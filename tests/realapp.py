"""The real app (its window, its Python side, its queue) for a test to play with. real_window.py and review_window.py use it.

    def test(app):
        app.js('document.title')                       # any JavaScript; promises are awaited
        app.click('#go'); app.hover('#quality')        # the real mouse of the page, in the middle of an element
        app.fill('#url', 'https://...'); app.press('Enter')
        app.size(460, 460)                             # pretends the window has this size
        app.api                                        # the Python side: window.Api
    App('some name').run(test)

A browser stands in for the window (mac_window.py opens the real one): the same page, and the same Python side behind it.
The person's own app, settings and downloads are never touched: everything goes into a folder of its own, and what would open something else (files, folders, the app's page, dialogs) is only written down in app.opened.
"""
from common import *
import base64, json, logging, subprocess, tempfile, threading, time, traceback, types
KEYS = {'Enter': (13, '\r'), 'Escape': (27, ''), 'Tab': (9, ''), ' ': (32, ' '), 'ArrowDown': (40, ''), 'ArrowUp': (38, ''), 'Home': (36, ''), 'End': (35, '')}

def apart(command, seconds):
    """Runs a test in a program of its own. Returns (exit code, or None if it took too long, what it printed)."""
    try: r = subprocess.run([sys.executable, *command], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, encoding='utf-8', errors='replace', timeout=seconds, env={**os.environ, 'PYTHONUNBUFFERED': '1'})
    except subprocess.TimeoutExpired as e: return None, (e.stdout or b'').decode('utf-8', 'replace')
    return r.returncode, r.stdout

class App:
    def __new__(cls, *a, **k): return super().__new__(Browser)
    def __init__(self, name='real', settings=None, keep=False):
        """keep: go on in the folder that an earlier run with this name left behind."""
        self.home = TMP / name if keep else Path(folder(name))
        self.downloads, private = self.home / 'Downloads', self.home / 'private'
        for path in (self.downloads, private): path.mkdir(exist_ok=True)
        os.environ.update(HOME=str(self.home), TMPDIR=str(private)); tempfile.tempdir = None
        self.began = time.perf_counter()
        import window
        self.window, self.settings = window, self.home / 'settings.json'
        window.SETTINGS = self.settings
        if settings is not None: self.settings.write_text(json.dumps(settings), encoding='utf-8')
        self.opened, self.picked, self.trouble, self.code, self.over = [], None, [], 1, threading.Event()  # over: the window is gone
        window.mac.open_file = lambda path: self.opened.append(('file', str(path)))
        window.mac.show_in_folder = lambda path: self.opened.append(('folder', str(path)))
        self.dock = []; window.mac.dock_badge = lambda text: self.dock.append(('badge', text)); window.mac.dock_bounce = lambda: self.dock.append(('bounce', 1))
        window.Api.open_page = lambda api: self.opened.append(('page', ''))
        listen = logging.Handler(); listen.emit = lambda record: self.trouble.append(record.getMessage()); logging.getLogger('pywebview').addHandler(listen)

    def errors(self): return self.js('window.TROUBLE') + self.trouble

    # ---- the page ----
    def js(self, code, *args):
        """js('1+1'), or js('(a,b)=>a+b', 1, 2)"""
        if args: code = f"({code})({','.join(json.dumps(a) for a in args)})"
        answer = self.cdp('Runtime.evaluate', expression=code, awaitPromise=True, returnByValue=True)
        if 'exceptionDetails' in answer: raise RuntimeError((answer['exceptionDetails'].get('exception') or {}).get('description') or answer['exceptionDetails']['text'])
        return answer['result'].get('value')
    def until(self, what, say='', seconds=20):
        """Waits until something is true: some JavaScript or a function."""
        end = time.time() + seconds
        while time.time() < end:
            if answer := what() if callable(what) else self.js(f'!!({what})'): return answer
            time.sleep(.03)
        raise TimeoutError(say or f'never true: {what}')
    def wait(self, ms): time.sleep(ms / 1000)
    def settle(self):
        """Two frames later everything has its place."""
        self.js('new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(1))))')
    def size(self, width, height): self.cdp('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=1, mobile=False); self.settle()
    def picture(self, **clip):
        extra = {'clip': {**clip, 'scale': 1}} if clip else {}
        return base64.b64decode(self.cdp('Page.captureScreenshot', format='png', **extra)['data'])
    def shot(self, name): path = SHOTS / name; path.write_bytes(self.picture()); return path

    # ---- the person ----
    def place(self, selector, at=None):
        """The middle of an element, or a few pixels inside its border. The element is scrolled into view first."""
        box = self.js("s=>{const e=document.querySelector(s);if(!e)return null;e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();return r.width?[r.left,r.top,r.width,r.height,e.clientLeft,e.clientTop]:null}", selector)
        if not box: raise LookupError(f'not to be seen on the page: {selector}')
        return (box[0] + box[4] + at[0], box[1] + box[5] + at[1]) if at else (box[0] + box[2] / 2, box[1] + box[3] / 2)
    def mouse(self, kind, x, y, count=0): self.cdp('Input.dispatchMouseEvent', type=kind, x=x, y=y, **(dict(button='left', buttons=int(kind == 'mousePressed'), clickCount=count) if count else {}))
    def hover(self, where, at=None): self.mouse('mouseMoved', *(where if isinstance(where, tuple) else self.place(where, at)))
    def click(self, where, count=1, at=None):
        if where in ('#min', '#full', '#close'): self.js('s=>{document.querySelector(s).click()}', where); return self.wait(60)  # hidden, but window.py and the top bar use them
        x, y = where if isinstance(where, tuple) else self.place(where, at); self.mouse('mouseMoved', x, y)
        for n in range(1, count + 1): self.mouse('mousePressed', x, y, n); self.mouse('mouseReleased', x, y, n)
        self.wait(60)
    def press(self, key, shift=False):
        code, text = KEYS.get(key) or (ord(key.upper()), key); more = dict(key=key, code=key, windowsVirtualKeyCode=code, nativeVirtualKeyCode=code, modifiers=8 if shift else 0)
        self.cdp('Input.dispatchKeyEvent', type='keyDown' if text else 'rawKeyDown', **more, **({'text': text} if text else {})); self.cdp('Input.dispatchKeyEvent', type='keyUp', **more); self.wait(60)
    def fill(self, selector, text):
        self.js("s=>{const e=document.querySelector(s);e.focus();e.select();document.execCommand('delete')}", selector)
        if text: self.cdp('Input.insertText', text=text)
    def text(self, selector): return self.js("s=>document.querySelector(s).innerText", selector)
    def seen(self, selector): return self.js("s=>[...document.querySelectorAll(s)].filter(e=>e.getClientRects().length).length", selector)

class Browser(App):
    """Stands in for the real window where there is none. Every call of the page gets a thread of its own, as in pywebview."""
    BRIDGE = """(() => { const call = async (name, args) => {
          if (name === 'minimize') SMALL(true);
          const answer = await (await fetch('http://127.0.0.1:PORT/' + name, {method: 'POST', body: JSON.stringify(args)})).json();
          if (answer.error) throw new Error(answer.error);
          return answer.value; };
        let small = false; Object.defineProperty(document, 'hidden', {get: () => small});
        window.SMALL = now => { small = now; document.dispatchEvent(new Event('visibilitychange')); };
        window.pywebview = {api: Object.fromEntries(NAMES.map(name => [name, (...args) => call(name, args)]))};
        addEventListener('DOMContentLoaded', () => setTimeout(() => dispatchEvent(new Event('pywebviewready')), 30)); })()"""
    def run(self, test):
        import http.server
        from playwright.sync_api import sync_playwright
        app, w, gone, made = self, self.window, threading.Event(), {}
        self.form = types.SimpleNamespace(Bounds=types.SimpleNamespace(Width=520), WindowState='Normal')
        def switch(api): self.form.Bounds.Width = 520 if self.form.Bounds.Width > 520 else 1600; return self.form.Bounds.Width > 520
        w.Api.switch_full = switch; w.mac.screen_size = lambda: (1600, 1000)
        class Event:
            def __iadd__(self, f): return self
        class Window:
            native, events = None, types.SimpleNamespace(shown=Event(), closing=Event())
            def destroy(self): gone.set()
            def minimize(self): app.form.WindowState = 'Minimized'
            def restore(self): app.form.WindowState = 'Normal'; app.js('SMALL(false);0')
            def create_file_dialog(self, *a, **k): app.opened.append(('dialog', k.get('directory'))); return app.picked
        def create(name, url, js_api, **k): self.api, self.win = js_api, Window(); made.update(k, url=url, name=name); return self.win
        def start(**k): threading.Thread(target=self.api._watch, daemon=True).start(); gone.wait()
        w.webview = types.SimpleNamespace(create_window=create, start=start, FOLDER_DIALOG=1, screens=[None])
        class Calls(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_POST(self):
                args = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                try: answer = dict(value=getattr(app.api, self.path[1:])(*args))
                except Exception as error: answer = dict(error=repr(error)); app.trouble.append(traceback.format_exc())
                data = json.dumps(answer).encode(); self.send_response(200); self.send_header('Access-Control-Allow-Origin', '*'); self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
        calls = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Calls); calls.handle_error = lambda *a: None; threading.Thread(target=calls.serve_forever, daemon=True).start()
        def main(): w.main(); self.over.set()
        threading.Thread(target=main, daemon=True).start()
        while 'url' not in made: time.sleep(.01)
        try:
            with sync_playwright() as p:
                self.page = browser(p).new_page(viewport=dict(width=made['width'], height=made['height'])); self.talk = self.page.context.new_cdp_session(self.page)
                names = [n for n in dir(self.api) if not n.startswith('_') and callable(getattr(self.api, n))]
                self.page.add_init_script(self.BRIDGE.replace('PORT', str(calls.server_address[1])).replace('NAMES', json.dumps(names)))
                self.page.add_init_script("window.TROUBLE=[];addEventListener('error',e=>TROUBLE.push(e.message));addEventListener('unhandledrejection',e=>TROUBLE.push(String(e.reason&&e.reason.stack||e.reason)))")
                self.page.goto(made['url']); self.until('!!(window.pywebview && window.pywebview.api)'); self.wait(300); self.ready = time.perf_counter() - self.began
                test(self); self.code = 0
                sys.stdout.flush(); os._exit(self.code)
        except BaseException: traceback.print_exc(file=sys.stdout)
        sys.stdout.flush(); os._exit(self.code)
    def cdp(self, method, **params): return self.talk.send(method, params)
    def wait(self, ms): self.page.wait_for_timeout(ms)
