"""Presents a Games on Demand package as the disc image it was made from, without converting anything.

A package is a header file (LIVE/PIRS/CON, content type at 0x344) next to a "<name>.data" folder of Data0000, Data0001, ...
Layout (iso2god-rs src/god/mod.rs, which writes it; god2iso Form1.cs, which reads it): each part is one master hash block,
then up to 203 groups of one hash block followed by 204 data blocks of 4 KB. The data blocks of all parts, joined, are the disc.
Two forms exist. iso2god keeps the disc from its start, so the volume descriptor sits at 0x10000. Others start at the volume
descriptor: 64 KB are then missing in front, and the header may ask to subtract a correction from every directory sector
(god2iso, FixSectorOffsets). Which form it is, is read from where the descriptor is found.
Not yet run on a console.
"""

import os
import re
import struct

SECTOR = 2048
MAGIC = b"MICROSOFT*XBOX*MEDIA"
PACKAGE_MAGICS = (b"LIVE", b"PIRS", b"CON ")
GAME_TYPES = (0x00007000, 0x00004000)  # Games on Demand, installed disc
HEADER_READ = 0x500
BLOCK = 0x1000
BLOCKS_PER_GROUP = 204
GROUP = (BLOCKS_PER_GROUP + 1) * BLOCK          # hash block + data blocks
GROUPS_PER_PART = 203
PART_DATA = GROUPS_PER_PART * BLOCKS_PER_GROUP * BLOCK
PART_SIZE = BLOCK + GROUPS_PER_PART * GROUP     # a full part, master hash block included
PREFIX = 32 * SECTOR
MAX_TABLE = 0xFFFF * 4


class GodError(Exception):
    pass


def _header(path):
    try:
        with open(path, "rb") as f:
            return f.read(HEADER_READ)
    except OSError:
        return b""


def is_package(path):
    """True for the header file of a game package that has its data folder beside it."""
    if not os.path.isfile(path) or not os.path.isdir(path + ".data"):
        return False
    header = _header(path)
    return (len(header) == HEADER_READ and header[:4] in PACKAGE_MAGICS
            and struct.unpack_from(">I", header, 0x344)[0] in GAME_TYPES)


def title(path):
    """The display name written in the package header, "" when it has none worth showing."""
    name = _header(path)[0x411:0x411 + 256].decode("utf-16-be", "replace").split("\0")[0].strip()
    return "" if name == "Xbox Game" else name


def parts(path):
    """The Data#### files in order; raises GodError when one is missing or cut short."""
    folder = path + ".data"
    found = {}
    for name in os.listdir(folder):
        match = re.fullmatch(r"Data(\d{4})", name, re.IGNORECASE)
        if match:
            found[int(match.group(1))] = os.path.join(folder, name)
    if not found or sorted(found) != list(range(len(found))):
        raise GodError("GOD package with missing data files: %s" % folder)
    ordered = [found[number] for number in range(len(found))]
    for part in ordered[:-1]:
        if os.path.getsize(part) != PART_SIZE:
            raise GodError("GOD package data file cut short: %s" % part)
    return ordered


def _data_size(part_size):
    """Disc bytes held by a part of this many bytes."""
    groups, rest = divmod(max(part_size - BLOCK, 0), GROUP)
    return groups * BLOCKS_PER_GROUP * BLOCK + max(rest - BLOCK, 0)


class GodDisc:
    """A package seen as a disc image: size in bytes and random-access reads (same interface as netiso_xdvdfs)."""

    def __init__(self, path):
        self._parts = parts(path)
        self._handles = {}
        self._patches = []   # (offset in the image, replacement bytes), only for the corrected form
        self._data = (len(self._parts) - 1) * PART_DATA + _data_size(os.path.getsize(self._parts[-1]))
        if self._raw(PREFIX, len(MAGIC)) == MAGIC:
            self._base = 0
        elif self._raw(0, len(MAGIC)) == MAGIC:
            self._base = PREFIX
        else:
            self.close()
            raise GodError("no disc volume found in this GOD package: %s" % path)
        # data blocks the header declares (u24 at 0x392, written by iso2god as ceil(bytes / 4096)); checked on the form it writes
        declared = int.from_bytes(_header(path)[0x392:0x395], "big")
        if not self._base and declared and self._data <= (declared - 1) * BLOCK:
            self.close()
            raise GodError("GOD package cut short: %s" % path)
        self.size = self._base + self._data
        self.descriptor_offset = PREFIX
        if self._base:
            try:
                self._correct_sectors(_header(path))
            except (GodError, OSError, struct.error):
                self.close()
                raise

    def _raw(self, offset, length):
        """Joined data blocks of the parts; zeros past the end."""
        out = bytearray(length)
        done = 0
        while done < length and offset + done < self._data:
            number, inside = divmod(offset + done, PART_DATA)
            block, rest = divmod(inside, BLOCK)
            group, index = divmod(block, BLOCKS_PER_GROUP)
            # a whole run up to the next hash block is contiguous in the file
            run = min((BLOCKS_PER_GROUP - index) * BLOCK - rest, length - done, self._data - offset - done)
            handle = self._handles.get(number)
            if handle is None:
                handle = self._handles[number] = open(self._parts[number], "rb", buffering=0)
            handle.seek(BLOCK + group * GROUP + BLOCK + index * BLOCK + rest)
            data = handle.read(run)
            out[done:done + len(data)] = data
            done += run
        return bytes(out)

    def read(self, offset, length):
        out = bytearray(length)
        low = max(offset, self._base)
        if low < offset + length:
            out[low - offset:] = self._raw(low - self._base, offset + length - low)
        for start, data in self._patches:
            low, high = max(offset, start), min(offset + length, start + len(data))
            if low < high:
                out[low - offset:high - offset] = data[low - start:high - start]
        return bytes(out)

    def _correct_sectors(self, header):
        """Subtracts the header's correction from the root and every directory entry."""
        if len(header) < 0x399 or not header[0x391] & 0x40:
            return
        raw = struct.unpack_from("<i", header, 0x395)[0]
        if raw == 0:
            return
        correction = raw * 2 - 34
        descriptor = bytearray(self.read(PREFIX, SECTOR))
        root_sector, root_size = struct.unpack_from("<II", descriptor, len(MAGIC))
        root_sector -= correction
        struct.pack_into("<I", descriptor, len(MAGIC), self._inside(root_sector, root_size))
        patches = [(PREFIX, bytes(descriptor))]
        pending, visited = [(root_sector, root_size)], set()
        while pending:
            table_sector, table_size = pending.pop()
            if table_sector in visited or table_size == 0:
                continue
            visited.add(table_sector)
            if table_size > MAX_TABLE:
                raise GodError("directory table too large in GOD package")
            table = bytearray(self.read(table_sector * SECTOR, table_size))
            nodes, seen = [0], set()
            while nodes:
                pos = nodes.pop()
                if pos in seen or pos + 14 > len(table):
                    continue
                seen.add(pos)
                left, right, sector, size, attributes, _length = struct.unpack_from("<HHIIBB", table, pos)
                if left == 0xFFFF and right == 0xFFFF:
                    continue
                if sector:
                    sector -= correction
                    struct.pack_into("<I", table, pos + 4, self._inside(sector, 0 if size == 0 else 1))
                    if attributes & 0x10:
                        pending.append((sector, size))
                nodes.extend(child * 4 for child in (left, right) if child not in (0, 0xFFFF))
            patches.append((table_sector * SECTOR, bytes(table)))
        self._patches = patches

    def _inside(self, sector, size):
        if sector < 0 or sector * SECTOR + size > self.size:
            raise GodError("directory entry outside the GOD package")
        return sector

    def close(self):
        for handle in self._handles.values():
            handle.close()
        self._handles = {}


class ImageFile:
    """A GodDisc used like an open file, for the code that reads ISO files."""

    def __init__(self, path):
        self._disc = GodDisc(path)
        self.size = self._disc.size
        self._position = 0

    def seek(self, position):
        self._position = position

    def read(self, length):
        data = self._disc.read(self._position, max(min(length, self.size - self._position), 0))
        self._position += len(data)
        return data

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self._disc.close()
