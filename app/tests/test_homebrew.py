import hashlib
import io
import json
import os
import re
import sqlite3
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import netiso_homebrew as h  # noqa: E402
import netiso_i18n  # noqa: E402


def _sign(data, d, k):
    """ECDSA P-256 signature in DER, for the test only."""
    z = int.from_bytes(hashlib.sha256(data).digest(), "big")
    r = h._mul(k, h._G)[0] % h._N
    s = pow(k, -1, h._N) * (z + r * d) % h._N

    def integer(v):
        b = v.to_bytes(33, "big").lstrip(b"\0")
        b = b"\0" + b if b[0] & 0x80 else b
        return b"\x02" + bytes([len(b)]) + b
    body = integer(r) + integer(s)
    return b"\x30" + bytes([len(body)]) + body


def _zip(entries):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, data in entries:
            z.writestr(name, data)
    return out.getvalue()


class HomebrewTest(unittest.TestCase):
    def test_signature_is_checked(self):
        d = 0x1234567890ABCDEF
        key = h._mul(d, h._G)
        sig = _sign(b"catalogue", d, 0xC0FFEE)
        self.assertTrue(h.signed(b"catalogue", sig, key))
        self.assertFalse(h.signed(b"catalogue!", sig, key))
        self.assertFalse(h.signed(b"catalogue", sig, h._mul(d + 1, h._G)))
        self.assertFalse(h.signed(b"catalogue", b"junk", key))

    def test_store_key_parses(self):
        x, y = h.public_key(h.STORE_KEY_PEM)
        b = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
        self.assertEqual((y * y - x ** 3 - h._A * x - b) % h._P, 0)  # on the curve

    def test_github_zip_loses_its_folder_and_store_files_are_checked(self):
        raw = _zip([("Emu/default.xex", b"x"), ("Emu/art/cover.png", b"p")])
        self.assertEqual(h.package_files({"name": "Emu"}, raw), [("default.xex", b"x"), ("art/cover.png", b"p")])
        listed = {"name": "S", "files": [{"path": "app\\a.xex", "size": 1, "sha256": hashlib.sha256(b"x").hexdigest()}]}
        self.assertEqual(h.package_files(listed, _zip([("app/a.xex", b"x")])), [("app/a.xex", b"x")])
        with self.assertRaises(h.HomebrewError):
            h.package_files(listed, _zip([("app/a.xex", b"changed")]))
        with self.assertRaises(h.HomebrewError):
            h.package_files({"name": "E"}, _zip([("Emu/../../evil", b"x")]))

    def test_receipt_is_the_store_format(self):
        r = json.loads(h.receipt({"id": "emu", "name": "Emu", "version": "1.0"}, [("a/b.xex", b"x")]))
        self.assertEqual(r["id"], "emu")
        self.assertEqual(r["files"], [{"path": "a\\b.xex", "size": 1, "sha256": hashlib.sha256(b"x").hexdigest()}])

    def test_every_app_has_a_place_for_player_files(self):
        self.assertEqual(h.player_targets({"id": "unknown"}), [("", None, None)])
        self.assertEqual(h.player_targets({"targets": [["roms", [".z64"], None]]}), [("roms", (".z64",), None)])

    def test_the_shipped_guide_is_complete(self):
        with mock.patch.object(h.netiso_content, "fetch", side_effect=OSError("offline")):
            entries = h.guide()
        self.assertEqual(len({e["id"] for e in entries}), len(entries))
        for entry in entries:
            if entry.get("repo"):
                re.compile(entry.get("asset", ""))
                self.assertIn(entry["kind"], ("emulators", "apps", "plugins"))
                for field in ("sentence", "needs"):
                    if field in entry:
                        self.assertEqual(set(entry[field]), set(netiso_i18n.LANGUAGES), entry["id"])

    def test_guide_takes_the_newer_copy_only(self):
        for date, taken in (("2000-01-01", False), ("2999-01-01", True)):
            online = json.dumps({"schema": 1, "updated": date, "apps": [{"id": "new"}]}).encode()
            with mock.patch.object(h.netiso_content, "fetch", return_value=online):
                self.assertEqual(h.guide() == [{"id": "new"}], taken)

    def test_release_skips_test_versions_and_files_without_a_digest(self):
        def release(tag, pre, digest="sha256:ab"):
            return {"tag_name": tag, "prerelease": pre, "published_at": "2026-12-01T00:00:00Z", "assets": [
                {"name": "app.zip", "size": 1, "digest": digest, "browser_download_url": "u/" + tag}]}
        answer = json.dumps([release("v3", True), release("v2", False, None), release("v1", False)]).encode()
        entry, cache = {"name": "A", "repo": "a/a", "asset": r"\.zip$"}, {}
        with mock.patch.object(h.netiso_content, "fetch", return_value=answer):
            self.assertEqual(h._release(entry, cache, 1)["version"], "1")
        with mock.patch.object(h.netiso_content, "fetch", side_effect=OSError("limit")):
            self.assertEqual(h._release(entry, cache, 1)["version"], "1")          # from the cache
            cache["a/a"]["at"] = 0
            self.assertEqual(h._release(entry, cache, 1)["version"], "1")          # too old, but all there is
            self.assertRaises(OSError, h._release, entry, {}, 1)

    def test_news_leaves_out_unlicensed_known_and_switch_projects(self):
        def repo(name, **more):
            return dict({"name": name, "full_name": "x/" + name, "description": "", "topics": [], "license": {"spdx_id": "MIT"},
                         "html_url": "u", "stargazers_count": 0, "pushed_at": "2026-12-01T00:00:00Z"}, **more)
        answer = json.dumps({"items": [repo("good"), repo("suite", license=None), repo("known"), repo("game-nx"),
                                       repo("port", topics=["nintendo-switch"])]}).encode()
        with mock.patch.object(h.netiso_content, "fetch", return_value=answer):
            self.assertEqual([r["name"] for r in h.news({"x/known"})], ["x/good"])

    def test_a_downloaded_file_is_recognised_by_its_content(self):
        app, plugin = b"XEX2" + struct.pack(">I", 1), b"XEX2" + struct.pack(">I", 8)
        cases = (("My App v1.2.zip", [("My App/default.xex", app), ("My App/data/a.bin", b"1"), ("README.txt", b"")], "app"),
                 ("Plug.zip", [("Plug.xex", plugin)], "plugin"), ("ds.zip", [("core.elf32", b"\x7fELF")], "xell"),
                 ("src.zip", [("main.c", b"")], "unknown"))
        with tempfile.TemporaryDirectory() as folder:
            for name, entries, kind in cases:
                path = os.path.join(folder, name)
                with open(path, "wb") as f:
                    f.write(_zip(entries))
                found = h.inspect(path)
                self.assertEqual(found["kind"], kind, name)
                if kind == "app":
                    self.assertEqual((found["name"], found["root"], found["version"]), ("My App", "My App/", "1.2"))
                    self.assertEqual(set(found["files"]), {"My App/default.xex", "My App/data/a.bin"})
                    self.assertEqual(h.inspect(path, [{"id": "myapp", "name": "MyApp"}])["entry"]["id"], "myapp")
                h.discard(found)
                self.assertFalse(os.path.exists(found["folder"]))
            bad = os.path.join(folder, "bad.rar")
            with open(bad, "wb") as f:
                f.write(b"not an archive")
            self.assertRaises(h.HomebrewError, h.inspect, bad)

    def test_what_does_not_fit_is_refused_before_copying(self):
        self.assertRaises(h.HomebrewError, h._check_fits, None, None, "Hdd1", {"a" * 43: 1})
        h._check_fits(None, None, "Usb0", {"a" * 43: 1})
        with mock.patch.object(h.netiso_content, "drive_spaces", return_value=[("Hdd1", 10 << 20, 1 << 30)]):
            h._check_fits(None, "host", "Hdd1", {"a": 1 << 20})
            self.assertRaises(h.HomebrewError, h._check_fits, None, "host", "Hdd1", {"a": 5 << 20})

    def test_aurora_scans_the_folder_or_one_above(self):
        def db(*lines):
            with tempfile.TemporaryDirectory() as folder:
                path = os.path.join(folder, "x.db")
                connection = sqlite3.connect(path)
                for line in lines:
                    connection.execute(line)
                connection.commit()
                connection.close()
                with open(path, "rb") as f:
                    return f.read()
        content = db("CREATE TABLE MountedDevices (DeviceId, DeviceName)", "INSERT INTO MountedDevices VALUES ('d', 'Hdd1')")
        for scanned, expected in (("\\Apps\\", True), ("\\", True), ("\\Games\\", False)):
            settings = db("CREATE TABLE ScanPaths (Id, Path, DeviceId)", "INSERT INTO ScanPaths VALUES (1, '%s', 'd')" % scanned)
            self.assertEqual(h.aurora_scans(content, settings, "Hdd1", "\\apps"), expected, scanned)
        self.assertFalse(h.aurora_scans(content, settings, "Usb0", "\\apps"))
        self.assertIsNone(h.aurora_scans(b"junk", b"junk", "Hdd1", "\\apps"))


if __name__ == "__main__":
    unittest.main()
