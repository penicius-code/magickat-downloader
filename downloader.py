"""The download queue. Nothing in here touches the window.

Two background workers share one list: the reader looks up each new link (and
unpacks playlists into one row per video), the downloader saves them in order.
"""
import gc
import glob
import itertools
import os
import re
import sys
import threading
from dataclasses import dataclass, replace
from urllib.parse import urlparse

import yt_dlp
from yt_dlp.postprocessor import EmbedThumbnailPP, FFmpegPostProcessor
from yt_dlp.utils import DownloadCancelled, PagedList, prepend_extension

MAX_LIST = 500  # most videos taken from a single playlist link
NAME = "%(title,id).150B.%(ext)s"                    # what a saved file is called
WORKING_NAME = "%(title,id).150B [%(id)s].%(ext)s"   # what it is called until it is finished
QUALITIES = ("best", "2160", "1440", "1080", "720", "480", "360", "240", "144")
DEFAULT_QUALITY = "1080"  # playlist folders only mention the quality when it isn't this one
# Downloads happen under working names, so they can never overwrite or delete a file you already have.
TEMP = ".temp-audio"
TEMP_VIDEO = ".temp-video"
RESERVED = r"(?i)(con|prn|aux|nul|com\d|lpt\d)(\..*)?"  # names Windows won't accept
UNFINISHED = ("reading", "waiting", "downloading", "processing")


def explain(error):
    """Turn the most common yt-dlp errors into plain sentences."""
    low = error.lower()
    if "/photo/" in low and "unsupported url" in low:
        return "TikTok photo posts aren't supported, only videos."
    if "instagram" in low and ("empty media" in low or "login" in low):
        return "Instagram wouldn't share this post. It may be private or need a login. Updating the app can help too."
    if "there is no video in this post" in low:
        return "This post has no video. Photos aren't supported."
    if "private video" in low:
        return "This video is private."
    return error.replace("ERROR: ", "")[:250]


def folder_name(title, tail=""):
    """A playlist title made safe to use as a Windows folder name."""
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", title or "").strip(" .")[:60 - len(tail)].strip(" .")
    text = " ".join(text.split())
    if os.path.expandvars(text) != text:  # yt-dlp would swap things like %TEMP% for real paths
        text = re.sub(r"[%$]", "", text)
    if not text or re.fullmatch(RESERVED, text):
        return "Playlist" + tail
    return text + tail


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


class SquareCover(FFmpegPostProcessor):
    """Cuts the middle square out of the video's picture and puts it in the MP3.

    A missing or broken picture never fails the song: it is just saved without one.
    """

    def __init__(self, downloader, item):
        super().__init__(downloader)
        self._item = item

    def run(self, info):
        unwanted = []
        try:
            picture = [t for t in info.get("thumbnails") or [] if t.get("filepath")][-1]
            original = picture["filepath"]
            square = os.path.splitext(original)[0] + ".cover.jpg"
            self.run_ffmpeg(original, square, ["-vf", "crop='min(iw,ih)':'min(iw,ih)'", "-frames:v", "1", "-q:v", "2"])
            picture["filepath"] = square
            unwanted = [original]
            unwanted += EmbedThumbnailPP(self._downloader).run({**info, "thumbnails": [picture]})[0]
        except Exception:
            self._item.bare = True
        return unwanted, info


def video_of(info):
    """Names the video itself, however its title reads."""
    site = info.get("extractor_key") or ""
    if site in ("Generic", "HTML5MediaEmbed", "QuotedHTML"):
        # Here the id is only the page's file name, so the page's address is needed too.
        address = urlparse(info.get("webpage_url") or "")
        site += f" {address.netloc}{address.path}"
    return f"{site}:{info.get('id')}"


class Stamp(FFmpegPostProcessor):
    """Writes inside the file which video (and quality) it is.

    File names are only the title, so this is how two videos with the same title are told apart.
    """

    def run(self, info):
        path = info["filepath"]
        working = prepend_extension(path, "temp")
        note = f"{video_of(info)}|{info.get('label') or ''}"
        extra = ["-id3v2_version", "3"] if path.endswith(".mp3") else ["-movflags", "+faststart"]
        try:
            self.run_ffmpeg(path, working, [*self.stream_copy_opts(), "-metadata", "comment=" + note, *extra])
            os.replace(working, path)
        except Exception:  # the file itself is fine, it just goes without the note
            if os.path.exists(working):
                os.remove(working)
        return [], info

    def read(self, path):
        """(video, quality) from a saved file, or (None, None) if it wasn't noted."""
        try:
            tags = self.get_metadata_object(path)["format"].get("tags") or {}
        except Exception:
            return None, None
        note = next((value for key, value in tags.items() if key.lower() == "comment"), "")
        video, found, quality = note.rpartition("|")
        return (video, quality) if found else (None, None)


class Logger:
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


QUIET = {"quiet": True, "no_warnings": True, "noprogress": True, "logger": Logger()}


@dataclass(eq=False)
class Item:
    id: int
    url: str
    kind: str                # "mp4" or "mp3"
    quality: str             # one of QUALITIES: the most the person wants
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
    cover: bool = False      # put a picture inside the MP3
    bare: bool = False       # a cover was wanted, but there was none to use
    batch: int = 0           # which run of downloads the row belongs to
    path: str = ""           # the saved file (the first one, if the row is several videos)

    def public(self):
        asked = {"best": "best", "2160": "4K"}.get(self.quality, self.quality + "p")
        if self.state == "done":
            asked = ""  # a bare video file may not say its size, so don't claim one
        tag = f"MP4 {self.got or asked}".strip()
        if self.kind == "mp3":
            tag = "MP3, no cover" if self.bare else "MP3"
        return {"id": self.id, "name": self.name, "tag": tag, "state": self.state, "percent": self.percent,
                "speed": self.speed, "eta": self.eta, "part": self.part, "error": self.error,
                "existed": self.state == "done" and not self.fetched,
                "saved": self.state == "done" and bool(self.path)}


class DownloadQueue:
    def __init__(self):
        self._items = []
        self._ids = itertools.count(1)
        self._batch = 0
        self._changed = threading.Condition()
        self._notice = {"id": 0, "text": "", "sticky": False}
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._downloader, daemon=True).start()

    # ---- what the window can ask for ----

    def say(self, text, sticky=False):
        with self._changed:
            self._notice = {"id": self._notice["id"] + 1, "text": text, "sticky": sticky}

    def add(self, links, kind, quality, folder, cover=False):
        """links is a list of (url, whole_playlist) pairs."""
        skipped = 0
        with self._changed:
            self._new_batch_if_idle()
            for url, whole in links:
                picture = cover and kind == "mp3"
                same = (url, kind, quality, whole, picture)
                if any((i.url, i.kind, i.quality, i.whole, i.cover) == same and i.state in UNFINISHED for i in self._items):
                    skipped += 1
                    continue
                self._items.append(Item(next(self._ids), url, kind, quality, folder, name=url, whole=whole,
                                        cover=picture, batch=self._batch))
            self._changed.notify_all()
        if skipped:
            self.say("That link is already in the queue.")

    def remove(self, item_id):
        """Removes a row. If it is downloading, this also cancels it."""
        self._drop(lambda i: i.id == item_id)

    def path_of(self, item_id):
        """Where a finished row was saved, or "" if there is no such row."""
        with self._changed:
            return next((i.path for i in self._items if i.id == item_id and i.state == "done"), "")

    def stop_all(self):
        """Stops everything, but leaves the rows, so each can still be downloaded with its retry button."""
        with self._changed:
            for at, i in enumerate(self._items):
                if i.state in UNFINISHED:
                    # The workers let go of the old item; the list keeps a fresh one in its place.
                    self._items[at] = replace(i, state="stopped", percent=0, speed=0, eta=0, part="", error="",
                                              got="", fetched=False, bare=False, path="")
                    i.cancelled = True
            self._changed.notify_all()

    def clear_list(self):
        """Removes every row that is saved, failed or stopped. What is still to do stays."""
        self._drop(lambda i: i.state not in UNFINISHED)

    def retry(self, item_id):
        with self._changed:
            for i in self._items:
                if i.id == item_id and i.state in ("failed", "stopped"):
                    i.state, i.error, i.percent, i.got = ("waiting" if i.read else "reading"), "", 0, ""
                    i.bare, i.path = False, ""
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
            return {"items": rows, "already": already, "notice": self._notice}

    # ---- the workers ----

    def _drop(self, matches):
        with self._changed:
            for i in self._items:
                if matches(i):
                    i.cancelled = True
            self._items = [i for i in self._items if not i.cancelled]
            self._changed.notify_all()

    def _finish(self, item, state, error=""):
        with self._changed:
            item.state, item.error, item.speed, item.eta, item.part = state, error, 0, 0, ""
            if state == "done":
                item.percent = 100
            self._changed.notify_all()

    def _reader(self):
        while True:
            with self._changed:
                item = self._changed.wait_for(
                    lambda: next((i for i in self._items if i.state == "reading"), None))
            try:
                self._read(item)
            except Exception as error:
                self._finish(item, "failed", explain(str(error)))

    def _read(self, item):
        with yt_dlp.YoutubeDL({**QUIET, "noplaylist": not item.whole}) as ydl:
            info = ydl.extract_info(item.url, download=False, process=False)
            for _ in range(3):  # follow redirects such as a video link inside a playlist
                if info.get("_type") != "url":
                    break
                info = ydl.extract_info(info["url"], download=False, process=False, ie_key=info.get("ie_key"))
            if info.get("_type") not in ("playlist", "multi_video"):
                self._ready(item, info.get("title"), whole=False)
                return
            found = []
            for entry in itertools.islice(self._walk(info.get("entries")), MAX_LIST + 1):
                if item.cancelled:
                    return
                found.append(entry)

        title = info.get("title") or "Playlist"
        if not found:
            raise ValueError("That playlist is empty.")
        links = [e.get("url") for e in found if e.get("_type") in ("url", "url_transparent")]
        if len(links) != len(found) or not all(str(link).startswith("http") for link in links):
            # The videos have no links of their own (an Instagram carousel, say): keep one row.
            self._ready(item, f"{title} ({len(found)} videos)", whole=True)
            return

        cut = len(found) > MAX_LIST
        found = found[:MAX_LIST]
        tail = ""  # a playlist inside a playlist is already inside a labelled folder
        if not item.depth:  # "Angel mp4", "Angel mp4 720p", "Angel mp3", "Angel mp3 - no cover"
            tail = " " + item.kind
            if item.kind == "mp3" and not item.cover:
                tail += " - no cover"
            if item.kind == "mp4" and item.quality != DEFAULT_QUALITY:
                tail += " " + {"best": "best", "2160": "4K"}.get(item.quality, item.quality + "p")
        folder = os.path.join(item.folder, folder_name(title, tail))
        width = max(2, len(str(len(found))))
        rows = []
        for number, entry in enumerate(found, 1):
            nested = entry.get("ie_key") == "YoutubeTab" and item.depth < 2  # a playlist inside a playlist
            rows.append(Item(next(self._ids), entry["url"], item.kind, item.quality, folder,
                             name=entry.get("title") or entry["url"], prefix=f"{number:0{width}d} - ",
                             state="reading" if nested else "waiting", whole=nested,
                             depth=item.depth + 1, read=not nested, cover=item.cover, batch=item.batch))
        with self._changed:
            if item not in self._items:
                return
            at = self._items.index(item)
            self._items[at:at + 1] = rows
            self._changed.notify_all()
        amount = f"the first {MAX_LIST}" if cut else str(len(rows))
        self.say(f"Added {amount} videos from \u201c{title}\u201d.")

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

    def _ready(self, item, title, whole):
        with self._changed:
            item.name = title or item.name
            item.whole, item.read, item.state = whole, True, "waiting"
            self._changed.notify_all()

    def _next_download(self):
        """The first row still to do, but only once the reader has finished with it."""
        first = next((i for i in self._items if i.state in ("reading", "waiting")), None)
        return first if first and first.state == "waiting" else None

    def _downloader(self):
        while True:
            with self._changed:
                item = self._changed.wait_for(self._next_download)
                item.state, item.percent = "downloading", 0
            files = set()
            try:
                self._download(item, files)
                self._finish(item, "done")
            except DownloadCancelled:
                pass
            except Exception as error:
                self._finish(item, "failed", explain(str(error)))
            # Outside the "except" so that Windows has let go of the half-written files.
            if item.cancelled:
                gc.collect()
                remove_leftovers(files)
            elif item.cover:
                remove_pictures(files)  # normally gone already; a failed download leaves one

    def _download(self, item, files):
        def progress(d):
            files.update(f for f in (d.get("tmpfilename"), d.get("filename")) if f)
            if item.cancelled:
                raise DownloadCancelled()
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
            if item.kind == "mp4" and info.get("acodec") == "none":    # picture: first 90%
                percent *= 0.9
            elif item.kind == "mp4" and info.get("vcodec") == "none":  # sound: last 10%
                percent = 90 + percent * 0.1
            item.state, item.percent = "downloading", int(percent)
            item.speed, item.eta = d.get("speed") or 0, int(d.get("eta") or 0)

        def processing(d):
            if item.cancelled:
                raise DownloadCancelled()
            if d["status"] == "started":
                item.state = "processing"

        def clean_name(info):
            """The full path this video should end up with, without the extension."""
            path = ydl.prepare_filename(info, outtmpl=item.prefix + name)
            stem = os.path.splitext(path)[0]
            title = os.path.basename(stem)
            if not title.strip(" ."):
                return os.path.join(os.path.dirname(stem), str(info.get("id")))
            if sys.platform == "darwin" and title.startswith("."):  # a Mac hides such files
                stem = os.path.join(os.path.dirname(stem), title.lstrip(" ."))
            return stem + "_" if re.fullmatch(RESERVED, title) else stem

        def numbered(stem, quality, ending):
            """Every name a video with this title may have been saved under."""
            yield stem + ending
            if quality:
                yield f"{stem} ({quality}){ending}"
            for number in range(2, 100):
                yield f"{stem} ({number}){ending}"

        def check(info, *, incomplete=False):
            """Runs once the formats are chosen, just before each video is saved."""
            if incomplete:
                return None
            if item.kind == "mp4":
                item.got = info["label"] = quality_label(info)
            quality, ending = info.get("label") or "", "." + item.kind
            working = os.path.splitext(ydl.prepare_filename(info))[0]
            older = working[:-len(TEMP if item.kind == "mp3" else TEMP_VIDEO)] + ending
            if os.path.exists(older):  # saved by an earlier version, with the code in its name
                item.path = item.path or older
                return "already saved"
            for path in numbered(clean_name(info), quality, ending):
                if os.path.exists(path) and stamp.read(path) == (video_of(info), quality):
                    item.path = item.path or path
                    return "already saved"
            wanted[os.path.basename(working)] = info
            if item.kind == "mp3":
                files.add(working)  # so a cancel can find the picture, saved before the sound
            return None

        def final_name(path):
            """Gives a finished file its clean name, never on top of another file."""
            working, ending = os.path.splitext(path)
            info = wanted.get(os.path.basename(working))
            if info is None:
                return
            stem, quality = clean_name(info), info.get("label") or ""
            target = stem + ending
            if os.path.exists(target):
                # The same video in another quality is labelled; a different video is numbered.
                same = quality and stamp.read(target)[0] == video_of(info)
                names = list(numbered(stem, quality if same else "", ending))
                target = next(n for n in names if not os.path.exists(n))
            os.replace(path, target)
            item.fetched, item.path = True, item.path or target

        wanted = {}  # working name -> what is known about that video
        # Working names carry the video's code (and MP4s their quality), so two downloads can't mix.
        ending = TEMP if item.kind == "mp3" else "%(label& {}|)s" + TEMP_VIDEO
        working_name = WORKING_NAME.replace(".%(ext)s", ending + ".%(ext)s")
        name = NAME
        if item.prefix:  # playlist files sit one folder deeper: stay under Windows' path limit
            name, working_name = (n.replace(".150B", ".100B") for n in (name, working_name))
        options = {
            **QUIET,
            "paths": {"home": item.folder},
            "outtmpl": {"default": item.prefix + working_name},
            "noplaylist": not item.whole,
            "progress_hooks": [progress],
            "postprocessor_hooks": [processing],
            "post_hooks": [final_name],
            "match_filter": check,
        }
        if item.kind == "mp3":
            options["format"] = "bestaudio/best"
            options["postprocessors"] = [
                {"key": "FFmpegExtractAudio", "preferredcodec": "mp3", "preferredquality": "192"}
            ]
            if item.cover:
                options["writethumbnail"] = True
                options["allow_playlist_files"] = False
                options["postprocessors"].append(
                    {"key": "FFmpegThumbnailsConvertor", "format": "jpg", "when": "before_dl"})
        else:
            res = "res" if item.quality == "best" else f"res:{int(item.quality)}"
            options["format"] = video_format(item.quality)
            options["format_sort"] = [res, "vcodec:h264", "acodec:aac"]
            options["merge_output_format"] = "mp4"
            options["postprocessors"] = [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}]
        with yt_dlp.YoutubeDL(options) as ydl:
            if item.cover:
                ydl.add_post_processor(SquareCover(ydl, item))  # runs after the MP3 is made
            stamp = Stamp(ydl)
            ydl.add_post_processor(stamp)
            ydl.download([item.url])


def remove_pictures(files):
    """Deletes the working pictures of an MP3 cover."""
    for name in files:
        if TEMP in name:
            stem = name[:name.index(TEMP)] + TEMP
            for ending in (".jpg", ".jpeg", ".png", ".webp", ".cover.jpg", ".temp.mp3"):
                try:
                    os.remove(stem + ending)
                except OSError:
                    pass


def remove_leftovers(files):
    """Deletes only the half-finished pieces of a cancelled download, never a finished file."""
    remove_pictures(files)
    for name in files:
        pieces = [name + ".part", name + ".ytdl"] + glob.glob(glob.escape(name) + "-Frag*")
        if name.endswith(".part") or TEMP in name or TEMP_VIDEO in name:  # only ever working files
            pieces.append(name)
        if TEMP in name:  # an MP3 that was half converted
            pieces.append(name[:name.index(TEMP)] + TEMP + ".mp3")
        if TEMP_VIDEO in name:  # a video that was half joined together
            stem = name[:name.index(TEMP_VIDEO)] + TEMP_VIDEO
            pieces += [stem + ".mp4", stem + ".temp.mp4"]
        for piece in pieces:
            try:
                os.remove(piece)
            except OSError:
                pass
