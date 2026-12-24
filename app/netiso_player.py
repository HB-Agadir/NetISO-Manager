"""Where the live sound comes out on the PC: the Windows default output or a chosen one (the headset), through WASAPI shared mode.

PortAudio (the `sounddevice` package) is used for WASAPI: on HB's PC the device period is about 3 ms in shared mode against 90 ms
for the old waveOut path (MME). A small queue sits between the network thread and the audio callback; it keeps `prefill` frames of
5.3 ms, drops the oldest when it grows beyond `limit` (the console clock is a little faster or slower than the PC's) and plays
silence, then re-primes, when it runs dry. If PortAudio or the device is not usable the caller falls back to the waveOut sink
of netiso_audio.py.
"""

import threading

RATE = 48000
FRAME_BYTES = 256 * 4          # one console frame as 16-bit stereo: 256 samples x 2 channels x 2 bytes
FRAME_MS = 256 * 1000 / RATE   # 5.33 ms

# "Latence : basse / normale": frames kept in the queue before playing, frames after which the oldest are dropped, PortAudio latency
LATENCY_PROFILES = {"low": (3, 8, "low"), "normal": (5, 14, "high")}


class PlayerError(Exception):
    pass


def _sd():
    try:
        import sounddevice
    except Exception as error:   # missing package, missing PortAudio DLL
        raise PlayerError("sounddevice is not available: %s" % error)
    return sounddevice


def preload():
    """Loads the sound library (0.4 s) ahead of its first use, from a thread."""
    try:
        _sd()
    except PlayerError:
        pass


_open_sinks = 0   # PortAudio streams open now: refreshing would close them


def _refresh(sd):
    """PortAudio reads the device list once, at start: a headset plugged in later stays invisible and the old default stays the default."""
    if _open_sinks:
        return
    # shortcut: _terminate/_initialize are private in sounddevice 0.5.6, check them when upgrading the package
    try:
        sd._terminate()
    except Exception:
        pass
    try:
        sd._initialize()
    except Exception as error:
        raise PlayerError("cannot restart PortAudio: %s" % error)


def list_outputs():
    """[(name, index)] of the WASAPI output devices, names as Windows shows them. The first is the Windows default."""
    sd = _sd()
    _refresh(sd)
    try:
        wasapi = next(i for i, api in enumerate(sd.query_hostapis()) if "WASAPI" in api["name"])
    except StopIteration:
        raise PlayerError("no WASAPI on this machine")
    default = sd.query_hostapis(wasapi)["default_output_device"]
    outputs, seen = [], {}
    for index, device in enumerate(sd.query_devices()):
        if device["hostapi"] == wasapi and device["max_output_channels"] > 0:
            # two jacks of one sound card can share a name (front headset, rear speakers): number the repeats, keep both
            seen[device["name"]] = seen.get(device["name"], 0) + 1
            name = device["name"] if seen[device["name"]] == 1 else "%s (%d)" % (device["name"], seen[device["name"]])
            outputs.append((name, index))
    default_name = next((n for n, i in outputs if i == default), sd.query_devices(default)["name"] if default >= 0 else "")
    return [("", default)] + [(n, i) for n, i in outputs], default_name


def choose_output(name, outputs=None):
    """(index, name used, fell back): the remembered device if it is still there, else the Windows default."""
    available, default_name = outputs or list_outputs()
    if name:
        for device_name, index in available[1:]:
            if device_name == name:
                return index, name, False
    return available[0][1], default_name, bool(name)


class PortAudioSink:
    """sink.write(pcm) -> bool (False when a frame had to be dropped); close(). Same interface as ListSink / WinmmSink."""

    def __init__(self, device_name="", latency="low", on_event=lambda kind, text: None):
        global _open_sinks
        sd = _sd()
        prefill, limit, pa_latency = LATENCY_PROFILES.get(latency, LATENCY_PROFILES["low"])
        self.prefill = prefill * FRAME_BYTES
        self.limit = limit * FRAME_BYTES
        index, used, fell_back = choose_output(device_name)
        if fell_back:
            on_event("fallback", used)
        self.device = used
        self.buffer = bytearray()
        self.lock = threading.Lock()
        self.playing = False
        self.underruns = 0
        self.dropped = 0
        self.callbacks = 0
        try:
            extra = sd.WasapiSettings(auto_convert=True)
            self.stream = sd.RawOutputStream(samplerate=RATE, channels=2, dtype="int16", device=index, latency=pa_latency,
                                             callback=self._callback, extra_settings=extra)
            self.stream.start()
            _open_sinks += 1
        except Exception as error:
            raise PlayerError("cannot open %r: %s" % (used, error))
        self.device_latency = self.stream.latency   # seconds, as PortAudio reports it for this stream

    def _callback(self, outdata, frames, time_info, status):
        need = frames * 4
        with self.lock:
            self.callbacks += 1
            if not self.playing and len(self.buffer) >= self.prefill:
                self.playing = True
            if self.playing and len(self.buffer) >= need:
                outdata[:] = self.buffer[:need]
                del self.buffer[:need]
                return
            if self.playing:   # ran dry: play silence and prime again, instead of crackling on every callback
                self.playing = False
                self.underruns += 1
        outdata[:] = bytes(need)

    def write(self, pcm):
        with self.lock:
            self.buffer += pcm
            excess = len(self.buffer) - self.limit
            if excess > 0:
                del self.buffer[:excess - excess % 4]   # the oldest sound goes: the delay never grows
                self.dropped += 1
                return False
        return True

    def queued_ms(self):
        with self.lock:
            return len(self.buffer) / 4 * 1000 / RATE

    def close(self):
        global _open_sinks
        if self.stream is not None:
            _open_sinks -= 1
        try:
            self.stream.stop()
            self.stream.close()
        except Exception:
            pass
        self.stream = None


def make_sink(device_name="", latency="low", on_event=lambda kind, text: None):
    """The best sink available: PortAudio WASAPI, else the old waveOut one (default device only)."""
    try:
        return PortAudioSink(device_name, latency, on_event)
    except PlayerError as error:
        on_event("fallback_api", str(error))
        import netiso_audio
        return netiso_audio.WinmmSink()
