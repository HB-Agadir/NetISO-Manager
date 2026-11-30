"""Empty the console's clip folder, with every safety on. This is the only place where the Manager deletes anything on the console.

What it can touch: files named *.n360 directly inside the clip folder (Hdd:\\NetISO\\Clips over xbdm, /Hdd1/NetISO/Clips over FTP),
and the sound file (*.n360a) of a clip it deletes. No other folder, no sub-folder, no other extension, no name with a path
separator or a leading dot: the name is checked again at the moment of each delete, whatever the caller passes.
A clip is "on the PC" when it was converted here from a download of the console's exact size (netiso_clip keeps that list) and
its video (MP4 or AVI) is still there; for clips converted by an older version, when the downloaded .n360 of that size sits next
to its AVI. Only those are deleted by default.
The list is shown to the user first; nothing is deleted without the user's confirmation (done by the caller, not here).
"""

import os
import re
from collections import namedtuple

import netiso_xbdm

CLIPS_FTP = "/Hdd1/NetISO/Clips"
CLIPS_XBDM = "HDD:\\NetISO\\Clips"
NAME = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_. \-]*\.n360$", re.IGNORECASE)
SOUND = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_. \-]*\.n360a$", re.IGNORECASE)

Clip = namedtuple("Clip", "name size on_pc")


class PurgeError(Exception):
    pass


def clip_name_ok(name):
    return bool(NAME.match(name)) and ".." not in name


class FtpTransport:
    kind = "FTP"

    def __init__(self, ftp, remote_dir=CLIPS_FTP):
        self.ftp = ftp
        self.remote_dir = remote_dir

    def list(self):
        """[(name, size, is_dir)] of the clip folder."""
        lines = []
        try:
            self.ftp.cwd(self.remote_dir)
            self.ftp.retrlines("LIST", lines.append)
        except Exception as error:   # ftplib.Error or OSError: the folder is missing or the console went away
            raise PurgeError("cannot list %s: %s" % (self.remote_dir, error))
        entries = []
        for line in lines:
            parts = line.split(None, 8)
            if len(parts) == 9 and parts[0][0] in "-d" and parts[4].isdigit():
                entries.append((parts[8], int(parts[4]), parts[0][0] == "d"))
        return entries

    def delete(self, name):
        self.ftp.cwd(self.remote_dir)
        self.ftp.delete(name)


class XbdmTransport:
    kind = "xbdm"

    def __init__(self, host, folder=CLIPS_XBDM):
        self.host = host
        self.folder = folder

    def list(self):
        try:
            with netiso_xbdm.Xbdm(self.host) as xbdm:
                return xbdm.dirlist(self.folder)
        except netiso_xbdm.XbdmError as error:
            raise PurgeError("cannot list %s: %s" % (self.folder, error))

    def delete(self, name):
        try:
            with netiso_xbdm.Xbdm(self.host) as xbdm:
                xbdm.delete(self.folder + "\\" + name)
        except netiso_xbdm.XbdmError as error:
            raise PurgeError(str(error))


def free_bytes(host):
    """Free space of the console's disk through xbdm, or None."""
    try:
        with netiso_xbdm.Xbdm(host, 4) as xbdm:
            return xbdm.drive_free("HDD:\\")
    except (OSError, netiso_xbdm.XbdmError):
        return None


def recording_now(host):
    """True when the console says it is recording; PurgeError when that cannot be known."""
    import netiso_clip
    try:
        word, _ = netiso_clip.read_state(host)
    except (OSError, netiso_xbdm.XbdmError) as error:
        raise PurgeError("cannot read the recording state (%s)" % error)
    return word == "REC"


def make_plan(entries, local_dir):
    """Clips of the folder listing, with whether each is already on the PC (see the top of this file)."""
    import netiso_clip
    done = netiso_clip.converted(local_dir)
    clips = []
    for name, size, is_dir in entries:
        if is_dir or not clip_name_ok(name):
            continue
        local = os.path.join(local_dir, name)
        stem = os.path.splitext(local)[0]
        video = any(os.path.isfile(stem + ext) and os.path.getsize(stem + ext) > 0 for ext in (".mp4", ".avi"))
        same_size = done.get(name.lower()) == size or (os.path.isfile(local) and os.path.getsize(local) == size)
        clips.append(Clip(name, size, video and same_size))
    return clips


def selection(clips, include_unfetched=False):
    """(to delete, to keep) for the user's choice."""
    chosen = [c for c in clips if c.on_pc or include_unfetched]
    return chosen, [c for c in clips if c not in chosen]


def purge(transport, chosen, log, free_before=None, free_after=lambda: None):
    """Deletes the chosen clips one by one if they still have the size they had when listed. Returns (deleted, skipped, freed bytes)."""
    current = {name: size for name, size, is_dir in transport.list() if not is_dir}
    log_free = lambda value: "free space: %s" % ("%.1f GB" % (value / 1e9) if value is not None else "unknown")
    log(log_free(free_before))
    deleted = skipped = freed = 0
    for clip in chosen:
        if not clip_name_ok(clip.name):
            raise PurgeError("refused, not a clip name: %r" % clip.name)
        if current.get(clip.name) != clip.size:
            log("kept %s: it changed or is gone since the list" % clip.name)
            skipped += 1
            continue
        try:
            transport.delete(clip.name)
        except Exception as error:   # one failure must not stop the others
            log("could not delete %s: %s" % (clip.name, error))
            skipped += 1
            continue
        log("deleted %s (%.1f MB)" % (clip.name, clip.size / 1e6))
        deleted += 1
        freed += clip.size
        # its sound goes with it (never on its own): same name, extension .n360a
        wanted = (os.path.splitext(clip.name)[0] + ".n360a").lower()
        for name, size in current.items():
            if name.lower() == wanted and SOUND.match(name) and ".." not in name:
                try:
                    transport.delete(name)
                    freed += size
                except Exception as error:
                    log("could not delete %s: %s" % (name, error))
    log(log_free(free_after()))
    return deleted, skipped, freed
