"""Games on Demand packages served as disc images, on small synthetic packages."""

import os
import struct
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

import netiso_god as god
import netiso_iso
from test_core import TempDirCase, make_iso, make_xex

TITLE = 0x4D530A26


def package_header(content_type=0x00007000, name="Halo Wars"):
    header = bytearray(0xB000)
    header[:4] = b"LIVE"
    struct.pack_into(">I", header, 0x344, content_type)
    encoded = name.encode("utf-16-be")
    header[0x411:0x411 + len(encoded)] = encoded
    return header


def write_parts(folder, disc):
    """Lays disc bytes out as Data files, hash blocks filled with 0xEE so that a wrong offset shows."""
    os.makedirs(folder)
    filler = b"\xee" * god.BLOCK
    run = god.BLOCKS_PER_GROUP * god.BLOCK
    for number in range(max((len(disc) + god.PART_DATA - 1) // god.PART_DATA, 1)):
        data = disc[number * god.PART_DATA:(number + 1) * god.PART_DATA]
        with open(os.path.join(folder, "Data%04d" % number), "wb") as f:
            f.write(filler)
            for start in range(0, len(data), run):
                f.write(filler + data[start:start + run])


class GodTests(TempDirCase):
    def package(self, disc, header=None, relative="4D530A26/00007000/A1B2C3"):
        path = os.path.join(self.dir.name, *relative.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(header or package_header())
        write_parts(path + ".data", disc)
        return path

    def raw_disc(self):
        """A small XISO: other.bin and default.xex, long enough to cross hash blocks."""
        iso = os.path.join(self.dir.name, "source.bin")
        make_iso(iso, 0, make_xex(TITLE, 0x1234))
        with open(iso, "rb") as f:
            data = f.read()
        os.remove(iso)
        return data + bytes(range(256)) * (3 * god.BLOCKS_PER_GROUP * god.BLOCK // 256)

    def test_the_package_reads_back_as_the_disc_across_hash_blocks(self):
        disc = self.raw_disc()
        image = god.GodDisc(self.package(disc))
        self.addCleanup(image.close)
        self.assertEqual(image.size, len(disc))
        run = god.BLOCKS_PER_GROUP * god.BLOCK
        for offset, length in ((0, 4096), (32 * 2048, 2048), (run - 100, 300), (2 * run - 4096, 3 * 4096)):
            self.assertEqual(image.read(offset, length), disc[offset:offset + length], (offset, length))
        self.assertEqual(image.read(image.size - 10, 20), disc[-10:] + bytes(10))   # past the end: zeros

    def test_reads_cross_from_one_data_file_to_the_next(self):
        with mock.patch.object(god, "PART_DATA", 408 * god.BLOCK), mock.patch.object(god, "PART_SIZE", god.BLOCK + 2 * god.GROUP):
            disc = self.raw_disc()
            image = god.GodDisc(self.package(disc))
            self.addCleanup(image.close)
            self.assertGreater(len(image._parts), 1)
            edge = god.PART_DATA
            self.assertEqual(image.read(edge - 5000, 10000), disc[edge - 5000:edge + 5000])
            self.assertEqual(image.size, len(disc))

    def test_scan_finds_the_package_with_its_header_name_even_when_not_recursive(self):
        disc = self.raw_disc()
        path = self.package(disc)
        for recursive in (True, False):
            tiles, errors = netiso_iso.scan([self.dir.name], recursive)
            self.assertEqual(errors, [])
            self.assertEqual([(t.name, t.title_id, t.games[0].path) for t in tiles], [("Halo Wars", TITLE, path)])
        game = tiles[0].games[0]
        self.assertTrue(game.is_god)
        self.assertEqual(game.size, len(disc))
        mounted = game.open()
        self.addCleanup(mounted.close)
        self.assertEqual((mounted.size, mounted.descriptor_offset), (len(disc), 32 * 2048))
        self.assertGreater(netiso_iso.snapshot([self.dir.name], True)[path][0], len(disc))   # the data, not the header file

    def test_a_package_that_starts_at_the_volume_descriptor_gets_its_front_and_its_sectors_corrected(self):
        disc = bytearray(self.raw_disc()[32 * 2048:])
        raw_offset = 117                      # the header's value; every directory sector is stored 200 too high
        correction = raw_offset * 2 - 34
        struct.pack_into("<I", disc, 20, 33 + correction)
        table = 2048                          # sector 33 of the image
        for entry, sector in ((0, 40), (28, 34)):
            struct.pack_into("<I", disc, table + entry + 4, sector + correction)
        header = package_header()
        header[0x391] = 0x40
        struct.pack_into("<i", header, 0x395, raw_offset)
        path = self.package(bytes(disc), header)
        self.assertEqual(netiso_iso.read_iso_ids(path)[0], TITLE)
        with netiso_iso.open_image(path) as f:
            files = {name: sector for name, sector, _size, _dir in netiso_iso.walk_iso(f, netiso_iso.find_partition(f))}
        self.assertEqual(files, {"other.bin": 40, "DEFAULT.XEX": 34})

    def test_other_packages_are_not_games(self):
        dlc = self.package(self.raw_disc(), package_header(content_type=2), "4D530A26/00000002/DLC1")
        self.assertFalse(god.is_package(dlc))
        self.assertEqual(netiso_iso.find_isos([self.dir.name], True), [])

    def test_a_package_shorter_than_its_header_says_is_refused_by_the_scan(self):
        disc = self.raw_disc()
        header = package_header()
        header[0x392:0x395] = (len(disc) // god.BLOCK).to_bytes(3, "big")
        path = self.package(disc, header)
        self.assertEqual(netiso_iso.scan([self.dir.name], True)[1], [])
        with open(os.path.join(path + ".data", "Data0000"), "r+b") as f:
            f.truncate(os.path.getsize(f.name) - 3 * god.BLOCK)
        tiles, errors = netiso_iso.scan([self.dir.name], True)
        self.assertEqual((tiles, [e[0] for e in errors]), ([], [path]))

    def test_a_cut_short_or_missing_part_is_refused(self):
        with mock.patch.object(god, "PART_DATA", 408 * god.BLOCK), mock.patch.object(god, "PART_SIZE", god.BLOCK + 2 * god.GROUP):
            path = self.package(self.raw_disc())
            first = os.path.join(path + ".data", "Data0000")
            with open(first, "r+b") as f:
                f.truncate(god.GROUP)
            with self.assertRaises(god.GodError):
                god.GodDisc(path)
            os.remove(first)
            with self.assertRaises(god.GodError):
                god.GodDisc(path)


if __name__ == "__main__":
    unittest.main()
