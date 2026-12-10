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


def console_apps(ftp, loaded=None, skip_folder="\\NetISO"):
    """What the running Aurora shows of the console's plugins and applications.

    Returns (launch.ini path or None, plugins, apps). plugins: [{"slot", "path", "name", "present", "loaded"}];
    present is None when the path's drive is unknown, loaded None when xbdm said nothing (loaded_modules).
    """
    ini_path, plugins = None, []
    for path in LAUNCH_INI_ORDER:
        if not _exists(ftp, path):   # Aurora's FTP hangs on RETR of a missing file (seen on Usb0, 2026-12-09)
            continue
        text = netiso_console.read_file(ftp, path)
        if text is not None:
            ini_path = path
            break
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
