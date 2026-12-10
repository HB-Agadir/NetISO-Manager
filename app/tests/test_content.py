import json
import os
import sqlite3
import struct
import sys
import tempfile
import unittest
import urllib.error
import zlib
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_content as k

FILETIME_2026 = int((1_790_000_000 + 11644473600) * 1e7)


def stfs(magic=b"LIVE", content_type=0x000B0000, title_id=0x4156091D, name="Title Update 8"):
    header = bytearray(0x600)
    header[:4] = magic
    struct.pack_into(">I", header, 0x344, content_type)
    struct.pack_into(">I", header, 0x360, title_id)
    encoded = name.encode("utf-16-be")
    header[0x411:0x411 + len(encoded)] = encoded
    return bytes(header)


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)

    def write(self, name, data):
        path = os.path.join(self.dir.name, name)
        with open(path, "wb") as f:
            f.write(data)
        return path

    def test_title_update_goes_to_its_content_folder(self):
        path = self.write("tu00000005_00000000", stfs())
        info = k.stfs_info(path)
        self.assertEqual(info, ("title_update", 0x4156091D, 0x000B0000, "Title Update 8"))
        self.assertEqual(k.package_destination(path, info),
                         "/Hdd1/Content/0000000000000000/4156091D/000B0000/tu00000005_00000000")

    def test_an_xbla_game_goes_to_its_arcade_folder(self):
        path = self.write("58410889AABBCCDD", stfs(b"LIVE", 0x000D0000, 0x58410889, "Arcade Game"))
        info = k.stfs_info(path)
        self.assertEqual(info[0], "arcade")
        self.assertEqual(k.package_destination(path, info),
                         "/Hdd1/Content/0000000000000000/58410889/000D0000/58410889AABBCCDD")

    def test_dlc(self):
        path = self.write("map_pack", stfs(b"PIRS", 0x00000002, 0x415607E6, "Map Pack"))
        self.assertEqual(k.stfs_info(path)[0], "dlc")
        self.assertTrue(k.package_destination(path, k.stfs_info(path)).endswith(
            "/415607E6/00000002/map_pack"))

    def test_other_files_are_refused(self):
        self.assertIsNone(k.stfs_info(self.write("readme.txt", b"hello" * 400)))
        with self.assertRaises(k.TransferError):
            k.install_package(None, self.write("game.iso", b"\0" * 0x600))


class PendingPackageTests(unittest.TestCase):
    """Battlefield 4: its disc 1 folder holds the HD content the console never installed."""

    def test_finds_packages_missing_from_the_console(self):
        game = "/Hdd1/Games/Battlefield 4 (Disc 1)"
        files = {game + "/Content/0000000000000000/454109BA/00000002/454109BA00000000": 1948311552,
                 game + "/Content/0000000000000000/454109BA/00000002/already_there": 10,
                 "/Hdd1/Content/0000000000000000/454109BA/00000002/already_there": 10}

        def list_dir(ftp, folder):
            names = {}
            for path in files:
                if path.startswith(folder + "/"):
                    rest = path[len(folder) + 1:].split("/")
                    names[rest[0]] = len(rest) > 1
            return sorted(names.items())

        class Ftp:
            def size(self, path):
                return files[path]

        def read_head(ftp, path, size):
            return stfs(b"PIRS", 0x00000002, 0x454109BA, "Battlefield 4 HD Content")

        for name, fake in (("list_dir", list_dir), ("read_head", read_head)):
            self.addCleanup(setattr, k.netiso_console, name, getattr(k.netiso_console, name))
            setattr(k.netiso_console, name, fake)
        found = k.pending_packages(Ftp(), [game])
        self.assertTrue(k.is_required(found[0]))
        self.assertFalse(k.is_required({"name": "French Voice Pack"}))
        self.assertEqual(found, [{
            "game": "Battlefield 4 (Disc 1)", "name": "Battlefield 4 HD Content",
            "source": game + "/Content/0000000000000000/454109BA/00000002/454109BA00000000",
            "destination": "/Hdd1/Content/0000000000000000/454109BA/00000002/454109BA00000000",
            "size": 1948311552}])


class CrcTests(unittest.TestCase):
    def test_reads_aurora_xcrc_reply(self):
        class Ftp:
            def sendcmd(self, command):
                return "211-Calculating CRC32 hash, please wait...\n 08EA12AE\n211 END"
        self.assertEqual(k.remote_crc32(Ftp(), "/x"), 0x08EA12AE)


class UsageTests(unittest.TestCase):
    def build(self):
        content = sqlite3.connect(":memory:")
        content.executescript("""
            CREATE TABLE MountedDevices (DeviceId, DeviceName, VirtualRoot, MountPoint);
            CREATE TABLE ContentItems (Id, TitleName, TitleId, Directory, ScanPathId, DateAdded);
            INSERT INTO MountedDevices VALUES ('DEV1', 'Hdd1', '', 'Hdd1:');
            INSERT INTO ContentItems VALUES (1, 'Played Long Ago', 1, '\\Games\\Old', 1, 0);
            INSERT INTO ContentItems VALUES (2, 'Never Played', 2, '\\Games\\New', 1, 0);
            INSERT INTO ContentItems VALUES (3, 'Played Today', 3, '\\Games\\Fav', 1, 0);
            INSERT INTO ContentItems VALUES (4, 'NetISO Tile', 4, '\\NetISO\\Tile', 2, 0);
        """)
        settings = sqlite3.connect(":memory:")
        settings.executescript("""
            CREATE TABLE ScanPaths (Id, Path, DeviceId, Depth);
            CREATE TABLE UserRecentGames (Id, DateTime, ContentId, ProfileId);
            INSERT INTO ScanPaths VALUES (1, '\\Games', 'DEV1', 5);
            INSERT INTO ScanPaths VALUES (2, '\\NetISO', 'DEV1', 3);
        """)
        settings.execute("INSERT INTO UserRecentGames VALUES (1, ?, 1, 1)", (FILETIME_2026 - 10 ** 15,))
        settings.execute("INSERT INTO UserRecentGames VALUES (2, ?, 3, 1)", (FILETIME_2026,))
        settings.execute("INSERT INTO UserRecentGames VALUES (3, ?, 3, 2)", (FILETIME_2026 - 10 ** 12,))
        return self.dump(content), self.dump(settings)

    def dump(self, connection):
        handle, path = tempfile.mkstemp(suffix=".db")
        os.close(handle)
        self.addCleanup(os.remove, path)
        target = sqlite3.connect(path)
        connection.commit()              # a pending transaction makes backup() wait forever
        connection.backup(target)
        target.close()
        with open(path, "rb") as f:
            return f.read()

    def test_least_recently_played_first_without_netiso_tiles(self):
        games = k.game_usage(*self.build())
        self.assertEqual([g["title"] for g in games], ["Never Played", "Played Long Ago", "Played Today"])
        self.assertIsNone(games[0]["last_played"])
        self.assertEqual(games[2]["last_played"].year, 2026)
        self.assertEqual(games[0]["drive"], "Hdd1")


class AppsTests(UsageTests):
    def test_apps_are_entries_outside_game_groups_or_in_app_scan_paths(self):
        content = sqlite3.connect(":memory:")
        content.executescript("""
            CREATE TABLE MountedDevices (DeviceId, DeviceName, VirtualRoot, MountPoint);
            CREATE TABLE ContentItems (Id, TitleName, TitleId, Directory, Executable, ScanPathId, ContentGroup);
            INSERT INTO MountedDevices VALUES ('DEV1', 'Hdd1', '', 'Hdd1:');
            INSERT INTO ContentItems VALUES (1, 'Halo 3', 1297287142, '\\Games\\Halo 3', 'default.xex', 1, 1);
            INSERT INTO ContentItems VALUES (2, 'XeXMenu', 0, '\\Apps\\XeXMenu', 'default.xex', 2, 1);
            INSERT INTO ContentItems VALUES (3, 'X360Remap Studio', 0, '\\Games\\Studio', 'studio.xex', 1, 5);
            INSERT INTO ContentItems VALUES (4, 'Pac-Man CE', 1480657236, '\\Games\\Arcade', 'x.xex', 1, 2);
        """)
        settings = sqlite3.connect(":memory:")
        settings.executescript("""
            CREATE TABLE ScanPaths (Id, Path, DeviceId, Depth, ScriptData, OptionsFlag);
            INSERT INTO ScanPaths VALUES (1, '\\Games', 'DEV1', 2, 'Games', 0);
            INSERT INTO ScanPaths VALUES (2, '\\Apps', 'DEV1', 2, 'Applications', 0);
        """)
        apps = k.apps_from_db(self.dump(content), self.dump(settings))
        self.assertEqual([a["title"] for a in apps], ["X360Remap Studio", "XeXMenu"])
        self.assertEqual(apps[0]["drive"], "Hdd1")

    def test_plugin_lines_keep_filled_slots_only(self):
        text = "[Paths]\nDefault = Hdd:\\Aurora.xex\n[Plugins]\nplugin1 = Usb:\\X360Remap.xex\nplugin2 = \n" \
               "plugin3 = Hdd:\\Apps\\NetISO360.xex\n[Settings]\nplugin4 = Hdd:\\not_a_plugin.xex\n"
        self.assertEqual(k.plugin_lines(text), [("plugin1", "Usb:\\X360Remap.xex"),
                                                ("plugin3", "Hdd:\\Apps\\NetISO360.xex")])


class CoverTests(unittest.TestCase):
    def test_official_covers_first(self):
        info = json.dumps([
            {"front": "http://x/front/1", "thumbnail": "http://x/sm/1", "official": False},
            {"front": "http://x/front/2", "thumbnail": "http://x/sm/2", "official": True},
            {"name": "no image"}]).encode()
        self.assertEqual(k.cover_urls(info), [("http://x/front/2", "http://x/sm/2"),
                                              ("http://x/front/1", "http://x/sm/1")])
        self.assertEqual(k.cover_urls(b"not json"), [])

    def test_downloads_only_missing_covers_and_skips_games_without_art(self):
        info = json.dumps([{"front": "http://x/front/7", "official": True}]).encode()
        asked = []

        def reply(request, timeout):
            asked.append(request.full_url)
            if request.full_url.endswith("/4D5307F4"):
                raise urllib.error.HTTPError(request.full_url, 404, "none", None, None)
            response = mock.MagicMock()
            response.__enter__.return_value.read.return_value = b"PNG" if "front" in request.full_url else info
            return response

        with tempfile.TemporaryDirectory() as folder, mock.patch("urllib.request.urlopen", reply):
            done = list(k.download_covers([0x4D5307F4, 0x454109BA], folder))
            again = list(k.download_covers([0x454109BA], folder))
            with open(os.path.join(folder, "454109BA.png"), "rb") as f:
                saved = f.read()
        self.assertEqual(done, [0x454109BA])
        self.assertEqual(again, [])
        self.assertEqual(saved, b"PNG")
        self.assertEqual(len(asked), 3)          # no art, list, picture; nothing for the saved one

    def test_a_site_out_of_reach_stops_quietly(self):
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            self.assertEqual(list(k.download_covers([1, 2], folder)), [])

    def test_a_cover_list_that_is_not_a_list_gives_nothing(self):
        self.assertEqual(k.cover_urls(b"null"), [])


class LaunchTests(unittest.TestCase):
    def test_ftp_folder_to_device_path(self):
        self.assertEqual(k.device_folder("/Hdd1/NetISO/Halo Wars"),
                         "\\Device\\Harddisk0\\Partition1\\NetISO\\Halo Wars")
        with self.assertRaises(k.TransferError):
            k.device_folder("/Usb0/Games/X")


if __name__ == "__main__":
    unittest.main()
