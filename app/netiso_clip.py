"""Clips recorded by the console (.n360), decoded on the PC to an MJPEG AVI. See docs/video-capture-design.md.

File layout, big-endian like the console:
  header 32 bytes: magic b"N360CLIP", u16 version (1), u16 flags (bit 0: frame dwords are big-endian,
                   bit 1: frame already linear, i.e. downsampled by the console; else tiled),
                   u32 width, u32 height, u32 pitch in bytes, u8 format (0 = 8_8_8_8, 1 = 2_10_10_10,
                   2 = RGB565 already converted by the console, 255 = detect), 3 pad bytes, u32 reserved
  then records: u32 timestamp in ms, u32 size, size bytes of the frame as the console holds it (tiled).
A record of size 0 ends the clip: the file is allocated before recording, so the rest is zeros.
Sound: a second file with the same name and the extension .n360a, holding the bytes of the live audio stream
(netiso_audio); see read_audio. With ffmpeg on the PC the result is an MP4 (H.264, AAC), else the AVI and a WAV.
"""

import os
import struct

import netiso_capture

MAGIC = b"N360CLIP"
HEADER = struct.Struct(">8sHHIIIB3xI")
RECORD = struct.Struct(">II")
FORMATS = {0: "8888", 1: "2101010", 2: "565", 255: "auto"}   # 565: converted on the console (module of 30 Nov 2026 on)
FORMAT_CODES = {v: k for k, v in FORMATS.items()}
AUDIO_EXT = ".n360a"
LEDGER = "converted.txt"   # in the video folder: "name size" of each console clip converted there


# quality -> (width, height, frames per second) recorded by the console module (recorder.cpp, measured on Metro)
PRESETS = {"light": (320, 180, 15), "normal": (426, 240, 15), "high": (640, 360, 10)}
DEFAULT_QUALITY = "normal"
# longest clip asked of the console, in seconds; the module cuts it to what fits in one file under 4 GB and in the free space
LENGTHS = (60, 300, 600, 1800)
DRIVES = ("hdd", "usb")   # usb: the module writes to <first USB drive>\NetISO\Clips
REMOTE_DIR = r"HDD:\NetISO"
TOGGLE_PATH = REMOTE_DIR + r"\rec_toggle.txt"
INI_PATH = REMOTE_DIR + r"\capture.ini"
STATE_PATH = REMOTE_DIR + r"\rec_state.txt"


class ClipError(Exception):
    pass


def settings_text(quality, audio, seconds=60, drive="hdd"):
    """The capture.ini the console module reads: quality, max_seconds, drive, and audio=1 to record the sound next to the clip."""
    if quality not in PRESETS:
        quality = DEFAULT_QUALITY
    seconds = min(max(int(seconds), 5), 3600)
    drive = drive if drive in DRIVES else "hdd"
    return "quality=%s\r\naudio=%d\r\nmax_seconds=%d\r\ndrive=%s\r\n" % (quality, int(audio), seconds, drive)


def send_record(host, action, quality=DEFAULT_QUALITY, audio=False, seconds=60, drive="hdd"):
    """Starts, stops or toggles the console recording through xbdm (works while a game runs).

    action: "start", "stop" or "toggle". The settings go first, then the flag file the module polls.
    """
    import netiso_xbdm
    if action not in ("start", "stop", "toggle"):
        raise ValueError(action)
    with netiso_xbdm.Xbdm(host) as xbdm:
        if action != "stop":
            xbdm.put_file(INI_PATH, settings_text(quality, audio, seconds, drive).encode("ascii"))
        xbdm.put_file(TOGGLE_PATH, action.encode("ascii"))


def parse_state(text):
    """rec_state.txt -> ("REC" or "IDLE" or "", the rest of the line)."""
    line = text.strip().splitlines()[0] if text.strip() else ""
    word, _, rest = line.partition(" ")
    return (word if word in ("REC", "IDLE") else ""), rest


def read_state(host):
    import netiso_xbdm
    return parse_state(netiso_xbdm.get_file(host, STATE_PATH).decode("ascii", "replace"))


def pull_clips(ftp, remote_dir, local_dir, step=2, log=print, progress=None, ffmpeg=None):
    """Downloads the .n360 clips of the console (and their sound) and converts those not converted yet.

    Returns the videos made: MP4 when ffmpeg is on this PC, else AVI (see finish_clip). Clips stay on the console:
    deleting is the user's call. The downloaded copies are removed once converted (a clip is about 250 MB).
    """
    import netiso_console
    files = [n for n, is_dir in netiso_console.list_dir(ftp, remote_dir) if not is_dir]
    sounds = {n.lower(): n for n in files if n.lower().endswith(AUDIO_EXT)}
    os.makedirs(local_dir, exist_ok=True)
    made = []
    for name in files:
        if not name.lower().endswith(".n360"):
            continue
        stem = os.path.splitext(name)[0]
        avi = os.path.join(local_dir, stem + ".avi")
        if os.path.exists(avi) or os.path.exists(os.path.join(local_dir, stem + ".mp4")):
            continue
        fetched = []
        for remote in (name, sounds.get((stem + AUDIO_EXT).lower())):
            if not remote:
                continue
            log("%s: download" % remote)
            ftp.cwd(remote_dir)
            fetched.append(os.path.join(local_dir, remote))
            with open(fetched[-1], "wb") as f:
                ftp.retrbinary("RETR " + remote, f.write, 1 << 20)
        count = convert(fetched[0], avi, step=step, progress=progress)
        video = finish_clip(avi, fetched[1] if len(fetched) > 1 else None, log, ffmpeg)
        log("%s: %d frames -> %s" % (name, count, video))
        # what "Empty the console's clips" trusts: this clip, at this size, was converted here
        with open(os.path.join(local_dir, LEDGER), "a", encoding="utf-8") as f:
            f.write("%s %d\n" % (name, os.path.getsize(fetched[0])))
        for path in fetched:
            os.remove(path)
        made.append(video)
    return made


def converted(local_dir):
    """{clip name in lower case: its size on the console} for the clips converted in this folder."""
    done = {}
    try:
        with open(os.path.join(local_dir, LEDGER), encoding="utf-8") as f:
            for line in f:
                name, _, size = line.strip().rpartition(" ")
                if name and size.isdigit():
                    done[name.lower()] = int(size)
    except OSError:
        pass
    return done


def read_audio(path):
    """The sound file of a clip -> (sample rate, start offset in ms, 16-bit stereo PCM).

    Same bytes as the live stream (netiso_audio): the header, then frames numbered by the console. A missing number is
    a frame the console dropped: silence takes its place, so the sound stays in step with the picture. In a clip the
    header's flags field says how long after the first picture the sound started (ms).
    """
    import netiso_audio as audio
    with open(path, "rb") as f:
        raw = f.read()
    if len(raw) < audio.HEADER.size:
        raise ClipError("sound file too short")
    magic, rate, channels, start_ms, frame_bytes, samples = audio.HEADER.unpack(raw[:audio.HEADER.size])
    if magic != audio.MAGIC or channels != audio.CHANNELS or frame_bytes != audio.FRAME_BYTES or samples != audio.SAMPLES:
        raise ClipError("not the sound file of a clip")
    step = 4 + audio.FRAME_BYTES
    frames = [(struct.unpack(">I", raw[at:at + 4])[0], raw[at + 4:at + step])
              for at in range(audio.HEADER.size, len(raw) - step + 1, step)]   # a frame cut by the end of the file is left out
    first = [frame for _, frame in frames[:audio.Stream.DETECT_FRAMES]]
    layout = audio.detect_layout(first) if first else "planar"
    scale = audio.input_scale(first) if first else 1.0
    silence = b"\0" * (4 * audio.SAMPLES)
    pcm, last = [], None
    for seq, frame in frames:
        missed = 0 if last is None else (seq - last - 1) & 0xFFFFFFFF
        if 0 < missed < 2000:   # 2000 frames = 10 s: beyond that the numbers are wrong, not the sound
            pcm.append(silence * missed)
        last = seq
        pcm.append(audio.pcm16(*audio.stereo(frame, layout), scale=scale))
    return rate, start_ms, b"".join(pcm)


def write_wav(path, rate, pcm):
    import wave
    with wave.open(path, "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(pcm)


def find_ffmpeg():
    import shutil
    return shutil.which("ffmpeg")


def to_mp4(avi_path, mp4_path, wav_path=None, sound_delay_ms=0, ffmpeg=None):
    """H.264 MP4 from the AVI, with the sound when there is one. False when ffmpeg is missing or fails: nothing is lost."""
    import subprocess
    ffmpeg = find_ffmpeg() if ffmpeg is None else ffmpeg   # "" = do without it (tests, or the user's choice)
    if not ffmpeg:
        return False
    command = [ffmpeg, "-y", "-loglevel", "error", "-i", avi_path]
    if wav_path:
        command += ["-itsoffset", "%.3f" % (sound_delay_ms / 1000.0), "-i", wav_path]
    # yuv420p needs even sizes (a 426x240 clip at half size is 213 wide): one column or row of padding at most
    command += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2"]
    if wav_path:
        command += ["-c:a", "aac", "-b:a", "160k"]
    command += ["-movflags", "+faststart", mp4_path]
    try:
        done = subprocess.run(command, stdin=subprocess.DEVNULL, capture_output=True, timeout=900,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return False
    return done.returncode == 0 and os.path.isfile(mp4_path) and os.path.getsize(mp4_path) > 0


def finish_clip(avi_path, sound_path=None, log=print, ffmpeg=None):
    """Adds the sound and makes the MP4 when ffmpeg is on this PC; returns the video to keep.

    Without ffmpeg the AVI stays, with a WAV next to it when the clip has sound. A sound file that cannot be read never
    costs the picture.
    """
    stem = os.path.splitext(avi_path)[0]
    wav, delay = None, 0
    if sound_path:
        try:
            rate, delay, pcm = read_audio(sound_path)
            if pcm:
                wav = stem + ".wav"
                write_wav(wav, rate, pcm)
        except (OSError, ClipError) as error:
            log("%s: sound not used (%s)" % (os.path.basename(sound_path), error))
    mp4 = stem + ".mp4"
    if to_mp4(avi_path, mp4, wav, delay, ffmpeg):
        os.remove(avi_path)
        if wav:
            os.remove(wav)
        return mp4
    if os.path.exists(mp4):
        os.remove(mp4)   # a failed run can leave a stub
    return avi_path


def write_clip(path, width, height, pitch, frames, fmt="2101010", big_endian=True, spare=0, linear=False):
    """frames: [(timestamp_ms, bytes)]. Used by the tests; spare zero bytes mimic the allocated rest of the file."""
    with open(path, "wb") as f:
        f.write(HEADER.pack(MAGIC, 1, (1 if big_endian else 0) | (2 if linear else 0), width, height, pitch, FORMAT_CODES[fmt], 0))
        for stamp, data in frames:
            f.write(RECORD.pack(stamp, len(data)) + data)
        f.write(b"\0" * spare)


def read_header(f):
    raw = f.read(HEADER.size)
    if len(raw) < HEADER.size:
        raise ClipError("clip too short")
    magic, version, flags, width, height, pitch, fmt, _ = HEADER.unpack(raw)
    if magic != MAGIC or version != 1 or fmt not in FORMATS:
        raise ClipError("not a version 1 clip")
    return {"width": width, "height": height, "pitch": pitch, "fmt": FORMATS[fmt], "big_endian": bool(flags & 1),
            "layout": "linear" if flags & 2 else "tiled"}


def records(f, header):
    """Yields (timestamp_ms, frame bytes) until the zero record or the end of the file."""
    size_max = header["pitch"] * (netiso_capture._align(header["height"]) + 32)   # tiled frames are padded to 32 rows
    while True:
        raw = f.read(RECORD.size)
        if len(raw) < RECORD.size:
            return
        stamp, size = RECORD.unpack(raw)
        if size == 0 or size > size_max:
            return
        data = f.read(size)
        if len(data) < size:
            return   # the recording stopped in the middle of a frame
        yield stamp, data


def jpeg(rgb, width, height, quality=85):
    from PySide6.QtGui import QImage
    return _save_jpeg(QImage(rgb, width, height, width * 3, QImage.Format_RGB888), quality)


def _save_jpeg(image, quality):
    from PySide6.QtCore import QBuffer, QIODevice
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if not image.save(buffer, "JPEG", quality):
        raise ClipError("JPEG encoding failed")
    return bytes(buffer.data())


def _chunk(tag, body):
    return tag + struct.pack("<I", len(body)) + body + (b"\0" if len(body) % 2 else b"")


def _list(kind, body):
    return b"LIST" + struct.pack("<I", len(body) + 4) + kind + body


def avi_head(width, height, frames, fps, biggest, movi_size):
    """Everything before the frame chunks, with sizes for `frames` frames and a movi list of movi_size bytes."""
    rate, scale = int(round(fps * 1000)), 1000
    avih = struct.pack("<IIIIIIIIII4I", int(1e6 / fps), biggest * int(fps + 1), 0, 0x10, frames, 0, 1, biggest,
                       width, height, 0, 0, 0, 0)
    strh = struct.pack("<4s4sIHHIIIIIIII4h", b"vids", b"MJPG", 0, 0, 0, 0, scale, rate, 0, frames, biggest, 0xFFFFFFFF,
                       0, 0, 0, width, height)
    strf = struct.pack("<IiiHH4sIiiII", 40, width, height, 1, 24, b"MJPG", width * height * 3, 0, 0, 0, 0)
    hdrl = _list(b"hdrl", _chunk(b"avih", avih) + _list(b"strl", _chunk(b"strh", strh) + _chunk(b"strf", strf)))
    return hdrl + b"LIST" + struct.pack("<I", movi_size + 4) + b"movi"


def write_avi(path, width, height, fps, jpegs):
    """jpegs: list of JPEG byte strings, already in memory (a 60 s clip at 640x360 is tens of MB)."""
    chunks = [_chunk(b"00dc", j) for j in jpegs]
    movi_size = sum(len(c) for c in chunks)
    index, offset = [], 4
    for j, c in zip(jpegs, chunks):
        index.append(b"00dc" + struct.pack("<III", 0x10, offset, len(j)))
        offset += len(c)
    biggest = max((len(j) for j in jpegs), default=0)
    head = avi_head(width, height, len(jpegs), fps, biggest, movi_size)
    idx1 = _chunk(b"idx1", b"".join(index))
    body = b"AVI " + head + b"".join(chunks) + idx1
    with open(path, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", len(body)) + body)


def _frame_jpeg(job):
    """One frame to JPEG; top-level so that worker processes can run it."""
    data, header, options, swap_rb, gamma, step, quality = job
    if header["fmt"] == "565":
        return _rgb565_jpeg(data, header, step, quality), "565", "linear"
    rgb, fmt, layout, _ = netiso_capture.decode(
        data, header["width"], header["height"], header["pitch"], swap_rb=swap_rb, gamma=gamma, step=step, **options)
    return jpeg(rgb, header["width"] // step, header["height"] // step, quality), fmt, layout


def _rgb565_jpeg(data, header, step, quality):
    """A frame the console already turned into RGB565 (big-endian words, row by row, as the live view sends them)."""
    import array
    import sys
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    width, height, pitch = header["width"], header["height"], header["pitch"]
    words = array.array("H", data[:pitch * height])
    if header["big_endian"] and sys.byteorder == "little":
        words.byteswap()
    image = QImage(words.tobytes(), width, height, pitch, QImage.Format_RGB16)
    if step > 1:
        image = image.scaled(width // step, height // step, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
    return _save_jpeg(image, quality)


BATCH = 128   # frames read at once by convert: 128 high-quality frames are about 59 MB


def convert(clip_path, avi_path, step=2, quality=85, progress=None, swap_rb=False, gamma=None, workers=None):
    """Decodes every frame (step 2 = half size) and writes the AVI. Returns the frame count.

    The first frame works out the format; the others are shared between worker processes
    (one per core but one, at most 8). progress(done, total) is called after each frame; raise from it to cancel.
    """
    # A long clip is up to 3.75 GB of raw frames: they are read and encoded a batch at a time, only the JPEGs stay in memory.
    workers = workers or max(1, min(8, (os.cpu_count() or 2) - 1))
    with open(clip_path, "rb") as f:
        header = read_header(f)
        if header["fmt"] not in ("8888", "2101010", "565"):
            raise ClipError("this clip does not say its pixel format, it is not decoded by guessing")
        # for progress only: the file's room in frames (a clip cut short has zeros after its last frame)
        total = max(1, (os.fstat(f.fileno()).st_size - HEADER.size) // (RECORD.size + header["pitch"] * header["height"]))
        # the clip header states it (the module writes it from the console's own report): flags bit 0 = big-endian dwords, else the GPU swap
        options = {"fmt": header["fmt"], "layout": header["layout"], "endian": 0 if header["big_endian"] else 2}
        reader = records(f, header)
        first = next(reader, None)
        if first is None:
            raise ClipError("no frame in the clip")
        jpeg_first, options["fmt"], options["layout"] = _frame_jpeg((first[1], header, options, swap_rb, gamma, step, quality))
        jpegs, last_stamp = [jpeg_first], first[0]
        if progress:
            progress(1, total)
        pool = None
        if workers > 1:
            from concurrent.futures import ProcessPoolExecutor
            pool = ProcessPoolExecutor(workers)
        try:
            while True:
                batch = [frame for _, frame in zip(range(BATCH), reader)]
                if not batch:
                    break
                last_stamp = batch[-1][0]
                jobs = [(data, header, options, swap_rb, gamma, step, quality) for _, data in batch]
                for result in (pool.map(_frame_jpeg, jobs, chunksize=1) if pool and len(jobs) > 1 else map(_frame_jpeg, jobs)):
                    jpegs.append(result[0])
                    if progress:
                        progress(len(jpegs), max(total, len(jpegs)))
        finally:
            if pool:
                pool.shutdown()
    if progress and total > len(jpegs):
        progress(len(jpegs), len(jpegs))   # the bar ends full: the rest of the file was the allocated room
    span = (last_stamp - first[0]) / 1000 or 1
    fps = min(60.0, max(1.0, (len(jpegs) - 1) / span if len(jpegs) > 1 else 1.0))
    write_avi(avi_path, header["width"] // step, header["height"] // step, fps, jpegs)
    return len(jpegs)
