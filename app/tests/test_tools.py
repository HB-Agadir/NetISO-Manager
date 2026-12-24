import ftplib
import hashlib
import io
import json
import os
import socket
import threading
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_console
import netiso_tools


class VersionTests(unittest.TestCase):
    def test_reads_tags(self):
        self.assertEqual(netiso_tools.version_tuple("v1.2.0"), (1, 2, 0))
        self.assertEqual(netiso_tools.version_tuple("1.10"), (1, 10))
        self.assertEqual(netiso_tools.version_tuple("beta"), ())

    def reply(self, tag):
        body = io.BytesIO(json.dumps({"tag_name": tag}).encode())
        body.__enter__ = lambda: body
        body.__exit__ = lambda *a: None
        return mock.patch("urllib.request.urlopen", return_value=body)

    def test_newer_installer_and_its_checked_download(self):
        release = {"tag_name": "v2.1.0", "assets": [
            {"name": "NetISOManager-2.1.0-portable.zip", "browser_download_url": "https://x/p.zip"},
            {"name": "NetISOManager-2.1.0-x64.msi", "browser_download_url": "https://x/NetISOManager-2.1.0-x64.msi",
             "digest": "sha256:" + hashlib.sha256(b"MSI").hexdigest()}]}
        body = io.BytesIO(json.dumps(release).encode())
        body.__enter__ = lambda: body
        body.__exit__ = lambda *a: None
        with mock.patch("urllib.request.urlopen", return_value=body):
            tag, url, sha = netiso_tools.newer_installer("2.0.0")
        self.assertEqual((tag, url), ("v2.1.0", "https://x/NetISOManager-2.1.0-x64.msi"))
        for content, ok in ((b"MSI", True), (b"tampered", False)):
            data = io.BytesIO(content)
            data.__enter__ = lambda d=data: d
            data.__exit__ = lambda *a: None
            with tempfile.TemporaryDirectory() as folder, mock.patch("urllib.request.urlopen", return_value=data):
                if ok:
                    path = netiso_tools.download_installer(url, sha, folder)
                    self.assertEqual(open(path, "rb").read(), b"MSI")
                else:
                    with self.assertRaises(ValueError):
                        netiso_tools.download_installer(url, sha, folder)
                    self.assertEqual(os.listdir(folder), [])

    def test_only_a_newer_release_is_offered(self):
        with self.reply("v1.4.0"):
            self.assertEqual(netiso_tools.newer_release("1.3.0"), "v1.4.0")
        with self.reply("v1.3.0"):
            self.assertIsNone(netiso_tools.newer_release("1.3.0"))
        with self.reply("v1.2.9"):
            self.assertIsNone(netiso_tools.newer_release("1.3.0"))

    def test_no_network_is_not_an_error(self):
        with mock.patch("urllib.request.urlopen", side_effect=OSError("offline")):
            self.assertIsNone(netiso_tools.newer_release("1.3.0"))


class FindTests(unittest.TestCase):
    def test_consoles_with_both_servers_come_first(self):
        open_ports = {("192.0.2.50", 21), ("192.0.2.60", 21),   # .60: the port opens but nobody speaks FTP
                      ("192.0.2.9", 21), ("192.0.2.9", 9999),
                      ("192.0.2.77", 9999)}
        with mock.patch.object(netiso_tools, "_open",
                               side_effect=lambda h, p, t: (h, p) in open_ports):
            with mock.patch.object(netiso_tools, "ftp_answers", side_effect=lambda h, t=2: h != "192.0.2.60"):
                found = netiso_tools.find_consoles("192.0.2.101")
        self.assertEqual(found, ["192.0.2.9", "192.0.2.50"])

    def test_an_open_port_that_says_nothing_is_not_a_console(self):
        for greeting, expected in ((b"220 Aurora\r\n", True), (b"", False)):
            with socket.create_server(("127.0.0.1", 0)) as server, \
                    mock.patch.object(netiso_tools, "FTP_PORT", server.getsockname()[1]):
                def answer(s=server, g=greeting):
                    connection = s.accept()[0]
                    connection.sendall(g)
                    connection.close()
                threading.Thread(target=answer, daemon=True).start()
                self.assertEqual(netiso_tools.ftp_answers("127.0.0.1"), expected)

    def test_bad_address(self):
        self.assertEqual(netiso_tools.find_consoles("not an address"), [])


class Game:
    def __init__(self, path, is_folder):
        self.path, self.is_folder = path, is_folder


class XeniaTests(unittest.TestCase):
    def test_target_is_the_iso_or_the_folder_default_xex(self):
        self.assertEqual(netiso_tools.xenia_target(Game("D:\\g.iso", False)), "D:\\g.iso")
        self.assertEqual(netiso_tools.xenia_target(Game("D:\\Game", True)),
                         os.path.join("D:\\Game", "default.xex"))

    def test_launch_passes_the_target_as_first_argument(self):
        with tempfile.TemporaryDirectory() as folder:
            iso = os.path.join(folder, "game.iso")
            open(iso, "wb").close()
            exe = os.path.join(folder, "xenia_canary.exe")
            with mock.patch("subprocess.Popen") as popen:
                netiso_tools.launch_xenia(exe, Game(iso, False))
            popen.assert_called_once_with([exe, iso], cwd=folder)
            with self.assertRaises(OSError):
                netiso_tools.launch_xenia(exe, Game(os.path.join(folder, "missing.iso"), False))


class ReportTests(unittest.TestCase):
    def test_scrub_hides_addresses_user_and_home(self):
        home = os.path.expanduser("~")
        user = os.environ.get("USERNAME", "")
        text = netiso_tools.scrub("console 192.0.2.102, file %s\\games\\x.iso" % home)
        self.assertNotIn("192.0.2.102", text)
        self.assertIn("x.x.x.102", text)
        self.assertNotIn(home, text)
        if len(user) > 2:
            self.assertNotIn(user.lower(), text.lower())

    def test_report_has_no_password(self):
        settings = {"ftp_password": "s3cret-ftp", "http_password": "s3cret-web",
                    "folders": ["E:\\Xbox"], "fast_read": True, "group_discs": True}
        report = netiso_tools.diagnostic_report(
            settings, [("ok", "fine"), ("fail", "broken")], [], "line 1\nconsole 10.0.0.5\n", True)
        self.assertNotIn("s3cret", report)
        self.assertNotIn("10.0.0.5", report)
        self.assertIn("[FAIL] broken", report)
        self.assertIn(netiso_tools.APP_VERSION, report)


class ChecksTests(unittest.TestCase):
    INI = ("[Plugins]\r\nplugin1 = Hdd:\\Apps\\NetISO360.xex\r\n").encode("latin-1")

    def run_with(self, files, network="Private", reachable=True, aurora=True, pc_ip="192.0.2.101"):
        class Ftp:
            def quit(self):
                pass

        settings = {"console_ip": "192.0.2.100", "ftp_user": "u", "ftp_password": "p",
                    "http_user": "", "http_password": ""}
        with mock.patch.object(netiso_tools.netiso_network, "network_category", return_value=network), \
                mock.patch.object(netiso_tools, "_open", return_value=reachable), \
                mock.patch.object(netiso_tools, "ftp_answers", return_value=reachable), \
                mock.patch.object(netiso_tools, "is_aurora", return_value=aurora), \
                mock.patch.object(netiso_console, "connect", return_value=Ftp()), \
                mock.patch.object(netiso_console, "read_file", side_effect=lambda f, p: files.get(p)), \
                mock.patch.object(netiso_console, "is_known_plugin", return_value=True):
            return netiso_tools.run_checks(settings, pc_ip, True)

    def statuses(self, results):
        return [status for status, _text in results]

    def good_files(self):
        return {"/Hdd1/launch.ini": self.INI, "/Hdd1/Apps/NetISO.xex": b"x",
                "/Hdd1/Apps/NetISO.xex.txt": b"192.0.2.101"}

    def test_everything_fine(self):
        results = self.run_with(self.good_files())
        self.assertEqual(set(self.statuses(results)), {"ok"})

    def test_public_network_and_wrong_address_are_problems(self):
        files = self.good_files()
        files["/Hdd1/Apps/NetISO.xex.txt"] = b"192.0.2.100"
        results = self.run_with(files, network="Public")
        self.assertEqual(self.statuses(results).count("fail"), 2)
        self.assertTrue(any("192.0.2.100" in text for _s, text in results))

    def test_stops_when_the_console_does_not_answer(self):
        results = self.run_with(self.good_files(), reachable=False)
        self.assertEqual(self.statuses(results)[-1], "fail")
        self.assertEqual(len(results), 3)

    def test_old_setup_without_netiso360_is_a_warning_and_the_checks_go_on(self):
        files = self.good_files()
        files["/Hdd1/launch.ini"] = b"[Plugins]\r\nplugin1 = Hdd:\\Apps\\NetISO.xex\r\n"
        statuses = self.statuses(self.run_with(files))
        self.assertEqual(statuses.count("warn"), 1)
        self.assertNotIn("fail", statuses)

    def test_plugin_not_registered(self):
        files = self.good_files()
        files["/Hdd1/launch.ini"] = b"[Plugins]\r\nplugin1 = \r\n"
        self.assertEqual(self.statuses(self.run_with(files))[-1], "fail")


if __name__ == "__main__":
    unittest.main()


class DiscRoleTests(unittest.TestCase):
    def test_roles_from_names_and_generic_title(self):
        import netiso_iso
        role = netiso_iso.disc_role
        self.assertEqual(role("Watch_Dogs (Disc 1) (Installation Disc).iso", 0x555308B7), "install")
        self.assertEqual(role("Watch_Dogs (Disc 2) (Game Disc).iso", 0x555308B7), "game")
        self.assertEqual(role("Resident Evil 6 (Disc 2) (Voice Over Pack).iso", 0xFFED2000), "extra")
        self.assertEqual(role("Resident Evil 6 (Disc 1) (Game).iso", 0x43430819), "game")
        self.assertEqual(role("Forza Horizon (Disc 2) (Content Disc).iso", 0x4D530910), "extra")
        self.assertEqual(role("Halo Wars.iso", 0x4D5307F4), "game")

    def test_scripts_hold_both_filters_and_the_combined_view(self):
        s, f = netiso_console.aurora_scripts("/Hdd1/NetISO")
        self.assertIn(netiso_console.FILTER_NAME.encode(), f)
        self.assertIn(netiso_console.DISC_FILTER_NAME.encode(), f)
        for old in netiso_console.OLD_DISC_FILTER_NAMES:   # views saved with an old name keep working
            self.assertIn(('User["%s"] = GameListFilterCategories' % old).encode(), f)
        setup =netiso_console.setup_script()
        self.assertIn(("User.%s;AND;User.%s" % (netiso_console.FILTER_NAME,
                                                netiso_console.DISC_FILTER_NAME)).encode(), setup)


class MarkerTests(unittest.TestCase):
    """Aurora uses the marker up when it starts and leaves pc_seen.txt while it shows the PC games."""

    def run_marker(self, files, online):
        class Ftp:
            def retrbinary(self, command, write):
                path = command.split(" ", 1)[1]
                if path not in files:
                    raise ftplib.error_perm("550")
                write(files[path])

            def storbinary(self, command, data):
                files[command.split(" ", 1)[1]] = data.read()

            def delete(self, path):
                if files.pop(path, None) is None:
                    raise ftplib.error_perm("550")

            def quit(self):
                pass

        listing = lambda ftp, folder: [(path.rsplit("/", 1)[1], False) for path in files if path.startswith(folder + "/")]
        settings = {"remote_root": "/Hdd1/NetISO", "console_ip": "192.0.2.10", "ftp_user": "", "ftp_password": ""}
        with mock.patch.object(netiso_console, "connect", return_value=Ftp()), \
                mock.patch.object(netiso_console, "list_dir", listing):
            return netiso_console.set_pc_online(settings, online)

    def test_online_asks_for_a_restart_only_when_aurora_started_without_the_pc(self):
        files = {}
        self.assertTrue(self.run_marker(files, True))
        self.assertIn("/Hdd1/NetISO/pc_online.txt", files)
        files["/Hdd1/NetISO/pc_seen.txt"] = b"1"
        self.assertFalse(self.run_marker(files, True))

    def test_offline_clears_both_files_and_asks_for_a_restart_when_games_were_shown(self):
        files = {"/Hdd1/NetISO/pc_online.txt": b"x", "/Hdd1/NetISO/pc_seen.txt": b"1"}
        self.assertTrue(self.run_marker(files, False))
        self.assertEqual(files, {})
        self.assertFalse(self.run_marker(files, False))


class DeleteFromConsoleTests(unittest.TestCase):
    FOLDERS = ["/Hdd1/Games", "/Usb0/Xbox"]

    def test_only_folders_inside_the_game_folders_can_go(self):
        ok = netiso_console.deletable
        self.assertTrue(ok("/Hdd1/Games/Halo 3", self.FOLDERS))
        self.assertTrue(ok("/hdd1/games/Halo 3/Disc 1", self.FOLDERS))
        self.assertTrue(ok("/Usb0/Content/0000000000000000/4D5307F4/00007000", self.FOLDERS))
        for path in ("/Hdd1/Games", "/Hdd1/Games/", "/Hdd1", "/", "/Hdd1/Apps/Aurora", "/Hdd1/GamesOld/Halo",
                     "/Hdd1/Games/../Apps", "/Hdd1/Content/E0000C7B8DA364D5/FFFE07D1",
                     "/Game/Data/Databases"):
            self.assertFalse(ok(path, self.FOLDERS), path)

    def test_delete_tree_empties_then_removes(self):
        tree = {"/Hdd1/Games/X": [("default.xex", False), ("Data", True)], "/Hdd1/Games/X/Data": [("a.bin", False)]}
        calls = []

        class Ftp:
            def delete(self, path):
                calls.append("file " + path)

            def cwd(self, path):
                pass

            def rmd(self, path):
                calls.append("dir " + path)

        with mock.patch.object(netiso_console, "list_dir", lambda ftp, path: tree.get(path, [])):
            netiso_console.delete_tree(Ftp(), "/Hdd1/Games/X")
        self.assertEqual(calls, ["file /Hdd1/Games/X/default.xex", "file /Hdd1/Games/X/Data/a.bin",
                                 "dir /Hdd1/Games/X/Data", "dir /Hdd1/Games/X"])

    def test_a_shared_voice_pack_id_never_selects_another_games_folder(self):
        class Game:
            def __init__(self, title_id):
                self.title_id = title_id

        class Tile:
            name = "Resident Evil 6"
            games = [Game(0x43430819), Game(netiso_console.netiso_iso.GENERIC_DISC_TITLE)]

        class Ftp:
            def quit(self):
                pass

        def installed(ftp, folders, drives, skip, locations=None):
            locations[0x43430819] = ["/Hdd1/Games/RE6"]
            locations[netiso_console.netiso_iso.GENERIC_DISC_TITLE] = ["/Hdd1/Games/Other game voices"]
            locations[0x11111111] = ["/Hdd1/Games/Another"]

        settings = {"remote_root": "/Hdd1/NetISO", "console_game_folders": ["/Hdd1/Games"],
                    "console_ip": "192.0.2.10", "ftp_user": "", "ftp_password": ""}
        with mock.patch.object(netiso_console, "connect", return_value=Ftp()), \
                mock.patch.object(netiso_console, "installed_games", installed), \
                mock.patch.object(netiso_console, "existing_tiles", return_value=["resident evil 6"]):
            self.assertEqual(netiso_console.console_copies(settings, Tile()),
                             ("resident evil 6", ["/Hdd1/Games/RE6"]))

    def test_a_folder_outside_the_game_folders_is_refused_at_delete_time(self):
        class Ftp:
            def quit(self):
                pass

        settings = {"remote_root": "/Hdd1/NetISO", "console_game_folders": ["/Hdd1/Games"],
                    "console_ip": "192.0.2.10", "ftp_user": "", "ftp_password": ""}
        with mock.patch.object(netiso_console, "connect", return_value=Ftp()), \
                mock.patch.object(netiso_console, "delete_tree") as delete:
            with self.assertRaises(netiso_console.ConsoleError):
                netiso_console.delete_from_console(settings, None, ["/Hdd1/Apps/Aurora"], lambda text: None)
        delete.assert_not_called()


class VersionNumberTests(unittest.TestCase):
    def test_app_and_installer_carry_the_same_version(self):
        """The number shown in the window must be the one of the installer."""
        build = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "build_msi.bat")
        with open(build, encoding="ascii") as f:
            line = next(l for l in f if l.startswith("set VERSION="))
        self.assertEqual(line.strip().split("=", 1)[1], netiso_tools.APP_VERSION)


class IssueTests(unittest.TestCase):
    def test_issue_address_carries_a_bounded_report(self):
        import urllib.parse
        url = netiso_tools.issue_url("x" * 20000)
        body = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["body"][0]
        self.assertTrue(url.startswith(netiso_tools.NEW_ISSUE + "?"))
        self.assertLess(len(body), netiso_tools.ISSUE_BODY_MAX + 100)
