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


class TitleUpdateTests(UsageTests):
    """Rows as Aurora wrote them on HB's console (2026-12-21): signed IDs, rounded sizes, one live path."""

    def content_db(self):
        content = sqlite3.connect(":memory:")
        content.executescript("""
            CREATE TABLE MountedDevices (DeviceId, DeviceName, VirtualRoot, MountPoint);
            CREATE TABLE TitleUpdates (Id, DisplayName, FileName, LiveDeviceId, LivePath, TitleId, MediaId,
                                       BaseVersion, Version, Hash, BackupPath, FileSize);
            INSERT INTO MountedDevices VALUES ('DEV1', 'Hdd1', '', 'Hdd1:');
            INSERT INTO TitleUpdates VALUES (1, 'BO3 TU 1', 'tu00000005_00000000', 'DEV1',
                '\\Content\\0000000000000000\\4156091D\\000B0000\\', 1096157469, 867750061, 5, 1, 'a', '', '50.8 MB');
            INSERT INTO TitleUpdates VALUES (2, 'BO3 TU 8', 'tu00000005_00000000', 'DEV1',
                '\\Content\\0000000000000000\\4156091D\\000B0000\\', 1096157469, 867750061, 5, 8, 'b', '', '111.3 MB');
            INSERT INTO TitleUpdates VALUES (3, 'Other disc', 'tu1', 'DEV1', '\\x\\', 1096157469, -5, 5, 9, 'c', '', '1.0 MB');
        """)
        return self.dump(content)

    def test_updates_of_this_disc_newest_first(self):
        updates = k.aurora_updates(self.content_db(), 0x4156091D, 0x33B8D0AD)
        self.assertEqual([u["version"] for u in updates], [8, 1])
        self.assertEqual(updates[0]["live"], "/Hdd1/Content/0000000000000000/4156091D/000B0000/tu00000005_00000000")

    def test_all_updates_at_once_match_the_per_disc_reading(self):
        every = k.all_aurora_updates(self.content_db())
        self.assertEqual(every[(0x4156091D, 0x33B8D0AD)], k.aurora_updates(self.content_db(), 0x4156091D, 0x33B8D0AD))
        self.assertEqual([u["version"] for u in every[(0x4156091D, 0xFFFFFFFB)]], [9])   # signed -5 read as unsigned

    def test_active_update_is_the_one_whose_size_matches_the_live_file(self):
        updates = k.aurora_updates(self.content_db(), 0x4156091D, 0x33B8D0AD)
        ftp = mock.Mock()
        ftp.size.return_value = int(50.8 * (1 << 20))
        self.assertEqual(k.active_update(ftp, updates)["version"], 1)
        ftp.size.side_effect = k.ftplib.error_perm("550 File not found")
        self.assertIsNone(k.active_update(ftp, updates))

    def test_latest_update_reads_xboxunity_for_this_media_id(self):
        answer = {"MediaIDS": [{"MediaID": "33B8D0AD", "Updates": [{"Version": "3"}, {"Version": "8"}]},
                               {"MediaID": "11111111", "Updates": [{"Version": "20"}]}]}
        with mock.patch.object(k, "fetch", return_value=json.dumps(answer).encode()):
            self.assertEqual(k.latest_update(0x4156091D, 0x33B8D0AD), 8)
            self.assertEqual(k.latest_update(0x4156091D, 0x22222222), 0)


class PluginSlotTests(unittest.TestCase):
    INI = ("[Paths]\r\nDefault = Hdd:\\Aurora\\Aurora.xex\r\n\r\n[Plugins]\r\nplugin1 = Hdd:\\xbdm.xex\r\n"
           "plugin2 = Hdd:\\Apps\\NetISO360.xex\r\nplugin3 = \r\n\r\n[Settings]\r\nliveblock = true\r\n")

    def test_reads_five_slots(self):
        self.assertEqual(k.plugin_slots(self.INI), ["Hdd:\\xbdm.xex", "Hdd:\\Apps\\NetISO360.xex", "", "", ""])

    def test_writes_slots_keeping_every_other_line(self):
        values = ["Usb:\\NetUsb360.xex", "Hdd:\\xbdm.xex", "", "Hdd:\\Apps\\NetISO360.xex", ""]
        text = k.set_plugin_slots(self.INI, values)
        self.assertEqual(k.plugin_slots(text), values)
        self.assertIn("Default = Hdd:\\Aurora\\Aurora.xex\r\n", text)
        self.assertTrue(text.endswith("[Settings]\r\nliveblock = true\r\n"))
        self.assertLess(text.index("plugin5"), text.index("[Settings]"))     # new lines stay inside [Plugins]
        self.assertNotIn("\n\n", text.replace("\r\n", "\n").split("[Settings]")[0].split("plugin5")[1][:3])

    def test_adds_a_plugins_section_when_there_is_none(self):
        text = k.set_plugin_slots("[Paths]\nDefault = x\n", ["Hdd:\\a.xex", "", "", "", ""])
        self.assertEqual(k.plugin_slots(text)[0], "Hdd:\\a.xex")
        self.assertIn("Default = x\n", text)

    def test_conflicts(self):
        values = ["Hdd:\\xbdm.xex", "Usb:\\NetUsb360.xex", "Hdd:\\Apps\\NetISO.xex",
                  "Hdd:\\Apps\\NetISO360.xex", "Usb:\\xbdm.xex"]
        problems = k.plugin_conflicts(values, {"Hdd:\\xbdm.xex": False})
        self.assertEqual(len(problems), 4)    # xbdm twice, xbdm missing, NetUsb360 not first, NetISO twice
        self.assertEqual(k.plugin_conflicts(["Usb:\\NetUsb360.xex", "Hdd:\\xbdm.xex", "", "", ""]), [])

    def test_hub_list(self):
        values = ["Usb:\\X360Remap.xex", "Hdd:\\xbdm.xex", "", "", "Hdd:\\Plugins\\NetISOHub.xex"]
        self.assertEqual(k.hub_slot(values), 4)
        self.assertIsNone(k.hub_slot(values[:4] + [""]))
        self.assertEqual(k.hub_list_path(values[4]), "/Hdd1/Plugins/plugins.ini")
        text = k.hub_text(["Hdd:\\JRPC2.xex", "Usb:\\A.xex"])
        self.assertEqual(k.hub_entries(text + "\r\n# note\r\n  \r\n"), ["Hdd:\\JRPC2.xex", "Usb:\\A.xex"])
        problems = k.hub_conflicts(values, ["Hdd:\\xbdm.xex", "Usb:\\NetUsb360.xex", "NetISOHub.xex",
                                            "Hdd:\\JRPC2.xex", "Usb:\\JRPC2.xex"], {"Hdd:\\JRPC2.xex": False})
        self.assertEqual(len(problems), 5)   # xbdm in a slot too, NetUsb360, itself, JRPC2 missing, JRPC2 twice
        self.assertEqual(k.hub_conflicts(values, ["Hdd:\\JRPC2.xex"]), [])

    def test_save_keeps_a_backup_first(self):
        ftp = mock.Mock()
        with mock.patch.object(k.netiso_console, "write_file") as write:
            k.write_launch_ini(ftp, "/Hdd1/launch.ini", b"old", "new")
        self.assertEqual([c.args[1:] for c in write.call_args_list],
                         [("/Hdd1/launch.ini.netiso.bak", b"old"), ("/Hdd1/launch.ini", b"new")])


class DlcBackupTests(unittest.TestCase):
    def test_copies_each_dlc_in_console_layout_and_skips_what_is_there(self):
        listing = {"/": [("Hdd1", True), ("Usb0", True), ("System", True)],
                   "/Hdd1/Content/0000000000000000": [("57520802", True), ("notes.txt", False)],
                   "/Hdd1/Content/0000000000000000/57520802/00000002": [("A", False), ("B", False), ("Sub", True)],
                   "/Usb0/Content/0000000000000000": [("454109BA", True)],
                   "/Usb0/Content/0000000000000000/454109BA/00000002": [("HD", False)]}
        sizes = {"A": 3, "B": 5, "HD": 7}
        ftp = mock.Mock()
        ftp.size.side_effect = lambda path: sizes[path.rsplit("/", 1)[1]]
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(k.netiso_console, "list_dir", side_effect=lambda f, path: listing.get(path, [])), \
                mock.patch.object(k, "download_verified") as download:
            existing = os.path.join(folder, "57520802", "00000002", "A")
            os.makedirs(os.path.dirname(existing))
            with open(existing, "wb") as f:
                f.write(b"abc")
            self.assertEqual(k.backup_dlc(ftp, folder), (2, 1, 12))
            targets = sorted(call.args[2] for call in download.call_args_list)
            self.assertEqual(targets, sorted([os.path.join(folder, "454109BA", "00000002", "HD"),
                                              os.path.join(folder, "57520802", "00000002", "B")]))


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


class RestartTests(unittest.TestCase):
    def test_the_hub_log_tells_whether_the_console_restarted(self):
        slots = ["", "Hdd:\\xbdm.xex", "", "", "Hdd:\\Plugins\\NetISOHub.xex"]
        present = {path: True for path in slots if path}
        loaded = {"xbdm.xex", "netisohub.xex"}
        log = "NetISOHub 1.0 from \\Device\\X\r\nOK Hdd:\\A.xex\r\ndone: 1 loaded, 0 failed\r\n"
        failed = log.replace("done", "FAILED Usb:\\B (1).xex (\\Device\\Mass0\\B (1).xex) 0xC000000F\r\ndone")
        a, b = "Hdd:\\A.xex", "Usb:\\B (1).xex"
        pending = lambda entries, text, modules=loaded: k.restart_pending(slots, present, modules, entries, text)
        self.assertFalse(pending([a], log))
        self.assertTrue(pending([a, b], log))                # added since the last start
        self.assertFalse(pending([a, b], failed))            # it did start; the plugin itself failed
        self.assertTrue(pending([a], log, {"netisohub.xex"}))   # a slot changed since the last start
        self.assertFalse(pending([a], log, None))            # no xbdm: only the log speaks
        self.assertFalse(k.restart_pending(["Hdd:\\xbdm.xex"], {"Hdd:\\xbdm.xex": True}, loaded, None, ""))


class LaunchTests(unittest.TestCase):
    def test_ftp_folder_to_device_path(self):
        self.assertEqual(k.device_folder("/Hdd1/NetISO/Halo Wars"),
                         "\\Device\\Harddisk0\\Partition1\\NetISO\\Halo Wars")
        self.assertEqual(k.device_folder("/Usb0/Games/X"), "\\Device\\Mass0\\Games\\X")
        with self.assertRaises(k.TransferError):
            k.device_folder("/Game/X")


if __name__ == "__main__":
    unittest.main()
