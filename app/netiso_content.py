"""What the console holds, and moving things to and from it.

Built on what was found on a real console on 2026-10-16:

- Aurora's FTP root lists the drives that are plugged in (Hdd1, Usb0...).
- Its FTP server answers XCRC <path> with the CRC32 of a remote file, so a
  copy is checked without downloading it again.
- content.db / settings.db: ContentItems (games), ScanPaths and MountedDevices
  (which drive a game lives on), UserRecentGames (date of each launch, per
  profile), TitleUpdates.
- Game:\\Data\\GameData\\<TitleID>_<n>\\GameCoverInfo.bin is JSON listing the
  game's covers on XboxUnity, as JPEG/PNG addresses.
- Title updates and DLC are STFS packages: content type at 0x344, Title ID at
  0x360, display name (UTF-16) at 0x411. They go in
  Content\\0000000000000000\\<TitleID>\\<content type>\\.
- Aurora's web server starts a title with POST /title/launch, form fields
  path (device path of the folder), exec (file name), type (0 = xex).

Nothing here deletes anything on the console.
"""

import datetime
import ftplib
import json
import os
import re
import sqlite3
import struct
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zlib

import netiso_console
import netiso_nova
from netiso_i18n import tr

CONTENT_ROOT = "/Hdd1/Content/0000000000000000"
COVERS_API = "https://xboxunity.net/api/Covers/%08X"
SYSTEM_DRIVES = {"Game", "System", "OnBoardMU", "HddX", "Flash"}
FTP_TO_DEVICE = {"Hdd1": "\\Device\\Harddisk0\\Partition1"}
STFS_MAGICS = (b"LIVE", b"PIRS", b"CON ")
CONTENT_TYPES = {0x000B0000: "title_update", 0x00000002: "dlc", 0x000D0000: "arcade"}
CHUNK = 1024 * 1024


class TransferError(netiso_console.ConsoleError):
    pass


# ---- drives

def console_drives(ftp):
    """Storage the user cares about: the hard disk and any USB drive plugged in."""
    return [name for name, is_dir in netiso_console.list_dir(ftp, "/")
            if is_dir and name not in SYSTEM_DRIVES]


def drive_spaces(ftp, host):
    """[(FTP drive name, free bytes or None, total bytes or None)] of the plugged-in drives. Only xbdm knows the free space: it calls
    Hdd1 HDD: and Usb0 USB0: (read on HB's console, 2026-12-18)."""
    import netiso_xbdm
    return [(name,) + netiso_xbdm.drive_space(host, ("HDD" if name.lower() == "hdd1" else name.upper()) + ":\\")
            for name in console_drives(ftp)]


# ---- checked transfers

def remote_crc32(ftp, path):
    """CRC32 that Aurora's FTP server computes on the console (XCRC command)."""
    reply = ftp.sendcmd("XCRC " + path)
    values = re.findall(r"\b[0-9A-Fa-f]{8}\b", reply)
    if not values:
        raise TransferError(tr("verify_failed", path=path))
    value = values[-1]
    return int(value, 16)


def _ensure_dirs(ftp, folder):
    path = ""
    for part in folder.strip("/").split("/"):
        path += "/" + part
        try:
            ftp.mkd(path)
        except ftplib.error_perm:
            pass  # already there


def upload_verified(ftp, local_path, remote_path, progress=None):
    """Streams a file to the console, then compares its CRC32 on both sides."""
    _ensure_dirs(ftp, remote_path.rsplit("/", 1)[0])
    total = os.path.getsize(local_path)
    state = {"crc": 0, "done": 0}

    def sent(block):
        state["crc"] = zlib.crc32(block, state["crc"])
        state["done"] += len(block)
        if progress:
            progress(state["done"], total)

    with open(local_path, "rb") as f:
        ftp.storbinary("STOR " + remote_path, f, CHUNK, callback=sent)
    if remote_crc32(ftp, remote_path) != state["crc"]:
        raise TransferError(tr("verify_failed", path=remote_path))
    return state["crc"]


def download_verified(ftp, remote_path, local_path, progress=None, total=None):
    """Copies a console file to the PC, then compares its CRC32 on both sides."""
    os.makedirs(os.path.dirname(local_path) or ".", exist_ok=True)
    if total is None:
        try:
            total = ftp.size(remote_path)
        except ftplib.Error:
            total = 0
    state = {"crc": 0, "done": 0}
    partial = local_path + ".part"
    with open(partial, "wb") as out:
        def received(block):
            out.write(block)
            state["crc"] = zlib.crc32(block, state["crc"])
            state["done"] += len(block)
            if progress:
                progress(state["done"], total)
        ftp.retrbinary("RETR " + remote_path, received, CHUNK)
    if remote_crc32(ftp, remote_path) != state["crc"]:
        os.remove(partial)
        raise TransferError(tr("verify_failed", path=remote_path))
    os.replace(partial, local_path)
    return state["crc"]


# ---- title updates and DLC

STFS_HEADER = 0x500


def stfs_info(path):
    """(kind, title_id, content_type, display name) of a title update or DLC file, or None."""
    try:
        with open(path, "rb") as f:
            return parse_stfs_header(f.read(STFS_HEADER))
    except OSError:
        return None


def parse_stfs_header(header):
    """stfs_info() from the first STFS_HEADER bytes of a package, or None."""
    if len(header) < STFS_HEADER or header[:4] not in STFS_MAGICS:
        return None
    content_type, = struct.unpack_from(">I", header, 0x344)
    title_id, = struct.unpack_from(">I", header, 0x360)
    name = header[0x411:0x411 + 256].decode("utf-16-be", "replace").split("\0")[0].strip()
    return CONTENT_TYPES.get(content_type, "other"), title_id, content_type, name


def package_destination(path, info):
    """Where the console expects a package: Content\\0000000000000000\\<TitleID>\\<type>\\<file>."""
    _kind, title_id, content_type, _name = info
    return "%s/%08X/%08X/%s" % (CONTENT_ROOT, title_id, content_type, os.path.basename(path))


def install_package(ftp, path, progress=None):
    """Copies a title update or DLC file to its place on the console, checked."""
    info = stfs_info(path)
    if info is None or info[0] == "other":
        raise TransferError(tr("not_a_package", path=os.path.basename(path)))
    destination = package_destination(path, info)
    upload_verified(ftp, path, destination, progress)
    return destination


def pending_packages(ftp, game_folders):
    """Install packages inside game folders that the console's Content folder lacks.

    A game folder copied from a disc keeps, under Content\\0000000000000000\\, the
    data the console would have installed from that disc. Battlefield 4 waits
    forever on its loading screen without it. The destination comes from each
    package's own header: install and add-on discs keep their packages under a
    generic FFED2000\\FFFFFFFF folder that is not where they belong.
    Returns [{"game", "name", "source", "destination", "size"}].
    """
    found, present = [], {}
    for folder in game_folders:
        root = folder + "/Content/0000000000000000"
        for title, title_dir in netiso_console.list_dir(ftp, root):
            for kind, kind_dir in netiso_console.list_dir(ftp, "%s/%s" % (root, title)) if title_dir else []:
                if not kind_dir:
                    continue
                for name, is_dir in netiso_console.list_dir(ftp, "%s/%s/%s" % (root, title, kind)):
                    if is_dir:
                        continue
                    source = "%s/%s/%s/%s" % (root, title, kind, name)
                    info = parse_stfs_header(netiso_console.read_head(ftp, source, STFS_HEADER))
                    if info is None:
                        continue
                    destination = package_destination(name, info)
                    folder_there = destination.rsplit("/", 1)[0]
                    if folder_there not in present:
                        present[folder_there] = {n.lower() for n, d in
                                                 netiso_console.list_dir(ftp, folder_there) if not d}
                    if name.lower() in present[folder_there]:
                        continue
                    try:
                        size = ftp.size(source) or 0
                    except ftplib.Error:
                        size = 0
                    found.append({"game": folder.rsplit("/", 1)[-1], "name": info[3] or name,
                                  "source": source, "destination": destination, "size": size})
    return found


TU_API = "https://xboxunity.net/Resources/Lib/TitleUpdateInfo.php?titleid=%08X"


def aurora_updates(content_db, title_id, media_id):
    """Title updates Aurora downloaded for this disc (its TitleUpdates table), newest first:
    [{"name", "version", "live", "size"}]. live is the FTP path the console loads it from."""
    db, path = _open_db(content_db)
    try:
        drives = {row[0]: row[1] for row in db.execute("SELECT DeviceId, DeviceName FROM MountedDevices")}
        rows = db.execute("SELECT DisplayName, Version, LiveDeviceId, LivePath, FileName, FileSize FROM TitleUpdates "
                          "WHERE (TitleId & 4294967295) = ? AND (MediaId & 4294967295) = ?", (title_id, media_id))
        found = [{"name": name, "version": version, "size": size,
                  "live": "/%s%s%s" % (drives.get(device, "Hdd1"), (folder or "").replace("\\", "/"), file_name)}
                 for name, version, device, folder, file_name, size in rows]
    finally:
        db.close()
        os.remove(path)
    return sorted(found, key=lambda u: -u["version"])



def all_aurora_updates(content_db):
    """aurora_updates() for every disc at once: {(title_id, media_id): [updates, newest first]}."""
    db, path = _open_db(content_db)
    try:
        drives = {row[0]: row[1] for row in db.execute("SELECT DeviceId, DeviceName FROM MountedDevices")}
        found = {}
        for title_id, media_id, name, version, device, folder, file_name, size in db.execute(
                "SELECT TitleId, MediaId, DisplayName, Version, LiveDeviceId, LivePath, FileName, FileSize "
                "FROM TitleUpdates"):
            found.setdefault((title_id & 0xFFFFFFFF, media_id & 0xFFFFFFFF), []).append(
                {"name": name, "version": version, "size": size,
                 "live": "/%s%s%s" % (drives.get(device, "Hdd1"), (folder or "").replace("\\", "/"), file_name)})
    finally:
        db.close()
        os.remove(path)
    return {key: sorted(found_, key=lambda u: -u["version"]) for key, found_ in found.items()}


def console_overview(ftp, host, discs):
    """Everything the console page shows, in one pass over FTP and xbdm.

    discs: [(name, title_id, media_id)] of the library. Returns {"drives": drive_spaces(), "loaded": modules or None,
    "slots": 5 launch.ini paths ("" when empty, [] without launch.ini), "present": plugin_presence(),
    "hub": plugins.ini entries or None, "dlc": console_dlc(), "apps": apps_from_db() or None,
    "updates": [(name, title_id, newest version fetched, version active or 0)] for the library discs Aurora
    fetched an update for}."""
    loaded = loaded_modules(host)
    ini_path, raw = find_launch_ini(ftp)
    slots = plugin_slots(raw.decode("latin-1")) if raw else []
    hub = None
    index = hub_slot(slots)
    if index is not None:
        text = netiso_console.read_file(ftp, hub_list_path(slots[index]))
        hub = hub_entries(text.decode("latin-1")) if text else []
    content = netiso_console.read_file(ftp, netiso_console.AURORA_CONTENT_DB)
    settings = netiso_console.read_file(ftp, netiso_console.AURORA_SETTINGS_DB)
    apps = apps_from_db(content, settings) if content and settings else None
    updates = []
    fetched = all_aurora_updates(content) if content else {}
    for name, title_id, media_id in discs:
        found = fetched.get((title_id, media_id))
        if found:
            active = active_update(ftp, found)
            updates.append((name, title_id, found[0]["version"], active["version"] if active else 0))
    return {"drives": drive_spaces(ftp, host), "loaded": loaded, "slots": slots,
            "present": plugin_presence(ftp, [s for s in slots if s] + list(hub or [])), "hub": hub,
            "dlc": console_dlc(ftp), "apps": apps, "updates": updates}


def active_update(ftp, updates):
    """The update the console loads now, or None. Aurora's table keeps every version it fetched but only one file
    sits at the live path; its size picks which. shortcut: sizes are rounded to 0.1 MB, two versions of equal size
    show as the newer one; hash the file if that ever matters."""
    sizes = {}
    for update in updates:
        if update["live"] not in sizes:
            try:
                sizes[update["live"]] = ftp.size(update["live"])
            except ftplib.Error:
                sizes[update["live"]] = None
        live = sizes[update["live"]]
        if live is not None and "%.1f MB" % (live / (1 << 20)) == update["size"]:
            return update
    return None


def latest_update(title_id, media_id, timeout=20):
    """The newest title update number XboxUnity has for this disc, 0 when it has none."""
    data = json.loads(fetch(TU_API % title_id, timeout).decode("utf-8", "replace"))
    for media in data.get("MediaIDS") or []:
        if media.get("MediaID", "").upper() == "%08X" % media_id:
            return max((int(u.get("Version", 0)) for u in media.get("Updates") or []), default=0)
    return 0


def installed_dlc(ftp, title_id):
    """Names of the DLC packages installed for this game, on every drive."""
    names = []
    for drive in console_drives(ftp):
        folder = "/%s/Content/0000000000000000/%08X/00000002" % (drive, title_id)
        for name, is_dir in netiso_console.list_dir(ftp, folder):
            if not is_dir:
                info = parse_stfs_header(netiso_console.read_head(ftp, folder + "/" + name, STFS_HEADER))
                names.append(info[3] if info and info[3] else name)
    return names


def console_dlc(ftp):
    """Every DLC package on the console's drives: [{"source", "title_id", "file", "size"}]."""
    found = []
    for drive in console_drives(ftp):
        root = "/%s/Content/0000000000000000" % drive
        for title, is_dir in netiso_console.list_dir(ftp, root):
            folder = "%s/%s/00000002" % (root, title)
            for name, file_is_dir in netiso_console.list_dir(ftp, folder) if is_dir else []:
                if file_is_dir:
                    continue
                try:
                    size = ftp.size(folder + "/" + name) or 0
                except ftplib.Error:
                    size = 0
                found.append({"source": folder + "/" + name, "title_id": title, "file": name, "size": size})
    return found


def backup_dlc(ftp, folder, log=None):
    """Copies the console's DLC to folder\\<TitleID>\\00000002\\<file>, the layout it goes back in with.
    Files already there with the same size are skipped. Returns (copied, skipped, bytes copied)."""
    copied = skipped = total = 0
    for package in console_dlc(ftp):
        target = os.path.join(folder, package["title_id"], "00000002", package["file"])
        if os.path.exists(target) and os.path.getsize(target) == package["size"]:
            skipped += 1
            continue
        if log:
            log(package)
        download_verified(ftp, package["source"], target, total=package["size"])
        copied += 1
        total += package["size"]
    return copied, skipped, total


def title_status(ftp, content_db, title_id, media_id):
    """What the console holds for one disc: {"active": update or None, "tu_files": TU files present,
    "fetched": newest version Aurora downloaded (0 if none), "latest": XboxUnity's newest (None when
    unreachable), "dlc": [names]}."""
    updates = aurora_updates(content_db, title_id, media_id)
    tu_files = [name for drive in console_drives(ftp) for name, is_dir in netiso_console.list_dir(
        ftp, "/%s/Content/0000000000000000/%08X/000B0000" % (drive, title_id)) if not is_dir]
    try:
        latest = latest_update(title_id, media_id)
    except (OSError, ValueError):
        latest = None
    return {"active": active_update(ftp, updates), "tu_files": tu_files,
            "fetched": updates[0]["version"] if updates else 0, "latest": latest,
            "dlc": installed_dlc(ftp, title_id)}


def is_required(package):
    """Packages a game needs before it plays (HD content, multi-part installs), pre-ticked;
    DLC and language packs are left for the player to choose."""
    return bool(re.search(r"hd content|install|part\s*\d", package["name"], re.IGNORECASE))


def copy_on_console(ftp, source, destination, work_folder, progress=None):
    """Copies a console file to another console folder. Aurora's FTP cannot copy in
    place, so the file goes through the PC, its CRC32 checked on each leg."""
    local = os.path.join(work_folder, os.path.basename(source) + ".netiso")
    try:
        download_verified(ftp, source, local, (lambda d, t: progress(d, 2 * t)) if progress else None)
        size = os.path.getsize(local)
        upload_verified(ftp, local, destination, (lambda d, t: progress(size + d, 2 * size)) if progress else None)
    finally:
        if os.path.exists(local):
            os.remove(local)


# ---- game usage, from Aurora's databases

def filetime_to_datetime(value):
    """Windows FILETIME (100 ns since 1601), as Aurora stores dates, to a local datetime."""
    if not value:
        return None
    try:
        return datetime.datetime.fromtimestamp(value / 1e7 - 11644473600)
    except (OverflowError, OSError, ValueError):
        return None


def _open_db(data):
    handle, path = tempfile.mkstemp(suffix=".db")
    with os.fdopen(handle, "wb") as f:
        f.write(data)
    return sqlite3.connect(path), path


def game_usage(content_db, settings_db, skip_folder="\\NetISO"):
    """Games Aurora knows, with the last time any profile launched them.

    Returns [{"id", "title", "title_id", "folder", "drive", "last_played",
    "added"}], never played first, then oldest launch first. Tiles under
    skip_folder (NetISO's own) are left out: they take no space.
    """
    content, content_path = _open_db(content_db)
    settings, settings_path = _open_db(settings_db)
    try:
        drives = {row[0]: row[1] for row in content.execute(
            "SELECT DeviceId, DeviceName FROM MountedDevices")}
        scan_drive = {row[0]: drives.get(row[1], "?") for row in settings.execute(
            "SELECT Id, DeviceId FROM ScanPaths")}
        last = {}
        for content_id, when in settings.execute(
                "SELECT ContentId, MAX(DateTime) FROM UserRecentGames GROUP BY ContentId"):
            last[content_id] = when
        games = []
        skip = skip_folder.lower().rstrip("\\") + "\\"
        for row in content.execute("SELECT Id, TitleName, TitleId, Directory, ScanPathId, DateAdded "
                                   "FROM ContentItems"):
            content_id, title, title_id, folder, scan_id, added = row
            if (folder or "").lower().startswith(skip):
                continue
            games.append({"id": content_id, "title": title, "title_id": title_id, "folder": folder,
                          "drive": scan_drive.get(scan_id, "?"),
                          "last_played": filetime_to_datetime(last.get(content_id)),
                          "added": filetime_to_datetime(added)})
    finally:
        content.close()
        settings.close()
        os.remove(content_path)
        os.remove(settings_path)
    never = datetime.datetime.min
    games.sort(key=lambda g: (g["last_played"] is not None, g["last_played"] or never))
    return games


def read_usage(ftp):
    """game_usage() on the databases read from the running Aurora."""
    content = netiso_console.read_file(ftp, netiso_console.AURORA_CONTENT_DB)
    settings = netiso_console.read_file(ftp, netiso_console.AURORA_SETTINGS_DB)
    if content is None or settings is None:
        raise TransferError(tr("aurora_db_missing"))
    return game_usage(content, settings)


# ---- apps and plugins

# DashLaunch reads launch.ini from USB before the hard disk (XboxUnity Homebrew Store source).
LAUNCH_INI_ORDER = ("/Usb0/launch.ini", "/Usb1/launch.ini", "/Usb2/launch.ini", "/Hdd1/launch.ini")
# Aurora's ContentGroup: 1 Xbox 360, 2 XBLA, 4 Xbox classic (a content.db on GitHub). On HB's console (2026-12-09)
# group 5 held both the NetISO tiles and the "Applications" scan paths, so the tiles folder is left out by name.
GAME_GROUPS = {1, 2, 4}
APP_WORDS = ("app", "homebrew", "emulat", "tool", "util")


def plugin_lines(text):
    """[(slot, DashLaunch path)] of the filled [Plugins] lines of launch.ini."""
    return [(slot.group(1).split("=")[0].strip(), slot.group(2))
            for _n, slot, _kind in netiso_console._plugin_slots(text) if slot.group(2)]


PLUGIN_SLOTS = 5
BACKUP_SUFFIX = ".netiso.bak"


def plugin_slots(text):
    """The five [Plugins] values of launch.ini, "" for an empty or missing slot."""
    values = [""] * PLUGIN_SLOTS
    for _n, slot, _kind in netiso_console._plugin_slots(text):
        number = int(re.search(r"\d", slot.group(1)).group(0))
        if 1 <= number <= PLUGIN_SLOTS:
            values[number - 1] = slot.group(2)
    return values


def set_plugin_slots(text, values):
    """launch.ini with plugin1..plugin5 set to values ("" empties a slot), every other line kept.
    Missing slot lines go at the end of [Plugins]; a missing [Plugins] section is added."""
    lines = text.splitlines(keepends=True)
    newline = "\r\n" if "\r\n" in text or not text else "\n"
    done = set()
    for number, slot, _kind in netiso_console._plugin_slots(text):
        index = int(re.search(r"\d", slot.group(1)).group(0))
        if 1 <= index <= PLUGIN_SLOTS:
            lines[number] = "%s %s%s" % (slot.group(1), values[index - 1], slot.group(3) or newline)
            done.add(index)
    missing = ["plugin%d = %s%s" % (i, values[i - 1], newline) for i in range(1, PLUGIN_SLOTS + 1) if i not in done]
    if not missing:
        return "".join(lines)
    section = next((i for i, line in enumerate(lines) if re.match(r"\s*\[plugins\]", line, re.I)), None)
    if lines and not lines[-1].endswith(("\n", "\r")):
        lines[-1] += newline
    if section is None:
        return "".join(lines) + "[Plugins]" + newline + "".join(missing)
    end = next((i for i in range(section + 1, len(lines)) if re.match(r"\s*\[.+?\]", lines[i])), len(lines))
    while end > section + 1 and not lines[end - 1].strip():   # before the blank lines that close the section
        end -= 1
    return "".join(lines[:end] + missing + lines[end:])


def _plugin_name(path):
    return path.replace("/", "\\").rsplit("\\", 1)[-1].lower()


def plugin_conflicts(values, present=None):
    """Problems DashLaunch users meet, as translated lines. present: {path: True/False/None} from the console."""
    problems, seen = [], {}
    for index, path in enumerate(values, 1):
        if not path:
            continue
        name = _plugin_name(path)
        if name in seen:
            problems.append(tr("slot_twice", name=name, first=seen[name], second=index))
        seen.setdefault(name, index)
        if present and present.get(path) is False:
            problems.append(tr("slot_missing", slot=index, path=path))
        if name.startswith(("netusb", "cusbenet")) and index != 1:   # NetUsb360's README: plugin1, before xbdm
            problems.append(tr("slot_netusb_first", slot=index))
    names = set(seen)
    if "netiso.xex" in names and netiso_console.COMBINED_NAME.lower() in names:
        problems.append(tr("slot_netiso_twice"))
    return problems


HUB_NAME = "NetISOHub.xex"
HUB_HEADER = "; NetISOHub: one plugin per line, loaded in this order. Written by NetISO Manager.\r\n"


def hub_slot(values):
    """Index of the slot that loads NetISOHub.xex, or None."""
    return next((i for i, path in enumerate(values) if _plugin_name(path) == HUB_NAME.lower()), None)


def hub_list_path(hub_path):
    """FTP path of the plugins.ini that sits next to the hub (hub_path as DashLaunch writes it)."""
    return netiso_console.ini_to_ftp_path(hub_path).rsplit("/", 1)[0] + "/plugins.ini"


def hub_entries(text):
    """The plugins a plugins.ini lists, in order (what the hub skips is left out: blank lines, ; and # comments)."""
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith((";", "#"))]


def hub_text(entries):
    return HUB_HEADER + "".join(entry + "\r\n" for entry in entries)


def hub_conflicts(values, entries, present=None):
    """plugin_conflicts() for the hub's list, plus what the hub cannot do."""
    problems = []
    in_slots = {_plugin_name(path) for path in values if path}
    for entry in entries:
        name = _plugin_name(entry)
        if name == HUB_NAME.lower():
            problems.append(tr("hub_self"))
        elif name in in_slots:
            problems.append(tr("hub_also_slot", name=name))
        if name.startswith(("netusb", "cusbenet")):
            problems.append(tr("hub_netusb"))
        if present and present.get(entry) is False:
            problems.append(tr("hub_missing", path=entry))
    names = [_plugin_name(entry) for entry in entries]
    problems += [tr("hub_twice", name=name) for name in sorted({n for n in names if names.count(n) > 1})]
    return problems


def write_launch_ini(ftp, ini_path, old_bytes, new_text):
    """Saves the old launch.ini as launch.ini.netiso.bak next to it, then writes the new one."""
    netiso_console.write_file(ftp, ini_path + BACKUP_SUFFIX, old_bytes)
    netiso_console.write_file(ftp, ini_path, new_text.encode("latin-1"))   # the same bytes setup_console writes


def apps_from_db(content_db, settings_db, skip_folder="\\NetISO"):
    """Aurora's entries that are not games: [{"title", "title_id", "folder", "executable", "drive"}], by title."""
    content, content_path = _open_db(content_db)
    settings, settings_path = _open_db(settings_db)
    try:
        drives = {row[0]: row[1] for row in content.execute("SELECT DeviceId, DeviceName FROM MountedDevices")}
        columns = {row[1] for row in settings.execute("PRAGMA table_info(ScanPaths)")}
        script = "ScriptData" if "ScriptData" in columns else "''"
        scans = {row[0]: (drives.get(row[1], "?"), (row[2] or "").lower())
                 for row in settings.execute("SELECT Id, DeviceId, %s FROM ScanPaths" % script)}
        apps = []
        skip = skip_folder.lower().rstrip("\\") + "\\"
        for title, title_id, folder, executable, scan_id, group in content.execute(
                "SELECT TitleName, TitleId, Directory, Executable, ScanPathId, ContentGroup FROM ContentItems"):
            drive, kind = scans.get(scan_id, ("?", ""))
            if not any(word in kind for word in APP_WORDS) and (group in GAME_GROUPS
                                                                 or (folder or "").lower().startswith(skip)):
                continue
            apps.append({"title": title or executable, "title_id": (title_id or 0) & 0xFFFFFFFF, "folder": folder,
                         "executable": executable, "drive": drive})
    finally:
        content.close()
        settings.close()
        os.remove(content_path)
        os.remove(settings_path)
    return sorted(apps, key=lambda a: (a["title"] or "").lower())


def loaded_modules(host):
    """Lower-case names of the modules running on the console (xbdm "modules"), None when xbdm does not answer."""
    import re
    import netiso_xbdm
    try:
        with netiso_xbdm.Xbdm(host, timeout=3) as xbdm:
            xbdm._send("modules")
            xbdm._expect("202")
            names = set()
            while True:
                line = xbdm._line()
                if line == ".":
                    return names
                found = re.search(r'name="([^"]*)"', line)
                if found:
                    names.add(found.group(1).lower())
    except (OSError, netiso_xbdm.XbdmError):
        return None


def _exists(ftp, path):
    folder, name = path.rsplit("/", 1)
    return any(entry.lower() == name.lower() for entry, _is_dir in netiso_console.list_dir(ftp, folder or "/"))


def find_launch_ini(ftp):
    """(FTP path, bytes) of the launch.ini DashLaunch reads, USB first; (None, None) when there is none."""
    for path in LAUNCH_INI_ORDER:
        if not _exists(ftp, path):   # Aurora's FTP hangs on RETR of a missing file (seen on Usb0, 2026-12-09)
            continue
        data = netiso_console.read_file(ftp, path)
        if data is not None:
            return path, data
    return None, None


def plugin_presence(ftp, values):
    """{path: True/False/None} for the filled slots (None: a drive DashLaunch names that FTP does not know)."""
    present = {}
    for path in values:
        if path and path not in present:
            try:
                present[path] = _exists(ftp, netiso_console.ini_to_ftp_path(path))
            except netiso_console.ConsoleError:
                present[path] = None
    return present


def install_plugin_file(ftp, local_path, device):
    """Copies a plugin .xex from the PC to the Plugins folder of a drive, checked. device "Hdd:" or "Usb:".
    Returns the DashLaunch path to put in a slot."""
    ini_path = "%s\\Plugins\\%s" % (device, os.path.basename(local_path))
    upload_verified(ftp, local_path, netiso_console.ini_to_ftp_path(ini_path))
    return ini_path


def console_apps(ftp, loaded=None, skip_folder="\\NetISO"):
    """What the running Aurora shows of the console's plugins and applications.

    Returns (launch.ini path or None, plugins, apps). plugins: [{"slot", "path", "name", "present", "loaded"}];
    present is None when the path's drive is unknown, loaded None when xbdm said nothing (loaded_modules).
    """
    plugins = []
    ini_path, text = find_launch_ini(ftp)
    if ini_path:
        for slot, path in plugin_lines(text.decode("utf-8", "replace")):
            name = path.replace("/", "\\").rsplit("\\", 1)[-1]
            try:
                present = _exists(ftp, netiso_console.ini_to_ftp_path(path))
            except netiso_console.ConsoleError:
                present = None
            plugins.append({"slot": slot, "path": path, "name": name, "present": present,
                            "loaded": None if loaded is None else name.lower() in loaded})
    content = netiso_console.read_file(ftp, netiso_console.AURORA_CONTENT_DB)
    settings = netiso_console.read_file(ftp, netiso_console.AURORA_SETTINGS_DB)
    if content is None or settings is None:
        raise TransferError(tr("aurora_db_missing"))
    return ini_path, plugins, apps_from_db(content, settings, skip_folder)


# ---- covers

def cover_urls(cover_info):
    """Cover addresses from a GameCoverInfo.bin, official covers first.

    Returns [(front, thumbnail)]: front is a PNG, thumbnail a small JPEG.
    """
    try:
        entries = json.loads(cover_info.decode("utf-8", "replace"))
    except ValueError:
        return []
    if not isinstance(entries, list):
        return []
    entries = [e for e in entries if isinstance(e, dict) and e.get("front")]
    entries.sort(key=lambda e: not e.get("official"))
    return [(e["front"], e.get("thumbnail") or e["front"]) for e in entries]


def fetch(url, timeout=20):
    """The bytes at an address. XboxUnity answers 403 to Python's default User-Agent."""
    request = urllib.request.Request(url, headers={"User-Agent": "NetISO Manager"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def online_covers(title_id, timeout=20):
    """cover_urls() straight from XboxUnity, the list Aurora itself saves in GameCoverInfo.bin.
    Empty when it has none. Raises OSError when the site cannot be reached."""
    try:
        return cover_urls(fetch(COVERS_API % title_id, timeout))
    except urllib.error.HTTPError:
        return []


def download_covers(title_ids, folder, timeout=20):
    """Front covers of these games, saved as folder/<TITLEID>.png. Yields each title ID
    once its file is there. Games already saved or without art are skipped; stops when
    XboxUnity is out of reach."""
    os.makedirs(folder, exist_ok=True)
    for title_id in title_ids:
        path = os.path.join(folder, "%08X.png" % title_id)
        if os.path.exists(path):
            continue
        try:
            urls = online_covers(title_id, timeout)
            if not urls:
                continue
            data = fetch(urls[0][0], timeout)
        except urllib.error.HTTPError:
            continue
        except OSError:
            return
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
        yield title_id


# ---- launching a title on the console from the PC

def device_folder(ftp_folder):
    """FTP folder (/Hdd1/NetISO/Halo Wars) to the device path Aurora's launcher wants."""
    parts = ftp_folder.strip("/").split("/")
    device = FTP_TO_DEVICE.get(parts[0])
    if device is None:
        raise TransferError(tr("launch_drive_unsupported", drive=parts[0]))
    return device + "".join("\\" + p for p in parts[1:])


def restart_aurora_if_idle(host, user, password):
    """Starts Aurora again when it is what the console shows (never during a game).

    Aurora runs its list filters only while building the list: the NetISO games
    appear or vanish at its next start. Called when the server starts or stops.
    Returns True when Aurora was restarted.
    """
    client = netiso_nova.NovaClient(host, user or "xboxhttp", password or "xboxhttp")
    try:
        path = json.loads(client._get("/title")).get("path", "")
    except (netiso_nova.NovaError, ValueError):
        return False
    if not path.lower().endswith("\\aurora.xex"):
        return False
    folder, executable = path.rsplit("\\", 1)
    body = urllib.parse.urlencode({"path": folder, "exec": executable, "type": "0"}).encode()
    try:
        client._request("/title/launch", data=body)
    except netiso_nova.NovaError:
        return False
    return True


def launch_on_console(host, user, password, ftp_folder, executable="default.xex"):
    """Asks Aurora to start a title. The console leaves whatever it is running."""
    client = netiso_nova.NovaClient(host, user or "xboxhttp", password or "xboxhttp")
    body = urllib.parse.urlencode({"path": device_folder(ftp_folder), "exec": executable,
                                   "type": "0"}).encode()
    client.login()
    client._request("/title/launch", data=body)
