"""The window: it shows ui.html and answers its buttons. The queue is downloader.py."""
import json
import os
import threading
import webbrowser
from pathlib import Path

import webview

import mac
from downloader import QUALITIES, DownloadQueue

THEMES = ("aqua", "chrome", "lime", "bubblegum", "xp",
          "plain", "cone", "nightamp", "deck", "silverblue", "messenger")
DEFAULT_THEME = "deck"  # ui.html starts with the same one
SETTINGS = Path(__file__).with_name("settings.json")
HERE = Path(__file__).resolve().parent
ICON = HERE / "logo.icns"
NAME = "Magickat Downloader"
PAGE = "https://github.com/penicius-code/magickat-downloader"  # new versions are here
SIZE, SMALLEST = (520, 570), (460, 460)  # every theme is tested from the smallest size up
DARK = ("bubblegum", "nightamp", "deck")
EDGES = ("n", "e", "s", "w", "ne", "nw", "se", "sw")


def version():
    """From the list of files that release.py makes. Empty if that list is gone."""
    try:
        return str(json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))["version"])
    except (OSError, ValueError, KeyError, TypeError):
        return ""


class Api:
    """Everything the window can call. Names starting with "_" are hidden from it."""

    def __init__(self):
        self._window = None
        self._folder = str(Path.home() / "Downloads")
        self._queue = DownloadQueue()
        self._lock = threading.Lock()
        self._leaving = False  # the person said yes to closing
        self._picking = False  # the folder picker is open
        self._before = None    # where the window was before it was made full size
        self._version = version()

    # ---- queue ----

    def add(self, links, kind, quality, cover=True):
        """links is a list of [url, whole_playlist] pairs. Returns True if anything was accepted."""
        good = [(url.strip(), bool(whole)) for url, whole in links
                if url.strip().lower().startswith(("http://", "https://"))]
        if not good or kind not in ("mp4", "mp3") or quality not in QUALITIES:
            self._queue.say("Paste a full link that starts with https://")
            return False
        self._queue.add(good, kind, quality, self._folder, bool(cover))
        if len(good) < len(links):
            self._queue.say("Some of that wasn't a link, so I skipped it.")
        return True

    def remove(self, item_id):
        self._queue.remove(item_id)

    def retry(self, item_id):
        self._queue.retry(item_id)

    def clear_list(self):
        self._queue.clear_list()

    def stop_all(self):
        self._queue.stop_all()

    def get_state(self):
        return {**self._queue.snapshot(), "version": self._version}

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
            if picked:
                self._folder = picked[0]
        finally:
            self._picking = False
        return self._folder

    def open_folder(self):
        try:
            mac.open_file(self._folder)
        except OSError:
            self._queue.say("That folder isn't there anymore. Pick another one with Browse.")

    def _saved(self, item_id):
        """The file of a finished row, or "" (and a message) if it is gone."""
        path = self._queue.path_of(item_id)
        if path and not os.path.exists(path):
            self._queue.say("That file isn't there anymore. It was moved, renamed or deleted.")
            return ""
        return path

    def show_file(self, item_id):
        """Opens the folder of a finished download, with the file selected."""
        path = self._saved(item_id)
        if path:
            mac.show_in_folder(path)

    def play_file(self, item_id):
        """Opens a finished download in the person's own player."""
        path = self._saved(item_id)
        if path.lower().endswith((".mp4", ".mp3")):  # the only kinds this app makes
            try:
                mac.open_file(path)
            except OSError:
                self._queue.say("Your Mac couldn't open that file. Use the folder button instead.")

    def open_page(self):
        webbrowser.open(PAGE)

    def _settings(self):
        try:
            data = json.loads(SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _remember(self, **changes):
        SETTINGS.write_text(json.dumps({**self._settings(), **changes}), encoding="utf-8")

    def get_theme(self):
        theme = self._settings().get("theme")
        return theme if theme in THEMES else DEFAULT_THEME

    def set_theme(self, theme):
        if theme in THEMES:
            self._remember(theme=theme)

    def get_cover(self):
        return self._settings().get("cover", True) is not False

    def set_cover(self, on):
        self._remember(cover=bool(on))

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


def main():
    api = Api()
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
    webview.start(icon=None if mac.in_bundle() else str(ICON))
