"""The download queue. Nothing in here touches the window.

Two background workers share one list: the reader looks up each new link (and
unpacks playlists into one row per video), the downloader saves them in order.
When the reader has nothing to do, it already looks up the row after the one
that is downloading, so there is no waiting in between.
"""
import gc
import glob
import itertools
import os
import re
import shutil
import subprocess
import threading
import time
import unicodedata
from collections import Counter
from dataclasses import dataclass, field, replace
from urllib.parse import urlparse

import yt_dlp
from yt_dlp.postprocessor import EmbedThumbnailPP, FFmpegExtractAudioPP, FFmpegPostProcessor, FFmpegVideoRemuxerPP
from yt_dlp.postprocessor.ffmpeg import FFmpegMergerPP, FFmpegPostProcessorError
from yt_dlp.utils import DownloadCancelled, PagedList, Popen, prepend_extension

from recovery import patiently

MAX_LIST = 500         # most videos taken from a single playlist link
LOOKS = 20             # lookups that are kept for the download, so a site isn't asked twice
LOOK_AGE = 15 * 60     # seconds; the addresses in a lookup stop working after a while (YouTube: hours)
NAME = "%(title,id).150B.%(ext)s"                    # what a saved file is called
WORKING_NAME = "%(title,id).150B [%(id)s].%(ext)s"   # what it is called until it is finished
QUALITIES = ("best", "2160", "1440", "1080", "720", "480", "360", "240", "144")
VIDEO = ("mp4", "mkv", "original", "gif")  # "original" and "audio" are the site's own video and sound, never converted
AUDIO = ("mp3", "m4a", "wav", "audio")
OLD_KINDS = {"video": "original", "webm": "original"}  # what a test build before 1.0 called them in its list of downloads
TYPE_NAMES = {"original": "Original", "audio": "Original", "webm": "WebM", "opus": "Opus"}  # the others are in capitals
SOUNDS = ("320", "256", "192", "128")  # MP3 quality, in kbps
DEFAULT_SOUND = "192"
DEFAULT_QUALITY = "1080"  # playlist folders only mention the quality when it isn't this one
OWN = ("original", "source")  # how the site's own sound is noted inside the file ("source" by a test build before 1.0)
BIG_WAV = ["-rf64", "auto"]   # a WAV of many hours is too big for the usual kind
# What a click may open: only media, never anything that Windows would run.
PLAYABLE = (".mp4", ".mkv", ".webm", ".mov", ".m4v", ".avi", ".flv", ".3gp", ".ts", ".mpg", ".ogv", ".wmv",
            ".gif", ".mp3", ".m4a", ".opus", ".ogg", ".flac", ".wav", ".aac", ".mka", ".wma", ".aiff")
COVERS = ("mp3", "m4a", "opus", "ogg", "flac")  # the song files that can hold a picture
SONG_FILES = (*COVERS, "wav", "aiff", "alac", "mka", "wma")  # what a site may offer that already is a song file
# Downloads happen under working names, so they can never overwrite or delete a file you already have.
TEMP = ".temp-audio"
TEMP_VIDEO = ".temp-video"
WORKING = re.compile(r"(?s).*\.temp-(?:audio|video)")  # everything up to the mark, which ends every working name
RESERVED = r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?"  # names Windows won't accept
UNFINISHED = ("reading", "waiting", "downloading", "processing")
MOVABLE = ("reading", "waiting", "stopped", "failed")  # rows that can still get another turn
KEPT = ("url", "kind", "quality", "folder", "name", "whole", "prefix", "depth", "read", "cover", "start", "end")  # what save_rows() keeps
LONGEST_GIF = 15    # seconds
LATEST = 100 * 3600  # seconds; no time to cut at may be later than this
MAX_ROWS = 5000  # most rows taken back from a file

BOT = "The site wants proof that you're not a bot, so it refused this one. Wait a few hours, then try again."
TOO_MUCH = "The site got too many requests from here and wants a break. Wait an hour or two, then try again."
BLOCKED = {BOT: 6, TOO_MUCH: 3}  # after so many in a row, the app leaves that site alone
SECOND_TRY = 20  # seconds before a refused video is tried once more. YouTube often refuses one and gives the next.
UNKNOWN = "Something went wrong that the app doesn't know. Update the app, then try again."
FULL = "The drive is full. Make some room and try again, or pick another folder and paste the link again."
NO_PICTURE = "This has only sound, so it can't be a GIF. Pick an audio type."
NO_FFMPEG = "FFmpeg is missing, and the app can't work without it. Close the app, run setup.command again, then open it."
# Problems on this PC: asking the site again wouldn't help.
OUR_SIDE = r"postprocessing|errno 28|winerror 112|no space left|ffmpeg (is )?not|errno 13|winerror 5\b|unable to create directory|live right now"
# What people really run into, and what they can do about it. The first match counts.
# (A row keeps its folder, so another folder only helps when the link is pasted again.)
REASONS = (
    (r"blocked from accessing this post", "TikTok doesn't show this video. It is private or removed, or not meant for your country. Check it in your browser."),
    (r"not a bot|captcha", BOT),
    (r"error 429|too many requests|rate.?limit", TOO_MUCH),
    (r"got error: http error 4(04|10)\b.*giving up|write to closed file", "The site didn't hand over every piece of this video, so it wasn't saved. Try again later."),
    (r"client challenge|when using impersonate target", "The site doesn't let apps in right now. Update the app and try again, or look for another upload of it."),
    (r"errno 28|winerror 112|no space left|not enough space", FULL),
    (r"(ffmpeg|ffprobe) (is )?not (found|installed)", NO_FFMPEG),
    (r"unable to obtain file audio codec", "This video has no sound, so there is nothing to save as audio. Pick a video type."),
    (r"initializing complex filters", NO_PICTURE),  # only GIFs use those
    (r"confirm your age|age.?restricted|inappropriate for some users|age.?verif", "This video has an age limit, and the app can't sign in. Look for another upload of it."),
    (r"(in|from) your (country|location|region)|geo.?restrict", "This video isn't available in your country. Look for another upload of it."),
    (r"premieres? (in|will|on)|(event|stream|premiere) will begin|not currently live|(hasn.t|not yet) started", "This hasn't started yet. Try again when it's over."),
    (r"live event has ended|recording is not available", "This stream is over, but there is no recording yet. Try again later."),
    (r"members.only|join this channel|channel's members|premium members|requires payment", "This video is only for paying members, so the app can't get it."),
    (r"\bdrm\b", "This video is copy-protected, so it can't be saved."),
    (r"\blog.?in\b|sign in|registered users|--cookies", "This video needs an account, and the app can't sign in. It only works if the link also opens in a private browser window."),
    (r"video unavailable|no longer available|been (removed|terminated|deleted)|video (is )?not available|error (404|410)", "This video isn't there. It was removed, or the link isn't complete. Check it in your browser."),
    (r"unsupported url", "I can't find a video on this page. Open the video itself and copy that link."),
    (r"certificate", "The site can't prove who it is. Check the date and time of this Mac, then try again."),
    (r"getaddrinfo|failed to resolve '|name resolution|resolve host|network is unreachable|winerror 100(51|65)", "The site can't be reached. Check your internet and the link, then try again."),
    (r"timed? ?out|connection.{0,20}(reset|abort|refused|broken|closed)|winerror 100(53|54|60|61)|incomplete.?read|bytes read|content too short|unexpected.eof|curl: \(", "The connection broke off. Check your internet, then try again."),
    (r"errno 1\b|errno 13|operation not permitted|access is denied", "Your Mac won't let the app save there. Pick another folder and paste the link again."),
    (r"winerror 32\b|used by another process", "Another program is using the file. Close it, then try again."),
    (r"errno (2|20)\b|no such file", "The file or its folder went away while it was being saved. Try again."),
    (r"unable to create directory|winerror (3|21|53)\b", "That folder can't be reached. Connect its drive and try again, or pick another folder and paste the link again."),
    (r"error 403", "The site refused the download. Update the app, then try again."),
    (r"http error 5\d\d", "The site has a problem right now. Try again later."),
    (r"report this issue|unable to extract|no video formats|format is not available|player response", "The app can't read this page. Update the app, then try again."),
)


def explain(error, folder=None):
    """Turn the most common yt-dlp errors into plain sentences. folder is where the download was going."""
    low = error.lower()
    if "/photo/" in low and "unsupported url" in low:
        return "TikTok photo posts aren't supported, only videos."
    if "instagram" in low and ("empty media" in low or "login" in low):
        return "Instagram wouldn't share this post. It may be private or need a login. Updating the app can help too."
    if "there is no video in this post" in low:
        return "This post has no video. Photos aren't supported."
    if "private video" in low:
        return "This video is private."
    for words, text in REASONS:
        if re.search(words, low):
            return text
    if "postprocessing" in low and folder and out_of_room(folder):
        return FULL  # after a write that failed, FFmpeg's last line is only "Conversion failed!"
    return re.sub(r"\x1b\[[\d;]*m|ERROR: |\r", "", error)[:250].strip() or UNKNOWN


def out_of_room(folder):
    try:
        return shutil.disk_usage(folder).free < 20_000_000
    except OSError:
        return False


def folder_name(title, tail=""):
    """A playlist title made safe to use as a Windows folder name."""
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title or "").strip(" .")[:60 - len(tail)].strip(" .")
    text = " ".join(text.split())
    if os.path.expandvars(text) != text:  # yt-dlp would swap things like %TEMP% for real paths
        text = re.sub(r"[%$]", "", text)
    if not text or re.fullmatch(RESERVED, text):
        return "Playlist" + tail
    return text + tail


def usual(kind, quality):
    """The quality itself if it fits the type, otherwise the normal one."""
    if kind in VIDEO and kind != "gif":
        return quality if quality in QUALITIES else DEFAULT_QUALITY
    if kind == "mp3":
        return quality if quality in SOUNDS else DEFAULT_SOUND
    return ""  # the other types have only one


def usual_part(kind, start, end):
    """The part to save, in whole seconds. An end of 0 means: up to the end of the video."""
    start, end = (at if type(at) is int and 0 <= at < LATEST else 0 for at in (start, end))
    if end and end <= start:
        end = 0
    if kind == "gif":
        end = min(end or LATEST, start + LONGEST_GIF)
    return start, end


def clock(seconds, mark=":"):
    """65 -> 1:05"""
    minutes, seconds = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}{mark}{minutes:02d}{mark}{seconds:02d}" if hours else f"{minutes}{mark}{seconds:02d}"


def holds_cover(kind):
    return kind in AUDIO and kind != "wav"


def size_name(quality):
    return {"best": "best", "2160": "4K"}.get(quality, quality + "p")


def gif_format():
    """A GIF is small and has no sound, so the big files and the sound aren't even downloaded."""
    small = "[format_note!*=?Premium][format_note!~=?'(720|1080|1440|2160|4320)p'][height<=?480]"
    return f"bv{small}/b{small}/bv/b/bv*"


def video_format(quality):
    """yt-dlp's rule for what to pick. "1080p Premium" is a paid YouTube tier, so it is left out."""
    free = "[format_note!*=?Premium]"
    anything = f"bv*{free}+ba/b{free}"
    if quality == "best":
        return anything
    # Widescreen videos are short for their tier (YouTube's "1440p" can be 2560x1072),
    # so height alone isn't enough: also leave out anything named as a higher tier.
    higher = "|".join(q for q in QUALITIES[1:] + ("4320",) if int(q) > int(quality))
    capped = free + f"[format_note!~=?'({higher})p']"
    return f"bv*{capped}+ba/b{capped}/{anything}"


def sound_ending(info):
    """The type of file the site's own sound is copied into, or "" if that only shows once it is here."""
    if info.get("ext") in SONG_FILES:
        return info["ext"]
    codec = (info.get("acodec") or "").split(".")[0].lower()
    return {"mp4a": "m4a", "aac": "m4a", "alac": "m4a", "opus": "opus", "vorbis": "ogg",
            "mp3": "mp3", "flac": "flac"}.get(codec, "")


def quality_label(info):
    """What was really picked, named the way YouTube names it: "1080p60", "2160p"..."""
    for f in info.get("requested_formats") or [info]:
        if f.get("vcodec") == "none":
            continue
        note = re.search(r"\b\d{3,4}p\d*", f.get("format_note") or "")
        if note:
            return note.group()
        sides = [side for side in (f.get("width"), f.get("height")) if side]
        if sides:
            return f"{min(sides)}p"
    return ""


class RepackPP(FFmpegVideoRemuxerPP):  # yt-dlp takes the PP off for its name in postprocessor_args
    """Puts the video into an MP4 or MKV file as it is. Only a video that an MP4 can't hold (old or small sites) is converted."""

    def __init__(self, downloader, item, closing):
        super().__init__(downloader, item.kind)
        self._item, self._closing, self._convert = item, closing, False

    def run(self, info):
        try:
            return super().run(info)
        except FFmpegPostProcessorError:
            if self._item.kind != "mp4" or self._item.cancelled or self._closing() or out_of_room(self._item.folder):
                raise
        self._convert = True
        return super().run(info)

    def _options(self, target_ext):
        if not self._convert:
            return super()._options(target_ext)
        return ["-map", "0:v:0?", "-map", "0:a:0?", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k",
                "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-pix_fmt", "yuv420p"]  # what every player can show


# How a cut video is written. A cut that is right to the second means that the picture has to be made again.
H264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]
VP9 = ["-c:v", "libvpx-vp9", "-crf", "26", "-b:v", "0", "-deadline", "realtime", "-cpu-used", "5", "-row-mt", "1", "-pix_fmt", "yuv420p"]
AS_IT_IS = ["-c:a", "copy", "-copypriorss", "0"]  # the sound, but nothing of it from before the cut
# 15 pictures a second, the longest side at most 480, and 256 colours picked from the video itself.
GIF = ("fps=15,scale='if(gte(iw,ih),min(480,iw),-1)':'if(gte(iw,ih),-1,min(480,ih))':flags=lanczos,split[a][b];"
       "[a]palettegen=stats_mode=full[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle")


def cut_ending(kind, info):
    """The type of file that a cut video ends up in."""
    if kind == "original":
        return info["ext"] if info["ext"] in ("mp4", "mkv", "webm", "mov") else "mkv"
    return kind


def cut_options(ending, info):
    if ending == "webm":
        return [*VP9, *AS_IT_IS]
    fits = ending == "mkv" or (info.get("acodec") or "").lower().startswith(("mp4a", "aac", "opus", "mp3", "none"))
    return [*H264, *(AS_IT_IS if fits else ["-c:a", "aac", "-b:a", "192k"])]


class CutPP(RepackPP):
    """Keeps only the part of the video or song that was asked for, and makes the GIF.

    If only that part was downloaded, FFmpeg has cut it already.
    """

    def run(self, info):
        item, path = self._item, info["filepath"]
        fetched = bool(info.get("section_end") or info.get("section_start"))
        if item.kind in AUDIO:
            if fetched:
                return [], info
            ending = info["ext"]
            how = ["-map", "0:a:0", "-vn", *(["-c:a", "flac"] if ending == "flac" else AS_IT_IS)]
        elif item.kind == "gif":
            ending, how = "gif", ["-filter_complex", "[0:v:0]" + GIF, "-an", "-loop", "0"]
        elif fetched:
            return super().run(info) if item.kind in ("mp4", "mkv") else ([], info)
        else:
            ending = cut_ending(item.kind, info)
            how = ["-map", "0:v:0", "-map", "0:a:0?", *cut_options(ending, info)]
        begin, length = (0, item.end - item.start) if fetched else (item.start, item.end - item.start)
        whole = self._length(path)
        if whole and begin >= whole:
            raise ValueError(too_late(item.start, whole))
        inside = [*(["-ss", str(begin)] if begin else []), *(["-t", str(length)] if item.end else [])]
        target = os.path.splitext(path)[0] + "." + ending
        working = prepend_extension(target, "cut")
        inputs, chapters = [(path, inside)], ["-map_chapters", "-1"]
        if WORKER.chapters and ending != "gif":
            inputs, chapters = [*inputs, (WORKER.chapters, [])], ["-map_chapters", "1"]
        if item.kind in VIDEO:
            left = max((whole or 0) - begin, 0)
            item.follow(working + ".progress", min(length, left or length) if item.end else left)
            how += item.report()
        self.real_run_ffmpeg(inputs, [(working, [*how, *chapters])])
        item.clock = None
        if ending != info["ext"]:
            os.replace(working, target)
            info["filepath"], info["ext"] = target, ending
            info["format"] = ending
            return [path], info
        os.replace(working, path)
        return [], info

    def _length(self, path):
        try:
            return float(self.get_metadata_object(path)["format"]["duration"])
        except Exception:
            return None  # then FFmpeg will show whether there is something to cut


def too_late(start, whole):
    return f"This video ends at {clock(whole)}, so there is nothing to save from {clock(start)} on. Paste the link again and trim it earlier."


class SquareCover(EmbedThumbnailPP):
    """Cuts the middle square out of the video's picture and puts it in the song.

    A missing or broken picture never fails the song: it is just saved without one.
    """

    def __init__(self, downloader, item):
        super().__init__(downloader)
        self._item = item

    def run(self, info):
        if info["ext"] == "wav":  # can't hold a picture, so none is missing
            return [], info
        try:
            if info["ext"] not in COVERS:
                raise ValueError("no room for a picture")
            picture = [t for t in info.get("thumbnails") or [] if t.get("filepath")][-1]
            square = os.path.splitext(picture["filepath"])[0] + ".cover.jpg"
            self.run_ffmpeg(picture["filepath"], square,
                            ["-vf", "crop='min(iw,ih)':'min(iw,ih)'", "-frames:v", "1", "-q:v", "2"])
            if info["ext"] == "mp3":
                put_in_mp3(info["filepath"], square)
            else:
                if info["ext"] == "flac":  # the only kind that would keep a picture of its own next to the new one
                    from mutagen.flac import FLAC
                    song = FLAC(info["filepath"])
                    song.clear_pictures()
                    song.save()
                super().run({**info, "thumbnails": [{"filepath": square}]})
        except Exception:
            self._item.bare = True
        return [], info  # the pictures themselves are cleared away with the other working files

    def _get_thumbnail_resolution(self, *_):
        return None  # optional, and it would start FFmpeg once more


def put_in_mp3(path, picture):
    """Only touches the details at the start of the file, so the song isn't written all over again."""
    from mutagen.id3 import APIC, ID3
    tags = ID3(path)
    tags.delall("APIC")  # the site's own MP3 may have a picture already
    with open(picture, "rb") as file:
        tags.add(APIC(mime="image/jpeg", type=3, desc="Album cover", data=file.read()))
    tags.update_to_v23()  # Windows reads this version best
    tags.save(path, v2_version=3)


SAME_SITE = {"youtu.be": "youtube.com", "youtube-nocookie.com": "youtube.com", "twitter.com": "x.com", "fb.watch": "facebook.com"}


def site_of(url):
    """The site behind a link. Many have more than one address, but a block counts for all of them."""
    host = re.sub(r"(?is)^https?://([^/?#]*@)?([^/?#]*).*", r"\2", url).lower()
    host = re.sub(r"^((www|m|mobile|music|vm|vt)\.)+", "", host)
    return SAME_SITE.get(host, host)


def video_of(info):
    """Names the video itself, however its title reads."""
    site = info.get("extractor_key") or ""
    if site in ("Generic", "HTML5MediaEmbed", "QuotedHTML"):
        # Here the id is only the page's file name, so the page's address is needed too.
        address = urlparse(info.get("webpage_url") or "")
        site += f" {address.netloc}{address.path}"
    return f"{site}:{info.get('id')}{info.get('cut_note') or ''}"


# What a title may say about a song that is still the same song. Anything else ("live", "cover", "remix") may be another one.
DRESSING = {"official", "music", "video", "audio", "mv", "lyric", "lyrics", "visualizer", "visualiser", "hd", "hq", "4k",
            "explicit", "feat", "ft", "featuring"}
JOINED = {"x", "and", "with", "vs"}  # between two names, but part of the song's name if there is only one
# Said about a better copy of the same recording: "(2011 Remaster)", "[Remastered in 4K]", "4K Upgrade".
POLISHED = re.compile(r"\b(?:(?:19|20)\d\d\s+)?(?:(?:4k|hd)\s+)?(?:digital(?:ly)?\s+)?remaster(?:ed)?\b(?:\s+(?:in\s+)?(?:4k|hd|(?:19|20)\d\d)\b)?"
                      r"|\b(?:4k|hd)\s+(?:upgraded?|restored)\b")
GUESTS = re.compile(r"(?i)[(\[]\s*(?:feat|ft|featuring)\b[^)\]]*[)\]]?|\b(?:feat|ft|featuring)\b.*?(?=\s-\s|[(\[]|$)")


def song_details(info):
    """Title, artist and album, but only if the site gives all three and the title shows that the video IS that song.

    Sites also name the music that plays somewhere in a video: a holiday film with a hit in it isn't that hit.
    """
    def words(text):
        text = unicodedata.normalize("NFKC", text or "").casefold().replace("m/v", "mv").replace("_", " ")
        return re.findall(r"\w+", POLISHED.sub(" ", text))

    artists = info.get("artists") or [info.get("artist")]
    track, album = info.get("track"), info.get("album")
    if not (track and album and all(artists)):
        return {}
    title, guests = words(info.get("title")), words(" ".join(GUESTS.findall(track)))
    known = Counter(words(" ".join(artists)) + guests)
    fine = DRESSING | JOINED if guests or len(artists) > 1 else DRESSING
    for name in (words(track), words(GUESTS.sub(" ", track))):  # the guests may be named anywhere, or not at all
        for at in range(len(title) - len(name) + 1):
            if name and title[at:at + len(name)] == name:
                rest = Counter(title[:at] + title[at + len(name):]) - known
                if not set(rest) - fine:
                    return {"title": track, "artist": ", ".join(artists), "album": album}
    return {}


def notes(info, songs):
    """FFmpeg's words for what is written inside the file: which video (and quality) it is, and a song's details."""
    lines = {"comment": f"{video_of(info)}|{info['label']}"}
    if songs:
        lines.update(song_details(info))
    said = [(name, str(value).replace("\0", "")[:500]) for name, value in lines.items() if value]
    return [part for name, value in said for part in ("-metadata", f"{name}={value}")]


def chapter_list(info, start=0, stop=0):
    """The video's chapters, the way FFmpeg reads them. "" if there are none, or only one.

    Of a cut video only those between start and stop, counted from the cut.
    """
    lines, last = [], 0
    for chapter in info.get("chapters") or []:
        begin, end = chapter.get("start_time"), chapter.get("end_time")
        if not all(isinstance(at, (int, float)) for at in (begin, end)) or not last <= begin < end:
            continue  # out of order, or empty
        last, begin, end = end, max(begin - start, 0), min(end, stop or end) - start
        if begin >= end:
            continue  # not in the part that is saved
        title = re.sub(r"([\\=;#])", r"\\\1", " ".join(str(chapter.get("title") or "").split())[:200])
        lines.append(f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={int(begin * 1000)}\nEND={int(end * 1000)}\ntitle={title}\n")
    return ";FFMETADATA1\n" + "".join(lines) if len(lines) > 1 else ""


def sign_gif(path, text):
    """FFmpeg can't write a note into a GIF. It goes right before the last byte, in pieces of at most 255."""
    data = text.encode()
    pieces = b"".join(bytes([len(piece)]) + piece for piece in (data[at:at + 255] for at in range(0, len(data), 255)))
    try:
        with open(path, "r+b") as file:
            file.seek(-1, os.SEEK_END)
            if file.read(1) == b";":
                file.seek(-1, os.SEEK_END)
                file.write(b"!\xfe" + pieces + b"\0;")
    except OSError:  # the GIF itself is fine, it just goes without the note
        pass


def gif_note(path):
    try:
        with open(path, "rb") as file:
            file.seek(max(os.path.getsize(path) - 4000, 0))
            data = file.read()
    except OSError:
        return ""
    at, text = data.rfind(b"!\xfe") + 2, b""
    while at >= 2 and at < len(data) and data[at]:
        text += data[at + 1:at + 1 + data[at]]
        at += 1 + data[at]
    return text.decode(errors="replace") if at >= 2 and data[at:] == b"\0;" else ""


class Stamp(FFmpegPostProcessor):
    """Makes sure that the file says inside which video (and quality) it is, and has its chapters.

    File names are only the title, so this is how two videos with the same title are told apart.
    Normally FFmpeg has written it already while it joined or converted the file. If there was
    nothing to join or convert, the file is copied once more with the note in it.
    """

    def run(self, info):
        path = info["filepath"]
        if path.endswith(".gif"):
            sign_gif(path, f"{video_of(info)}|{info['label']}")
            return [], info
        found = self._probe(path)
        if self._note(found) == (video_of(info), info["label"]) and (found.get("chapters") or not WORKER.chapters):
            return [], info
        working = prepend_extension(path, "temp")
        extra = {".mp3": ["-id3v2_version", "3"], ".wav": BIG_WAV}.get(os.path.splitext(path)[1], ["-movflags", "+faststart"])
        try:
            if path.endswith((".opus", ".ogg")):  # FFmpeg can't copy these if there is a picture inside
                from mutagen import File
                song = File(path)
                song.update(line.split("=", 1) for line in info["notes"][1::2])
                song.save()
                return [], info
            self.run_ffmpeg(path, working, [*self.stream_copy_opts(), *info["notes"], *extra])
            os.replace(working, path)
        except Exception:  # the file itself is fine, it just goes without the note
            if os.path.exists(working):
                os.remove(working)
        return [], info

    def read(self, path):
        """(video, quality) from a saved file, or (None, None) if it wasn't noted."""
        return self._note(self._probe(path))

    def _probe(self, path):
        if path.endswith(".gif"):
            return {"format": {"tags": {"comment": gif_note(path)}}}
        try:
            return self.get_metadata_object(path, ["-show_chapters"])
        except Exception:
            return {}

    def _note(self, found):
        for part in (found.get("format") or {}, *(found.get("streams") or [])):  # Ogg and Opus keep it with the sound
            for key, value in (part.get("tags") or {}).items():
                if key.lower() == "comment" and "|" in value:
                    video, _, quality = value.rpartition("|")
                    return video, quality
        return None, None


TOOLS = {}  # which worker is waiting for which FFmpeg
WORKER = threading.local()  # .unwanted() says whether the row that a worker is busy with was cancelled
# .chapters is the file with the chapters of the video it is saving, or ""
_popen_start = Popen.__init__


def _start_quietly(self, *args, **kwargs):
    """For everything yt-dlp starts: it gives way to a game or a film, and a cancel can end it."""
    if os.name == "nt":
        kwargs["creationflags"] = kwargs.get("creationflags", 0) | subprocess.BELOW_NORMAL_PRIORITY_CLASS
    _popen_start(self, *args, **kwargs)
    TOOLS[threading.get_ident()] = self
    if getattr(WORKER, "unwanted", bool)():  # cancelled just before this began, so nobody else will end it
        self.kill()


Popen.__init__ = _start_quietly
_run_files = FFmpegPostProcessor.run_ffmpeg_multiple_files


def _run_with_chapters(self, input_paths, out_path, opts, **kwargs):
    """The chapters go in while the video is put together anyway, so a big file isn't copied once more for them."""
    if getattr(WORKER, "chapters", "") and isinstance(self, (FFmpegMergerPP, RepackPP, Stamp)):
        opts = [*opts, "-map_chapters", str(len(input_paths))]
        input_paths = [*input_paths, WORKER.chapters]
    return _run_files(self, input_paths, out_path, opts, **kwargs)


FFmpegPostProcessor.run_ffmpeg_multiple_files = _run_with_chapters


class Logger:
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


QUIET = {"quiet": True, "no_warnings": True, "noprogress": True, "logger": Logger()}


@dataclass(eq=False)
class Look:
    """What a site said about a video. The download can go on from here."""
    info: dict
    cookies: list            # some sites only hand out the file together with these
    at: float

    def fresh(self):
        return 0 <= time.time() - self.at < LOOK_AGE


def look_up(ydl, url):
    info = ydl.extract_info(url, download=False, process=False)
    for _ in range(3):  # follow redirects such as a video link inside a playlist
        if info.get("_type") != "url":
            break
        info = ydl.extract_info(info["url"], download=False, process=False, ie_key=info.get("ie_key"))
    return info


def keep(ydl, info):
    for unused in ("automatic_captions", "subtitles", "heatmap", "comments"):  # by far the biggest parts
        info.pop(unused, None)
    return Look(info, list(ydl.cookiejar), time.time())


def refuse_live(info):
    """A stream that is still going on would never finish. (On unknown sites this is only a guess, so those may try.)"""
    if (info.get("is_live") or info.get("live_status") == "is_live") and info.get("extractor_key") != "Generic":
        raise ValueError("This is live right now. Try again when it's over.")


@dataclass(eq=False)
class Item:
    id: int
    url: str
    kind: str                # one of VIDEO or AUDIO
    quality: str             # one of QUALITIES (the most the person wants), one of SOUNDS for an MP3, otherwise ""
    folder: str
    name: str
    state: str = "reading"   # reading, waiting, downloading, processing, done, failed, stopped
    whole: bool = False      # take every video behind the link
    prefix: str = ""         # "01 - " for playlist videos
    depth: int = 0
    read: bool = False
    cancelled: bool = False
    percent: int = 0
    speed: float = 0
    eta: int = 0
    part: str = ""
    error: str = ""
    fetched: bool = False    # stays False when the file was already there
    got: str = ""            # the quality actually saved, once known
    ext: str = ""            # the file type actually saved, once known
    cover: bool = False      # put a picture inside the song
    bare: bool = False       # a cover was wanted, but there was none to use
    batch: int = 0           # which run of downloads the row belongs to
    path: str = ""           # the saved file (the first one, if the row is several videos)
    size: int = 0            # bytes, of all its saved files together
    length: int = 0          # seconds, the same
    fell: bool = False       # it has failed before
    crowd: list = field(default_factory=lambda: [0])  # how many were saved, shared by all rows of a playlist
    start: int = 0           # seconds; only the part from here is saved...
    end: int = 0             # ...up to here. 0 is the end of the video.
    clock: tuple | None = None  # (file, seconds, percent): where FFmpeg notes how far it is, while it cuts
    pieces: set = field(default_factory=set)  # its working files, so they can go when the row goes
    look: Look | None = None  # what the reader found out, until the download uses it
    looking: bool = False    # the reader is looking ahead at this row right now
    looked: bool = False     # it did that once already
    again: bool = False      # the site refused it, so it gets a second try after everything else
    known: bool = False      # the site has answered for this download, so the reader may ask about the next row

    def tag(self):
        """The type and what is special about it. Once saved, it goes by the file that is really there."""
        done = self.state == "done"
        kind = os.path.splitext(self.path)[1][1:] if done and self.path else self.ext or self.kind
        asked = ""
        if self.quality and not (done or self.ext):  # once the site has answered, only what is really there is claimed
            asked = size_name(self.quality) if self.kind in VIDEO else self.quality
        name = TYPE_NAMES.get(kind, kind.upper())
        return f"{name} {self.got or asked}".strip() + (", no cover" if self.bare else "")

    def part_name(self, mark=":", joint=" to "):
        """"1:05 to 2:30", or "" if everything is saved."""
        if not (self.start or self.end):
            return ""
        return clock(self.start, mark) + joint + (clock(self.end, mark) if self.end else "end")

    def follow(self, file, seconds):
        """FFmpeg is about to cut. That counts as downloading, so the percentage simply goes on."""
        self.state, self.speed, self.eta = "downloading", 0, 0
        self.clock = (file, seconds, self.percent) if seconds else None

    def report(self):
        """What makes FFmpeg write down how far it is."""
        return ["-progress", "file:" + self.clock[0]] if self.clock else []

    def catch_up(self):
        if not self.clock:
            return
        file, seconds, before = self.clock
        try:
            with open(file, "rb") as notes:
                notes.seek(max(os.path.getsize(file) - 600, 0))
                times = re.findall(rb"out_time_us=(\d+)", notes.read())
        except OSError:  # nothing written yet
            return
        if times:
            share = min(int(times[-1]) / 1e6 / seconds, 1)
            self.percent = max(self.percent, int(before + (99 - before) * share))

    def record(self):
        """What the history wants to know about a finished row. It can be put back in the queue with again()."""
        return {"name": self.name, "tag": self.tag(), "url": self.url, "path": os.path.abspath(self.path), "folder": self.folder,
                "kind": self.kind, "quality": self.quality, "prefix": self.prefix, "cut": self.part_name(), "size": self.size, "length": self.length,
                "start": self.start, "end": self.end, "cover": self.cover, "whole": self.whole, "rescued": self.fell, "crowd": self.crowd[0]}

    def public(self):
        self.catch_up()
        return {"id": self.id, "name": self.name, "tag": self.tag(), "state": self.state, "percent": self.percent,
                "speed": self.speed, "eta": self.eta, "part": self.part, "error": self.error,
                "existed": self.state == "done" and not self.fetched,
                "saved": self.state == "done" and bool(self.path), "size": self.size if self.state == "done" else 0,
                "cut": self.part_name()}


def sensible(row):
    """One row for load_rows(), or None. It comes from a file, so anything may be in it."""
    def text(field, most):
        value = row.get(field)
        return value if isinstance(value, str) and len(value) <= most and not re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", value) else ""

    if not isinstance(row, dict):
        return None
    url, folder, kind, depth = text("url", 4000), text("folder", 400), text("kind", 10), row.get("depth")
    kind = OLD_KINDS.get(kind, kind)
    if not re.match(r"(?i)https?://[^\s/]", url) or " " in url or kind not in VIDEO + AUDIO or not os.path.isabs(folder):
        return None
    prefix = text("prefix", 10)
    pieces = row.get("pieces") if isinstance(row.get("pieces"), list) else []
    start, end = usual_part(kind, row.get("start"), row.get("end"))
    pieces = [piece for piece in pieces if isinstance(piece, str) and WORKING.fullmatch(piece)
              and os.path.dirname(piece) == os.path.normpath(folder)]
    return {"url": url, "kind": kind, "quality": usual(kind, row.get("quality")), "folder": folder,
            "name": text("name", 1000) or url, "whole": row.get("whole") is True, "read": row.get("read") is True,
            "prefix": prefix if re.fullmatch(r"\d{2,4} - ", prefix) else "",
            "depth": depth if type(depth) is int and 0 <= depth <= 3 else 0,
            "cover": row.get("cover") is True and holds_cover(kind), "start": start, "end": end, "pieces": set(pieces[:MAX_LIST])}


class DownloadQueue:
    def __init__(self, on_saved=None):
        """on_saved gets the record() of every download that has finished."""
        self._on_saved = on_saved
        self._items = []
        self._ids = itertools.count(1)
        self._batch = 0
        self._changed = threading.Condition()
        self._notice = {"id": 0, "text": "", "sticky": False}
        self._shown, self._revision = None, 0  # the last snapshot, and how often it has changed
        self._saving = None        # the row that is being downloaded
        self._closing = False      # the app is about to end, so nothing long may begin
        self._litter = set()       # working files of rows that are gone
        self._look_ahead = True    # off after an error, until something was saved again
        self._calm = 0             # no second tries before this moment
        self._refused = {}         # site -> how often in a row it blocked us
        self._saver = threading.Thread(target=self._work, args=(self._save_next,), daemon=True)
        threading.Thread(target=self._work, args=(self._read_next,), daemon=True).start()
        self._saver.start()

    # ---- what the window can ask for ----

    def say(self, text, sticky=False):
        with self._changed:
            self._notice = {"id": self._notice["id"] + 1, "text": text, "sticky": sticky}

    def add(self, links, kind, quality, folder, cover=False, start=0, end=0, prefix=""):
        """links is a list of (url, whole_playlist) pairs. start and end say which part to save, in seconds."""
        skipped = 0
        with self._changed:
            self._new_batch_if_idle()
            quality, picture = usual(kind, quality), bool(cover) and holds_cover(kind)
            start, end = usual_part(kind, start, end)
            for url, whole in links:
                same = (url, kind, quality, whole, picture, start, end)
                if any((i.url, i.kind, i.quality, i.whole, i.cover, i.start, i.end) == same and i.state in UNFINISHED for i in self._items):
                    skipped += 1
                    continue
                self._items.append(Item(next(self._ids), url, kind, quality, folder, name=url, whole=whole, prefix=prefix,
                                        cover=picture, start=start, end=end, batch=self._batch))
            self._changed.notify_all()
        if skipped:
            self.say("That link is already in the queue.")

    def again(self, record):
        """Downloads something from the history once more, to where it was. False if that isn't possible."""
        row = sensible({**record, "read": False})
        if not row:
            return False
        self.add([(row["url"], row["whole"])], row["kind"], row["quality"], row["folder"], row["cover"], row["start"], row["end"], row["prefix"])
        return True

    def remove(self, item_id):
        """Removes a row. If it is downloading, this also cancels it."""
        self._drop(lambda i: i.id == item_id)

    def move(self, item_id, before):
        """Puts a row that is still to do in front of row "before", or at the end if there is no such row."""
        with self._changed:
            item = next((i for i in self._items if i.id == item_id and i.state in MOVABLE), None)
            if not item or before == item_id:
                return
            rest = [i for i in self._items if i is not item]
            at = next((n for n, i in enumerate(rest) if i.id == before), len(rest))
            busy = [n for n, i in enumerate(rest) if i.state in ("downloading", "processing")]
            at = max([at, *(n + 1 for n in busy)])  # what is running already can't be overtaken
            self._items = [*rest[:at], item, *rest[at:]]
            self._changed.notify_all()

    def path_of(self, item_id):
        """Where a finished row was saved, or "" if there is no such row."""
        with self._changed:
            return next((i.path for i in self._items if i.id == item_id and i.state == "done"), "")

    def stop_all(self):
        """Stops everything, but leaves the rows, so each can still be downloaded with its retry button."""
        self._stop(lambda i: True)

    def _stop(self, matches, reason=""):
        """The reason is for rows that a site has refused already."""
        with self._changed:
            for at, i in enumerate(self._items):
                if i.state in UNFINISHED and matches(i):
                    # The workers let go of the old item; the list keeps a fresh one in its place.
                    refused = reason if i.again else ""
                    self._items[at] = replace(i, state="failed" if refused else "stopped", again=False,
                                              percent=0, speed=0, eta=0, part="", error=refused,
                                              got="", ext="", fetched=False, bare=False, path="", size=0, length=0, fell=i.fell or bool(refused), clock=None, look=None,
                                              looking=False, looked=False, known=False)
                    self._let_go(i)
            self._changed.notify_all()

    def _let_go(self, item):
        """The workers drop this row. A conversion that is running for it is ended, which can save minutes."""
        item.cancelled = True
        tool = TOOLS.get(self._saver.ident) if item is self._saving else None
        if tool and tool.poll() is None:
            tool.kill()

    def close(self):
        """The app is closing. A conversion that is running would otherwise go on without it, for a file nobody takes."""
        with self._changed:
            self._closing = True
            tool = TOOLS.get(self._saver.ident)
            if tool and tool.poll() is None:
                tool.kill()
            # A row that was taken off the list a moment ago still has to clean up behind itself.
            self._changed.wait_for(lambda: not (self._saving and self._saving.cancelled), 3)
            litter, self._litter = self._litter, set()
        remove_leftovers(litter)

    def clear_list(self):
        """Removes every row that is saved, failed or stopped. What is still to do stays."""
        self._drop(lambda i: i.state not in UNFINISHED)

    def retry(self, item_id):
        self._again(lambda i: i.id == item_id)

    def start_all(self):
        """Every failed and stopped row goes back to work."""
        self._again(lambda i: True)

    def _again(self, matches):
        with self._changed:
            for i in self._items:
                if matches(i) and i.state in ("failed", "stopped"):
                    i.state, i.error, i.percent, i.got, i.ext = ("waiting" if i.read else "reading"), "", 0, "", ""
                    i.bare, i.path, i.size, i.length, i.look, i.looked, i.fetched, i.again = False, "", 0, 0, None, False, False, False
                    self._new_batch_if_idle(besides=i)
                    i.batch = self._batch
            self._changed.notify_all()

    def _new_batch_if_idle(self, besides=None):
        if not any(i.state in UNFINISHED for i in self._items if i is not besides):
            self._batch += 1

    def busy(self):
        with self._changed:
            return any(i.state in UNFINISHED for i in self._items)

    def snapshot(self):
        with self._changed:
            rows = [i.public() for i in self._items]
            already = any(i.batch == self._batch and row["existed"] for i, row in zip(self._items, rows))
            shown = {"items": rows, "already": already, "notice": self._notice}
            if shown != self._shown:
                self._shown, self._revision = shown, self._revision + 1
            return {**shown, "revision": self._revision}

    def save_rows(self):
        """The rows that aren't saved yet, as plain data for load_rows()."""
        with self._changed:
            return [{**{name: getattr(i, name) for name in KEPT}, "pieces": sorted(working_stems(tuple(i.pieces)))}
                    for i in self._items if i.state != "done"]

    def load_rows(self, rows):
        """Puts back rows from save_rows(). They wait for their round arrow: nothing starts by itself."""
        with self._changed:
            room = MAX_ROWS - len(self._items)
            for row in filter(None, map(sensible, rows if isinstance(rows, list) else [])):
                if room <= 0:
                    break
                self._items.append(Item(next(self._ids), state="stopped", batch=self._batch, **row))
                room -= 1
            self._changed.notify_all()

    # ---- the workers ----

    def _drop(self, matches):
        with self._changed:
            for i in self._items:
                if matches(i):
                    self._let_go(i)
                    if i is not self._saving:  # that one is cleaned up when the download has really stopped
                        self._litter |= i.pieces
            self._items = [i for i in self._items if not i.cancelled]
            self._changed.notify_all()

    def _finish(self, item, state, error=""):
        with self._changed:
            item.state, item.error, item.speed, item.eta, item.part, item.clock = state, error, 0, 0, "", None
            item.fell = item.fell or state == "failed"
            if state == "done":
                item.percent = 100
                item.crowd[0] += 1
            self._changed.notify_all()

    def _second_chance(self, item, reason):
        """Puts a refused row back, for one more try when the others are done. False if it had that already."""
        with self._changed:
            if reason != BOT or item.again or item.cancelled or self._closing:
                return False
            item.again, item.state = True, "waiting" if item.read else "reading"
            item.percent, item.speed, item.eta, item.part, item.look, item.looked, item.clock = 0, 0, 0, "", None, False, None
            self._calm = time.monotonic() + SECOND_TRY
            self.say(f"{site_of(item.url)} refused a video. I'll try it once more at the end.")
            self._changed.notify_all()
        wake = threading.Timer(SECOND_TRY + 0.1, self._wake)
        wake.daemon = True
        wake.start()
        return True

    def _wake(self):
        with self._changed:
            self._changed.notify_all()

    def _next_in_line(self):
        """The first row still to do. Refused ones come last, and not right away."""
        to_do = [i for i in self._items if i.state in UNFINISHED]
        first = next((i for i in to_do if not i.again and i.state in ("reading", "waiting")), None)
        if first or not to_do or not all(i.again for i in to_do) or time.monotonic() < self._calm:
            return first
        return next((i for i in to_do if i.state in ("reading", "waiting")), None)

    def _work(self, step):
        """A worker never ends, whatever goes wrong: without it the list would stand still until the app is opened again."""
        while True:
            try:
                step()
            except BaseException:
                time.sleep(1)  # so that a problem that stays doesn't keep the processor busy

    def _read_next(self):
        with self._changed:
            item = self._changed.wait_for(self._next_look)
            ahead = item.looking = item.state == "waiting"
        again = False
        try:
            if ahead:
                self._read_ahead(item)
            else:
                self._read(item)
        except Exception as error:
            if ahead:  # doesn't matter: the download itself will ask again
                self._look_ahead = False
            else:
                reason = explain(str(error))
                again = self._second_chance(item, reason)
                if not again:
                    self._finish(item, "failed", reason)
                if not item.cancelled:
                    self._mind_blocks(item, reason)  # separate links are refused here, not in the download
        finally:
            with self._changed:
                item.looking = False
                if item.state == "reading" and not again:  # nothing above has settled it, and it must not be read for ever
                    self._finish(item, "failed", UNKNOWN)
                self._changed.notify_all()

    def _next_look(self):
        """A new link, or else the row that comes after the one that is downloading."""
        ahead = None
        for i in self._items:
            if i.state == "reading" and not i.again:
                return i
            if i.state == "waiting" and not i.again and not ahead:
                ahead = i
        last = self._next_in_line()
        if last and last.state == "reading":  # a link that was refused, and now gets its second try
            return last
        now = self._saving
        if not (ahead and now and now.known and self._look_ahead) or ahead.looked or ahead.whole or ahead.look and ahead.look.fresh():
            return None
        return ahead

    def _read_ahead(self, item):
        item.looked = True
        with yt_dlp.YoutubeDL({**QUIET, "noplaylist": True}) as ydl:
            info = look_up(ydl, item.url)
            if info.get("_type", "video") in ("video", "url_transparent"):
                item.look = keep(ydl, info)

    def _read(self, item):
        with yt_dlp.YoutubeDL({**QUIET, "noplaylist": not item.whole}) as ydl:
            info = look_up(ydl, item.url)
            if info.get("_type") not in ("playlist", "multi_video"):
                refuse_live(info)
                self._ready(item, info.get("title"), whole=False, look=keep(ydl, info))
                return
            found = []
            for entry in itertools.islice(self._walk(info.get("entries")), MAX_LIST + 1):
                if item.cancelled:
                    return
                found.append(entry)
            look = keep(ydl, {**info, "entries": found}) if len(found) <= MAX_LIST else None

        title = info.get("title") or "Playlist"
        if not found:
            raise ValueError("That playlist is empty.")
        links = [e.get("url") for e in found if e.get("_type") in ("url", "url_transparent")]
        if len(links) != len(found) or not all(str(link).startswith("http") for link in links):
            # The videos have no links of their own (an Instagram carousel, say): keep one row.
            self._ready(item, f"{title} ({len(found)} videos)", whole=True, look=look)
            return

        cut = len(found) > MAX_LIST
        found = found[:MAX_LIST]
        tail = ""  # a playlist inside a playlist is already inside a labelled folder
        if not item.depth:  # "Angel mp4", "Angel mp4 720p", "Angel mp3", "Angel mp3 320 - no cover", "Angel original"
            tail = " " + {"audio": "original audio"}.get(item.kind, item.kind)
            if item.kind in VIDEO and item.quality not in (DEFAULT_QUALITY, ""):
                tail += " " + size_name(item.quality)
            if item.kind == "mp3" and item.quality != DEFAULT_SOUND:
                tail += " " + item.quality
            if holds_cover(item.kind) and not item.cover:
                tail += " - no cover"
            if item.part_name():
                tail += f" ({item.part_name('.', '-')})"
        folder = os.path.join(item.folder, folder_name(title, tail))
        older = os.path.join(item.folder, folder_name(title, tail.replace(" original", " source", 1)))  # by a test build before 1.0
        if os.path.isdir(older) and not os.path.isdir(folder):
            folder = older  # go on in there, instead of saving the whole list once more
        width = max(2, len(str(len(found))))
        rows, crowd = [], [0]
        for number, entry in enumerate(found, 1):
            nested = entry.get("ie_key") == "YoutubeTab" and item.depth < 2  # a playlist inside a playlist
            rows.append(Item(next(self._ids), entry["url"], item.kind, item.quality, folder,
                             name=entry.get("title") or entry["url"], prefix=f"{number:0{width}d} - ",
                             state="reading" if nested else "waiting", whole=nested,
                             depth=item.depth + 1, read=not nested, cover=item.cover, start=item.start, end=item.end, batch=item.batch, crowd=crowd))
        with self._changed:
            if item not in self._items:
                return
            at = self._items.index(item)
            self._items[at:at + 1] = rows
            self._changed.notify_all()
        amount = f"the first {MAX_LIST} videos" if cut else "1 video" if len(rows) == 1 else f"{len(rows)} videos"
        self.say(f"Added {amount} from \u201c{title}\u201d.")

    def _walk(self, entries, depth=0):
        if isinstance(entries, PagedList):
            entries = entries.getslice(0, MAX_LIST + 1)
        for entry in entries or []:
            if not entry:
                continue
            if entry.get("_type") in ("playlist", "multi_video") and entry.get("entries") is not None and depth < 2:
                yield from self._walk(entry["entries"], depth + 1)
            else:
                yield entry

    def _ready(self, item, title, whole, look):
        with self._changed:
            item.name = title or item.name
            if sum(i.look is not None for i in self._items) < LOOKS:  # the others are looked up when it's their turn
                item.look = look
            item.whole, item.read, item.state = whole, True, "waiting"
            self._changed.notify_all()

    def _next_download(self):
        """The first row still to do, but only once the reader has finished with it."""
        if self._closing:
            return None
        first = self._next_in_line()
        return first if first and first.state == "waiting" else None

    def _save_next(self):
        with self._changed:
            self._changed.wait_for(lambda: self._litter or self._next_download())
            litter, self._litter = self._litter, set()
        remove_leftovers(litter)
        # yt-dlp asks FFmpeg once which version it is, and believes the answer for good. Asked here, before
        # a row is taken, a cancel can't end that question and leave "FFmpeg is missing" behind.
        try:
            FFmpegPostProcessor.get_versions()
        except Exception:  # the download will say what is wrong
            pass
        with self._changed:
            item = self._saving = self._next_download()
            if not item:
                return
            item.state, item.percent, item.known = "downloading", 0, False
        files, state, reason, spoiled = item.pieces, "failed", UNKNOWN, False
        try:
            with self._changed:
                self._changed.wait_for(lambda: item.cancelled or not item.looking)
                look, item.look = item.look, None
            try:
                self._download(item, files, look if look and look.fresh() else None)
                state, reason = "done", ""
            except Exception as error:
                reason = explain(str(error), item.folder)  # now, while the half-made file still fills the drive
                # What FFmpeg can't use must be downloaded again: a retry would only fail on the same file.
                spoiled = "postprocessing" in str(error).lower() and reason not in (FULL, NO_FFMPEG) and not self._closing
            # Outside the "except" so that Windows has let go of the half-written files.
            if item.cancelled:
                gc.collect()
            remove_leftovers(files, keep_started=state == "failed" and not item.cancelled and not spoiled)
        finally:
            WORKER.unwanted = bool
            with self._changed:
                self._saving = None
                if item.cancelled:  # perhaps only just now, and then something was kept for a retry
                    self._litter |= files
                if not (state == "failed" and self._second_chance(item, reason)):
                    self._finish(item, state, reason)  # nobody sees this one if it was cancelled
        if not item.cancelled:
            if self._on_saved and item.fetched and item.path:
                self._on_saved(item.record())
            self._look_ahead = self._look_ahead or state == "done"
            self._mind_blocks(item, reason)

    def _mind_blocks(self, item, reason):
        """A site that blocks this PC refuses every other video too, and asking on and on makes it worse."""
        site = site_of(item.url)
        with self._changed:  # the reader and the downloader both count
            self._refused[site] = self._refused.get(site, 0) + 1 if reason in BLOCKED else 0
            if self._refused[site] < BLOCKED.get(reason, 1):
                return
            self._refused[site] = 0
            self._stop(lambda i: site_of(i.url) == site and i is not self._saving, reason)  # that one did get through
            self.say(f"{site} is blocking this Mac for now, so I stopped its other downloads. Try again in a few hours.")

    def _download(self, item, files, look=None):
        def unwanted():
            return item.cancelled or self._closing

        def go_on():
            if unwanted():
                raise DownloadCancelled()

        def pause(n):
            """Seconds until the next try: 0, 1, 2... With a dead connection, only here a cancel gets noticed."""
            go_on()
            return n

        def progress(d):
            files.update(f for f in (d.get("tmpfilename"), d.get("filename")) if f)
            go_on()
            info = d.get("info_dict") or {}
            if info.get("n_entries") and item.whole:
                item.part = f"{info.get('playlist_index')}/{info['n_entries']}"
            if d["status"] == "finished":
                item.state = "processing"
                return
            if d["status"] != "downloading":
                return
            item.fetched = True
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if total:
                share = d.get("downloaded_bytes", 0) / total
            else:
                share = d.get("fragment_index", 0) / (d.get("fragment_count") or 1) if d.get("fragment_count") else 0
            percent = max(0, min(share, 1)) * 100
            if item.kind in VIDEO and item.kind != "gif" and info.get("acodec") == "none":    # picture: first 90%
                percent *= 0.9
            elif item.kind in VIDEO and info.get("vcodec") == "none":  # sound: last 10%
                percent = 90 + percent * 0.1
            if part and item.kind in VIDEO:  # cutting it takes a while too
                percent *= 0.6
            item.state, item.percent = "downloading", max(item.percent, int(percent))  # an estimate may shrink
            item.speed, item.eta = d.get("speed") or 0, int(d.get("eta") or 0)

        def processing(d):
            go_on()
            if d["status"] == "started":
                item.state = "processing"

        def clean_name(info):
            """The full path this video should end up with, without the extension."""
            path = ydl.prepare_filename(info, outtmpl=item.prefix + name)
            stem = path[:path.rindex(".")]  # os.path.splitext sees no ending in "....mp4", a title of only dots
            if not os.path.basename(stem).strip(" ."):
                # Through yt-dlp, like the title: the code comes from the site and could be a path.
                path = ydl.prepare_filename(info, outtmpl="%(id)s.%(ext)s")
                stem = path[:path.rindex(".")]
            folder, title = os.path.split(stem)
            if title.startswith("."):  # a Mac hides such files
                stem = os.path.join(folder, title.lstrip(" ."))
            stem += part
            return stem + "_" if re.fullmatch(RESERVED, os.path.basename(stem)) else stem

        def numbered(stem, quality, ending):
            """Every name a video with this title may have been saved under."""
            yield stem + ending
            if quality:
                yield f"{stem} ({quality}){ending}"
            for number in itertools.count(2):
                yield f"{stem} ({number}){ending}"
                if number >= 99 and not os.path.exists(f"{stem} ({number}){ending}"):
                    break  # past 99 only as far as there are files, and then the first free name

        def look_at(info):
            """Works out what this file is called, what is written inside it, and what would be the same file."""
            own = sound_ending(info)
            info["label"] = info["called"] = ""  # what is noted inside, and what the name says if it has to differ
            # "same": file type -> the notes that count as already saved
            if item.kind == "gif":
                item.ext, info["same"] = "gif", {"gif": ("",)}
            elif item.kind in VIDEO:
                item.ext = item.kind if item.kind != "original" else cut_ending(item.kind, info) if part else info["ext"]
                item.got = info["label"] = info["called"] = quality_label(info)
                info["same"] = {item.ext: (info["label"],)}
            elif item.kind == "mp3":
                item.ext, info["called"] = "mp3", item.quality + " kbps"
                fits = ("", DEFAULT_SOUND + " kbps")  # every MP3 from before 1.0 has the usual quality, and doesn't say so
                if own != "mp3":  # an MP3 is copied, whatever was asked
                    item.got = item.quality
                    if item.quality != DEFAULT_SOUND:
                        info["label"], fits = info["called"], (info["called"],)
                info["same"] = {"mp3": (*fits, *OWN)}
            elif item.kind in ("m4a", "wav"):
                item.ext = item.kind
                info["same"] = {item.kind: ("", *OWN)}
            else:
                item.ext = own
                info["label"] = info["called"] = OWN[0]
                info["same"] = dict.fromkeys(SONG_FILES, OWN)
                if own:  # an M4A, say, is the same file if it was asked for as M4A
                    info["same"][own] = ("", *OWN)
            info["notes"] = notes(info, songs=item.kind in AUDIO)

        def saved(path):
            item.path = item.path or path
            try:
                item.size += os.path.getsize(path)
            except OSError:  # gone already, or on a drive that is
                pass

        def check(info, *, incomplete=False):
            """Runs once the formats are chosen, just before each video is saved."""
            go_on()
            if incomplete:
                return None
            with self._changed:
                item.known, item.percent = True, 0
                if item.name == item.url and info.get("title") and not item.whole:
                    item.name = info["title"]  # a playlist that didn't name its videos
                self._changed.notify_all()
            refuse_live(info)
            if item.kind == "gif" and info.get("vcodec") == "none":
                raise ValueError(NO_PICTURE)
            whole = info.get("duration") or 0
            stop = min(item.end or whole, whole or item.end)
            if part:
                if whole and item.start >= whole:
                    raise ValueError(too_late(item.start, whole))
                info["cut_note"] = f"#{item.start}-{item.end}"
            look_at(info)
            working = os.path.splitext(ydl.prepare_filename(info))[0]
            older = working[:-len(mark)] + "." + item.kind
            if not part and (item.kind == "mp4" or item.kind == "mp3" and not info["label"]) and os.path.exists(older):
                saved(older)  # by an early version, with the code in its name
                return "already saved"
            for ending, fits in info["same"].items():
                for path in numbered(clean_name(info), info["called"], "." + ending):
                    if os.path.exists(path) and stamp.read(path) in [(video_of(info), quality) for quality in fits]:
                        saved(path)
                        return "already saved"
            item.length += max(round((stop or 0) - item.start), 0)
            wanted[os.path.basename(working)] = info
            files.add(working)  # so a cancel can find the picture too, which is saved before the song
            forget_position([working])  # from an earlier try, or from an app that was closed in the middle
            WORKER.chapters = ""
            chapters = chapter_list(info, item.start, stop) if item.kind in VIDEO and item.kind != "gif" else ""
            if chapters:
                try:
                    os.makedirs(item.folder, exist_ok=True)
                    with open(working + ".chapters", "w", encoding="utf-8") as file:
                        file.write(chapters)
                    WORKER.chapters = working + ".chapters"
                except OSError:  # what is wrong with the folder shows when the video itself is saved
                    pass
            write = [*info["notes"], "-id3v2_version", "3"]  # Windows reads this kind of MP3 details best
            args = {step + "+ffmpeg_o": write for step in ("merger", "repack", "cut", "extractaudio", "fixupm4a", "fixupm3u8")}
            if item.kind == "wav":
                args["extractaudio+ffmpeg_o"] = write + BIG_WAV
            ydl.params["postprocessor_args"] = args
            if part and only_part and worth_it(info, whole, stop - item.start):
                info["section_start"], info["section_end"] = item.start, stop
                item.follow(working + ".progress", stop - item.start)
                how = [*AS_IT_IS, "-vn"] if item.kind in AUDIO else cut_options(info["ext"], info)
                ydl.params["external_downloader_args"] = {
                    "ffmpeg_i": ["-rw_timeout", "20000000", "-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "5"],
                    "ffmpeg_o": [*how, "-map_chapters", "-1", *item.report()]}
            return None

        def final_name(path):
            """Gives a finished file its clean name, never on top of another file."""
            working, ending = os.path.splitext(path)
            info = wanted.get(os.path.basename(working))
            if info is None:
                return
            stem = clean_name(info)
            target = stem + ending
            if os.path.exists(target):
                # The same video in another quality is labelled; a different video is numbered.
                same = stamp.read(target)[0] == video_of(info)
                names = list(numbered(stem, info["called"] if same else "", ending))
                target = next(n for n in names if not os.path.exists(n))
            go_on()  # only now: a cancel also ends the look into that other file, and then the name would be wrong
            patiently(os.replace, path, target)
            item.fetched = True
            saved(target)

        def worth_it(info, whole, length):
            """A short part of a long video: FFmpeg can fetch just that. Slower per minute, so not for more than two."""
            plain = all(f.get("protocol") in ("http", "https") and not f.get("impersonate") for f in info.get("requested_formats") or [info])
            return plain and whole - length > 240 and length <= 120

        part = item.part_name(".", "-") and f" ({item.part_name('.', '-')})"  # as it is in the file's name: " (1.05-2.30)"
        only_part = True  # until that has failed once
        wanted = {}  # working name -> what is known about that video
        # Working names carry the video's code, the quality and the type, so two downloads can't mix.
        mark = part + ("" if item.kind in ("mp3", "mp4") else " " + item.kind) + (TEMP if item.kind in AUDIO else TEMP_VIDEO)
        working_name = WORKING_NAME.replace(".%(ext)s", "%(label& {}|)s" + mark + ".%(ext)s")
        name = NAME
        if item.prefix:  # playlist files sit one folder deeper: stay under Windows' path limit
            name, working_name = (n.replace(".150B", ".100B") for n in (name, working_name))
        options = {
            **QUIET,
            "retries": 5,  # without these, one hiccup ends the download, or leaves a hole in the video
            "fragment_retries": 5,
            "skip_unavailable_fragments": False,  # a video with a piece missing is not saved at all
            "file_access_retries": 10,  # antivirus and OneDrive hold on to new files for a moment
            "retry_sleep_functions": {"http": pause, "fragment": pause, "file_access": lambda n: 0.3},
            "concurrent_fragment_downloads": 3,  # see forget_position()
            "paths": {"home": item.folder},
            "outtmpl": {"default": item.prefix + working_name},
            "noplaylist": not item.whole,
            "progress_hooks": [progress],
            "postprocessor_hooks": [processing],
            "post_hooks": [final_name],
            "match_filter": check,
        }
        if item.kind in AUDIO:
            # An M4A is best taken from the site as it is. Without one (Dolby
            # sound can be called M4A too), it is made from the best sound.
            ready = "bestaudio[ext=m4a][acodec!^=?ec-3][acodec!^=?ac-3]/bestaudio[acodec^=mp4a]/" if item.kind == "m4a" else ""
            options["format"] = ready + "bestaudio/best"
            if item.cover:
                options["writethumbnail"] = True
                options["allow_playlist_files"] = False
        elif item.kind == "gif":
            options["format"], options["format_sort"] = gif_format(), ["res", "hdr:sdr", "vcodec:h264"]
        else:
            res = "res" if item.quality == "best" else f"res:{int(item.quality)}"
            options["format"] = video_format(item.quality)
            options["format_sort"] = [res]
            if item.kind == "mp4":
                options["format_sort"] += ["vcodec:h264", "acodec:aac"]
            elif part:  # it is written anew, for screens of every kind
                options["format_sort"] += ["hdr:sdr"]
            if item.kind in ("mp4", "mkv"):
                options["merge_output_format"] = item.kind
        if part and item.kind in VIDEO:
            options["force_keyframes_at_cuts"] = True  # right to the second. Sound can be cut anywhere.
        WORKER.unwanted, WORKER.chapters = unwanted, ""
        with yt_dlp.YoutubeDL(options) as ydl:
            if part:
                ydl.add_post_processor(CutPP(ydl, item, lambda: self._closing))
            elif item.kind in ("mp4", "mkv"):
                ydl.add_post_processor(RepackPP(ydl, item, lambda: self._closing))
            if item.kind in AUDIO:
                ydl.add_post_processor(FFmpegExtractAudioPP(ydl, "best" if item.kind == "audio" else item.kind, item.quality or DEFAULT_SOUND))
            stamp = Stamp(ydl)
            ydl.add_post_processor(stamp)
            if item.cover:
                ydl.add_post_processor(SquareCover(ydl, item))  # last, because FFmpeg can't copy an Opus file with a picture
            go_on()
            if look:
                try:
                    for cookie in look.cookies:
                        ydl.cookiejar.set_cookie(cookie)
                    ydl.process_ie_result(look.info, download=True)  # what extract_info() does after a lookup
                    return
                except Exception as error:
                    if unwanted() or re.search(OUR_SIDE, str(error).lower()):
                        raise
                item.state, item.percent, item.clock = "downloading", 0, None  # the addresses may have run out: ask the site again
            try:
                ydl.download([item.url])
            except Exception as error:
                if not item.clock or unwanted() or re.search(OUR_SIDE, str(error).lower()):
                    raise
                only_part = False  # the site doesn't let FFmpeg fetch a part, so take all of it and cut it here
                item.state, item.percent, item.clock = "downloading", 0, None
                ydl.download([item.url])


def working_stems(files):
    return {found.group() for found in map(WORKING.match, files) if found}


def forget_position(files):
    """Makes a video that comes in pieces start all over.

    With several pieces at once, yt-dlp notes a place that is further on than what it has really written,
    so going on from there would leave a hole in the video.
    """
    for stem in working_stems(files):
        for note in glob.glob(glob.escape(stem) + "*.ytdl"):
            for piece in (note, *glob.glob(glob.escape(note[:-5] + ".part") + "*")):
                try:
                    os.remove(piece)
                except OSError:
                    pass


def remove_leftovers(files, keep_started=False):
    """Deletes the working files of a download, never a finished file.

    After a failure, what was already downloaded is kept, so that a retry can go on from there.
    """
    stems = working_stems(files)
    started = tuple(name for name in files if name not in stems)
    for wait in (0.2, 0.5, 1, 0):  # a virus scanner may be looking at one of them
        pieces = [piece for stem in stems for piece in glob.glob(glob.escape(stem) + "*")
                  if not (keep_started and piece.startswith(started))]
        for piece in pieces:
            try:
                os.remove(piece)
            except OSError:
                pass
        if not any(map(os.path.exists, pieces)):
            break
        time.sleep(wait)
