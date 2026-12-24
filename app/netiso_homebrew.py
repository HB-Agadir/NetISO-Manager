"""Emulators and homebrew apps for the console: a helper to install them, not a shop.

Three sources, never mixed up on screen:
- The Homebrew App Store's signed catalogue (github.com/xenosworks/homebrew-app-store, MIT): each entry gives its package
  zip with the SHA-256 of the zip and of every file in it. It is taken only when xenosworks's key signed it (ECDSA P-256
  over SHA-256, the signature in DER beside it as catalogue.json.sig), the check the store makes on the console.
- guide.json: projects whose README was read, with where each one goes and what it needs. The newest copy comes from this
  project's repository, and each version from the author's own GitHub releases, checked against the SHA-256 GitHub gives.
- Anything the player downloaded: the file is opened and its .xex read, to say what it is and where it goes.
On top of that, news() lists projects just published on GitHub; those are only shown, with a link to their page.

An app goes in <drive>/apps/<id>, with app.json written last in the store's own receipt format, so the store on the
console sees it installed and offers its updates. What the player supplies (games, BIOS) is never downloaded: the
Manager only copies the player's own files from the PC into the folder the app reads them from.
"""

import hashlib
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import zipfile

import netiso_console
import netiso_content
from netiso_i18n import tr

CATALOGUE_URL = "https://xenosworks.github.io/homebrew-app-catalogue/catalogue.json"
# keys/catalogue.pub.pem of the store, the key the store on the console trusts.
STORE_KEY_PEM = """-----BEGIN PUBLIC KEY-----
MFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEykBBsrApVyYE7th/sTO9pliiUKHa
fpebrbAfjFZSVydvdJkGqun/nPwjMOnpvUKKtAcO6toLMeGDghDtXhg9iA==
-----END PUBLIC KEY-----"""

APP_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
GUIDE_URL = "https://raw.githubusercontent.com/HB-Agadir/NetISO-Manager/main/app/guide.json"
SEARCH_URL = "https://api.github.com/search/repositories?sort=updated&per_page=40&q=topic:%s"
NEWS_TOPICS = ("rgh", "xbox-360-homebrew", "xbox360+topic:homebrew")
WIKIS = (("ConsoleMods", "https://consolemods.org/wiki/Xbox_360:Emulators"),
         ("Emulation Wiki", "https://emulation.gametechwiki.com/index.php/Emulators_on_Xbox_360"))   # read by people only:
                                                                    # both turn programs away
RELEASE_CACHE_S = 6 * 3600        # GitHub allows 60 questions an hour without an account
NAME_MAX = 42                     # FATX, the internal disk's format, holds no longer file name


class HomebrewError(Exception):
    pass


# ---- ECDSA P-256 (FIPS 186-4), enough to check one signature without a crypto library ----

_P = 2 ** 256 - 2 ** 224 + 2 ** 192 + 2 ** 96 - 1
_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_A = _P - 3
_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
      0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)


def _add(p, q):
    if p is None:
        return q
    if q is None:
        return p
    if p[0] == q[0] and (p[1] + q[1]) % _P == 0:
        return None
    if p == q:
        slope = (3 * p[0] * p[0] + _A) * pow(2 * p[1], -1, _P)
    else:
        slope = (q[1] - p[1]) * pow(q[0] - p[0], -1, _P)
    x = (slope * slope - p[0] - q[0]) % _P
    return x, (slope * (p[0] - x) - p[1]) % _P


def _mul(k, point):
    result = None
    while k:
        if k & 1:
            result = _add(result, point)
        point = _add(point, point)
        k >>= 1
    return result


def _der_int(data, at):
    if data[at] != 0x02:
        raise ValueError("not an integer")
    size = data[at + 1]
    return int.from_bytes(data[at + 2:at + 2 + size], "big"), at + 2 + size


def public_key(pem):
    """(x, y) from a PEM P-256 public key: its last 65 bytes are 04, x and y."""
    import base64
    der = base64.b64decode("".join(line for line in pem.strip().splitlines() if "-----" not in line))
    if len(der) < 65 or der[-65] != 4:
        raise ValueError("not an uncompressed P-256 key")
    return int.from_bytes(der[-64:-32], "big"), int.from_bytes(der[-32:], "big")


def signed(data, signature, key):
    """True when signature (DER) is key's ECDSA P-256 signature of data's SHA-256."""
    try:
        if signature[0] != 0x30:
            return False
        r, at = _der_int(signature, 2)
        s, _ = _der_int(signature, at)
    except (IndexError, ValueError):
        return False
    if not (0 < r < _N and 0 < s < _N):
        return False
    z = int.from_bytes(hashlib.sha256(data).digest(), "big")
    w = pow(s, -1, _N)
    point = _add(_mul(z * w % _N, _G), _mul(r * w % _N, key))
    return point is not None and point[0] % _N == r


# ---- the list ----

def guide(timeout=15):
    """The entries of guide.json: the repository's copy when it is newer than the one shipped with the app."""
    with open(os.path.join(APP_DIR, "guide.json"), encoding="utf-8") as f:
        shipped = json.load(f)
    try:
        online = json.loads(netiso_content.fetch(GUIDE_URL, timeout))
        if online.get("schema") == 1 and online["updated"] > shipped["updated"]:
            return online["apps"]
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        pass                      # offline, or no such file yet: the shipped one does
    return shipped["apps"]


def store_apps(timeout=30):
    """The Homebrew App Store's apps; raises HomebrewError when the signature is not the store's."""
    data = netiso_content.fetch(CATALOGUE_URL, timeout)
    signature = netiso_content.fetch(CATALOGUE_URL + ".sig", timeout)
    if not signed(data, signature, public_key(STORE_KEY_PEM)):
        raise HomebrewError("the catalogue is not signed with the Homebrew App Store's key")
    listing = json.loads(data)
    # the store installs itself; the Manager lists what runs from the dashboard
    return [dict(app, kind="emulators" if app.get("category") == "emulators" else "ports", page=app.get("source", ""),
                 catalogue=listing.get("url", CATALOGUE_URL), serial=listing.get("serial", 0))
            for app in listing.get("apps", []) if app.get("id") != "homebrew-app-store" and app.get("package")]


def catalogue(language="en", cache_path=None, timeout=30):
    """(apps, problems): the store's apps then the guide's, as dicts, and what could not be read, as
    sentences to show."""
    problems, entries = [], guide()
    known_here = {entry["id"]: entry for entry in entries}

    def translated(entry):
        return {field: entry[field].get(language) or entry[field]["en"] for field in ("sentence", "needs") if field in entry}
    try:
        apps = store_apps(timeout)
    except (OSError, ValueError, HomebrewError) as error:
        apps = []
        problems.append(tr("hb_failed", error=error))
    for app in apps:
        entry = known_here.get(app["id"], {})
        app.update(translated(entry), targets=entry.get("files"))
    limited = False
    known = {app["id"] for app in apps}
    cache = _read_cache(cache_path)
    for entry in entries:
        if entry["id"] in known or not entry.get("repo"):
            continue
        app = dict(entry, targets=entry.get("files"), page="https://github.com/" + entry["repo"])
        app.update(translated(entry))
        app.pop("files", None)              # in the store's entries "files" is the package's content
        if entry.get("asset"):
            try:
                app.update(_release(entry, cache, timeout))
            except (OSError, ValueError, KeyError, IndexError, HomebrewError) as error:
                if getattr(error, "code", None) in (403, 429):      # said once: the next ones would be refused too
                    limited = True
                else:
                    problems.append(tr("hb_failed", error="%s: %s" % (entry["name"], error)))
        apps.append(app)
    if limited:
        problems.append(tr("hb_github_limit"))
    _write_cache(cache_path, cache)
    return apps, problems


def _read_cache(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError, TypeError):
        return {}


def _write_cache(path, cache):
    if path:
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(cache, f)
        except OSError:
            pass


def _release(entry, cache, timeout):
    """The version and the file of a guide entry's newest GitHub release, from cache when read a short while ago."""
    kept = cache.get(entry["repo"])
    if not kept or time.time() - kept["at"] > RELEASE_CACHE_S:
        try:
            releases = json.loads(netiso_content.fetch(
                "https://api.github.com/repos/%s/releases?per_page=8" % entry["repo"], timeout))
            kept = cache[entry["repo"]] = {"at": time.time(), "releases": [
                {"tag_name": r["tag_name"], "prerelease": r["prerelease"], "published_at": r["published_at"],
                 "assets": [{k: a.get(k) for k in ("name", "size", "digest", "browser_download_url")}
                            for a in r["assets"]]} for r in releases if not r.get("draft")]}
        except OSError:
            if not kept:
                raise                       # GitHub out of reach or its hourly limit: an old answer is better than none
    for release in kept["releases"]:
        if release["prerelease"] and not entry.get("prerelease"):
            continue
        for asset in release["assets"]:
            if re.search(entry["asset"], asset["name"], re.I) and str(asset["digest"]).startswith("sha256:"):
                return {"version": release["tag_name"].lstrip("vV"), "published": release["published_at"][:10],
                        "catalogue": "https://github.com/%s/releases" % entry["repo"], "serial": 0,
                        "package": {"url": asset["browser_download_url"], "size": asset["size"], "name": asset["name"],
                                    "sha256": asset["digest"].split(":", 1)[1]}}
    raise HomebrewError("no file to install in its releases")


def news(known_repos, cache_path=None, timeout=20):
    """Projects for modded consoles just updated on GitHub: [{"name", "page", "sentence", "stars", "license", "date"}].
    Nobody checked them: they are only shown. Those without a licence are left out (it also drops the
    suspicious "mod suites" seen under these topics), and so are the Switch ports that share these topics."""
    cache = _read_cache(cache_path)
    kept = cache.get("news")
    if kept and time.time() - kept["at"] < RELEASE_CACHE_S:
        return kept["found"]
    try:
        items = [repo for topic in NEWS_TOPICS
                 for repo in json.loads(netiso_content.fetch(SEARCH_URL % topic, timeout)).get("items", [])]
    except OSError:
        if kept:
            return kept["found"]
        raise
    found = {}
    for repo in items:
        text = " ".join([repo["name"], repo.get("description") or ""] + repo.get("topics", [])).lower()
        if (not repo.get("license") or repo.get("archived") or repo["full_name"].lower() in known_repos
                or re.search(r"switch|\bnx\b|keyvault|\bkv\b", text)):
            continue
        found[repo["full_name"]] = {"name": repo["full_name"], "page": repo["html_url"],
                                    "sentence": repo.get("description") or "", "stars": repo["stargazers_count"],
                                    "license": (repo["license"].get("spdx_id") or "").replace("NOASSERTION", ""), "date": repo["pushed_at"][:10]}
    newest = sorted(found.values(), key=lambda r: r["date"], reverse=True)[:15]
    cache["news"] = {"at": time.time(), "found": newest}
    _write_cache(cache_path, cache)
    return newest


def installed(ftp, drive="Hdd1"):
    """{app id: version} from the app.json receipts in /<drive>/apps."""
    found = {}
    for name, is_dir in netiso_console.list_dir(ftp, "/%s/apps" % drive):
        if not is_dir:
            continue
        raw = netiso_console.read_file(ftp, "/%s/apps/%s/app.json" % (drive, name))
        try:
            receipt = json.loads(raw) if raw else None
        except ValueError:
            receipt = None
        if receipt and receipt.get("id"):
            found[receipt["id"]] = receipt.get("version", "")
    return found


# ---- installing ----

def download(app, progress=None):
    """The package zip's bytes, checked against its SHA-256."""
    package = app["package"]
    request = netiso_content.urllib.request.Request(package["url"], headers={"User-Agent": "NetISO Manager"})
    data = io.BytesIO()
    with netiso_content.urllib.request.urlopen(request, timeout=60) as response:
        while True:
            block = response.read(1 << 20)
            if not block:
                break
            data.write(block)
            if progress:
                progress("download", data.tell(), package.get("size") or 0)
    raw = data.getvalue()
    if hashlib.sha256(raw).hexdigest() != package["sha256"].lower():
        raise HomebrewError("%s: the download is not the published file" % app["name"])
    return raw


def _root(paths, wanted=None):
    """The folder, inside an archive, that holds the app: where its .xex is, nearest the top, default.xex first."""
    xex = [p for p in paths if p.lower().endswith(".xex")]
    if not xex:
        return ""
    best = min(xex, key=lambda p: (p.count("/"), os.path.basename(p).lower() != (wanted or "default.xex").lower(), p.lower()))
    return best.rsplit("/", 1)[0] + "/" if "/" in best else ""


def package_files(app, raw):
    """[(path inside the app's folder, bytes)] from the package, every file checked when the catalogue lists it."""
    if raw[:4] == b"XEX2":        # a release that is only the program
        return [("default.xex", raw)]
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as error:
        raise HomebrewError("%s: %s" % (app["name"], error))
    names = [n for n in archive.namelist() if not n.endswith("/")]
    for name in names:
        if ".." in name.split("/") or name.startswith("/") or ":" in name:
            raise HomebrewError("%s: unsafe path %s in the package" % (app["name"], name))
    # an author's zip: the folder holding the program goes in (store packages have their files at the root)
    root = "" if app.get("files") else _root(names, app.get("launch"))
    files = [(name[len(root):], archive.read(name)) for name in names if name.startswith(root)]
    listed = {f["path"].replace("\\", "/"): f for f in app.get("files") or []}
    if listed:
        have = {path: data for path, data in files}
        for path, entry in listed.items():
            data = have.get(path)
            if data is None or hashlib.sha256(data).hexdigest() != entry["sha256"].lower():
                raise HomebrewError("%s: %s is not the catalogue's" % (app["name"], path))
        files = [(path, have[path]) for path in listed]
    return files


def receipt(app, files):
    """The store's app.json (homebrew-app-store src/install.c, make_receipt)."""
    listed = app.get("files") or [{"path": path.replace("/", "\\"), "size": len(data),
                                   "sha256": hashlib.sha256(data).hexdigest()} for path, data in files]
    return json.dumps({"id": app["id"], "name": app["name"], "author": app.get("author", ""),
                       "version": app.get("version", ""), "version_number": app.get("version_number", 0),
                       "title_id": app.get("title_id", ""), "catalogue": app.get("catalogue", ""),
                       "serial": app.get("serial", 0), "files": listed}, indent=1).encode("utf-8")


def _check_fits(ftp, host, drive, sizes):
    """Raises HomebrewError when the files' names or their total size do not fit the drive. sizes: {path: bytes}."""
    if drive.lower().startswith("hdd"):
        for path in sizes:
            for part in path.split("/"):
                if len(part) > NAME_MAX:
                    raise HomebrewError(tr("hb_long_name", name=part, max=NAME_MAX))
    if host:
        free = {name: free for name, free, _total in netiso_content.drive_spaces(ftp, host)}.get(drive)
        total = sum(sizes.values())
        if free is not None and total + (8 << 20) > free:
            raise HomebrewError(tr("hb_no_room", need=total / 1e6, free=free / 1e6))


def install(ftp, app, raw, drive="Hdd1", progress=None, host=None):
    """Checks a downloaded package and copies it to /<drive>/apps/<id>; returns that folder."""
    files = package_files(app, raw)
    _check_fits(ftp, host, drive, {path: len(data) for path, data in files})
    folder = "/%s/apps/%s" % (drive, app["id"])
    done = 0
    for path, data in files:
        remote = folder + "/" + path
        netiso_content._ensure_dirs(ftp, remote.rsplit("/", 1)[0])
        netiso_console.write_file(ftp, remote, data)
        done += 1
        if progress:
            progress("copy", done, len(files))
    netiso_console.write_file(ftp, folder + "/app.json", receipt(app, files))  # last, as the store does
    return folder


# ---- what the player downloaded ----

def _unpack(path):
    """The folder holding what `path` contains, and whether it is a temporary one to delete afterwards."""
    if os.path.isdir(path):
        return path, False
    folder = tempfile.mkdtemp(prefix="netiso_app_")
    try:
        if path.lower().endswith(".xex"):
            shutil.copy(path, folder)
        elif zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                archive.extractall(folder)        # Python drops drive letters and ".." from the names
        else:                                     # .7z, .rar: the tar that comes with Windows 10 and 11 reads them
            tar = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "tar.exe")
            done = subprocess.run([tar, "-xf", path, "-C", folder], capture_output=True,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if done.returncode:
                raise HomebrewError(tr("hb_cannot_open", name=os.path.basename(path)))
    except (OSError, zipfile.BadZipFile, RuntimeError) as error:   # RuntimeError: a zip with a password
        shutil.rmtree(folder, ignore_errors=True)
        raise HomebrewError("%s: %s" % (os.path.basename(path), error))
    except HomebrewError:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    return folder, True


def _plain(text):
    return re.sub(r"[^a-z0-9]", "", text.lower())


def inspect(path, entries=()):
    """What a downloaded file (or folder) is, read from its content:
    {"kind", "name", "folder", "root", "files": {path: size}, "temporary", "entry", "version"}.
    kind: "app" (a program Aurora can start), "plugin" (for DashLaunch), "patch" (a title update), "xell" (starts from XeLL)
    or "unknown". entry: the guide's entry when the name is one it knows. Raises HomebrewError when it cannot be opened.
    Call discard() with the result when done."""
    base, temporary = _unpack(path)
    files = {}
    for folder, _dirs, names in os.walk(base):
        for name in names:
            full = os.path.join(folder, name)
            if not os.path.islink(full):
                files[os.path.relpath(full, base).replace("\\", "/")] = os.path.getsize(full)
    flags = {}
    for name in files:
        if name.lower().endswith(".xex"):
            with open(os.path.join(base, name), "rb") as f:
                head = f.read(8)
            if len(head) == 8 and head[:4] == b"XEX2":
                flags[name] = struct.unpack(">I", head[4:])[0]      # XEX module flags: 1 title, 8 DLL, 0x10 patch
    titles = [n for n, f in flags.items() if f & 1]
    if titles:
        kind, root = "app", _root(titles)
    elif flags:
        kind = "plugin" if any(f & 8 for f in flags.values()) else "patch"
        root = _root(list(flags))
    else:
        kind = "xell" if any(n.lower().endswith((".elf", ".elf32", ".elf64")) for n in files) else "unknown"
        root = ""
    stem = os.path.basename(path.rstrip("/\\"))
    if not os.path.isdir(path):
        stem = os.path.splitext(stem)[0]
    version = re.search(r"\d+(?:\.\d+)+", stem)
    title = root.rstrip("/").rsplit("/", 1)[-1] or re.sub(r"[-_ ]*v?\d+(?:\.\d+)+.*$", "", stem) or stem
    entry = next((e for e in entries if _plain(e.get("name") or e["id"]) in (_plain(title), _plain(stem))
                  or _plain(stem).startswith(_plain(e.get("name") or e["id"]))), None)
    return {"kind": kind, "name": re.sub(r'[<>:"/\\|?*,;=+\[\]]', "", (entry or {}).get("name") or title)[:NAME_MAX].strip(),
            "folder": base, "root": root, "temporary": temporary, "entry": entry,
            "version": version.group(0) if version else "",
            "files": {n: size for n, size in files.items() if n.startswith(root)} if kind == "app" else
                     {n: files[n] for n in flags} if kind == "plugin" else files}


def discard(found):
    if found["temporary"]:
        shutil.rmtree(found["folder"], ignore_errors=True)


def install_found(ftp, found, drive, progress=None, host=None):
    """Copies an inspected app to /<drive>/apps/<name>, each file checked; returns that folder."""
    entry, root = found["entry"], found["root"]
    sizes = {name[len(root):]: size for name, size in found["files"].items()}
    _check_fits(ftp, host, drive, sizes)
    folder = "/%s/apps/%s" % (drive, entry["id"] if entry else found["name"])
    for done, name in enumerate(sorted(found["files"]), 1):
        netiso_content.upload_verified(ftp, os.path.join(found["folder"], name), folder + "/" + name[len(root):])
        if progress:
            progress("copy", done, len(found["files"]))
    if entry:                     # the receipt lets the Manager and the store follow its updates
        files = []
        for name in found["files"]:
            with open(os.path.join(found["folder"], name), "rb") as f:
                files.append((name[len(root):], f.read()))
        netiso_console.write_file(ftp, folder + "/app.json", receipt(dict(entry, files=None, version=found["version"]), files))
    return folder


def aurora_scans(content_db, settings_db, drive, folder):
    """True when Aurora looks for programs in <drive>:<folder> (like \\apps): one of its scan paths is that folder or one
    above it. None when its databases cannot be read."""
    try:
        content, content_path = netiso_content._open_db(content_db)
        settings, settings_path = netiso_content._open_db(settings_db)
    except Exception:
        return None
    try:
        drives = {row[0]: (row[1] or "").lower() for row in content.execute("SELECT DeviceId, DeviceName FROM MountedDevices")}
        def parts(path):
            return [part for part in (path or "").lower().split("\\") if part]
        wanted = parts(folder)
        return any(drives.get(device) == drive.lower() and wanted[:len(parts(path))] == parts(path)
                   for device, path in settings.execute("SELECT DeviceId, Path FROM ScanPaths"))
    except Exception:
        return None
    finally:
        content.close()
        settings.close()
        os.remove(content_path)
        os.remove(settings_path)


def player_targets(app):
    """Where an app reads the player's own files: [(folder inside its own, extensions or None for any, fixed name)]."""
    return [(sub, tuple(ext) if ext else None, fixed) for sub, ext, fixed in app.get("targets") or [["", None, None]]]


def send_player_files(ftp, folder, target, paths, progress=None):
    """Copies the player's files into the app's folder; returns (copied, skipped). A file already there with the same
    size is skipped."""
    sub, extensions, fixed = target
    remote_dir = folder + ("/" + sub if sub else "")
    there = {}
    for name, is_dir in netiso_console.list_dir(ftp, remote_dir):
        if not is_dir:
            try:
                there[name.lower()] = ftp.size(remote_dir + "/" + name)
            except netiso_console.ftplib.Error:
                pass
    copied = skipped = 0
    for path in paths:
        if extensions and os.path.splitext(path)[1].lower() not in extensions:
            continue
        name = fixed or os.path.basename(path)
        if there.get(name.lower()) == os.path.getsize(path):
            skipped += 1
            continue
        netiso_content.upload_verified(ftp, path, remote_dir + "/" + name,
                                       (lambda d, t, n=name: progress(n, d, t)) if progress else None)
        copied += 1
    return copied, skipped
