import hashlib
import os
import struct
import sys
import unittest
import unittest.mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_god
import netiso_godwrite as w
import netiso_iso
from test_core import TempDirCase, make_iso, make_xex

class GodWriteTests(TempDirCase):
    def make_two_part_iso(self):
        """make_iso's image with other.bin moved past the first part, so the package needs two parts."""
        path = os.path.join(self.dir.name, "game.iso")
        make_iso(path, 0, make_xex(0x4D5307F4, 0x1234ABCD, 1, 1))
        sector = w.BLOCKS_PER_PART * w.BLOCK // netiso_iso.SECTOR + 100     # inside the second part
        with open(path, "r+b") as f:
            f.seek(33 * netiso_iso.SECTOR + 4)
            f.write(struct.pack("<II", sector, 5000))                       # other.bin: sector, size
            for i in range(0, 60):                                          # some data to hash, not all zeros
                f.seek(i * 3 * 1024 * 1024 + 50 * netiso_iso.SECTOR)
                f.write(os.urandom(777))
            f.seek(sector * netiso_iso.SECTOR)
            f.write(b"tail" * 1250)
            f.write(b"\0" * 9000)                                           # past the trim point: still in the part
        return path

    def test_package_reads_back_as_the_image_with_valid_hashes(self):
        iso = self.make_two_part_iso()
        header_path = w.write_local(iso, self.dir.name, game_title="Halo Wars")
        plan = w.Plan(iso)
        self.assertEqual(plan.part_count, 2)
        self.assertTrue(netiso_god.is_package(header_path))
        self.assertEqual(netiso_god.title(header_path), "Halo Wars")
        self.assertEqual(netiso_iso.read_iso_ids(header_path), (0x4D5307F4, 0x1234ABCD, 1, 1))
        with open(iso, "rb") as f:
            original = f.read()
        with netiso_iso.open_image(header_path) as image:
            image.seek(0)
            copy = image.read(len(original))
        self.assertEqual(copy, original[:len(copy)])
        self.assertGreater(len(copy), plan.block_count * w.BLOCK - w.BLOCK)

        parts = netiso_god.parts(header_path)
        masters = []
        for part in parts:
            with open(part, "rb") as f:
                data = f.read()
            master, offset, groups = data[:w.BLOCK], w.BLOCK, []
            while offset < len(data):
                hash_block = data[offset:offset + w.BLOCK]
                blocks = data[offset + w.BLOCK:offset + w.BLOCK * (1 + w.BLOCKS_PER_GROUP)]
                for i in range(0, len(blocks), w.BLOCK):
                    self.assertEqual(hash_block[i // w.BLOCK * 20:i // w.BLOCK * 20 + 20],
                                     hashlib.sha1(blocks[i:i + w.BLOCK]).digest())
                groups.append(hashlib.sha1(hash_block).digest())
                offset += w.BLOCK + len(blocks)
            self.assertEqual(master[:20 * len(groups)], b"".join(groups))
            masters.append(master)
        self.assertEqual(masters[0][20 * w.GROUPS_PER_PART:20 * w.GROUPS_PER_PART + 20],
                         hashlib.sha1(masters[1]).digest())          # the chain to the next part
        with open(header_path, "rb") as f:
            header = f.read()
        self.assertEqual(header[0x37D:0x37D + 20], hashlib.sha1(masters[0]).digest())
        self.assertEqual(header[0x32C:0x32C + 20], hashlib.sha1(header[0x344:0x344 + 0xACBC]).digest())
        self.assertEqual(struct.unpack_from("<I", header, 0x3A0)[0], 2)

    def test_stream_over_ftp_is_the_same_bytes(self):
        iso = os.path.join(self.dir.name, "small.iso")
        make_iso(iso, 0, make_xex(0x41560845, 0x00000042))
        local = w.write_local(iso, os.path.join(self.dir.name, "local"))
        stored = {}

        class Ftp:
            def storbinary(self, command, reader, blocksize=8192):
                data = b""
                while True:
                    chunk = reader.read(blocksize)
                    if not chunk:
                        break
                    data += chunk
                stored[command[5:]] = data

            def sendcmd(self, command):
                import zlib
                return "250 %08X" % (zlib.crc32(stored[command[5:]]) & 0xFFFFFFFF)

        with unittest.mock.patch("netiso_content._ensure_dirs"):
            remote = w.install_over_ftp(Ftp(), iso, "/Hdd1/Games", "Blur", log=lambda _text: None)
        self.assertEqual(remote, "/Hdd1/Games/Blur/41560845/00007000/00000042")
        with open(local, "rb") as f:
            self.assertEqual(stored[remote], f.read())
        with open(os.path.join(local + ".data", "Data0000"), "rb") as f:
            self.assertEqual(stored[remote + ".data/Data0000"], f.read())


if __name__ == "__main__":
    unittest.main()
