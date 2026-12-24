"""Reads game identifiers from Xbox 360 ISO images and builds Aurora tiles."""

import copy
import hashlib
import json
import os
import re
import struct

import netiso_god
import netiso_stfs
import netiso_xdvdfs
from netiso_i18n import tr

SECTOR = 2048
XDVDFS_MAGIC = b"MICROSOFT*XBOX*MEDIA"
# Offset of the game partition inside the image, by disc layout.
PARTITION_OFFSETS = (0x2080000, 0xFD90000, 0x18300000, 0)  # XGD3, XGD2, XGD1, raw XISO
XEX_EXECUTION_INFO = 0x00040006
# Offsets inside the XEX security info block.
XEX_HEADER_HASH = 0x164
XEX_HASHED_TAIL = 0x17C
FATX_NAME_MAX = 42
# Title ID shared by install and add-on discs that are not games of their own.
GENERIC_DISC_TITLE = 0xFFED2000


class IsoError(Exception):
    pass


# What a disc is for, read from its file name (Redump-style tags) and Title ID.
# Watch_Dogs: "(Disc 1) (Installation Disc)" then "(Disc 2) (Game Disc)";
# Resident Evil 6: "(Disc 2) (Voice Over Pack)" with the generic Title ID.
GAME_DISC_TAG = re.compile(r"game disc|\(game\)|play disc", re.IGNORECASE)
INSTALL_DISC_TAG = re.compile(r"install", re.IGNORECASE)
EXTRA_DISC_TAG = re.compile(r"voice|language|lang\.? pack|hd content|texture|add-?on|content disc|bonus",
                            re.IGNORECASE)


def disc_role(path, title_id):
    """"game", "install" (installs data to the hard disk) or "extra" (voices, textures...)."""
    name = os.path.basename(path)
    if GAME_DISC_TAG.search(name):
        return "game"
    if title_id == GENERIC_DISC_TITLE:
        return "extra"
    if INSTALL_DISC_TAG.search(name):
        return "install"
    if EXTRA_DISC_TAG.search(name):
        return "extra"
    return "game"


class Game:
    """One disc on the PC: an ISO file, a folder of extracted game files or a Games on Demand package."""

    def __init__(self, path, name, title_id, media_id, disc, discs, size=None):
        self.path = path
        self.is_folder = os.path.isdir(path)
        self.is_god = netiso_god.is_package(path)
        self.is_xbla = not self.is_folder and not self.is_god and netiso_stfs.is_xbla(path)
        self.name = name  # readable game title, without region, language or disc tags
        self.title_id = title_id
        self.media_id = media_id
        self.disc = disc
        self.discs = discs
        self.size = os.path.getsize(path) if size is None else size
        self.set_id = title_id  # discs with the same set_id belong to one game
        # What the console reports for this disc once installed; disc numbers
        # may be corrected below, this stays as read from the disc.
        self.console_key = (title_id, disc)
        self.role = disc_role(path, title_id)

    def open(self):
        """Returns the disc image the console will read: .size, .read(offset, length), .close()."""
        if self.is_folder:
            try:
                return netiso_xdvdfs.VirtualDisc(self.path)
            except netiso_xdvdfs.DiscError as error:
                raise IsoError(str(error))
        if self.is_xbla:
            try:
                return netiso_stfs.XblaDisc(self.path)
            except (netiso_stfs.StfsError, netiso_xdvdfs.DiscError, OSError) as error:
                raise IsoError(str(error))
        if self.is_god:
            try:
                return netiso_god.GodDisc(self.path)
            except netiso_god.GodError as error:
                raise IsoError(str(error))
        source = netiso_xdvdfs.IsoFile(self.path)
        try:
            source.descriptor_offset = find_partition(source._file) + 32 * SECTOR
        except (IsoError, OSError):
            pass
        return source


class Tile:
    """One entry in Aurora: a game, with every disc of it found on the PC."""

    def __init__(self, name, games):
        self.name = name  # tile folder name, also the name the server lists
        self.games = sorted(games, key=lambda game: game.disc)
        # Disc served when the tile is launched: the first one you play, not an
        # installation or voice disc (those stay one trigger pull away).
        playable = [game for game in self.games if game.role == "game"] or self.games
        self.active = playable[0].disc

    @property
    def title_id(self):
        return self.games[0].title_id

    @property
    def media_id(self):
        return self.games[0].media_id

    @property
    def multi_disc(self):
        return len(self.games) > 1

    def game(self):
        """The disc currently selected for this tile."""
        for game in self.games:
            if game.disc == self.active:
                return game
        return self.games[0]

    def step_disc(self, step):
        """Selects the following (1) or previous (-1) disc, wrapping around; returns its number."""
        numbers = [game.disc for game in self.games]
        self.active = numbers[(numbers.index(self.game().disc) + step) % len(numbers)]
        return self.active

    def next_disc(self):
        return self.step_disc(1)


def find_partition(f):
    for offset in PARTITION_OFFSETS:
        f.seek(offset + 32 * SECTOR)
        if f.read(len(XDVDFS_MAGIC)) == XDVDFS_MAGIC:
            return offset
    raise IsoError(tr("no_partition"))


def find_root_file(f, partition, wanted):
    """Returns (sector, size) of a file in the root directory of the partition."""
    f.seek(partition + 32 * SECTOR + len(XDVDFS_MAGIC))
    root_sector, root_size = struct.unpack("<II", f.read(8))
    f.seek(partition + root_sector * SECTOR)
    table = f.read(root_size)
    wanted = wanted.lower()
    pending = [0]
    seen = set()
    while pending:
        pos = pending.pop()
        if pos in seen or pos + 14 > len(table):
            continue
        seen.add(pos)
        left, right, sector, size, _attr, name_len = struct.unpack_from("<HHIIBB", table, pos)
        if left == 0xFFFF and right == 0xFFFF:
            continue
        name = table[pos + 14:pos + 14 + name_len].decode("ascii", "replace")
        if name.lower() == wanted:
            return sector, size
        # The directory is a binary tree; child offsets are in 4-byte units.
        for child in (left, right):
            if child not in (0, 0xFFFF):
                pending.append(child * 4)
    raise IsoError(tr("file_missing", name=wanted))


ATTR_DIRECTORY = 0x10


def walk_iso(f, partition):
    """Yields (path, sector, size, is_dir) for every entry of the disc, folders before
    their content. path uses "/" and is relative to the disc root."""
    f.seek(partition + 32 * SECTOR + len(XDVDFS_MAGIC))
    root_sector, root_size = struct.unpack("<II", f.read(8))
    pending = [("", root_sector, root_size)]
    visited = set()
    while pending:
        prefix, table_sector, table_size = pending.pop()
        if table_sector in visited or table_size == 0:
            continue
        visited.add(table_sector)
        f.seek(partition + table_sector * SECTOR)
        table = f.read(table_size)
        if len(table) < table_size:
            raise IsoError(tr("iso_truncated"))
        nodes, seen = [0], set()
        while nodes:
            pos = nodes.pop()
            if pos in seen or pos + 14 > len(table):
                continue
            seen.add(pos)
            left, right, sector, size, attr, name_len = struct.unpack_from("<HHIIBB", table, pos)
            if left == 0xFFFF and right == 0xFFFF:
                continue
            name = table[pos + 14:pos + 14 + name_len].decode("ascii", "replace")
            path = prefix + name
            is_dir = bool(attr & ATTR_DIRECTORY)
            yield path, sector, size, is_dir
            if is_dir:
                pending.append((path + "/", sector, size))
            for child in (left, right):
                if child not in (0, 0xFFFF):
                    nodes.append(child * 4)


# ISOs already found whole, by path: (size, modification time). Walking a disc's
# directories costs about 0.4 s per ISO on a cold hard disk, so it is done once
# per file version. The app loads and saves it (CHECKED_PATH).
CHECKED_PATH = None
_checked = {}


def load_checked():
    global _checked
    try:
        with open(CHECKED_PATH, encoding="utf-8") as f:
            _checked = {k: tuple(v) for k, v in json.load(f).items()}
    except (OSError, ValueError, TypeError):
        _checked = {}


def save_checked():
    if not CHECKED_PATH:
        return
    try:
        with open(CHECKED_PATH, "w", encoding="utf-8") as f:
            json.dump(_checked, f)
    except OSError:
        pass


def open_image(path):
    """The disc image of an ISO or of a Games on Demand package, as an open file."""
    if netiso_god.is_package(path):
        try:
            return netiso_god.ImageFile(path)
        except netiso_god.GodError as error:
            raise IsoError(str(error))
    return open(path, "rb")


def image_size(path):
    if netiso_god.is_package(path):
        with open_image(path) as f:
            return f.size
    return os.path.getsize(path)


def _checked_as(path):
    return os.path.normcase(os.path.abspath(path)), (image_size(path), os.stat(path).st_mtime)


def _is_checked(path):
    try:
        key, version = _checked_as(path)
    except (IsoError, OSError):
        return False
    return _checked.get(key) == version


def check_iso(path):
    """Raises IsoError when the image is cut short: some file lies beyond its end.

    A partial download or an interrupted copy otherwise only shows up as a game
    that freezes or crashes on the console.
    """
    if _is_checked(path):
        return
    key, version = _checked_as(path)
    with open_image(path) as f:
        partition = find_partition(f)
        end = 0
        for _path, sector, length, is_dir in walk_iso(f, partition):
            end = max(end, partition + sector * SECTOR + length)
    if end > version[0]:
        raise IsoError(tr("iso_truncated"))
    _checked[key] = version


def extract_iso(iso_path, destination, progress=None, chunk=4 * 1024 * 1024):
    """Writes every file of the disc under destination (a game folder that runs as is).

    progress(done_bytes, total_bytes) is called as data is written. Returns the
    number of files written.
    """
    with open_image(iso_path) as f:
        partition = find_partition(f)
        entries = list(walk_iso(f, partition))
        total = sum(length for _p, _s, length, is_dir in entries if not is_dir)
        done = files = 0
        os.makedirs(destination, exist_ok=True)
        for rel, sector, length, is_dir in entries:
            target = os.path.join(destination, *rel.split("/"))
            if is_dir:
                os.makedirs(target, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(target), exist_ok=True)
            f.seek(partition + sector * SECTOR)
            left = length
            with open(target, "wb") as out:
                while left:
                    data = f.read(min(chunk, left))
                    if not data:
                        raise IsoError(tr("iso_truncated"))
                    out.write(data)
                    left -= len(data)
                    done += len(data)
                    if progress:
                        progress(done, total)
            files += 1
    return files


def xex_execution_info_offset(header):
    if header[:4] != b"XEX2":
        raise IsoError(tr("not_xex2"))
    count = struct.unpack_from(">I", header, 0x14)[0]
    for i in range(count):
        key, value = struct.unpack_from(">II", header, 0x18 + i * 8)
        if key == XEX_EXECUTION_INFO:
            return value
    raise IsoError(tr("no_exec_info"))


def read_iso_ids(path):
    """Returns (title_id, media_id, disc, discs) read from default.xex inside the ISO."""
    with open_image(path) as f:
        partition = find_partition(f)
        sector, size = find_root_file(f, partition, "default.xex")
        f.seek(partition + sector * SECTOR)
        header = f.read(min(size, 0x10000))
    offset = xex_execution_info_offset(header)
    media_id, _version, _base, title_id, _platform, _exe_type, disc, discs = struct.unpack_from(
        ">IIIIBBBB", header, offset)
    return title_id, media_id, disc, discs


def read_xbla_ids(path):
    """Returns (title_id, media_id, disc, discs) of an XBLA package; its xex says disc 0 of 0."""
    try:
        disc = netiso_stfs.XblaDisc(path)
    except (netiso_stfs.StfsError, netiso_xdvdfs.DiscError) as error:
        raise IsoError(str(error))
    try:
        header = disc.xex_header()
    except netiso_stfs.StfsError as error:
        raise IsoError(str(error))
    finally:
        disc.close()
    media_id, _version, _base, title_id, _platform, _exe_type, number, count = struct.unpack_from(
        ">IIIIBBBB", header, xex_execution_info_offset(header))
    return title_id, media_id, max(number, 1), max(count, 1)


def read_folder_ids(folder):
    """Returns (title_id, media_id, disc, discs) of a folder of extracted game files."""
    xex = _game_xex(folder)
    if xex is None:
        raise IsoError(tr("file_missing", name="default.xex"))
    with open(xex, "rb") as f:
        header = f.read(0x10000)
    offset = xex_execution_info_offset(header)
    media_id, _version, _base, title_id, _platform, _exe_type, disc, discs = struct.unpack_from(
        ">IIIIBBBB", header, offset)
    return title_id, media_id, disc, discs


def xex_header_hash(data):
    """SHA-1 the kernel expects in the XEX security info for these headers.

    It covers the headers after the hash field's block (from the allowed
    media types to the start of the image), then the start of the file up to
    the RSA signature.
    """
    data_offset, _reserved, security = struct.unpack_from(">III", data, 8)
    covered = bytes(data[security + XEX_HASHED_TAIL:data_offset]) + bytes(data[:security + 8])
    return hashlib.sha1(covered).digest()


def stamp_stub(stub, game):
    """Returns a copy of the launcher stub carrying the game's Title ID and Media ID."""
    data = bytearray(stub)
    security = struct.unpack_from(">I", data, 0x10)[0]
    hash_at = security + XEX_HEADER_HASH
    if xex_header_hash(data) != bytes(data[hash_at:hash_at + 20]):
        raise IsoError(tr("bad_stub"))
    offset = xex_execution_info_offset(data)
    struct.pack_into(">I", data, offset, game.media_id)
    struct.pack_into(">I", data, offset + 12, game.title_id)
    # The IDs sit in the hashed part of the headers: without a fresh hash the
    # console refuses to load the file.
    data[hash_at:hash_at + 20] = xex_header_hash(data)
    return bytes(data)


DISC_TAG = re.compile(r"\s*[(\[][^)\]]*dis[ck][^)\]]*[)\]]", re.I)


def clean_title(iso_path):
    """Game title from an ISO file name, without the (region) and (languages) tags.

    Tags that mention a disc, such as (Disc 2) or (Add-On Content Disc), are
    kept: they tell apart discs that are separate entries in Aurora.
    """
    stem = os.path.basename(iso_path.rstrip("\\/"))
    if netiso_god.is_package(iso_path):
        # the file name is a hash: the header's name, else the Title ID folder above 00007000
        stem = netiso_god.title(iso_path) or os.path.basename(os.path.dirname(os.path.dirname(iso_path))) or stem
    elif netiso_stfs.is_xbla(iso_path):
        stem = netiso_stfs.title(iso_path) or os.path.basename(os.path.dirname(os.path.dirname(iso_path))) or stem
    elif not os.path.isdir(iso_path):
        stem = os.path.splitext(stem)[0]
    kept = lambda match: match.group(0) if DISC_TAG.fullmatch(match.group(0)) else " "
    title = re.sub(r"\s*(\([^)]*\)|\[[^\]]*\])", kept, stem)
    title = re.sub(r"\s+", " ", title).strip(" -_.")
    return title or stem


def tile_name(title, taken):
    """Folder name for a tile: FATX-safe, at most 42 characters, unique."""
    name = re.sub(r"[^A-Za-z0-9 !#$%&'()\-.@\[\]^_`{}~]", "_", title).strip(" .")
    name = name[:FATX_NAME_MAX].rstrip(" .") or "game"
    base, n = name, 2
    while name.lower() in taken:
        suffix = " (%d)" % n  # brackets, so a second copy does not read like a sequel
        name = base[:FATX_NAME_MAX - len(suffix)] + suffix
        n += 1
    taken.add(name.lower())
    return name


DISC_NUMBER = re.compile(r"dis[ck]\s*(\d+)", re.I)


def number_discs_from_names(games):
    """Recognises multi-disc sets whose discs do not say so themselves.

    Some games ship several discs that each claim to be "disc 1 of 1". When
    ISOs share a Title ID, all make that claim, and their file names carry
    different disc numbers, those numbers are trusted instead.
    """
    by_title = {}
    for game in games:
        # ISOs and folders are numbered apart: a set may exist in both forms.
        by_title.setdefault((game.title_id, game.is_folder), []).append(game)
    for group in by_title.values():
        if len(group) < 2 or any(game.discs > 1 for game in group):
            continue
        numbers = [DISC_NUMBER.search(game.name) for game in group]
        if not all(numbers):
            continue
        numbers = [int(match.group(1)) for match in numbers]
        if len(set(numbers)) != len(numbers):
            continue
        for game, number in zip(group, numbers):
            game.disc, game.discs = number, max(numbers)
    attach_generic_discs(games)


def _base_title(name):
    return DISC_TAG.sub("", name).strip().lower()


def attach_generic_discs(games):
    """Joins a numbered install disc to the game it belongs to.

    Such a disc carries a generic Title ID instead of the game's, so nothing
    but its file name links it to the game. It is attached when exactly one
    game has a matching title and a different disc number.
    """
    for extra in games:
        number = DISC_NUMBER.search(extra.name)
        if extra.title_id != GENERIC_DISC_TITLE or not number:
            continue
        base = _base_title(extra.name)
        matches = []
        for game in games:
            other = DISC_NUMBER.search(game.name)
            other_base = _base_title(game.name)
            if (game.title_id != GENERIC_DISC_TITLE and other and base
                    and other.group(1) != number.group(1)
                    and (other_base.startswith(base) or base.startswith(other_base))):
                matches.append(game)
        if len({game.set_id for game in matches}) != 1:
            continue
        extra.set_id = matches[0].set_id
        for game in matches + [extra]:
            game.disc = int(DISC_NUMBER.search(game.name).group(1))
        count = max(game.disc for game in matches + [extra])
        for game in matches + [extra]:
            game.discs = max(game.discs, count)


def drop_identical_copies(games):
    """Keeps one copy of each disc when the PC holds the very same disc twice.

    Two copies are the same disc when Title ID, Media ID and disc number all
    match, typically an ISO and the folder it was extracted to. The ISO is
    kept. Different editions of a game have different Media IDs and both stay.
    """
    kept = {}
    for game in sorted(games, key=lambda game: game.is_folder):
        kept.setdefault((game.title_id, game.media_id, game.console_key[1]), game)
    chosen = set(map(id, kept.values()))
    return [game for game in games if id(game) in chosen]


def build_tiles(games, group_discs=True):
    """Turns the ISOs into tiles.

    With group_discs, the discs of a multi-disc game share a single tile; a
    second copy of a disc already seen (another region, a duplicate file) gets
    a tile of its own. Without it, every ISO is a tile, as in a plain list.
    """
    games = drop_identical_copies(games)
    if group_discs:
        number_discs_from_names(games)
    groups, order = {}, []
    for game in games:
        grouped = group_discs and game.discs > 1
        key = (game.set_id, game.is_folder) if grouped else (game.set_id, id(game))
        if key in groups and any(other.disc == game.disc for other in groups[key]):
            key = (game.set_id, id(game))
        if key not in groups:
            groups[key] = []
            order.append(key)
        groups[key].append(game)
    taken = set()
    tiles = [Tile(None, groups[key]) for key in order]
    tiles.sort(key=lambda tile: tile.games[0].name.lower())
    for tile in tiles:
        title = tile.games[0].name
        if tile.multi_disc:
            # One tile stands for every disc: its name must not single one out.
            title = DISC_TAG.sub("", title).strip() or title
            title = re.sub(r"[\s\-_]*dis[ck]\s*\d+\s*$", "", title, flags=re.I).strip() or title
        tile.name = tile_name(title, taken)
    return tiles


def _game_xex(folder):
    """Path of the default.xex that makes a folder a game folder, or None."""
    try:
        for name in os.listdir(folder):
            if name.lower() == "default.xex" and os.path.isfile(os.path.join(folder, name)):
                return os.path.join(folder, name)
    except OSError:
        pass
    return None


def find_isos(folders, recursive):
    """Returns the games found: ISO files, and folders that hold a default.xex.

    A game folder is taken as a whole: what lies inside it is not searched.
    """
    found = []

    def look(folder, deeper):
        try:
            names = os.listdir(folder)
        except OSError:
            return
        for name in names:
            path = os.path.join(folder, name)
            if os.path.isdir(path):
                if name.lower().endswith(".data") and netiso_god.is_package(path[:-5]):
                    continue   # the data of a package, found through its header file
                if _game_xex(path):
                    found.append(path)
                elif deeper:
                    look(path, True)
                else:
                    # a Title ID folder as the console lays it out (<TitleID>/00007000/<package>), searched even when not recursive
                    for kind in ("00007000", "00004000", "000D0000"):
                        if os.path.isdir(os.path.join(path, kind)):
                            look(os.path.join(path, kind), False)
            elif name.lower().endswith(".iso") or netiso_god.is_package(path) or netiso_stfs.is_xbla(path):
                found.append(path)

    for folder in folders:
        if os.path.isdir(folder):
            look(folder, recursive)
    unique = {os.path.normcase(os.path.abspath(p)): p for p in found}
    return sorted(unique.values(), key=lambda p: os.path.basename(p).lower())


def folder_size(folder):
    """Returns (bytes, files) of everything under a folder."""
    total = count = 0
    for root, _dirs, files in os.walk(folder):
        for name in files:
            try:
                total += os.path.getsize(os.path.join(root, name))
                count += 1
            except OSError:
                pass
    return total, count


def snapshot(folders, recursive):
    """Returns what is on disk for every game, to notice additions, removals and copies in progress.

    The value is the size of an ISO, or the (bytes, files) of a game folder.
    """
    result = {}
    for path in find_isos(folders, recursive):
        try:
            if netiso_god.is_package(path):
                result[path] = folder_size(path + ".data")   # a copy in progress grows there, not in the header file
            else:
                result[path] = folder_size(path) if os.path.isdir(path) else os.path.getsize(path)
        except OSError:
            pass
    return result


def is_being_written(path):
    """True while another program (a copy, a download) still holds the file open for writing."""
    if os.path.isdir(path):
        return False  # a folder still being copied is caught by its size changing
    if not os.access(path, os.W_OK):
        return False  # read-only file: nothing is writing to it
    try:
        with open(path, "r+b"):
            return False
    except OSError:
        return True


def scan(folders, recursive, group_discs=True, early=None):
    """Returns (tiles, errors) for every ISO in the folders; errors are (path, message).

    early(tiles) is called before the ISOs never checked are walked, which takes 40 s for a library of 170 games.
    """
    games, errors, images = [], [], []
    for path in find_isos(folders, recursive):
        try:
            if os.path.isdir(path):
                title_id, media_id, disc, discs = read_folder_ids(path)
                size = folder_size(path)[0]
            elif netiso_stfs.is_xbla(path):
                title_id, media_id, disc, discs = read_xbla_ids(path)
                size = None
            else:
                title_id, media_id, disc, discs = read_iso_ids(path)
                if netiso_god.is_package(path):
                    # completeness is checked against the package's own header when it is opened: the ISO file walk
                    # rejects some complete repacks (a FIFA 17 one has a directory larger than its offsets can address)
                    size = image_size(path)
                else:
                    images.append(path)
                    size = None
            games.append(Game(path, clean_title(path), title_id, media_id, disc, discs, size))
        except (IsoError, OSError, struct.error) as error:
            errors.append((path, str(error)))
    unchecked = [path for path in images if not _is_checked(path)]
    if early and unchecked:
        early(build_tiles([copy.copy(game) for game in games], group_discs))   # build_tiles renumbers the discs
    broken = set()
    for path in unchecked:
        try:
            check_iso(path)
            save_checked()        # each time: closing the app halfway keeps what is done
        except (IsoError, OSError, struct.error) as error:
            errors.append((path, str(error)))
            broken.add(path)
    games = [game for game in games if game.path not in broken]
    return build_tiles(games, group_discs), errors


def library_data(tiles):
    """The tiles as plain data: what remember() writes, and what tells two readings apart."""
    return [[tile.name, [dict(vars(game), console_key=list(game.console_key)) for game in tile.games]] for tile in tiles]


def remember(path, made_with, tiles):
    """Keeps the library on the PC's system disk, to show it at the next start before the game disks are read."""
    try:
        with open(path + ".part", "w", encoding="utf-8") as f:
            json.dump([made_with, library_data(tiles)], f)
        os.replace(path + ".part", path)
    except OSError:
        pass


def recall(path, made_with):
    """The tiles remember() kept, [] when there are none or when they were made with other folders or settings."""
    try:
        with open(path, encoding="utf-8") as f:
            kept, tiles = json.load(f)
        if kept != made_with:
            return []
        result = []
        for name, games in tiles:
            discs = []
            for values in games:
                game = Game.__new__(Game)          # not Game(): it reads the disk, which may be asleep
                game.__dict__.update(values, console_key=tuple(values["console_key"]))
                discs.append(game)
            result.append(Tile(name, discs))
        return result
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError):
        return []


FAST_REQUEST_SIZE = 0x7800  # bytes per read request asked of the plugin; 0 keeps its own 0x1000


def tile_files(stub, tile, message="", request_size=0):
    """Returns the files of a tile as {filename: bytes}.

    netiso.cfg holds the tile name on its first line, on the second the text
    the launcher shows on the console when the PC cannot be reached, on the
    third the number of discs of the game, and on the fourth the size of the
    read requests the plugin should use (0 leaves the plugin as it is).
    """
    config = b"\r\n".join((tile.name.encode("ascii"), message.encode("utf-8"),
                            str(len(tile.games)).encode("ascii"),
                            str(request_size).encode("ascii"), b""))
    return {"default.xex": stamp_stub(stub, tile), "netiso.cfg": config}
