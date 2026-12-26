"""Opens the real window for a few seconds and works it with made-up mouse and key events.

Nothing is downloaded or opened. Leave the mouse alone while it runs.
"""
from common import *
import subprocess, threading, time, traceback
import AppKit as A
import webview, mac, window as app
from PyObjCTools import AppHelper
app.SETTINGS = TMP / 'mac_settings.json'; app.SETTINGS.unlink(missing_ok=True)
DOWN, UP, DRAG, KEYDOWN, KEYUP = 1, 2, 6, 10, 11
ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)
def flat(r): return r.origin.x, r.origin.y, r.size.width, r.size.height
def ask(action): return mac._on_window_thread(action)

# ---- sums ----
LEAST, F = (460, 460), (100, 100, 520, 570)
check('right and top edges grow away from the corner', mac.resized(F, 'ne', 30, 20, LEAST) == (100, 100, 550, 590))
check('left and bottom edges keep the other side in place', mac.resized(F, 'sw', -30, -20, LEAST) == (70, 80, 550, 590))
check('never smaller than allowed, and it does not walk away', mac.resized(F, 'nw', 900, -900, LEAST) == (160, 100, 460, 460) and mac.resized(F, 'se', -900, 900, LEAST) == (100, 210, 460, 460))

# ---- files ----
calls, real = [], subprocess.run
class Fine: returncode, stderr = 0, ''
subprocess.run = lambda command, **k: (calls.append(command), Fine)[1]
mac.show_in_folder('/x/a b.mp4'); mac.open_file('/x/-a.mp3'); subprocess.run = real
check('files and folders go to the open command', calls == [['open', '-R', '/x/a b.mp4'], ['open', '/x/-a.mp3']], calls)
try: mac.open_file(str(TMP / 'nothing-here.mp4')); check('a missing file is an OSError', False)
except OSError: check('a missing file is an OSError', True)

def drive():
    try:
        while not webview.windows: time.sleep(.05)
        w = webview.windows[0]; js = w.evaluate_js; js('1'); time.sleep(1); native, api = w.native, w._js_api
        frame = lambda: ask(lambda: flat(native.frame()))
        def mouse(kind, x, y, clicks=1):  # a point on the screen
            if kind == DOWN and not ask(native.isKeyWindow):  # the first click on a window in the background only brings it to the front
                ask(lambda: (A.NSApp.activateIgnoringOtherApps_(True), native.makeKeyAndOrderFront_(None))); time.sleep(.5)
                if not ask(native.isKeyWindow): print('NOTE: another app is in front, so this click may do nothing. Leave the Mac alone and run it again.', flush=True)
            f = frame(); at = A.NSMakePoint(x - f[0], y - f[1]); now = A.NSProcessInfo.processInfo().systemUptime()
            ask(lambda: native.sendEvent_(A.NSEvent.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(kind, at, 0, now, native.windowNumber(), None, 0, clicks, 1.0)))
            time.sleep(.05)
        def place(x, y): f = frame(); return f[0] + x, f[1] + f[3] - y
        def click(x, y, times=1):
            s = place(x, y)
            for n in range(1, times + 1): mouse(DOWN, *s, n); mouse(UP, *s, n)
        def middle(selector): return js(f'(()=>{{const r=document.querySelector("{selector}").getBoundingClientRect();return [r.x+r.width/2,r.y+r.height/2]}})()')

        check('page is loaded from the file, for a Mac', js('location.protocol+document.body.classList.contains("mac")+/Cmd/.test(url.placeholder)') == 'file:truetrue', js('location.href'))
        check('window has exactly the page\'s size', js('[innerWidth,innerHeight]') == list(app.SIZE) and frame()[2:] == app.SIZE, frame())
        a = frame(); s = place(200, 14); mouse(DOWN, *s); mouse(DRAG, s[0] + 20, s[1] - 15); b = frame(); mouse(UP, s[0] + 20, s[1] - 15); time.sleep(.3)
        check('top bar drags the window', abs(b[0] - a[0] - 20) < 2 and abs(b[1] - a[1] + 15) < 2 and b[2:] == a[2:], (a, b))
        area = ask(lambda: flat(native.screen().visibleFrame()))
        w.move(120, 2); time.sleep(.4); b = frame(); check('it stops at the menu bar', b[0] == 120 and b[1] + b[3] == area[1] + area[3], (b, area))
        w.move(200, 100); time.sleep(.4); a = frame()
        click(200, 14, 2); time.sleep(.8); check('double-click fills the screen, beside menu bar and Dock', frame() == area and js('document.body.classList.contains("full")'), (frame(), area))
        click(200, 14, 2); time.sleep(.8); check('and goes back to the same place', frame() == a, (a, frame()))
        check('full size is not remembered as the size', 'size' not in api._settings(), api._settings())

        # the red, yellow and green buttons of macOS itself
        RED, YELLOW, GREEN = (ask(lambda k=k: native.standardWindowButton_(k)) for k in (A.NSWindowCloseButton, A.NSWindowMiniaturizeButton, A.NSWindowZoomButton))
        def spot(b): r = b.convertRect_toView_(b.bounds(), None); return r.origin.x, native.frame().size.height - r.origin.y - r.size.height, r.size.width, r.size.height
        check('macOS shows its own three buttons', ask(lambda: all(not b.isHidden() and b.isEnabled() for b in (RED, YELLOW, GREEN))))
        check('and the page shows none of its own', js('[...document.querySelectorAll(".cap")].every(b=>!b.offsetWidth)'))
        red, green = ask(lambda: spot(RED)), ask(lambda: spot(GREEN)); wrong = []
        for theme in app.THEMES:
            js(f'showTheme("{theme}")'); time.sleep(.35)
            left, top, height = js('(()=>{const t=document.querySelector(".title").getBoundingClientRect();return [document.querySelector("#topbar img").getBoundingClientRect().left,t.top,t.height]})()')
            if left < green[0] + green[2] + 4 or abs(top + height / 2 - red[1] - red[3] / 2) > 2 or not ask(lambda: not RED.isHidden()): wrong.append((theme, left, top, height, red, green))
        check('they fit in the top bar of every theme', not wrong, wrong); js(f'showTheme("{app.DEFAULT_THEME}")')
        ask(lambda: YELLOW.performClick_(None)); time.sleep(1.5); check('yellow minimizes', ask(native.isMiniaturized)); ask(lambda: native.deminiaturize_(None)); time.sleep(1)

        # an edge that follows the mouse, with a made-up mouse
        real, spots = A.NSEvent, iter([A.NSMakePoint(500, 500), A.NSMakePoint(560, 460), A.NSMakePoint(590, 440)])
        class Mouse:
            pressedMouseButtons = staticmethod(lambda: 1)
            mouseLocation = staticmethod(lambda: next(spots))
        def pull():
            for kind in (DRAG, DRAG, UP): A.NSApp.postEvent_atStart_(real.mouseEventWithType_location_modifierFlags_timestamp_windowNumber_context_eventNumber_clickCount_pressure_(kind, A.NSMakePoint(9, 9), 0, 0, native.windowNumber(), None, 0, 1, 1.0), False)
            A.NSEvent = Mouse
            try: mac._follow_mouse(native, 'se')
            finally: A.NSEvent = real
        ask(pull); b = frame(); check('the corner grip follows the mouse and lets go', b == (a[0], a[1] - 60, a[2] + 90, a[3] + 60), (a, b))
        ask(lambda: A.NSNotificationCenter.defaultCenter().postNotificationName_object_(A.NSWindowDidEndLiveResizeNotification, native)); time.sleep(.3)
        check('a dragged size is remembered', api._size() == (int(b[2]), int(b[3])), api._settings())

        click(*middle('#url'))
        for letter in 'https://a.b/c':
            for kind in (KEYDOWN, KEYUP): ask(lambda: native.sendEvent_(A.NSEvent.keyEventWithType_location_modifierFlags_timestamp_windowNumber_context_characters_charactersIgnoringModifiers_isARepeat_keyCode_(kind, A.NSMakePoint(0, 0), 0, A.NSProcessInfo.processInfo().systemUptime(), native.windowNumber(), None, letter, letter, False, 0)))
        time.sleep(.4); check('typing works, and the box turns green', js('[url.value,url.className]') == ['https://a.b/c', 'ready'], js('[url.value,url.className]')); js('url.value=""')
        keys = ask(lambda: {str(item.keyEquivalent()) for menu in A.NSApp.mainMenu().itemArray() for item in menu.submenu().itemArray()})
        check('menus have Cmd+V, C, A and Q', set('vcaq') <= keys, keys)
        js('document.getElementById("browse").click()'); time.sleep(1.5); check('Browse opens the folder picker', A.NSApp.modalWindow() is not None)
        A.NSApp.performSelectorOnMainThread_withObject_waitUntilDone_modes_('abortModal', None, False, [A.NSModalPanelRunLoopMode]); time.sleep(1)
        check('cancelling keeps the folder', js('folder.value') == api.get_folder() == str(Path.home() / 'Downloads'), js('folder.value'))

        # the full screen of macOS itself
        look = '[document.body.classList.contains("full"),topbar.classList.contains("pywebview-drag-region")]'
        kept, was = api._size(), frame(); ask(lambda: GREEN.performClick_(None)); time.sleep(2); inside = frame(); full = api.switch_full(); during = mac._own_space(native), js(look); ask(lambda: GREEN.performClick_(None)); time.sleep(2)
        check('green enters and leaves the full screen of macOS', during[0] and not ask(lambda: mac._own_space(native)), during)
        check('nothing can be dragged in there, but afterwards it can', during[1] == [True, False] and js(look) == [False, True], (during, js(look)))
        check('macOS full screen is not taken for a chosen size', inside != was and frame() == was and api._size() == kept and full is False, (was, inside, frame(), api._settings()))

        # the red button and Cmd+Q while something runs
        api._queue.busy = lambda: True; js('state.items=[{id:1,state:"downloading",name:"x",tag:"",percent:3}];refresh=async()=>{}')
        AppHelper.callAfter(RED.performClick_, None); time.sleep(1.2)
        check('red asks first while downloading', len(webview.windows) == 1 and js('!document.getElementById("ask").hidden')); js('document.querySelector("#askbuttons button").click()'); time.sleep(.3)
        AppHelper.callAfter(A.NSApp.terminate_, None); time.sleep(1.2)
        check('Cmd+Q asks first while downloading', js('!ask_.hidden'.replace('ask_', 'document.getElementById("ask")')) and 'still running' in js('asktext.textContent'))
        js('document.querySelector("#askbuttons button").click()'); time.sleep(.3); check('"Keep downloading" keeps it open', len(webview.windows) == 1 and js('document.getElementById("ask").hidden'))
        AppHelper.callAfter(A.NSApp.terminate_, None); time.sleep(1)
        threading.Thread(target=js, args=('document.querySelectorAll("#askbuttons button")[1].click()',), daemon=True).start(); time.sleep(1.2)
        check('"Close anyway" closes it', not webview.windows)
    except Exception:
        traceback.print_exc(); ok.append(False)
        if webview.windows: AppHelper.callAfter(webview.windows[0].native.close)
threading.Thread(target=drive, daemon=True).start()
app.main(); time.sleep(1.5); check('closing the window ends the app', not webview.windows)
print(sum(ok), 'of', len(ok), 'passed', flush=True); os._exit(not all(ok))
