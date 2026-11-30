"""Screenshot of the console frame through xbdm (TCP 730), decoded to PNG on the PC.

The decode is deterministic: nothing is chosen from the pixels.
- xbdm's screenshot header carries the surface address and the endian swap (format word 0x18280186 = format 6, endianness 2, base
  0x18280000) but NOT the real surface format: Aurora (8_8_8_8) and Metro (2_10_10_10) give the identical word.
- The real format is the one the game gave to VdSwap, the 6-dword texture fetch constant of the front buffer. The console module
  (console_capture/recorder.cpp) copies it in its hook and writes it to HDD:\\NetISO\\frame_info.txt; this file reads it through xbdm
  and takes the pixel format and the tiling from it, the endian from xbdm's header, and refuses a report whose width and height
  are not the screenshot's. The addresses are not compared: xbdm's buffer is its own (constant base 0x18280000 in all five captures,
  while the game's fetch constants point at 0xFE6A0000 on Aurora and 0xFF7A7000 on Metro) and carries its own endian.
- Bit meanings, from Xenia's src/xenia/gpu/xenos.h (xe_gpu_texture_fetch_t): dword_0 bit 31 = tiled; dword_1 bits 0-5 = TextureFormat,
  bits 6-7 = Endian (0 none, 1 8in16, 2 8in32, 3 16in32), bits 12-31 = base address >> 12. TextureFormat 6 = k_8_8_8_8,
  7 = k_2_10_10_10, 50 = k_8_8_8_8_AS_16_16_16_16, 54 = k_2_10_10_10_AS_16_16_16_16 (what Metro gives: 0x36).
- No report from the console, an unknown format, or another surface = no picture, the raw file kept and a message. A smoothness
  score of the result is only used to log a warning.
Not run on a console yet.
"""

import array
import re
import socket
import struct
import sys
import zlib
from collections import namedtuple

XBDM_PORT = 730
FRAME_INFO_PATH = r"HDD:\NetISO\frame_info.txt"

# xenos.h TextureFormat -> decoder. 7 and 50 are the same data layouts as 54 and 6 (the "AS_16_16_16_16" names say how the
# resolve target is sampled, not how the dwords are packed).
TEXTURE_DECODERS = {6: "8888", 50: "8888", 7: "2101010", 54: "2101010"}
TEXTURE_NAMES = {0: "k_1_REVERSE", 1: "k_1", 2: "k_8", 3: "k_1_5_5_5", 4: "k_5_6_5", 5: "k_6_5_5", 6: "k_8_8_8_8",
                 7: "k_2_10_10_10", 10: "k_8_8", 13: "k_16_16_EDRAM", 14: "k_8_8_8_8_A", 15: "k_4_4_4_4", 16: "k_10_11_11",
                 17: "k_11_11_10", 18: "k_DXT1", 19: "k_DXT2_3", 20: "k_DXT4_5", 21: "k_16_16_16_16_EDRAM", 26: "k_16_16_16_16",
                 32: "k_16_16_16_16_FLOAT", 38: "k_32_32_32_32_FLOAT", 50: "k_8_8_8_8_AS_16_16_16_16",
                 54: "k_2_10_10_10_AS_16_16_16_16"}
ENDIAN_NAMES = {0: "none", 1: "8in16", 2: "8in32", 3: "16in32"}


class CaptureError(Exception):
    pass


class NoReport(CaptureError):
    """The console did not report the surface format (module missing or too old)."""


class UnsupportedFormat(CaptureError):
    pass


Plan = namedtuple("Plan", "decoder layout endian texture_format notes")
Result = namedtuple("Result", "decoder layout endian texture_format warnings")


def tiled_offset32(x, y, aligned_width):
    """Texel index of (x, y) in a tiled 32-bit surface (same formula as the plugin's TiledOffset32)."""
    macro = ((x >> 5) + (y >> 5) * (aligned_width >> 5)) << 9
    micro = ((x & 7) + ((y & 6) << 2)) << 2
    off = macro + ((micro & ~15) << 1) + (micro & 15) + ((y & 8) << 5) + ((y & 1) << 4)
    return (((off & ~511) << 3) + ((off & 448) << 2) + (off & 63) + ((y & 16) << 7)
            + ((((y & 8) >> 2) + (x >> 3)) & 3) * 64) >> 2


def _align(value, step=32):
    return (value + step - 1) // step * step


def fetch(host, timeout=10):
    """Returns (header dict, raw bytes) from xbdm's screenshot command."""
    with socket.create_connection((host, XBDM_PORT), timeout=timeout) as sock:
        buf = b""

        def line():
            nonlocal buf
            while b"\r\n" not in buf:
                chunk = sock.recv(65536)
                if not chunk:
                    raise CaptureError("xbdm closed the connection")
                buf += chunk
            text, buf = buf.split(b"\r\n", 1)
            return text.decode("ascii", "replace")

        if not line().startswith("201"):
            raise CaptureError("xbdm did not greet")
        sock.sendall(b"screenshot\r\n")
        status = line()
        if not status.startswith("203"):
            raise CaptureError(status)
        header = dict((k, int(v, 0)) for k, v in re.findall(r"(\w+)=(0x[0-9a-fA-F]+|\d+)", line()))
        size = header.get("framebuffersize", 0)
        if not size:
            raise CaptureError("no framebuffersize in %r" % header)
        while len(buf) < size:
            chunk = sock.recv(1 << 20)
            if not chunk:
                raise CaptureError("frame cut short (%d of %d bytes)" % (len(buf), size))
            buf += chunk
        return header, buf[:size]


# ---- what the console reports ----

def parse_frame_info(text):
    """frame_info.txt: 'fetch=d0 d1 d2 d3 d4 d5 format=0x36 width=1280 height=720 front=ff7a7000' (hex, one line)."""
    match = re.search(r"fetch=((?:[0-9a-fA-F]{8}\s+){5}[0-9a-fA-F]{8})", text)
    if not match:
        raise NoReport("frame_info.txt has no fetch constant")
    fetch_words = [int(v, 16) for v in match.group(1).split()]
    info = {"fetch": fetch_words}
    for key in ("format", "front"):
        found = re.search(r"%s=([0-9a-fA-F]+)" % key, text)
        if found:
            info[key] = int(found.group(1), 16)
    for key in ("width", "height"):
        found = re.search(r"%s=(\d+)" % key, text)
        if found:
            info[key] = int(found.group(1))
    return info


def read_frame_info(host):
    """The console's report, or None when it cannot be read (module not loaded or too old, xbdm refused)."""
    import netiso_xbdm
    try:
        return parse_frame_info(netiso_xbdm.get_file(host, FRAME_INFO_PATH).decode("ascii", "replace"))
    except (OSError, netiso_xbdm.XbdmError, CaptureError):
        return None


# Aurora's own front buffer, as the module reported it on HB's console (5 Nov 2026): 8888, tiled, 1280x720. Since 13 Nov the module
# does nothing outside a running game, so under Aurora frame_info.txt is the last game's (a 640x480 one on 28 Nov): Aurora is told
# apart by the running title instead.
AURORA_REPORT = "fetch=8a000002 fe6a0006 0059e4ff 00001414 00000000 00000200 format=00000006 width=1280 height=720 front=fe6a0000"


def is_aurora(running):
    return running.replace("/", "\\").rsplit("\\", 1)[-1].lower() == "aurora.xex"


def surface_from_fetch(words):
    """Fields of a texture fetch constant (xenos.h xe_gpu_texture_fetch_t): dword_0 pitch bits 22-30 (in 32-texel units) and
    tiled bit 31; dword_1 format, endianness, base address >> 12; dword_2 width - 1 (bits 0-12) and height - 1 (bits 13-25)."""
    d0, d1, d2 = words[0], words[1], words[2]
    return {"format": d1 & 0x3F, "endian": (d1 >> 6) & 3, "tiled": bool(d0 >> 31), "base": d1 >> 12,
            "pitch": ((d0 >> 22) & 0x1FF) * 32, "width": (d2 & 0x1FFF) + 1, "height": ((d2 >> 13) & 0x1FFF) + 1}


def resolve(header, info, manual="console"):
    """The decode plan for a capture: (decoder, layout, endian, texture format, notes). Raises when it cannot be known.

    manual: 'console' (the report decides) or '8888' / '2101010' (HB's own choice; endian from the header, front buffers
    being tiled).
    """
    word = header["format"]
    header_endian = (word >> 6) & 3
    if manual in ("8888", "2101010"):
        return Plan(manual, "tiled", header_endian, None, ["format chosen by hand: %s" % manual])
    if info is None:
        raise NoReport("the console did not report the surface format (install or update the capture module)")
    surface = surface_from_fetch(info["fetch"])
    # xbdm's buffer is NOT the game's front buffer: its base is a constant (0x18280000 for Aurora and for Metro) while the
    # fetch constants of VdSwap point at the game's own buffer (0xFE6A0000 on Aurora, 0xFF7A7000 on Metro), and it comes with its
    # own endian (8in32, where Aurora's constant says none). What xbdm keeps is the pixel format and the tiling, and the size:
    # so the report is accepted for the resolution it states, never matched by address.
    if (surface["width"], surface["height"]) != (header["width"], header["height"]):
        raise CaptureError("the console's report is from an earlier game (a %dx%d surface, the screenshot is %dx%d): "
                           "play this game for 15 s, then capture again" % (
                               surface["width"], surface["height"], header["width"], header["height"]))
    decoder = TEXTURE_DECODERS.get(surface["format"])
    if decoder is None:
        raise UnsupportedFormat("surface format %d (%s) is not supported" % (
            surface["format"], TEXTURE_NAMES.get(surface["format"], "unknown")))
    return Plan(decoder, "tiled" if surface["tiled"] else "linear", header_endian, surface["format"], [])


# ---- decoding ----

def _words(raw, endian):
    """The dwords the GPU sees: the endian swap mode of the fetch constant applied to the memory bytes."""
    count = len(raw) // 4
    data = raw[:count * 4]
    if endian == 0:
        return struct.unpack(">%dI" % count, data)
    if endian == 2:
        return struct.unpack("<%dI" % count, data)
    if sys.byteorder != "little":
        raise CaptureError("endian modes 1 and 3 are written for a little-endian PC")
    halves = array.array("H", data)
    if endian == 1:        # 8in16: swap the two bytes of each half
        halves.byteswap()
    elif endian == 3:      # 16in32: swap the two halves of each dword
        halves[0::2], halves[1::2] = halves[1::2], halves[0::2]
    else:
        raise CaptureError("unknown endian mode %r" % endian)
    return struct.unpack(">%dI" % count, halves.tobytes())


def _linear_index(width, pitch_words):
    return lambda x, y: y * pitch_words + x


def _tiled_width(width, pitch):
    return pitch // 4 if pitch // 4 >= width and (pitch // 4) % 32 == 0 else _align(width)


def _index(layout, width, pitch):
    if layout == "tiled":
        tiled_w = _tiled_width(width, pitch)
        return lambda x, y: tiled_offset32(x, y, tiled_w)
    if layout == "linear":
        return _linear_index(width, max(width, pitch // 4))
    raise CaptureError("unknown layout %r" % layout)


def decode(raw, width, height, pitch, fmt, layout, endian, swap_rb=False, gamma=None, step=1, depth=8):
    """Returns (rgb bytes, fmt, layout, endian). Nothing is detected here: every argument is given.

    fmt '8888' (A8 R8 G8 B8) or '2101010' (A2 R10 G10 B10 as HB checked on Metro; swap_rb flips it, gamma 1.2 by default, HB:
    2.2 and 1.5 were too bright, the display gamma is not in the data). step > 1 keeps one pixel in step.
    depth 16 writes each channel as 2 big-endian bytes (PNG order), keeping the 10 bits of 2101010.
    """
    if fmt not in ("8888", "2101010"):
        raise CaptureError("unknown decoder %r" % fmt)
    words = _words(raw, endian)
    index = _index(layout, width, pitch)
    if gamma is None:
        gamma = 1.2 if fmt == "2101010" else 1.0
    top = 65535 if depth == 16 else 255
    ramp = [round(top * (v / 1023) ** (1 / gamma)) if depth == 16 or gamma != 1 else v >> 2 for v in range(1024)]
    if depth == 16:
        ramp = [bytes((v >> 8, v & 255)) for v in ramp]
        wide = [bytes((v, v)) for v in range(256)]   # 8 bits spread over 16: v * 257
    size = depth // 8
    out = bytearray((width // step) * (height // step) * 3 * size)
    o = 0
    for y in range(0, height - step + 1, step):
        for x in range(0, width - step + 1, step):
            w = words[index(x, y)]
            if fmt == "2101010":
                a, b, c = (w >> 20) & 1023, (w >> 10) & 1023, w & 1023
                r, g, bl = (c, b, a) if swap_rb else (a, b, c)
                if size == 2:
                    out[o:o + 6] = ramp[r] + ramp[g] + ramp[bl]
                else:
                    out[o], out[o + 1], out[o + 2] = ramp[r], ramp[g], ramp[bl]
            else:
                r, g, bl = (w >> 16) & 255, (w >> 8) & 255, w & 255
                if swap_rb:
                    r, bl = bl, r
                if size == 2:
                    out[o:o + 6] = wide[r] + wide[g] + wide[bl]
                else:
                    out[o], out[o + 1], out[o + 2] = r, g, bl
            o += 3 * size
    return bytes(out), fmt, layout, endian


# ---- a check, never a choice ----

_FIELDS = {"8888": (16, 8, 0), "2101010": (22, 12, 2)}   # top 8 bits of the three colour channels


def _roughness(words, index, width, height, fmt):
    """Mean step between neighbouring pixels on a few rows: low for a picture, high for noise (inf for a flat frame)."""
    total = count = 0
    seen = [set(), set(), set()]
    for y in range(0, height, max(1, height // 12)):
        previous = None
        for x in range(width):
            i = index(x, y)
            if i >= len(words):
                return float("inf")
            value = [(words[i] >> s) & 255 for s in _FIELDS[fmt]]
            for k in range(3):
                seen[k].add(value[k])
            if previous is not None:
                total += sum(abs(a - b) for a, b in zip(value, previous))
                count += 1
            previous = value
    if any(len(v) < 4 for v in seen) or not count:
        return float("inf")
    return total / count


def smoothness_warning(raw, width, height, pitch, decoder, layout, endian, margin=2.0):
    """A message when another reading is more than `margin` times smoother than the reported one, else None."""
    chosen = None
    best = None
    for e in (0, 2):
        words = _words(raw, e)
        for lay in ("tiled", "linear"):
            index = _index(lay, width, pitch)
            for fmt in ("8888", "2101010"):
                score = _roughness(words, index, width, height, fmt)
                if (fmt, lay, e) == (decoder, layout, endian if endian in (0, 2) else -1):
                    chosen = score
                elif best is None or score < best[0]:
                    best = (score, fmt, lay, e)
    if endian not in (0, 2):
        chosen = _roughness(_words(raw, endian), _index(layout, width, pitch), width, height, decoder)
    if chosen is None or best is None or chosen == float("inf") or best[0] == float("inf"):
        return None
    if best[0] * margin < chosen:
        return "the picture looks smoother read as %s, %s, endian %s (%.1f against %.1f): the report may be wrong" % (
            best[1], best[2], ENDIAN_NAMES[best[3]], best[0], chosen)
    return None


def png_bytes(rgb, width, height, depth=8):
    stride = width * 3 * depth // 8
    data = b"".join(b"\0" + rgb[y * stride:(y + 1) * stride] for y in range(height))

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(data, 6)) + chunk(b"IEND", b""))


def capture(host, path, manual="console", swap_rb=False):
    """Takes a screenshot of the console and writes a PNG. The raw frame is always kept next to it (.raw).

    Returns a Result; raises NoReport, UnsupportedFormat or CaptureError (the raw file is already saved) when the picture cannot
    be decoded without guessing.
    """
    header, raw = fetch(host)
    with open(path[:-4] + ".raw", "wb") as f:   # kept: a decode that cannot be trusted can be redone offline
        f.write(repr(header).encode("ascii") + b"\n" + raw)
    info = None
    if manual == "console":
        import netiso_xbdm
        info = parse_frame_info(AURORA_REPORT) if is_aurora(netiso_xbdm.running_title(host)) else read_frame_info(host)
    plan = resolve(header, info, manual)
    width, height = header["width"], header["height"]
    pitch = header.get("pitch", width * 4)
    depth = 16 if plan.decoder == "2101010" else 8   # as many bits as the console has: 10 per channel need a 16-bit PNG
    rgb, *_ = decode(raw, width, height, pitch, plan.decoder, plan.layout, plan.endian, swap_rb, depth=depth)
    with open(path, "wb") as f:
        f.write(png_bytes(rgb, width, height, depth))
    warnings = list(plan.notes)
    warning = smoothness_warning(raw, width, height, pitch, plan.decoder, plan.layout, plan.endian)
    if warning:
        warnings.append(warning)
    return Result(plan.decoder, plan.layout, plan.endian, plan.texture_format, warnings)
