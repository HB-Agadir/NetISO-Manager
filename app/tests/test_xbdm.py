import os
import socket
import struct
import sys
import threading
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_clip as clip
import netiso_xbdm


class FakeXbdm:
    """Speaks the three commands of netiso_xbdm over a local socket and keeps files in a dict."""

    def __init__(self):
        self.files = {}
        self.memory, self.writes = None, 0
        self.server = socket.socket()
        self.server.bind(("127.0.0.1", 0))
        self.server.listen(4)
        self.port = self.server.getsockname()[1]
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _serve(self, conn):
        buf = b""
        conn.sendall(b"201- connected\r\n")
        while True:
            while b"\r\n" not in buf:
                chunk = conn.recv(65536)
                if not chunk:
                    return
                buf += chunk
            line, buf = buf.split(b"\r\n", 1)
            text = line.decode()
            name = text.split('name="')[1].split('"')[0] if 'name="' in text else ""
            if text.startswith("sendfile"):
                size = int(text.split("length=")[1], 16)
                conn.sendall(b"204- send binary data\r\n")
                while len(buf) < size:
                    buf += conn.recv(65536)
                self.files[name], buf = buf[:size], buf[size:]
                conn.sendall(b"200- OK\r\n")
            elif text.startswith("getfile"):
                if name in self.files:
                    conn.sendall(b"203- binary response follows\r\n" + struct.pack("<I", len(self.files[name])) + self.files[name])
                else:
                    conn.sendall(b"402- file not found\r\n")
            elif text.startswith("screenshot") and getattr(self, "screenshot", None):
                header, raw = self.screenshot
                conn.sendall(b"203- binary response follows\r\n" + header.encode("ascii") + b"\r\n" + raw)
            elif text.startswith("dirlist"):
                prefix = name.rstrip("\\") + "\\"
                body = b""
                for path, data in sorted(self.files.items()):
                    if path.startswith(prefix) and "\\" not in path[len(prefix):]:
                        size = len(data)
                        body += ('name="%s" sizehi=0x%x sizelo=0x%x createhi=0x1 createlo=0x2 changehi=0x1 changelo=0x2\r\n'
                                 % (path[len(prefix):], size >> 32, size & 0xFFFFFFFF)).encode()
                for folder in getattr(self, "folders", []):
                    if folder.startswith(prefix) and "\\" not in folder[len(prefix):]:
                        body += ('name="%s" sizehi=0x0 sizelo=0x0 createhi=0x1 createlo=0x2 changehi=0x1 changelo=0x2 directory\r\n'
                                 % folder[len(prefix):]).encode()
                conn.sendall(b"202- multiline response follows\r\n" + body + b".\r\n")
            elif text.startswith("drivefreespace"):
                free = getattr(self, "free", 5_000_000_000)
                if getattr(self, "multiline", False):    # what HB's console answers
                    conn.sendall(("202- multiline response follows\r\nfreetocallerlo=0x%x freetocallerhi=0x%x "
                                  "totalfreebyteslo=0x%x totalfreebyteshi=0x%x\r\n.\r\n"
                                  % (free & 0xFFFFFFFF, free >> 32, free & 0xFFFFFFFF, free >> 32)).encode())
                    continue
                conn.sendall(("200- totalbyteslo=0x1 totalbyteshi=0x1 totalfreebyteslo=0x%x totalfreebyteshi=0x%x freebyteslo=0x%x freebyteshi=0x%x\r\n"
                              % (free & 0xFFFFFFFF, free >> 32, free & 0xFFFFFFFF, free >> 32)).encode())
            elif text.startswith("getmem"):
                shown = self.memory.hex() if self.memory else "??" * 32
                conn.sendall(("202- memory data follows\r\n%s\r\n.\r\n" % shown).encode())
            elif text.startswith("setmem"):
                self.writes += 1
                self.memory = bytes.fromhex(text.split("data=")[1])
                conn.sendall(b"200- set 32 bytes\r\n")
            elif text.startswith("delete"):
                removed = self.files.pop(name, None)
                self.free = getattr(self, "free", 5_000_000_000) + len(removed or b"")
                self.deleted = getattr(self, "deleted", []) + [name]
                conn.sendall(b"200- OK\r\n")

    def close(self):
        self.server.close()


class XbdmTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeXbdm()
        self.addCleanup(self.fake.close)
        netiso_xbdm.XBDM_PORT = self.fake.port
        self.addCleanup(setattr, netiso_xbdm, "XBDM_PORT", 730)

    def test_put_get_delete(self):
        with netiso_xbdm.Xbdm("127.0.0.1") as x:
            x.put_file(r"HDD:\NetISO\a.txt", b"hello")
            self.assertEqual(x.get_file(r"HDD:\NetISO\a.txt"), b"hello")
            x.delete(r"HDD:\NetISO\a.txt")
            with self.assertRaises(netiso_xbdm.XbdmError):
                x.get_file(r"HDD:\NetISO\a.txt")

    def test_free_space_in_one_or_several_lines(self):
        self.fake.free = 10_790_000_000
        self.assertEqual(netiso_xbdm.drive_free("127.0.0.1"), 10_790_000_000)
        self.assertEqual(netiso_xbdm.drive_space("127.0.0.1"), (10_790_000_000, (1 << 32) + 1))
        self.fake.multiline = True
        self.assertEqual(netiso_xbdm.drive_free("127.0.0.1"), 10_790_000_000)

    def test_the_running_plugin_gets_the_new_address(self):
        point = netiso_xbdm.point_plugin_at
        self.fake.memory = b"192.0.2.100".ljust(32, b"\0")
        self.assertTrue(point("127.0.0.1", "192.0.2.7"))
        self.assertEqual(self.fake.memory, b"192.0.2.7".ljust(32, b"\0"))
        self.assertTrue(point("127.0.0.1", "192.0.2.7"))             # already right: not written again
        self.assertEqual(self.fake.writes, 1)
        for other in (b"\x7c\x08\x02\xa6" * 8, b"\0" * 32, None):     # code, nothing, or no such memory: left alone
            self.fake.memory = other
            self.assertFalse(point("127.0.0.1", "192.0.2.7"))
        self.assertEqual(self.fake.writes, 1)

    def test_unreachable_console_is_an_xbdm_error(self):
        self.fake.close()
        netiso_xbdm.XBDM_PORT = 1   # nothing listens here
        with self.assertRaises(netiso_xbdm.XbdmError):
            netiso_xbdm.Xbdm("127.0.0.1", timeout=1)


class RecordControlTests(unittest.TestCase):
    def setUp(self):
        self.fake = FakeXbdm()
        self.addCleanup(self.fake.close)
        netiso_xbdm.XBDM_PORT = self.fake.port
        self.addCleanup(setattr, netiso_xbdm, "XBDM_PORT", 730)

    def test_start_pushes_the_settings_then_the_flag(self):
        clip.send_record("127.0.0.1", "start", "high", False)
        self.assertEqual(self.fake.files[clip.TOGGLE_PATH], b"start")
        text = self.fake.files[clip.INI_PATH].decode()
        self.assertIn("quality=high", text)
        self.assertIn("max_seconds=60", text)

    def test_stop_pushes_only_the_flag(self):
        clip.send_record("127.0.0.1", "stop")
        self.assertEqual(list(self.fake.files), [clip.TOGGLE_PATH])
        self.assertEqual(self.fake.files[clip.TOGGLE_PATH], b"stop")

    def test_unknown_quality_falls_back_to_normal_and_bad_action_is_refused(self):
        self.assertIn("quality=normal", clip.settings_text("ultra", False))
        with self.assertRaises(ValueError):
            clip.send_record("127.0.0.1", "explode")

    def test_state_file_is_read(self):
        self.fake.files[clip.STATE_PATH] = b"REC normal clip_20261103_101500 12 s\r\n"
        self.assertEqual(clip.read_state("127.0.0.1"), ("REC", "normal clip_20261103_101500 12 s"))
        self.assertEqual(clip.parse_state("IDLE saved clip_x 150 samples 10 s (toggle)\r\n")[0], "IDLE")
        self.assertEqual(clip.parse_state(""), ("", ""))
        self.assertEqual(clip.parse_state("garbage here")[0], "")

    def test_presets_are_the_measured_ones(self):
        self.assertEqual(clip.PRESETS, {"light": (320, 180, 15), "normal": (426, 240, 15), "high": (640, 360, 10)})


if __name__ == "__main__":
    unittest.main()
