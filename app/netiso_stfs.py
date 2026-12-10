"""Reads the files inside an STFS package (LIVE/PIRS/CON), the container XBLA games come in.

Read-only port of the layout in py360's stfs.py (BSD, Copyright 2011 Arkem; see free60.org/STFS).
Only what reading a game needs: the file table and the data blocks, hashes are not checked.
"""

import os
import struct

BLOCK = 0x1000
MAGICS = (b"LIVE", b"PIRS", b"CON ")
XBLA_TYPE = 0x000D0000


class StfsError(Exception):
    pass


class Entry:
    def __init__(self, path, is_dir, size, first_block, contiguous, block_count):
        self.path, self.is_dir, self.size = path, is_dir, size
        self.first_block, self.contiguous, self.block_count = first_block, contiguous, block_count


class Package:
    def __init__(self, path):
        self.path = path
        self.f = open(path, "rb")
        try:
            header = self.f.read(0x971A)
            if header[:4] not in MAGICS or len(header) < 0x971A:
                raise StfsError("not an STFS package: %s" % path)
            self.content_type, = struct.unpack_from(">I", header, 0x344)
            self.title_id, = struct.unpack_from(">I", header, 0x360)
            self.title = header[0x411:0x411 + 0x80].decode("utf-16-be", "replace").split("\0")[0]
            header_size, = struct.unpack_from(">I", header, 0x340)
            # Read-only packages (0xB000 of header) have hash tables of one block, the others two.
            self.shift = 0 if ((header_size + 0xFFF) & 0xF000) == 0xB000 else 1
            table_blocks, = struct.unpack_from("<H", header, 0x37C)
            table_first = int.from_bytes(header[0x37E:0x381], "little")
            self.allocated, = struct.unpack_from(">I", header, 0x395)
            self.entries = self._file_table(table_first, table_blocks)
        except Exception:
            self.f.close()
            raise

    def close(self):
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    # Layout: a level 0 hash table every 0xAA data blocks, a level 1 table every 0x70E4.
    def _offset(self, block):
        adjust = 0
        if block >= 0xAA:
            adjust += (block // 0xAA + 1) << self.shift
        if block >= 0x70E4:
            adjust += (block // 0x70E4 + 1) << self.shift
        return 0xC000 + (block + adjust) * BLOCK

    def _next_block(self, block):
        table = block // 0xAA * (0xAB if self.shift == 0 else 0xAC)
        if block >= 0xAA:
            table += (block // 0x70E4 + 1) << self.shift
            if block >= 0x70E4:
                table += 1 << self.shift
        table -= 1 << self.shift
        self.f.seek(0xC000 + table * BLOCK + block % 0xAA * 0x18)
        record = self.f.read(0x18)
        return int.from_bytes(record[0x15:0x18], "big")

    def _read_block(self, block, length=BLOCK):
        self.f.seek(self._offset(block))
        return self.f.read(length)

    def _file_table(self, first, count):
        data, block = b"", first
        for _ in range(count):
            data += self._read_block(block)
            block = self._next_block(block)
        raw = []
        for i in range(0, len(data), 0x40):
            record = data[i:i + 0x40]
            name_length = record[0x28] & 0x3F
            if not name_length:
                break
            raw.append((record[:name_length].decode("latin-1"), record[0x28],
                        int.from_bytes(record[0x29:0x2C], "little"), int.from_bytes(record[0x2F:0x32], "little"),
                        struct.unpack_from(">h", record, 0x32)[0], struct.unpack_from(">I", record, 0x34)[0]))
        entries = []
        for name, flags, blocks, first_block, parent, size in raw:
            parts, seen = [name], 0
            while 0 <= parent < len(raw) and seen < len(raw):
                parts.append(raw[parent][0])
                parent, seen = raw[parent][4], seen + 1
            entries.append(Entry("/".join(reversed(parts)), bool(flags & 0x80), size, first_block,
                                 bool(flags & 0x40), blocks))
        return entries

    def blocks(self, entry):
        """Data block numbers of a file, in order."""
        if entry.contiguous:
            return list(range(entry.first_block, entry.first_block + entry.block_count))
        result, block = [], entry.first_block
        for _ in range(entry.block_count):
            result.append(block)
            block = self._next_block(block)
        return result

    def read(self, entry, offset=0, length=None):
        """Bytes of a file from offset, following its blocks."""
        if length is None:
            length = entry.size - offset
        length = max(0, min(length, entry.size - offset))
        blocks = self.blocks(entry)
        out = bytearray()
        while length > 0:
            index, inside = divmod(offset, BLOCK)
            chunk = self._read_block(blocks[index])[inside:inside + length]
            out += chunk
            offset += len(chunk)
            length -= len(chunk)
        return bytes(out)

    def extract(self, destination):
        for entry in self.entries:
            target = os.path.join(destination, *entry.path.split("/"))
            if entry.is_dir:
                os.makedirs(target, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target, "wb") as out:
                for start in range(0, entry.size, 1 << 22):
                    out.write(self.read(entry, start, 1 << 22))


def is_xbla(path):
    """True for an XBLA package file (LIVE or PIRS, content type 000D0000)."""
    try:
        with open(path, "rb") as f:
            header = f.read(0x348)
    except OSError:
        return False
    return len(header) == 0x348 and header[:4] in MAGICS and struct.unpack_from(">I", header, 0x344)[0] == XBLA_TYPE


class XblaDisc:
    """An XBLA package seen as a disc image, the way NetISO serves a folder of game files."""

    def __init__(self, path):
        import netiso_xdvdfs
        self.package = Package(path)
        try:
            self._disc = netiso_xdvdfs.VirtualDisc(path, self.package)
        except Exception:
            self.package.close()
            raise
        self.size = self._disc.size
        self.descriptor_offset = self._disc.descriptor_offset

    def read(self, offset, length):
        return self._disc.read(offset, length)

    def close(self):
        self._disc.close()
        self.package.close()

    def xex_header(self):
        for entry in self.package.entries:
            if entry.path.lower() == "default.xex":
                return self.package.read(entry, 0, min(entry.size, 0x10000))
        raise StfsError("no default.xex in %s" % self.package.path)


def title(path):
    """The package's display name, '' when it has none."""
    try:
        with open(path, "rb") as f:
            f.seek(0x411)
            return f.read(0x80).decode("utf-16-be", "replace").split("\0")[0].strip()
    except OSError:
        return ""
