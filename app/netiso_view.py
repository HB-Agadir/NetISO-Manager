"""Live view of the console's screen in NetISO Manager's "Voir l'ecran de la console" window.

The console module (console_capture/view.cpp) streams strided samples of the front buffer, converted on the console to RGB565 (format
and endian from the game's own fetch constant, same table as the screenshot), over TCP; this file receives them and turns the latest one
into a picture. The Manager listens, then starts/stops the module through xbdm like the live sound (netiso_audio.Session keeps it up).

Wire format, big-endian: header b"N360VID1", u16 width, u16 height, u16 fps, u16 flags, u32 bytes per frame (w*h*2); then per frame
u32 sequence number, u32 milliseconds since the start, and w*h u16 pixels (RGB565, row by row). Not run on a console yet.
"""

import array
import struct
import sys
import threading

import netiso_audio

PORT = 4325
MAGIC = b"N360VID1"
HEADER = struct.Struct(">8sHHHHI")
FRAME_HEAD = struct.Struct(">II")

# preset id -> (width, height, fps, read ms per sample measured on Metro). The cost to the game is read ms x fps per second.
PRESETS = {"small15": (320, 180, 15, 20), "small30": (320, 180, 30, 20), "normal": (426, 240, 15, 37), "high": (640, 360, 10, 52)}
DEFAULT_PRESET = "small15"

REMOTE_DIR = r"HDD:\NetISO"
TOGGLE_PATH = REMOTE_DIR + r"\view_toggle.txt"
INI_PATH = REMOTE_DIR + r"\view.ini"
STATE_PATH = REMOTE_DIR + r"\view_state.txt"


class ViewError(Exception):
    pass


def cost(preset):
    """(busy milliseconds per second of the console's worker thread, megabytes per second on the network) of a preset."""
    width, height, fps, read_ms = PRESETS[preset]
    return read_ms * fps, width * height * 2 * fps / 1e6


class Frame:
    def __init__(self, width, height, seq, ms, pixels):
        self.width, self.height, self.seq, self.ms, self.pixels = width, height, seq, ms, pixels   # pixels: RGB565 big-endian

    def rgb565_native(self):
        """The pixels as 16-bit values in this PC's byte order (what Qt's Format_RGB16 wants)."""
        values = array.array("H", self.pixels)
        if sys.byteorder == "little":
            values.byteswap()
        return values.tobytes()

    def rgb888(self):
        """RGB bytes, five and six bits spread over eight (for the tests and for a PNG)."""
        out = bytearray(self.width * self.height * 3)
        for i in range(self.width * self.height):
            v = (self.pixels[2 * i] << 8) | self.pixels[2 * i + 1]
            r, g, b = v >> 11, (v >> 5) & 63, v & 31
            out[3 * i] = r << 3 | r >> 2
            out[3 * i + 1] = g << 2 | g >> 4
            out[3 * i + 2] = b << 3 | b >> 2
        return bytes(out)


class LatestFrame:
    """Sink that keeps only the newest frame: the window paints on its own timer, older frames are of no use."""

    def __init__(self):
        self.lock = threading.Lock()
        self.frame = None
        self.count = 0

    def write(self, frame):
        with self.lock:
            self.frame = frame
            self.count += 1
        return True

    def take(self):
        with self.lock:
            return self.frame

    def close(self):
        pass


class ViewStream:
    """Reads one console connection to the end; same interface as netiso_audio.Stream (run, frames, missed)."""

    def __init__(self, sock, sink):
        self.sock, self.sink = sock, sink
        self.frames = 0
        self.missed = 0
        self._last = None

    def run(self):
        magic, width, height, fps, _flags, frame_bytes = HEADER.unpack(netiso_audio.read_exact(self.sock, HEADER.size))
        if magic != MAGIC or frame_bytes != width * height * 2 or not 0 < width <= 1280 or not 0 < height <= 720:
            raise ViewError("not a live view stream (%r, %dx%d, %d bytes)" % (magic, width, height, frame_bytes))
        self.width, self.height, self.fps = width, height, fps
        while True:
            seq, ms = FRAME_HEAD.unpack(netiso_audio.read_exact(self.sock, FRAME_HEAD.size))
            pixels = netiso_audio.read_exact(self.sock, frame_bytes)
            if self._last is not None and seq != (self._last + 1) & 0xFFFFFFFF:
                self.missed += (seq - self._last - 1) & 0xFFFFFFFF
            self._last = seq
            self.frames += 1
            self.sink.write(Frame(width, height, seq, ms, pixels))


def stream_factory(sock, sink):
    return ViewStream(sock, sink)


def send_view(host, action, pc_ip=None, port=PORT, preset=DEFAULT_PRESET):
    """Starts or stops the console's live view through xbdm ('start' writes view.ini with the PC address and the preset first)."""
    import netiso_xbdm
    if action not in ("start", "stop", "toggle"):
        raise ValueError(action)
    if preset not in PRESETS:
        preset = DEFAULT_PRESET
    with netiso_xbdm.Xbdm(host) as xbdm:
        if action == "start":
            xbdm.put_file(INI_PATH, ("host=%s\r\nport=%d\r\npreset=%s\r\n" % (pc_ip, port, preset)).encode("ascii"))
        xbdm.put_file(TOGGLE_PATH, action.encode("ascii"))


def read_state(host):
    import netiso_xbdm
    return netiso_xbdm.get_file(host, STATE_PATH).decode("ascii", "replace").strip().splitlines()[0]


class ViewSession(netiso_audio.Session):
    DOWN_REPORT_S = 8.0   # after 8 s without a frame the window falls back to Aurora's web view


def make_session(host, pc_ip, sink, on_event, preset_fn=lambda: DEFAULT_PRESET, port=PORT):
    """A netiso_audio.Session for the view: listens on `port`, asks the module to start (with the chosen preset) and reconnects by
    itself; the sink receives Frame objects."""
    send = lambda h, action, ip=None, p=port: send_view(h, action, ip, p, preset_fn())
    return ViewSession(host, pc_ip, lambda: sink, lambda: 1.0, on_event, port, None, send, read_state, stream_factory)
