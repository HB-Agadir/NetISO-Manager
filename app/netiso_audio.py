"""Live console audio: receives the frames sent by the console module (console_capture/audio.cpp) and plays them on the PC.

Wire format, big-endian: header b"N360AUD1", u32 sample rate (48000), u16 channels (6), u16 flags, u32 frame bytes (6144),
u32 samples per frame (256); then per frame a u32 sequence number and the 6144 bytes the kernel wrote: 256 samples of 6 channels
of 32-bit float. The first two channels are the stereo pair. Planar (channel after channel) is assumed from the method notes
(X360AudioStream README); the first frames are checked against the interleaved reading and the smoother one wins, because the
layout was not read from the kernel code (the copy there is a flat 0x1800-byte move).
Not run against a real console yet.
"""

import ctypes
import socket
import struct
import threading
import time
from ctypes import wintypes

PORT = 4324
MAGIC = b"N360AUD1"
HEADER = struct.Struct(">8sIHHII")
SAMPLES = 256
CHANNELS = 6
FRAME_BYTES = SAMPLES * CHANNELS * 4
RATE = 48000
FLOATS = struct.Struct(">%df" % (SAMPLES * CHANNELS))


class AudioError(Exception):
    pass


def read_exact(sock, count):
    data = b""
    while len(data) < count:
        chunk = sock.recv(count - len(data))
        if not chunk:
            raise AudioError("console closed the connection")
        data += chunk
    return data


def read_header(sock):
    magic, rate, channels, _flags, frame_bytes, samples = HEADER.unpack(read_exact(sock, HEADER.size))
    if magic != MAGIC or channels != CHANNELS or frame_bytes != FRAME_BYTES or samples != SAMPLES:
        raise AudioError("not a live audio stream (%r, %d channels, %d bytes)" % (magic, channels, frame_bytes))
    return rate


def stereo(frame, layout):
    """Left and right float lists of a 6144-byte frame."""
    values = FLOATS.unpack(frame)
    if layout == "interleaved":
        return values[0::CHANNELS], values[1::CHANNELS]
    return values[0:SAMPLES], values[SAMPLES:2 * SAMPLES]


def is_silent(frame):
    """True when every value of the frame is (nearly) zero: a game that starts quiet."""
    return max(map(abs, FLOATS.unpack(frame))) < 1e-4


def roughness(left):
    """Mean step between neighbouring samples: low for a real signal, high when the reading is wrong."""
    return sum(abs(a - b) for a, b in zip(left, left[1:])) / (len(left) - 1)


def detect_layout(frames):
    """'planar' or 'interleaved', whichever makes the first channel smoother over the given frames (planar on a tie)."""
    scores = {"planar": 0.0, "interleaved": 0.0}
    for frame in frames:
        for layout in scores:
            scores[layout] += roughness(stereo(frame, layout)[0])
    return "interleaved" if scores["interleaved"] < scores["planar"] * 0.7 else "planar"


def pcm16(left, right, volume=1.0, scale=1.0):
    """Interleaved little-endian 16-bit stereo; scale 1.0 for floats in -1..1, clamped to avoid wrap-around."""
    gain = 32767.0 * volume * scale
    out = [0] * (2 * len(left))
    for i, (l, r) in enumerate(zip(left, right)):
        l = l * gain
        r = r * gain
        out[2 * i] = 32767 if l > 32767 else -32768 if l < -32768 else int(l)
        out[2 * i + 1] = 32767 if r > 32767 else -32768 if r < -32768 else int(r)
    return struct.pack("<%dh" % len(out), *out)


def input_scale(frames):
    """1.0 when the floats look like -1..1, 1/32768 when they look like 16-bit sample values."""
    peak = 0.0
    for frame in frames:
        left, right = stereo(frame, "planar")
        peak = max(peak, max(map(abs, left)), max(map(abs, right)))
    return 1.0 / 32768.0 if peak > 4.0 else 1.0


class ListSink:
    """Collects the PCM, for the tests."""

    def __init__(self):
        self.chunks = []

    def write(self, pcm):
        self.chunks.append(pcm)
        return True

    def close(self):
        pass


class WinmmSink:
    """Plays 16-bit stereo 48 kHz PCM on the default Windows output (waveOut through ctypes, nothing to install).

    Eight buffers of 1024 samples (21 ms): about 100 ms of latency at most; a frame that finds no free buffer is dropped, so
    the delay never grows when the PC clock is slower than the console clock.
    """

    BUFFERS = 8
    BUFFER_SAMPLES = 1024
    WHDR_DONE = 1

    class WAVEHDR(ctypes.Structure):
        _fields_ = [("lpData", ctypes.c_void_p), ("dwBufferLength", wintypes.DWORD), ("dwBytesRecorded", wintypes.DWORD),
                    ("dwUser", ctypes.c_void_p), ("dwFlags", wintypes.DWORD), ("dwLoops", wintypes.DWORD),
                    ("lpNext", ctypes.c_void_p), ("reserved", ctypes.c_void_p)]

    class WAVEFORMATEX(ctypes.Structure):
        _fields_ = [("wFormatTag", wintypes.WORD), ("nChannels", wintypes.WORD), ("nSamplesPerSec", wintypes.DWORD),
                    ("nAvgBytesPerSec", wintypes.DWORD), ("nBlockAlign", wintypes.WORD), ("wBitsPerSample", wintypes.WORD),
                    ("cbSize", wintypes.WORD)]

    def __init__(self, rate=RATE):
        self.winmm = ctypes.WinDLL("winmm")
        fmt = self.WAVEFORMATEX(1, 2, rate, rate * 4, 4, 16, 0)
        self.handle = wintypes.HANDLE()
        if self.winmm.waveOutOpen(ctypes.byref(self.handle), 0xFFFFFFFF, ctypes.byref(fmt), 0, 0, 0) != 0:   # WAVE_MAPPER
            raise AudioError("no audio output available")
        size = self.BUFFER_SAMPLES * 4
        self.bufs = [ctypes.create_string_buffer(size) for _ in range(self.BUFFERS)]
        self.hdrs = []
        for buf in self.bufs:
            hdr = self.WAVEHDR(ctypes.cast(buf, ctypes.c_void_p), size, 0, None, 0, 0, None, None)
            self.winmm.waveOutPrepareHeader(self.handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
            hdr.dwFlags |= self.WHDR_DONE
            self.hdrs.append(hdr)
        self.pending = b""
        self.size = size
        self.next = 0

    def write(self, pcm):
        self.pending += pcm
        ok = True
        while len(self.pending) >= self.size:
            hdr = self.hdrs[self.next]
            if not hdr.dwFlags & self.WHDR_DONE:
                self.pending = self.pending[self.size:]   # every buffer busy: drop, keep the latency low
                ok = False
                continue
            ctypes.memmove(self.bufs[self.next], self.pending[:self.size], self.size)
            self.pending = self.pending[self.size:]
            hdr.dwFlags &= ~self.WHDR_DONE
            self.winmm.waveOutWrite(self.handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
            self.next = (self.next + 1) % self.BUFFERS
        return ok

    def close(self):
        self.winmm.waveOutReset(self.handle)
        for hdr in self.hdrs:
            self.winmm.waveOutUnprepareHeader(self.handle, ctypes.byref(hdr), ctypes.sizeof(hdr))
        self.winmm.waveOutClose(self.handle)


class Stream:
    """Reads one console connection to the end and feeds the sink; stats are in the attributes."""

    DETECT_FRAMES = 20

    def __init__(self, sock, sink, volume=lambda: 1.0, layout=None):
        self.sock = sock
        self.sink = sink
        self.volume = volume
        self.layout = layout            # None: detected from the first frames
        self.frames = 0
        self.missed = 0                 # frames the console numbered but the PC never got (ring overflow on the console)
        self.dropped = 0                # frames the PC player had no room for
        self._last = None

    def run(self):
        read_header(self.sock)
        first = []
        scale = 1.0
        while True:
            seq, = struct.unpack(">I", read_exact(self.sock, 4))
            frame = read_exact(self.sock, FRAME_BYTES)
            if self._last is not None and seq != (self._last + 1) & 0xFFFFFFFF:
                self.missed += (seq - self._last - 1) & 0xFFFFFFFF
            self._last = seq
            self.frames += 1
            if len(first) < self.DETECT_FRAMES:
                if not first and is_silent(frame):   # a quiet start reads the same in every layout and scale: it must not decide them
                    self._play(frame, scale)
                    continue
                first.append(frame)
                if len(first) == self.DETECT_FRAMES:
                    self.layout = self.layout or detect_layout(first)
                    scale = input_scale(first)
                    for early in first:
                        self._play(early, scale)
                continue
            self._play(frame, scale)

    def _play(self, frame, scale):
        left, right = stereo(frame, self.layout or "planar")
        if not self.sink.write(pcm16(left, right, self.volume(), scale)):
            self.dropped += 1


class Listener:
    """Waits for the console on PORT; one connection at a time. on_event(kind, text) is called from the worker thread."""

    def __init__(self, sink_factory, volume=lambda: 1.0, on_event=lambda kind, text: None, port=PORT, layout=None, stream_factory=None):
        self.stream_factory = stream_factory   # (conn, sink) -> object with run() and a frames counter; audio by default
        self.sink_factory = sink_factory
        self.volume = volume
        self.on_event = on_event
        self.layout = layout
        self.server = socket.socket()
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("0.0.0.0", port))
        self.server.listen(1)
        self.port = self.server.getsockname()[1]
        self.stream = None
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        while True:
            try:
                conn, address = self.server.accept()
            except OSError:
                return
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.on_event("connected", address[0])
            sink = None
            self.stream = None
            try:
                sink = self.sink_factory()
                self.stream = (self.stream_factory(conn, sink) if self.stream_factory
                               else Stream(conn, sink, self.volume, self.layout))
                self.stream.run()
            except (AudioError, OSError) as error:
                self.on_event("ended", str(error))
            finally:
                conn.close()
                sink = getattr(self.stream, "sink", None) or sink   # replace_sink may have swapped it (and closed the old one)
                if sink:
                    sink.close()

    def replace_sink(self):
        """Opens a new sink for the stream playing now (another output or latency chosen): True when one was playing."""
        stream = self.stream
        if stream is None or getattr(stream, "sink", None) is None:
            return False
        new = self.sink_factory()
        old, stream.sink = stream.sink, new
        old.close()
        return True

    def close(self):
        try:
            self.server.close()
        except OSError:
            pass


# ---- control of the console module through xbdm (works while a game runs) ----

REMOTE_DIR = r"HDD:\NetISO"
TOGGLE_PATH = REMOTE_DIR + r"\audio_toggle.txt"
INI_PATH = REMOTE_DIR + r"\audio.ini"
STATE_PATH = REMOTE_DIR + r"\audio_state.txt"


def send_audio(host, action, pc_ip=None, port=PORT):
    """action: 'start' (writes audio.ini with the PC address first), 'stop' or 'toggle'."""
    import netiso_xbdm
    if action not in ("start", "stop", "toggle"):
        raise ValueError(action)
    with netiso_xbdm.Xbdm(host) as xbdm:
        if action == "start":
            xbdm.put_file(INI_PATH, ("host=%s\r\nport=%d\r\n" % (pc_ip, port)).encode("ascii"))
        xbdm.put_file(TOGGLE_PATH, action.encode("ascii"))


def read_state(host):
    """The one line of audio_state.txt, for example 'AUDIO streaming 120 frames, 0 dropped, 0 capture errors'."""
    import netiso_xbdm
    return netiso_xbdm.get_file(host, STATE_PATH).decode("ascii", "replace").strip().splitlines()[0]


REC_OFF_PATH = REMOTE_DIR + r"\rec_off.txt"


def module_off(host):
    """True when rec_off.txt is on the console: the capture module (sound, clips, live view) may not have started at all."""
    import netiso_xbdm
    try:
        netiso_xbdm.get_file(host, REC_OFF_PATH)
        return True
    except Exception:   # missing file, or xbdm down: nothing to say about the switch
        return False


class Session:
    """Keeps the live sound up for as long as it is wanted, across games, Aurora, the dashboard and console restarts.

    The Manager listens once; whenever no console is connected it asks the console module to start (xbdm, every RETRY_S), so a module
    that restarted, a console that rebooted or a game that came and went reconnects by itself. It says nothing while that works: only
    a failure that lasts more than DOWN_REPORT_S is reported (once), and the recovery after it. A connected stream that stops
    delivering frames for STALL_S is restarted (stop, start). Events: ("connected", host) the first time, ("down", reason), ("recovered", "").
    """

    RETRY_S = 3.0
    DOWN_REPORT_S = 10.0
    STALL_S = 3.0

    def __init__(self, host, pc_ip, sink_factory, volume=lambda: 1.0, on_event=lambda kind, text: None, port=PORT, layout=None,
                 send=send_audio, state=read_state, stream_factory=None, off=module_off):
        self.host, self.pc_ip, self.port = host, pc_ip, port
        self.send, self.state, self.off = send, state, off
        self.on_event = on_event
        self.connected = False
        self.ever_connected = False
        self.reported_down = False
        self.last_error = ""
        self._down_since = time.monotonic()
        self._last_try = 0.0
        self._frames, self._progress = 0, time.monotonic()
        self._stop = threading.Event()
        self.listener = Listener(sink_factory, volume, self._listener_event, port, layout, stream_factory)   # OSError when the port is busy
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _listener_event(self, kind, text):
        now = time.monotonic()
        if kind == "connected":
            self.connected = True
            self._frames, self._progress = 0, now
            if self.reported_down:
                self.reported_down = False
                self.on_event("recovered", "")
            elif not self.ever_connected:
                self.on_event("connected", text)
            self.ever_connected = True
        elif kind == "ended":
            self.connected = False
            self._down_since = now

    def _run(self):
        while not self._stop.wait(0.25):
            now = time.monotonic()
            if self.connected:
                stream = self.listener.stream
                frames = stream.frames if stream else 0
                if frames != self._frames:
                    self._frames, self._progress = frames, now
                elif now - self._progress > self.STALL_S:
                    self._progress = now
                    self._try(("stop",), ("start", self.pc_ip, self.port))   # the module went quiet: register again
                continue
            if now - self._last_try >= self.RETRY_S:
                self._last_try = now
                self._try(("start", self.pc_ip, self.port))
            if not self.reported_down and now - self._down_since >= self.DOWN_REPORT_S:
                self.reported_down = True
                self.on_event("down", self._why())

    def _try(self, *calls):
        for call in calls:
            try:
                self.send(self.host, *call)
            except Exception as error:   # xbdm refused or the console is off: retried later, silently
                self.last_error = str(error)
                return False
        return True

    def _why(self):
        """What to tell after 10 s: the module's own state line when xbdm answers, else the last network error."""
        try:
            line = self.state(self.host)
            if line.startswith("AUDIO error") or line.startswith("AUDIO disabled"):
                return line
        except Exception as error:
            self.last_error = self.last_error or str(error)
        # 2026-11-21: the module ignored every start because rec_off.txt kept it from loading; the message said only "no answer".
        if not self.last_error and self.off(self.host):
            return r"HDD:\NetISO\rec_off.txt is on the console: the capture module is off"
        return self.last_error or "no answer from the console"

    def stop(self):
        self._stop.set()
        self.thread.join(1)
        self.listener.close()
        self._try(("stop",))
