"""What was saved so far: the history, the stats and the achievements.

All of it is in history.json, beside the app, and none of it ever leaves this Mac.
"""
import json
import os
import re
import threading
import time
from pathlib import Path

import recovery
from downloader import AUDIO, VIDEO, site_of

MOST = 5000   # rows in the history. Older ones go, the stats keep counting them.
PAGE = 100    # rows the window gets at a time
SITES = {"youtube.com": "YouTube", "tiktok.com": "TikTok", "instagram.com": "Instagram", "x.com": "X", "facebook.com": "Facebook",
         "soundcloud.com": "SoundCloud", "twitch.tv": "Twitch", "clips.twitch.tv": "Twitch", "vimeo.com": "Vimeo", "reddit.com": "Reddit",
         "dailymotion.com": "Dailymotion", "bandcamp.com": "Bandcamp"}
TEXTS = ("name", "tag", "site", "url", "path", "folder", "kind", "quality", "prefix", "cut")
NUMBERS = ("id", "at", "size", "length", "start", "end")
COUNTS = ("count", "songs", "bytes", "seconds", "rescued", "pets")  # these only ever go up
TALLIES = ("days", "sites", "types", "kinds")                       # name -> how often

BIG_PASTE, BIG_LIST = 10, 50  # links at once, and videos from one playlist
PETS = 10
THEMES = 15

# What there is to earn: name, what for, how much it takes, how far it is.
ACHIEVEMENTS = {
    "first": ("First catch", "Your very first download", 1, lambda d: d["count"]),
    "night": ("Night prowler", "Download between 3 and 5 at night", 1, lambda d: "night" in d["marks"]),
    "snip": ("Snip snip", "Save only a part of something", 1, lambda d: "snip" in d["marks"]),
    "gif": ("Purrpetual motion", "Make a GIF", 1, lambda d: d["kinds"].get("gif", 0)),
    "eyes": ("Cat eyes", "Save a 4K video", 1, lambda d: "4k" in d["marks"]),
    "paws": ("Quick paws", f"Paste {BIG_PASTE} links at once", 1, lambda d: "paste" in d["marks"]),
    "lives": ("Nine lives", "Rescue 9 failed downloads", 9, lambda d: d["rescued"]),
    "pitch": ("Purrfect pitch", "Save 100 songs", 100, lambda d: d["songs"]),
    "themes": ("Chameleon", f"Try all {THEMES} themes", THEMES, lambda d: len(d["themes"])),
    "herd": ("Herding cats", f"Save a playlist of {BIG_LIST} or more", 1, lambda d: "playlist" in d["marks"]),
    "types": ("Curiosity", "Use every file type once", len(VIDEO + AUDIO), lambda d: sum(kind in d["kinds"] for kind in VIDEO + AUDIO)),
    "hoard": ("Hoarder", "Save 100 GB", 100, lambda d: int(d["bytes"] / 2**30 * 10) / 10),
    "couch": ("Couch cat", "Save 100 hours of playing time", 100, lambda d: d["seconds"] // 3600),
    "alley": ("Alley cat", "Save from 5 different sites", 5, lambda d: len(d["sites"])),
    "top": ("Top cat", "1,000 downloads", 1000, lambda d: d["count"]),
    "pet": ("Good human", f"Pet the cat {PETS} times", PETS, lambda d: d["pets"]),
}
SECRET = "pet"  # not told until it is earned


class History:
    def __init__(self, file):
        self._file = Path(file)
        self._lock = threading.RLock()
        self._data, self._stamp = None, ()  # what the file says, and which version of it that was
        self._late = []      # what couldn't be written yet, because another program held the file
        self.version = 0     # goes up with every change
        self.news = []       # what was earned since the app opened

    # ---- the file ----

    def _load(self):
        """An OSError means that the file is there, but can't be read right now."""
        try:
            info = self._file.stat()
            stamp = info.st_mtime_ns, info.st_size
        except FileNotFoundError:
            stamp = ()
        if self._data is None or stamp != self._stamp:  # a second window can have written in it
            try:
                found = json.loads(recovery.patiently(self._file.read_bytes)) if stamp else {}
            except (ValueError, RecursionError, FileNotFoundError):  # damaged: that must never stop the app
                found = {}
            self._data, self._stamp = tidy(found), stamp
        return self._data

    def _change(self, *steps):
        """Runs the steps on what is in the file, and writes it. They wait for next time if that isn't possible."""
        with self._lock:
            self._late += steps
            try:
                data = self._load()
                steps, self._late = self._late, []
                for step in steps:
                    step(data)
                self._reward(data)
                self.version += 1
                recovery.write(self._file, json.dumps(data, separators=(",", ":")).encode())
                info = self._file.stat()
                self._stamp = info.st_mtime_ns, info.st_size
                return True
            except OSError:  # what is in memory is right, and goes along with the next change
                return False

    def _reward(self, data):
        for name, (title, text, goal, measure) in ACHIEVEMENTS.items():
            if name not in data["earned"] and measure(data) >= goal:
                data["earned"][name] = int(time.time())
                self.news.append({"number": len(self.news) + 1, "id": name, "name": title, "text": text})

    def _look(self):
        """What there is to show. An empty history if it can't be read."""
        try:
            return self._load()
        except OSError:
            return self._data or tidy({})

    def flush(self):
        """The app is closing: whatever couldn't be written gets one more try."""
        with self._lock:
            if self._late:
                self._change()

    # ---- what happens in the app ----

    def saved(self, row):
        """row is Item.record(): a download that has just finished."""
        now = time.time()

        def step(data):
            if not data["on"]:
                return
            site = site_of(row["url"])
            site = SITES.get(site, site)
            title = re.sub(r"[\x00-\x1f\x7f\ud800-\udfff]", "", " ".join(row["name"].split()))[:1000]  # it can be a whole caption
            data["rows"].append({**{name: row[name] for name in TEXTS + NUMBERS if name in row}, "name": title or row["url"], "cover": row["cover"], "whole": row["whole"],
                                 "id": data["next"], "at": int(now), "site": site})
            data["next"] += 1
            del data["rows"][:-MOST]
            for name, more in (("count", 1), ("songs", row["kind"] in AUDIO), ("bytes", row["size"]), ("seconds", row["length"]), ("rescued", row["rescued"])):
                data[name] += int(more)
            for name, what in (("days", time.strftime("%Y-%m-%d", time.localtime(now))), ("sites", site), ("kinds", row["kind"]), ("types", row["tag"].split(" ")[0].strip(","))):
                data[name][what] = data[name].get(what, 0) + 1
            sharp = re.search(r"(\d{4})p", row["tag"])
            for mark, true in (("night", time.localtime(now).tm_hour in (3, 4)), ("snip", row["cut"] and row["kind"] != "gif"),
                               ("4k", sharp and int(sharp[1]) >= 2160), ("playlist", row["crowd"] >= BIG_LIST)):
                if true:
                    mark_as(data, mark)
        self._change(step)

    def pasted(self, links):
        if links >= BIG_PASTE:
            self._once(lambda data: "paste" in data["marks"], lambda data: mark_as(data, "paste"))

    def used_themes(self, *names):
        def step(data):
            data["themes"] += [name for name in dict.fromkeys(names) if name not in data["themes"]]
        self._once(lambda data: set(names) <= set(data["themes"]), step)

    def pet(self):
        def step(data):
            data["pets"] += 1
        before = len(self.news)
        self._once(lambda data: data["pets"] >= PETS, step)
        return any(one["id"] == SECRET for one in self.news[before:])

    def _once(self, known, step):
        """Something that only counts for an achievement. Nothing is written if that is known already."""
        with self._lock:
            data = self._look()
            if data["on"] and not known(data):
                self._change(step)

    # ---- what the window asks for ----

    def page(self, words="", before=None):
        """The newest rows with all these words in them, or the ones that come after row "before"."""
        words = words.casefold().split()
        with self._lock:
            data, found, more = self._look(), [], False
            for row in reversed(data["rows"]):
                if before is not None and row["id"] >= before:
                    continue
                text = f"{row['name']} {row['site']} {row['tag']}".casefold()
                if all(word in text for word in words):
                    if len(found) == PAGE:
                        more = True
                        break
                    found.append({name: row[name] for name in ("id", "name", "tag", "site", "at", "size", "cut")})
            return {"rows": found, "more": more, "all": len(data["rows"]), "on": data["on"]}

    def row(self, row_id):
        with self._lock:
            return next((dict(row) for row in self._look()["rows"] if row["id"] == row_id), None)

    def remove(self, row_id):
        def step(data):
            data["rows"] = [row for row in data["rows"] if row["id"] != row_id]
        return self._change(step)

    def clear(self):
        def step(data):
            data["rows"] = []
        return self._change(step)

    def switch(self, on):
        def step(data):
            data["on"] = bool(on)
        return self._change(step)

    def stats(self):
        with self._lock:
            data = self._look()
            now = time.localtime()
            months = [divmod(now.tm_year * 12 + now.tm_mon - 1 - ago, 12) for ago in range(11, -1, -1)]
            each = {}
            for day, number in data["days"].items():
                each[day[:7]] = each.get(day[:7], 0) + number
            longest = max(data["rows"], key=lambda row: row["length"], default=None)
            busiest = max(data["days"].items(), key=lambda day: day[1], default=None)
            return {**{name: data[name] for name in ("count", "songs", "bytes", "seconds")},
                    "months": [[f"{year}-{month + 1:02d}", each.get(f"{year}-{month + 1:02d}", 0)] for year, month in months],
                    "sites": top_three(data["sites"]), "types": top_three(data["types"]),
                    "longest": [longest["name"], longest["length"]] if longest and longest["length"] else None, "busiest": busiest}

    def achievements(self):
        """The earned ones first."""
        with self._lock:
            data, listed = self._look(), []
            for name, (title, text, goal, measure) in ACHIEVEMENTS.items():
                earned = name in data["earned"]
                hidden = name == SECRET and not earned
                listed.append({"id": "secret" if hidden else name, "name": "Secret" if hidden else title, "text": "Find out yourself" if hidden else text,
                               "earned": earned, "goal": 0 if hidden or goal == 1 else goal, "now": 0 if hidden else min(measure(data), goal)})
            return sorted(listed, key=lambda one: not one["earned"])


def mark_as(data, mark):
    if mark not in data["marks"]:
        data["marks"].append(mark)


def top_three(tally):
    """The three biggest, or two and all the others together."""
    names = sorted(tally.items(), key=lambda one: -one[1])
    if len(names) > 3:
        names = [*names[:2], ("Others", sum(number for _, number in names[2:]))]
    return [list(one) for one in names]


def tidy(data):
    """What was in the file, with everything in it that the rest counts on. It is a file, so anything can be in there."""
    data = data if isinstance(data, dict) else {}

    def number(value):
        return value if type(value) is int and 0 <= value < 2**60 else 0

    def text(value, most=4000):
        return value if isinstance(value, str) and len(value) <= most and not re.search(r"[\x00-\x1f\x7f\ud800-\udfff]", value) else ""

    def listed(name):
        return data[name] if isinstance(data.get(name), list) else []

    new = {"on": data.get("on") is not False, **{name: number(data.get(name)) for name in COUNTS}}
    rows, last = [], 0
    for row in listed("rows")[-MOST:]:
        if not isinstance(row, dict) or number(row.get("id")) <= last or not text(row.get("name")) or not os.path.isabs(text(row.get("path"))):
            continue
        last = row["id"]
        rows.append({**{name: text(row.get(name)) for name in TEXTS}, **{name: number(row.get(name)) for name in NUMBERS},
                     "at": min(number(row.get("at")), 2**35), "cover": row.get("cover") is True, "whole": row.get("whole") is True})
    new["rows"], new["next"] = rows, max(number(data.get("next")), last + 1)
    for name in TALLIES:
        tally = data[name] if isinstance(data.get(name), dict) else {}
        new[name] = {key: number(value) for key, value in tally.items() if text(key, 300) and number(value)
                     and (name != "days" or re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", key))}
    new["themes"], new["marks"] = ([*dict.fromkeys(filter(None, (text(one, 40) for one in listed(name)[:100])))] for name in ("themes", "marks"))
    earned = data["earned"] if isinstance(data.get("earned"), dict) else {}
    new["earned"] = {name: number(earned[name]) for name in ACHIEVEMENTS if name in earned}
    return new
