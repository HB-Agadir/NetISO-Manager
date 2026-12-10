import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_iso
import netiso_stfs
from test_core import TempDirCase, make_xex


def make_package(path, files, title="Braid", title_id=0x584108CE):
    """Read-only LIVE package: file table in data block 0, each file contiguous after it.
    Files larger than 0xAA blocks cross the level 0 hash tables, like real XBLA games."""
    header = bytearray(0xC000)
    header[:4] = b"LIVE"
    struct.pack_into(">II", header, 0x340, 0xAD0E, netiso_stfs.XBLA_TYPE)
    struct.pack_into(">I", header, 0x360, title_id)
    header[0x411:0x411 + 2 * len(title)] = title.encode("utf-16-be")
    struct.pack_into("<H", header, 0x37C, 1)
    header[0x37E:0x381] = (0).to_bytes(3, "little")
    table, blocks, block = bytearray(netiso_stfs.BLOCK), {}, 1
    for i, (name, data) in enumerate(files):
        count = (len(data) + 0xFFF) // 0x1000
        record = bytearray(0x40)
        record[:len(name)] = name.encode()
        record[0x28] = 0x40 | len(name)
        record[0x29:0x2C] = record[0x2C:0x2F] = count.to_bytes(3, "little")
        record[0x2F:0x32] = block.to_bytes(3, "little")
        struct.pack_into(">hI", record, 0x32, -1, len(data))
        table[i * 0x40:i * 0x40 + 0x40] = record
        for n in range(count):
            blocks[block + n] = data[n * 0x1000:(n + 1) * 0x1000]
        block += count
    blocks[0] = bytes(table)
    package = netiso_stfs.Package.__new__(netiso_stfs.Package)
    package.shift = 0
    with open(path, "wb") as f:
        f.write(header)
        for number, data in blocks.items():
            f.seek(package._offset(number))
            f.write(data.ljust(netiso_stfs.BLOCK, b"\0"))


class StfsTests(TempDirCase):
    def test_xbla_package_is_a_game_served_as_a_disc(self):
        xex = make_xex(0x584108CE, 0x765B4E5C, 0, 0).ljust(0x1000 * 0x180, b"x")   # crosses a hash table
        path = os.path.join(self.dir.name, "BA65E8A651E793DA039D9E1B2F4526A96F7300FD58")
        make_package(path, [("ArcadeInfo.xml", b"<xml/>"), ("default.xex", xex)])
        self.assertTrue(netiso_stfs.is_xbla(path))
        self.assertEqual(netiso_stfs.title(path), "Braid")
        self.assertEqual(netiso_iso.read_xbla_ids(path), (0x584108CE, 0x765B4E5C, 1, 1))
        tiles, errors = netiso_iso.scan([self.dir.name], False)
        self.assertEqual(errors, [])
        self.assertEqual(tiles[0].name, "Braid")
        disc = tiles[0].game().open()
        try:
            class Reader:
                pos = 0
                def seek(self, offset, whence=0):
                    self.pos = offset
                def read(self, n):
                    data = disc.read(self.pos, n)
                    self.pos += n
                    return data
            reader = Reader()
            partition = netiso_iso.find_partition(reader)
            sector, size = netiso_iso.find_root_file(reader, partition, "default.xex")
            reader.seek(partition + sector * netiso_iso.SECTOR)
            self.assertEqual(reader.read(size), xex)
        finally:
            disc.close()


if __name__ == "__main__":
    unittest.main()
