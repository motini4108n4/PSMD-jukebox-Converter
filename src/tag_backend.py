"""Metadata writer adapted from the reviewed USUM Mutagen implementation."""
from threading import Event
ID3_FRAME_MAP = [("title","TIT2"),("artist","TPE1"),("album","TALB"),("albumartist","TPE2"),("track","TRCK"),("disc","TPOS"),("composer","TCOM"),("genre","TCON"),("year","TDRC")]
class FFmpegError(RuntimeError):
    pass

def _apply_id3(tag_obj, tags, cover_bytes, cover_mime):
    """Write text frames + cover art into an ID3 tag object.

    Used both for MP3 (fresh ID3v2 tag) and for ID3-wrapped containers such as
    WAV/AIFF, where mutagen returns an ID3FileType whose tags are ID3 frames —
    assigning plain lists to those would raise TypeError.
    """
    from mutagen.id3 import (APIC, COMM, TALB, TCOM, TCON, TDRC, TIT2, TPE1,
                             TPE2, TPOS, TRCK)
    classes = {"TIT2": TIT2, "TPE1": TPE1, "TALB": TALB, "TPE2": TPE2,
               "TRCK": TRCK, "TPOS": TPOS, "TCOM": TCOM, "TCON": TCON,
               "TDRC": TDRC}
    # NOTE: mutagen 1.48 exposes FrameID as a class-level property object;
    # always use literal frame-ID strings as keys (ID3.add() keys frames
    # via FrameID, which silently drops them when saving).
    for key, frame_id in ID3_FRAME_MAP:
        if key in tags and not tags[key]:
            tag_obj.delall(frame_id)
        elif tags.get(key):
            tag_obj[frame_id] = classes[frame_id](encoding=3, text=[tags[key]])
    if tags.get("comment"):
        tag_obj["COMM"] = COMM(encoding=3, lang="eng", desc="",
                               text=[tags["comment"]])
    if cover_bytes:
        tag_obj["APIC"] = APIC(3, cover_mime, 3, "", cover_bytes)

def tag_file(path, tags, cover_bytes=None, cover_mime="image/png"):
    """Apply metadata tags + cover to flac/m4a/mp3 using mutagen.
    tags keys: title, artist, album, albumartist, track, disc, composer,
    genre, year, comment."""
    from mutagen import File
    from mutagen.flac import Picture
    from mutagen.mp3 import MP3
    from mutagen.mp4 import MP4, MP4Cover

    f = File(path)
    if f is None:
        raise FFmpegError("mutagen cannot open tagged file")

    if isinstance(f, MP3):                         # MP3: fresh ID3v2 tag
        from mutagen.id3 import ID3
        id3 = ID3()
        _apply_id3(id3, tags, cover_bytes, cover_mime)
        id3.save(path)
        return

    if isinstance(f, MP4):                          # M4A / MP4 container
        for key, atom in [("title", "\xa9nam"), ("artist", "\xa9ART"),
                          ("album", "\xa9alb"), ("albumartist", "aART"),
                          ("composer", "\xa9wrt"), ("genre", "\xa9gen"),
                          ("year", "\xa9day"), ("comment", "\xa9cmt")]:
            if key in tags and not tags[key]:
                f.pop(atom, None)
            elif tags.get(key):
                f[atom] = [tags[key]]
        if tags.get("track"):
            num, _sep, total = tags["track"].partition("/")
            f["trkn"] = [(int(num), int(total) if total else 0)]
        if tags.get("disc"):
            num, _sep, total = tags["disc"].partition("/")
            f["disk"] = [(int(num), int(total) if total else 0)]
        if cover_bytes:
            imageformat = (MP4Cover.FORMAT_PNG if cover_mime == "image/png"
                           else MP4Cover.FORMAT_JPEG)
            f["covr"] = [MP4Cover(cover_bytes, imageformat=imageformat)]
        f.save()
        return

    from mutagen.id3 import ID3FileType
    if isinstance(f, ID3FileType):        # AIFF etc.: ID3v2 in own container
        if f.tags is None:
            f.add_tags()                  # container-specific ID3 subclass
        _apply_id3(f.tags, tags, cover_bytes, cover_mime)
        f.save()
        return

    try:
        from mutagen.wave import WAVE     # mutagen >= 1.33
    except ImportError:
        WAVE = None
    if WAVE is not None and isinstance(f, WAVE):   # WAV: ID3v2 in RIFF 'id3'
        if f.tags is None:
            f.add_tags()                  # _WaveID3 -> writes the RIFF chunk
        _apply_id3(f.tags, tags, cover_bytes, cover_mime)
        f.save()
        return

    if hasattr(f, "add_picture") and cover_bytes:   # FLAC
        pic = Picture()
        pic.data = cover_bytes
        pic.mime = cover_mime
        pic.type = 3
        f.add_picture(pic)
    tags = dict(tags)
    # Vorbis comments use DATE for the release year. ID3 and MP4 are handled above.
    if tags.get("year"):
        tags["date"] = tags.pop("year")
    if tags.get("track"):
        num, _, total = tags.pop("track").partition("/")
        tags["tracknumber"] = num
        if total:
            tags["tracktotal"] = total
    for key, value in tags.items():
        if key in ("artist", "album", "albumartist", "composer") and not value:
            f.pop(key, None)
        elif value:
            f[key] = [value]
    f.save()

def write_tags(path, tags, cover_bytes=None, cover_mime="image/png", stop=None):
    if stop and stop.is_set():
        raise InterruptedError("stopped by user")
    tag_file(path, tags, cover_bytes, cover_mime)
    if stop and stop.is_set():
        raise InterruptedError("stopped by user")
