"""The window: it shows ui.html and answers its buttons. The queue is downloader.py."""
import json
import os
import threading
import time
import webbrowser
from pathlib import Path

import webview

import history
import mac
import recovery
from downloader import AUDIO, PLAYABLE, QUALITIES, SOUNDS, UNFINISHED, VIDEO, DownloadQueue

THEMES = ("aqua", "chrome", "lime", "bubblegum", "xp",
          "plain", "cone", "nightamp", "deck", "silverblue", "messenger",
          "portal", "cleargreen", "console", "scene")
DEFAULT_THEME = "deck"  # ui.html starts with the same one
SETTINGS = Path(__file__).with_name("settings.json")
HERE = Path(__file__).resolve().parent
ICON = HERE / "logo.icns"
NAME = "Magickat Downloader"
PAGE = "https://github.com/penicius-code/magickat-downloader"  # new versions are here
SIZE, SMALLEST = (520, 570), (460, 460)  # every theme is tested from the smallest size up
DARK = ("bubblegum", "nightamp", "deck", "portal", "cleargreen", "scene")
# What can be picked under Options. "kind" is Video ("mp4") or Audio ("mp3"), the rest are the boxes beside it.
CHOICES = {"kind": ("mp4", "mp3"), "type": VIDEO, "sound": AUDIO, "quality": QUALITIES, "rate": SOUNDS}
EDGES = ("n", "e", "s", "w", "ne", "nw", "se", "sw")


def version():
    """From the list of files that release.py makes. Empty if that list is gone."""
    try:
        manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
        return str(manifest.get("shown") or manifest["version"])  # "version" is only for comparing, see release.py
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""


class Api:
    """Everything the window can call. Names starting with "_" are hidden from it."""

    def __init__(self):
        self._window = None
        self._saving = threading.Lock()  # one at a time, or two changes at once could undo each other
        self._folder, self._lost = str(Path.home() / "Downloads"), False
        last = self._settings().get("folder")
        if last:
            if isinstance(last, str) and os.path.isabs(last) and is_there(last):
                self._folder = last
            else:
                self._lost = True  # an unplugged drive, say. It stays in the settings, for when it is back.
        self._history = history.History(SETTINGS.with_name("history.json"))
        self._queue = DownloadQueue(self._history.saved)
        self._kept = None      # what queue.json says. None: it isn't this window's business
        self._safe = False     # what isn't finished will be there next time
        self._waiting = 0      # how many rows came back from last time
        self._lock = threading.Lock()
        self._turns = 0        # how often something changed that isn't in the queue
        self._leaving = False  # the person said yes to closing
        self._picking = False  # the folder picker is open
        self._greeted = False
        self._before = None    # where the window was before it was made full size
        self._version = version()

    # ---- queue ----

    def add(self, links, kind, quality, cover=True, start=0, end=0):
        """links is a list of [url, whole_playlist] pairs. start and end are the part to save, in seconds; an end
        of 0 is the end of the video. Returns True if anything was accepted."""
        good = [(url.strip(), bool(whole)) for url, whole in links
                if url.strip().lower().startswith(("http://", "https://"))]
        if not good or kind not in VIDEO + AUDIO:  # the queue itself puts an odd quality right
            self._queue.say("Paste a full link that starts with https://")
            return False
        self._queue.add(good, kind, quality, self._folder, bool(cover), start, end)
        self._history.pasted(len(good))
        if len(good) < len(links):
            self._queue.say("Some of that wasn't a link, so I skipped it.")
        return True

    def remove(self, item_id):
        self._queue.remove(item_id)

    def move(self, item_id, before=None):
        self._queue.move(item_id, before)

    def retry(self, item_id):
        self._queue.retry(item_id)

    def clear_list(self):
        self._queue.clear_list()

    def stop_all(self):
        self._queue.stop_all()

    def start_all(self):
        self._queue.start_all()

    def get_state(self, seen=None):
        """Everything the page shows. If nothing has changed since revision "seen", it only says that."""
        if not self._greeted:  # the page asks for this first, so the window works
            self._greeted = True
            self._greet()
        turns, past, earned = self._turns, self._history.version, list(self._history.news)  # before the rest: a change that comes right now is then simply sent once more
        state = self._queue.snapshot()
        state["revision"] += turns + past
        if state["revision"] == seen:
            return {"same": True, "revision": seen}
        # The page is shared with the original, which can update itself. Here that never happens.
        return {**state, "updating": False, "step": "", "version": self._version, "test": False, "kept": self._safe, "past": past, "earned": earned}

    def _greet(self):
        """What there is to say when the app opens."""
        if self._lost:  # stays on screen. The page itself adds how many downloads are waiting.
            self._queue.say("Your last folder isn't there, so files go to Downloads for now.", sticky=True)
        elif self._waiting:
            self._queue.say(("1 download from last time is" if self._waiting == 1 else
                             f"{self._waiting} downloads from last time are") + " waiting. Click Start all to go on.")

    # ---- history, stats, achievements ----

    def get_history(self, words="", before=None):
        return self._history.page(words, before)

    def get_gone(self, row_ids):
        """Which of these files aren't where they were saved. On its own, because a slow drive takes a while."""
        paths = {row_id: row["path"] for row_id in row_ids if (row := self._history.row(row_id))}
        missing = gone(set(paths.values()))
        return [row_id for row_id, path in paths.items() if path in missing]

    def get_stats(self):
        return self._history.stats()

    def get_achievements(self):
        return self._history.achievements()

    def show_past(self, row_id):
        self._show(self._there(self._past_path(row_id)))

    def play_past(self, row_id):
        self._play(self._there(self._past_path(row_id)))

    def _past_path(self, row_id):
        row = self._history.row(row_id)
        return row["path"] if row else ""

    def again_past(self, row_id):
        """Downloads it once more, to the folder where it was."""
        row = self._history.row(row_id)
        if row:
            self._bring_back(row)

    def _bring_back(self, row):
        self._queue.say("Added to the queue again.")
        if not self._queue.again(row):
            self._queue.say("That one can't be downloaded again. Paste its link instead.")

    def remove_past(self, row_id):
        self._written(self._history.remove(row_id))

    def clear_past(self):
        self._written(self._history.clear())

    def keep_past(self, on):
        self._written(self._history.switch(on))

    def _written(self, worked):
        if not worked:
            self._queue.say("The history couldn't be saved. Is the disk full?")

    def pet(self):
        """True if this one earned the achievement."""
        return self._history.pet()

    # ---- the list for next time ----

    def _load_queue(self):
        """Puts back what wasn't finished last time. Nothing starts by itself."""
        self._kept, self._safe = [], True
        try:
            rows = json.loads(recovery.patiently(queue_file().read_bytes))
            self._queue.load_rows(rows)
            self._kept = list(rows)
        except PermissionError:  # another program holds it. Writing now would lose what is waiting in there.
            self._kept, self._safe = None, False
        except Exception:  # no list yet, or a damaged one: that must never keep the app from opening
            pass
        self._waiting = len(self._queue.save_rows())

    def _keep_queue(self):
        """Writes down what isn't finished, if that has changed."""
        with self._saving:
            if self._kept is None:
                return
            rows = self._queue.save_rows()
            if rows != self._kept:
                was, self._safe = self._safe, write_json(queue_file(), rows)
                if self._safe:
                    self._kept = rows
                if self._safe != was:
                    self._turns += 1  # the page asks about this before it closes

    def keep_list(self):
        """The page asks this right before it closes. True if what isn't finished will be there next time."""
        self._keep_queue()
        return self._safe

    def _watch(self):
        """Looks after queue.json and the cat in the Dock, also while the window is minimized."""
        kept, written, shown = None, 0, ""
        busy = False
        before = 0  # rows that were finished when this run of downloads began
        while True:
            time.sleep(1)
            state, was_busy = self._queue.snapshot(), busy
            rows = state["items"]
            busy = any(row["state"] in UNFINISHED for row in rows)
            finished = sum(row["state"] in ("done", "failed") for row in rows)
            if was_busy and not busy:
                mac.dock_bounce()
            before = min(before, finished) if busy else finished
            what, share = run_share(rows, before)
            look = f"{share}%" if what == "run" else ""
            if look != shown:
                mac.dock_badge(look)
                shown = look
            if state["revision"] != kept and time.monotonic() - written > 3:
                kept, written = state["revision"], time.monotonic()
                self._keep_queue()

    def _finish(self):
        """The app is about to end. Doing this twice does no harm."""
        self._keep_queue()
        self._queue.close()
        self._history.flush()

    # ---- folder, theme, window ----

    def get_folder(self):
        return self._folder

    def choose_folder(self):
        with self._lock:
            if self._picking:
                return self._folder
            self._picking = True
        try:
            kind = webview.FileDialog.FOLDER if hasattr(webview, "FileDialog") else webview.FOLDER_DIALOG
            picked = self._window.create_file_dialog(kind, directory=self._folder)
        finally:
            self._picking = False
        if picked:
            self._folder = picked[0]
            self._remember(folder=self._folder)
            if self._lost:
                self._lost = False
                self._queue.say("")  # takes the line about the lost folder away
        return self._folder

    def open_folder(self):
        if not os.path.isdir(self._folder):
            self._queue.say("That folder isn't there. Click Browse to pick another one.")
            return
        try:
            mac.open_file(self._folder)
        except OSError:
            self._queue.say("Your Mac couldn't open that folder.")

    def _saved(self, item_id):
        return self._there(self._queue.path_of(item_id))

    def _there(self, path):
        """The path of a saved file, or "" (and a message) if it is gone."""
        if path and not os.path.exists(path):
            self._queue.say("That file isn't there anymore. It was moved, renamed or deleted.")
            return ""
        return path

    def show_file(self, item_id):
        """Opens the folder of a finished download, with the file selected."""
        self._show(self._saved(item_id))

    def _show(self, path):
        if path:
            mac.show_in_folder(path)

    def play_file(self, item_id):
        """Opens a finished download in the person's own player."""
        self._play(self._saved(item_id))

    def _play(self, path):
        if path.lower().endswith(PLAYABLE):
            try:
                mac.open_file(path)
            except OSError:
                self._queue.say("Your Mac couldn't open that file. The free app VLC plays almost anything.")
        elif path:
            self._queue.say("That isn't a video or a song, so it wasn't opened. Use the folder button instead.")

    def open_page(self):
        webbrowser.open(PAGE)

    def _settings(self):
        try:
            return read_settings()
        except OSError:
            return {}

    def _remember(self, **changes):
        with self._saving:
            try:
                old = read_settings()
            except OSError:  # another program holds it. Writing now would lose everything else in it.
                self._queue.say("Your settings couldn't be saved. Try again in a moment.")
                return
            new = {**old, **changes}
            if new != old and not write_json(SETTINGS, new):
                self._queue.say("Your settings couldn't be saved. Is the disk full?")

    def get_theme(self):
        theme = self._settings().get("theme")
        return theme if theme in THEMES else DEFAULT_THEME

    def set_theme(self, theme):
        if theme in THEMES:
            self._history.used_themes(self.get_theme(), theme)
            self._remember(theme=theme)

    def get_cover(self):
        return self._settings().get("cover", True) is not False

    def set_cover(self, on):
        self._remember(cover=bool(on))

    def get_choices(self):
        """What was picked under Options last time. Anything this version doesn't know is left out."""
        return known(self._settings().get("choices"))

    def set_choices(self, choices):
        self._remember(choices=known(choices))

    def start_resize(self, edge):
        if edge in EDGES:
            mac.drag_edge(self._window, edge)

    def switch_full(self):
        """Fills the screen (menu bar and Dock stay visible), or goes back. Returns True if it is full now."""
        self._before = mac.fill_screen(self._window, self._before)
        return self._before is not None

    def remember_size(self, width, height):
        self._remember(size=[int(width), int(height)])

    def _size(self):
        """The size from last time, if it makes sense on this screen."""
        size = self._settings().get("size")
        if not (isinstance(size, list) and len(size) == 2 and all(type(side) is int for side in size)):
            return SIZE
        return tuple(max(least, min(side, most)) for side, least, most in zip(size, SMALLEST, mac.screen_size()))

    def minimize(self):
        self._window.minimize()

    def close(self):
        self._leaving = True
        self._window.destroy()

    def _may_quit(self):
        """The red button or Cmd+Q: while something is running, it asks first."""
        if self._leaving or not self._queue.busy():
            self._finish()  # after Cmd+Q, macOS ends the app before main() gets another turn
            return True
        threading.Thread(target=self._ask_to_close, daemon=True).start()  # the page can't answer until this returns
        return False

    def _ask_to_close(self):
        self._window.restore()
        self._window.show()
        self._window.evaluate_js("document.getElementById('close').click()")

    def _resized(self, width, height):
        if self._before is None:
            self.remember_size(width, height)

    def _full_screen(self, on):
        # The page can't answer until macOS has its thread back, so don't wait for it here.
        threading.Thread(target=self._window.evaluate_js, args=(f"macFullScreen({json.dumps(on)})",), daemon=True).start()


def known(choices):
    choices = choices if isinstance(choices, dict) else {}
    return {name: choices[name] for name, allowed in CHOICES.items() if choices.get(name) in allowed}


def read_settings():
    """{} if there is nothing useful in it. An OSError means that it is there, but can't be read right now."""
    try:
        data = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except (FileNotFoundError, ValueError, RecursionError):  # missing, damaged, or nothing but brackets
        return {}
    return data if isinstance(data, dict) else {}


def queue_file():
    return SETTINGS.with_name("queue.json")


def write_json(path, data):
    """False if it couldn't be saved. Even a crash halfway never leaves a broken file."""
    try:
        recovery.write(path, json.dumps(data).encode())
        return True
    except OSError:
        return False


def is_there(folder):
    """Gives up after two seconds: a network drive that is switched off can take half a minute to answer."""
    found = []
    look = threading.Thread(target=lambda: found.append(os.path.isdir(folder)), daemon=True)
    look.start()
    look.join(2)
    return found == [True]


def gone(paths):
    """Which of these files aren't there anymore. A drive that doesn't answer is asked only once."""
    drives = {path: os.sep.join(path.split(os.sep)[:3]) if path.startswith("/Volumes/") else os.sep for path in paths}
    answer = {drive for drive in set(drives.values()) if is_there(drive)}
    return {path for path in paths if drives[path] not in answer or not os.path.exists(path)}


def run_share(rows, before):
    """What the cat in the Dock shows: how much of this run is done. "before" rows were already finished."""
    left = [row for row in rows if row["state"] in UNFINISHED]
    now = next((row["percent"] for row in left if row["state"] in ("downloading", "processing")), None)
    finished = sum(row["state"] in ("done", "failed") for row in rows) - before
    if not left:
        return "off", 0
    if now is None and not finished:
        return "search", 0
    return "run", (finished * 100 + (now or 0)) // (finished + len(left))


def main():
    api = Api()
    api._load_queue()
    width, height = api._size()
    api._window = webview.create_window(
        # Straight from the file: pywebview's little web server can take many seconds to start.
        NAME, url=(HERE / "ui.html").as_uri(), js_api=api, width=width, height=height,
        min_size=SMALLEST, frameless=True, easy_drag=False,
        screen=webview.screens[0],  # with two screens, dragging counts from the first one
        background_color="#101828" if api.get_theme() in DARK else "#ffffff",  # seen while it grows
    )
    api._window.events.closing += api._may_quit
    api._window.events.shown += lambda: mac.show_buttons(api._window)
    api._window.events.shown += lambda: mac.watch(api._window, api._resized, api._full_screen)
    api._window.events.shown += lambda: threading.Thread(target=api._watch, daemon=True).start()
    webview.start(icon=None if mac.in_bundle() else str(ICON))
    api._finish()
