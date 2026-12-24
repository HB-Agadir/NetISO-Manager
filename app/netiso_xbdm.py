"""Small xbdm client (TCP 730): push, read and delete a file on the console, also while a game runs.

FTP is off during a game, xbdm is not. Commands used (public xbdm protocol, seen in XeCLI's own error messages):
  sendfile name="P" length=0xN  -> "204- send binary data", then N bytes, then "200- OK"
  getfile name="P"              -> "203- binary response follows", a 4-byte little-endian size, the bytes
  delete name="P"               -> "200- OK"
  dirlist name="D"              -> "202- multiline response follows", one line per entry
                                   (name="x" sizehi=0x.. sizelo=0x.. ... and the word directory for a folder), then "."
  drivefreespace name="D:"      -> "200- ... freebyteslo=0x.. freebyteshi=0x.." (key names tolerated, see drive_free)
Not yet run on a console: the first real test is in the batched console test.
"""

import socket
import struct

XBDM_PORT = 730


class XbdmError(Exception):
    pass


class Xbdm:
    def __init__(self, host, timeout=6):
        try:
            self.sock = socket.create_connection((host, XBDM_PORT), timeout=timeout)
        except OSError as error:
            raise XbdmError("xbdm %s: %s" % (host, error))
        self.buf = b""
        try:
            greeting = self._line()
        except OSError as error:
            self.close()
            raise XbdmError("xbdm %s: %s" % (host, error))
        if not greeting.startswith("201"):
            self.close()
            raise XbdmError("xbdm did not greet: %r" % greeting)

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _line(self):
        while b"\r\n" not in self.buf:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise XbdmError("xbdm closed the connection")
            self.buf += chunk
        text, self.buf = self.buf.split(b"\r\n", 1)
        return text.decode("ascii", "replace")

    def _exact(self, count):
        while len(self.buf) < count:
            chunk = self.sock.recv(1 << 20)
            if not chunk:
                raise XbdmError("xbdm closed the connection")
            self.buf += chunk
        data, self.buf = self.buf[:count], self.buf[count:]
        return data

    def _expect(self, prefix):
        line = self._line()
        if not line.startswith(prefix):
            raise XbdmError(line)
        return line

    def _send(self, command):
        try:
            self.sock.sendall(command.encode("ascii") + b"\r\n")
        except OSError as error:
            raise XbdmError(str(error))

    def put_file(self, path, data):
        self._send('sendfile name="%s" length=0x%x' % (path, len(data)))
        self._expect("204")
        try:
            self.sock.sendall(data)
        except OSError as error:
            raise XbdmError(str(error))
        self._expect("200")

    def get_file(self, path):
        self._send('getfile name="%s"' % path)
        self._expect("203")
        (size,) = struct.unpack("<I", self._exact(4))
        return self._exact(size)

    def delete(self, path):
        self._send('delete name="%s"' % path)
        self._expect("200")


def _hex(line, key):
    import re
    found = re.search(r"%s=(0x[0-9a-fA-F]+|\d+)" % key, line)
    return int(found.group(1), 0) if found else None


def _xbdm_dirlist(self, path):
    """[(name, size, is_dir)] of one folder (not recursive)."""
    import re
    self._send('dirlist name="%s"' % path)
    self._expect("202")
    entries = []
    while True:
        line = self._line()
        if line == ".":
            return entries
        name = re.search(r'name="([^"]*)"', line)
        if not name:
            continue
        size = ((_hex(line, "sizehi") or 0) << 32) | (_hex(line, "sizelo") or 0)
        entries.append((name.group(1), size, "directory" in line[name.end():].split()))   # after the name: a file may be called "directory"


def _xbdm_drive_space(self, drive):
    """(free bytes, total bytes) of a drive, each None when xbdm does not say (never an error)."""
    try:
        self._send('drivefreespace name="%s"' % drive)
        line = self._expect("20")
        if line.startswith("202"):     # HB's console: "202- multiline", the values on the next line, then "."
            lines = []
            while True:
                more = self._line()
                if more == ".":
                    break
                lines.append(more)
            line = " ".join(lines)
    except XbdmError:
        return None, None

    def value(*keys):
        for key in keys:
            lo, hi = _hex(line, key + "lo"), _hex(line, key + "hi")
            if lo is not None:
                return ((hi or 0) << 32) | lo
        return None
    return value("totalfreebytes", "freebytes", "freetocallerbytes"), value("totalbytes")


def _xbdm_running(self):
    """Full path of the title running now (xbeinfo running: 202 multiline, one line name="...")."""
    import re
    self._send("xbeinfo running")
    self._expect("202")
    name = ""
    while True:
        line = self._line()
        if line == ".":
            return name
        found = re.search(r'name="([^"]*)"', line)
        if found:
            name = found.group(1)


Xbdm.running = _xbdm_running
Xbdm.dirlist = _xbdm_dirlist
Xbdm.drive_space = _xbdm_drive_space
Xbdm.drive_free = lambda self, drive: _xbdm_drive_space(self, drive)[0]


def put_file(host, path, data, timeout=6):
    with Xbdm(host, timeout) as xbdm:
        xbdm.put_file(path, data)


def running_title(host, timeout=6):
    """The running title's path, "" when xbdm does not say."""
    try:
        with Xbdm(host, timeout) as xbdm:
            return xbdm.running()
    except (OSError, XbdmError):
        return ""


def drive_free(host, drive="HDD:\\", timeout=3):
    """Free bytes of a console drive, None when xbdm does not answer."""
    try:
        with Xbdm(host, timeout) as xbdm:
            return xbdm.drive_free(drive)
    except (OSError, XbdmError):
        return None


def drive_space(host, drive="HDD:\\", timeout=3):
    """(free bytes, total bytes) of a console drive, (None, None) when xbdm does not answer."""
    try:
        with Xbdm(host, timeout) as xbdm:
            return xbdm.drive_space(drive)
    except (OSError, XbdmError):
        return None, None


def get_file(host, path, timeout=6):
    with Xbdm(host, timeout) as xbdm:
        return xbdm.get_file(path)


# Where cOz's NetISO.xex 1.0 keeps the text of its .txt file, and reads the PC's address from each time it connects
# (Function_91103218 in analysis/NetISO.xex.dump.txt). It tries again every few seconds while it has no PC.
PLUGIN_ADDRESS_AT = 0x9110D118
PLUGIN_ADDRESS_SIZE = 0x20


def point_plugin_at(host, pc_ip, timeout=4):
    """Gives the plugin already running on the console the PC's new address, so it needs no restart. True when the plugin
    holds pc_ip afterwards. Nothing is written unless that place in memory holds an IPv4 address, as it does in the one
    version of the plugin this app ships."""
    def held(x):
        x._send("getmem addr=0x%x length=0x%x" % (PLUGIN_ADDRESS_AT, PLUGIN_ADDRESS_SIZE))
        x._expect("202")
        text = ""
        while True:
            line = x._line()
            if line == ".":
                break
            text += line.strip()
        try:
            raw = bytes.fromhex(text)          # memory that is not there comes back as question marks
        except ValueError:
            return None
        address = raw.rstrip(b"\0").decode("latin-1")
        try:
            socket.inet_pton(socket.AF_INET, address)
        except OSError:
            return None
        return address if len(raw) == PLUGIN_ADDRESS_SIZE else None

    try:
        with Xbdm(host, timeout) as x:
            current = held(x)
            if current is None or current == pc_ip:
                return current == pc_ip
            x._send("setmem addr=0x%x data=%s" % (
                PLUGIN_ADDRESS_AT, pc_ip.encode("ascii").ljust(PLUGIN_ADDRESS_SIZE, b"\0").hex()))
            x._expect("200")
            return held(x) == pc_ip
    except (XbdmError, OSError):
        return False
