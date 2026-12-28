"""Everything that talks to macOS itself: files, the window, and opening the app again."""
import os
import subprocess
import sys
import threading

BUNDLE = "com.fizi117.magickat-downloader"  # the same as in setup.command


# ---- files ----

def show_in_folder(path):
    subprocess.run(["open", "-R", path], stdin=subprocess.DEVNULL, capture_output=True)


def open_file(path):
    """Also opens a folder. Raises OSError if nothing on this Mac can open it."""
    result = subprocess.run(["open", path], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if result.returncode != 0:
        raise OSError(result.stderr.strip())


def launch(folder, *args):
    """Opens the app again. Call this last, right before this one ends."""
    command = [sys.executable, str(folder / "app.py")]
    launcher = os.environ.get("MAGICKAT_LAUNCHER", "")
    if os.path.isfile(launcher) and os.access(launcher, os.X_OK):
        command = [launcher]  # the app itself, so that the Dock doesn't show "Python"
    subprocess.Popen([*command, *args], cwd=folder, close_fds=True, start_new_session=True,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


# ---- the Dock ----

def dock_badge(text):
    """A small text on the cat in the Dock, such as "64%". Nothing if it is empty."""
    import AppKit
    from PyObjCTools import AppHelper
    AppHelper.callAfter(lambda: AppKit.NSApp.dockTile().setBadgeLabel_(text or None))


def dock_bounce():
    """The cat jumps once, but only if the person is in another app."""
    import AppKit
    from PyObjCTools import AppHelper
    AppHelper.callAfter(lambda: AppKit.NSApp.requestUserAttention_(AppKit.NSInformationalRequest))


# ---- the window ----

def in_bundle():
    """True when started as "Magickat Downloader.app", which brings its own icon and name."""
    from AppKit import NSBundle
    return NSBundle.mainBundle().bundleIdentifier() == BUNDLE


def screen_size():
    from AppKit import NSScreen
    area = NSScreen.screens()[0].visibleFrame().size  # without the menu bar and the Dock
    return int(area.width), int(area.height)


def fill_screen(window, before):
    """Returns where the window was, or None once it is back there."""
    from Foundation import NSMakeRect

    def switch():
        native, now = window.native, window.native.frame()
        if _own_space(native):
            return before
        area = native.screen().visibleFrame() if before is None else NSMakeRect(*before)
        native.setFrame_display_(area, True)
        return (now.origin.x, now.origin.y, now.size.width, now.size.height) if before is None else None

    try:
        return _on_window_thread(switch)
    except Exception:
        return before


def _own_space(native):
    """True in the full screen of macOS itself (the green button). The size isn't ours then."""
    import AppKit
    return bool(native.styleMask() & AppKit.NSWindowStyleMaskFullScreen)


def drag_edge(window, edge):
    """Lets an edge ("n", "se"...) follow the mouse until the button is let go."""
    from PyObjCTools import AppHelper
    AppHelper.callAfter(_follow_mouse, window.native, edge)


def _follow_mouse(native, edge):
    import AppKit
    if _own_space(native) or not AppKit.NSEvent.pressedMouseButtons() & 1:
        return  # a quick click: the button is already up again
    start, first, least = AppKit.NSEvent.mouseLocation(), native.frame(), native.minSize()
    wanted = AppKit.NSEventMaskLeftMouseDragged | AppKit.NSEventMaskLeftMouseUp
    while True:
        event = AppKit.NSApp.nextEventMatchingMask_untilDate_inMode_dequeue_(
            wanted, AppKit.NSDate.distantFuture(), AppKit.NSEventTrackingRunLoopMode, True)
        if event.type() == AppKit.NSEventTypeLeftMouseUp:
            native.sendEvent_(event)  # the page saw the button go down, so it should see it come up
            return
        at = AppKit.NSEvent.mouseLocation()
        native.setFrame_display_(AppKit.NSMakeRect(*resized(
            (first.origin.x, first.origin.y, first.size.width, first.size.height),
            edge, at.x - start.x, at.y - start.y, (least.width, least.height))), True)


def resized(frame, edge, dx, dy, least):
    """The new (x, y, width, height). On a Mac, y counts upwards from the bottom of the screen."""
    x, y, width, height = frame
    if "e" in edge:
        width = max(least[0], width + dx)
    if "w" in edge:
        width = max(least[0], width - dx)
        x += frame[2] - width  # the right side stays where it is
    if "n" in edge:
        height = max(least[1], height + dy)
    if "s" in edge:
        height = max(least[1], height - dy)
        y += frame[3] - height  # the top stays where it is
    return x, y, width, height


def show_buttons(window):
    """The red, yellow and green buttons of macOS itself. pywebview hides them in a window without a frame."""
    import AppKit

    def show():
        native = window.native
        native.setCollectionBehavior_(native.collectionBehavior() | AppKit.NSWindowCollectionBehaviorFullScreenPrimary)
        for button in (AppKit.NSWindowCloseButton, AppKit.NSWindowMiniaturizeButton, AppKit.NSWindowZoomButton):
            native.standardWindowButton_(button).setHidden_(False)

    _on_window_thread(show)


def watch(window, resized, full_screen):
    """Calls resized(width, height) each time the person has dragged the window to a new size,
    and full_screen(True or False) when it enters or leaves the full screen of macOS.

    Also keeps the top bar out from under the menu bar, where nobody could grab it anymore.
    """
    import AppKit

    def ended(notification):
        native = notification.object()
        if not _own_space(native):
            resized(native.frame().size.width, native.frame().size.height)

    def moved(notification):
        native = notification.object()
        frame, screen = native.frame(), native.screen()
        if screen is None or _own_space(native):
            return
        area = screen.visibleFrame()
        highest = area.origin.y + area.size.height
        if frame.origin.y + frame.size.height > highest:
            native.setFrameTopLeftPoint_(AppKit.NSMakePoint(frame.origin.x, highest))

    center = AppKit.NSNotificationCenter.defaultCenter()
    center.addObserverForName_object_queue_usingBlock_(
        AppKit.NSWindowDidEndLiveResizeNotification, window.native, None, ended)
    center.addObserverForName_object_queue_usingBlock_(
        AppKit.NSWindowDidMoveNotification, window.native, None, moved)
    center.addObserverForName_object_queue_usingBlock_(
        AppKit.NSWindowDidEnterFullScreenNotification, window.native, None, lambda _: full_screen(True))
    center.addObserverForName_object_queue_usingBlock_(
        AppKit.NSWindowDidExitFullScreenNotification, window.native, None, lambda _: full_screen(False))


def _on_window_thread(action):
    """Windows may only be touched from the main thread. Waits for the answer."""
    from PyObjCTools import AppHelper
    done, answer = threading.Event(), []

    def run():
        try:
            answer.append(action())
        finally:
            done.set()

    AppHelper.callAfter(run)
    done.wait(5)
    return answer[0]
