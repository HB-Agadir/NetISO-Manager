"""Turns a disc image into a Games on Demand package, part by part, without writing it on the PC first.

A port of iso2god-rs (github.com/iliazeus/iso2god-rs, MIT licence, plugin/LICENSE-iso2god-rs.txt), same bytes:
- the data is the image from its game partition on, cut after the last byte any file uses ("trim from end");
- each Data#### part is a master hash block, then up to 203 groups of one hash block and 204 data blocks of 4 KB;
  a hash block lists the SHA-1 of each block below it, the last data block may be short;
- each part's master hash block also ends with the SHA-1 of the next part's master hash block, so parts are
  built from the last one back to the first; the header (plugin/god_header.bin, iso2god's template) is last.
Built from the last part back, each part is read twice in a row: once to hash it, once to send it (the second
read comes from the disk cache). The parts go to <console game folder>\\<game>\\<Title ID>\\00007000\\.
"""

import hashlib
import os
import struct
import zlib

import netiso_console
import netiso_iso

BLOCK = 0x1000
BLOCKS_PER_GROUP = 0xCC
GROUPS_PER_PART = 0xCB
BLOCKS_PER_PART = 0xA1C4                   # 203 * 204
GROUP_DATA = BLOCK * BLOCKS_PER_GROUP
PART_FILE_BLOCKS = 0xA290                  # 1 + 203 * 205: a full part file in blocks
GOD_TYPE = 0x7000
HEADER_TEMPLATE = "god_header.bin"
CHUNK = 1 << 20


class GodWriteError(Exception):
    pass


class Plan:
    """What the package of one image will be. Read from the image only, nothing written."""

    def __init__(self, iso_path):
        self.iso_path = iso_path
        with netiso_iso.open_image(iso_path) as f:
            self.partition = netiso_iso.find_partition(f)
            f.seek(self.partition + 32 * netiso_iso.SECTOR + len(netiso_iso.XDVDFS_MAGIC))
            root_sector, root_size = struct.unpack("<II", f.read(8))
            used = max(0x21 * netiso_iso.SECTOR, root_sector * netiso_iso.SECTOR + root_size)
            for _path, sector, size, _is_dir in netiso_iso.walk_iso(f, self.partition):
                used = max(used, sector * netiso_iso.SECTOR + size)
            sector, size = netiso_iso.find_root_file(f, self.partition, "default.xex")
            f.seek(self.partition + sector * netiso_iso.SECTOR)
            header = f.read(min(size, 0x10000))
        offset = netiso_iso.xex_execution_info_offset(header)
        (self.media_id, _version, _base, self.title_id, self.platform, self.executable_type,
         self.disc, self.discs) = struct.unpack_from(">IIIIBBBB", header, offset)
        self.image_size = netiso_iso.image_size(iso_path)
        self.block_count = -(-used // BLOCK)
        self.part_count = -(-self.block_count // BLOCKS_PER_PART)

    def folder(self, games_folder, name):
        """FTP folder of the package: <games folder>/<game>/<Title ID>/00007000. Aurora lists only what its scan
        paths reach; Hdd1:\\Content is not one of them on HB's console, his game folder is (2026-12-09)."""
        return "%s/%s/%08X/%08X" % (games_folder.rstrip("/"), name, self.title_id, GOD_TYPE)

    def media_name(self):
        return "%08X" % self.media_id

    def part_data(self, f, part):
        """The data blocks of one part as (group, bytes) chunks of at most one group. Like iso2god, a part reads
        on to the end of the image or of the part, even past the trimmed size (only the part count is trimmed)."""
        start = self.partition + part * BLOCKS_PER_PART * BLOCK
        for group in range(GROUPS_PER_PART):
            position = start + group * GROUP_DATA
            if position >= self.image_size:
                return
            f.seek(position)
            data = f.read(min(GROUP_DATA, self.image_size - position))
            if not data:
                return
            yield group, data
            if len(data) < GROUP_DATA:
                return

    def part_hashes(self, f, part, next_master):
        """(master hash block, [group hash blocks]) of one part; next_master is the following part's master
        hash block, or None for the last part."""
        groups = []
        for _group, data in self.part_data(f, part):
            groups.append(_hash_block(data[i:i + BLOCK] for i in range(0, len(data), BLOCK)))
        hashes = [hashlib.sha1(block).digest() for block in groups]
        if next_master is not None:
            hashes.append(hashlib.sha1(next_master).digest())
        return _pad(b"".join(hashes)), groups

    def part_stream(self, f, part, master, groups):
        """The bytes of a Data#### file, in order, as chunks."""
        yield master
        for group, data in self.part_data(f, part):
            yield groups[group]
            for i in range(0, len(data), CHUNK):
                yield data[i:i + CHUNK]

    def header(self, first_master, last_part_size, game_title=None):
        template = netiso_console.bundled_plugin(HEADER_TEMPLATE)
        if template is None:
            raise GodWriteError("plugin/%s is missing" % HEADER_TEMPLATE)
        with open(template, "rb") as t:
            h = bytearray(t.read())
        struct.pack_into(">I", h, 0x354, self.media_id)
        struct.pack_into(">I", h, 0x360, self.title_id)
        struct.pack_into(">BBBB", h, 0x364, self.platform, self.executable_type, self.disc, self.discs)
        h[0x392:0x395] = self.block_count.to_bytes(3, "big")          # blocks allocated
        struct.pack_into(">H", h, 0x395, 0)                            # blocks not allocated
        struct.pack_into("<I", h, 0x3A0, self.part_count)              # little-endian, as iso2god writes it
        total = last_part_size + (self.part_count - 1) * BLOCK * PART_FILE_BLOCKS
        struct.pack_into(">I", h, 0x3A4, total // 0x100)
        struct.pack_into(">I", h, 0x344, GOD_TYPE)
        h[0x37D:0x37D + 20] = hashlib.sha1(first_master).digest()
        if game_title:
            name = game_title.encode("utf-16-be") + b"\0\0"
            h[0x411:0x411 + len(name)] = name
            h[0x1691:0x1691 + len(name)] = name
        h[0x35B] = h[0x35F] = h[0x391] = 0
        h[0x32C:0x32C + 20] = hashlib.sha1(bytes(h[0x344:0x344 + 0xACBC])).digest()
        return bytes(h)


def _pad(data):
    return data + b"\0" * (BLOCK - len(data))


def _hash_block(blocks):
    return _pad(b"".join(hashlib.sha1(block).digest() for block in blocks))


def build(plan, send_part, send_header, game_title=None, progress=None):
    """Makes the package from the last part back to the first.

    send_part(index, chunks) stores one Data#### file from an iterator of bytes and returns its size;
    send_header(data) stores the header file. progress(parts_done, part_count) after each part.
    """
    next_master, first_master, last_size = None, None, 0
    with netiso_iso.open_image(plan.iso_path) as f:
        for done, part in enumerate(reversed(range(plan.part_count)), 1):
            master, groups = plan.part_hashes(f, part, next_master)
            size = send_part(part, plan.part_stream(f, part, master, groups))
            if part == plan.part_count - 1:
                last_size = size
            next_master = first_master = master
            if progress:
                progress(done, plan.part_count)
    send_header(plan.header(first_master, last_size, game_title))


def write_local(iso_path, destination, game_title=None):
    """The package on the PC (what iso2god writes); used by the tests and to check a conversion."""
    plan = Plan(iso_path)
    folder = os.path.join(destination, "%08X" % plan.title_id, "%08X" % GOD_TYPE)
    data_folder = os.path.join(folder, plan.media_name() + ".data")
    os.makedirs(data_folder, exist_ok=True)

    def send_part(index, chunks):
        size = 0
        with open(os.path.join(data_folder, "Data%04d" % index), "wb") as out:
            for chunk in chunks:
                out.write(chunk)
                size += len(chunk)
        return size

    def send_header(data):
        with open(os.path.join(folder, plan.media_name()), "wb") as out:
            out.write(data)

    build(plan, send_part, send_header, game_title)
    return os.path.join(folder, plan.media_name())


class _ChunkReader:
    """A file-like view of an iterator of bytes for ftplib's storbinary, keeping the CRC-32 and size."""

    def __init__(self, chunks):
        self.chunks, self.buffer, self.crc, self.size = iter(chunks), b"", 0, 0

    def read(self, count=-1):
        while (count < 0 or len(self.buffer) < count):
            chunk = next(self.chunks, None)
            if chunk is None:
                break
            self.buffer += chunk
        data, self.buffer = (self.buffer, b"") if count < 0 else (self.buffer[:count], self.buffer[count:])
        self.crc = zlib.crc32(data, self.crc)
        self.size += len(data)
        return data


def install_over_ftp(ftp, iso_path, games_folder, name, game_title=None, progress=None, log=print):
    """Sends the package of an image to the console over Aurora's FTP, each part checked with XCRC.

    Returns the FTP path of the header file. A part whose CRC does not match raises GodWriteError: nothing is
    deleted on the console, the next try overwrites it.
    """
    import netiso_content  # imports netiso_console, loaded here like elsewhere
    plan = Plan(iso_path)
    folder = plan.folder(games_folder, name)
    data_folder = folder + "/" + plan.media_name() + ".data"
    netiso_content._ensure_dirs(ftp, data_folder)
    log("%s: %d part(s), %d MB" % (os.path.basename(iso_path), plan.part_count, plan.block_count * BLOCK >> 20))

    def send_part(index, chunks):
        path = "%s/Data%04d" % (data_folder, index)
        reader = _ChunkReader(chunks)
        ftp.storbinary("STOR " + path, reader, blocksize=CHUNK)
        remote = netiso_content.remote_crc32(ftp, path)
        if remote is not None and remote != reader.crc & 0xFFFFFFFF:
            raise GodWriteError("CRC mismatch on %s" % path)
        return reader.size

    def send_header(data):
        ftp.storbinary("STOR %s/%s" % (folder, plan.media_name()), _ChunkReader([data]))

    build(plan, send_part, send_header, game_title, progress)
    return "%s/%s" % (folder, plan.media_name())
