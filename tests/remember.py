"""What the app remembers: the file type and quality, the folder, and the downloads that weren't finished."""
from common import *
import json, sys, time
import downloader, window as app
from downloader import AUDIO, QUALITIES, SOUNDS, VIDEO
HOME = Path(folder('remember')); (HOME/'Downloads').mkdir(); os.environ['HOME'] = os.environ['USERPROFILE'] = str(HOME)
app.SETTINGS = HOME/'settings.json'; QUEUE = HOME/'queue.json'
ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra)
def settings(): return json.loads(app.SETTINGS.read_text(encoding='utf-8')) if app.SETTINGS.exists() else {}
def write(**what): app.SETTINGS.write_text(json.dumps(what), encoding='utf-8')

print('--- the types and qualities')
check('the names both sides agreed on', VIDEO == ('mp4', 'mkv', 'original', 'gif') and AUDIO == ('mp3', 'm4a', 'wav', 'audio') and SOUNDS == ('320', '256', '192', '128') and downloader.DEFAULT_SOUND == '192' and downloader.DEFAULT_QUALITY == '1080', (VIDEO, AUDIO, SOUNDS))
api = app.Api(); check('at first: nothing remembered, so the page shows its usual ones', api.get_choices() == {}, api.get_choices())
write(theme='xp', cover=False); api.set_choices(dict(kind='mp3', sound='audio')); check('a choice is remembered, and the rest stays', app.Api().get_choices() == dict(kind='mp3', sound='audio') and settings()['theme'] == 'xp' and settings()['cover'] is False, settings())
odd = [dict(kind=k) for k in ('exe', '', None, 5, ['mp4'], {}, 'MP4', 'mkv')] + [dict(type='mp3'), dict(sound='mkv'), dict(quality='999'), dict(quality=720), dict(quality=['720']), dict(rate='192k'), dict(rate={'a': 1}), dict(something='else')]
wrong = []
for x in odd:
    write(choices=x); got = app.Api().get_choices()
    if got: wrong.append((x, got))
check('odd values in the settings: back to normal', not wrong, wrong)
wrong = []
for x in odd + [None, 'mp4', [], 7]:
    write(theme='xp'); a = app.Api(); a.set_choices(x)
    if app.Api().get_choices() or settings() != dict(theme='xp', choices={}): wrong.append((x, settings()))
check('nor can the page put any in', not wrong, wrong)
for x in ('[]', '{broken', 'null', '7', '\xff', '[' * 100000):
    app.SETTINGS.write_bytes(x.encode('latin-1')); a = app.Api()
    if a.get_choices() or a.get_folder() != str(HOME/'Downloads'): wrong.append(x[:20])
check('damaged settings: a fresh start', not wrong, wrong); app.SETTINGS.unlink()

print('--- what may join the queue')
api = app.Api(); q = api._queue; added = []
q.add = lambda links, kind, quality, *more: added.append((kind, downloader.usual(kind, quality))) or downloader.DownloadQueue.add(q, [], kind, quality, *more)
L = [['https://x.test/a', False]]
check('every type is accepted', all(api.add(L, k, '1080') for k in VIDEO) and all(api.add(L, k, '192') for k in AUDIO), added)
check('nothing else', not any(api.add(L, k, '1080') for k in ('exe', '', None, 'MP4', 'best', 'webm', 'source')) and not api.add([['file:///c:/x', False]], 'mp4', '1080'))

added.clear(); [api.add(L, k, w) for k, w in (('mp3', '320'), ('mp3', '1080'), ('mp3', ''), ('mp4', '192'), ('mp4', None), ('mp4', '999'), ('m4a', '320'), ('wav', '192'), ('audio', ''))]
check('MP3 keeps its kbps, and an odd quality becomes the usual one', added == [('mp3', '320'), ('mp3', '192'), ('mp3', '192'), ('mp4', '1080'), ('mp4', '1080'), ('mp4', '1080'), ('m4a', ''), ('wav', ''), ('audio', '')], added)

print('--- the folder')
class Window:
    picked = None
    def create_file_dialog(self, kind, directory='', **k): self.asked = directory; return self.picked
api._window = Window(); music = HOME/'Musi\u010dki \u0161\u0111'; music.mkdir()
check('at first: Downloads', api.get_folder() == str(HOME/'Downloads'), api.get_folder())
check('Cancel changes nothing', api.choose_folder() == str(HOME/'Downloads') and 'folder' not in settings() and api._window.asked == str(HOME/'Downloads'))
Window.picked = (str(music),); check('Browse: the new folder counts at once and next time', api.choose_folder() == str(music) == api.get_folder() == app.Api().get_folder(), (api.get_folder(), app.Api().get_folder()))
music.rename(HOME/'away'); a = app.Api(); check('it is gone (an unplugged drive): Downloads for now', a.get_folder() == str(HOME/'Downloads'), a.get_folder())
a.set_choices(dict(kind='mp3')); a.set_theme('xp'); (HOME/'away').rename(music); check('and when it is back, it is used again', app.Api().get_folder() == str(music), settings())
wrong = [x for x in ('', None, 5, ['a'], {}, str(app.APP if hasattr(app, 'APP') else APP/'app.py'), 'no\0thing') if (write(folder=x), app.Api().get_folder())[1] != str(HOME/'Downloads')]
check('odd folders in the settings: Downloads', not wrong, wrong); app.SETTINGS.unlink()

print('--- the page asks what is new')
api = app.Api(); s = api.get_state(); check('everything the first time', s['items'] == [] and type(s['revision']) is int and not s.get('same'), s)
check('nothing new: only that', api.get_state(s['revision']) == {'same': True, 'revision': s['revision']}, api.get_state(s['revision']))
check('without a number: always everything', 'items' in api.get_state() and 'items' in api.get_state(None))
def changed(what):
    global s
    what(); new = api.get_state(s['revision']); good = 'items' in new and new['revision'] != s['revision']; s = new if good else s; return good
dead = 'http://127.0.0.1:9/a.mp4'
def wait(): 
    end = time.time() + 30
    while api._queue.busy() and time.time() < end: time.sleep(.05)
check('a message is news', changed(lambda: api._queue.say('hello')) and s['notice']['text'] == 'hello'); check('the same message again too', changed(lambda: api._queue.say('hello')))
check('a new row is news', changed(lambda: api.add([[dead, False]], 'mp4', '1080')) and len(s['items']) == 1, s); wait(); s = api.get_state(); check('it fails, as it should', s['items'][0]['state'] == 'failed', s)
check('then it is quiet', api.get_state(s['revision']).get('same') is True)

print('--- Start all')
api.add([[dead + '?2', False], [dead + '?3', False]], 'mp3', '192'); wait()
check('three failed', [i['state'] for i in api.get_state()['items']] == ['failed'] * 3, api.get_state())
tried = []; read = api._queue._read; api._queue._read = lambda item: tried.append(item.url) or read(item)
api.start_all(); wait(); check('Start all tries every one of them again', sorted(tried) == [dead, dead + '?2', dead + '?3'], tried)

print('--- the downloads that were not finished')
class Event:
    def __iadd__(self, f): return self
class FakeView:  # the page opens, does something, and the window closes
    do = None
    def create_window(self, *a, **k): FakeView.api = k['js_api']; w = Window(); w.events = type('E', (), dict.fromkeys(('shown', 'closing', 'closed', 'loaded'), Event()))(); return w
    def start(self, **k): FakeView.do(FakeView.api) if FakeView.do else None
    FOLDER_DIALOG, screens = 1, [None]
view, app.webview = app.webview, FakeView()
def session(do): FakeView.do = do; app.main()
rows = []
def leave(a):
    a.add([[dead + '?4', False]], 'mp3', '320'); a.add([[dead + '?5', False]], 'mkv', '720')
    end = time.time() + 30
    while a._queue.busy() and time.time() < end: time.sleep(.05)
session(leave); kept = json.loads(QUEUE.read_text(encoding='utf-8')) if QUEUE.exists() else None
check('failed ones are written down on close', kept and len(kept) == 2, kept)
def look(a): rows[:] = a.get_state()['items']; time.sleep(.4); rows.append(a._queue.busy())
session(look); check('and are there again next time, stopped, with their type and quality', [(i['state'], i['tag']) for i in rows[:-1]] == [('stopped', 'MP3 320'), ('stopped', 'MKV 720p')] and rows[-1] is False, rows)
session(lambda a: a.clear_list()); session(look); check('Clear list: they are gone for good', rows == [False], rows)
def stop(a): a.add([[dead + '?6', False], ['http://127.0.0.1:9/b.mp4', False]], 'audio', '192'); a.stop_all()
session(stop); session(look); check('stopped ones come back too', [(i['state'], i['tag']) for i in rows[:-1]] == [('stopped', 'Original')] * 2, rows)
good = json.loads(QUEUE.read_text(encoding='utf-8')); wrong = []
for junk in (b'', b'{', b'null', b'7', b'"x"', b'{}', b'[1, null, "x", [], {}]', b'\xff\xfe', b'[{"url": 5}]', b'[{"url": "file:///c:/windows/win.ini", "kind": "mp4"}]', json.dumps([{**good[0], 'kind': 'exe'}]).encode(), json.dumps([{**good[0], 'folder': 5}]).encode(),
             json.dumps([{**good[0], 'prefix': '../../'}]).encode(), json.dumps([{**good[0], 'depth': 'x'}]).encode(), json.dumps([{k: v for k, v in good[0].items() if k != 'url'}]).encode()):
    QUEUE.write_bytes(junk)
    try: session(look)
    except Exception as e: rows[:] = [repr(e)]
    if any(type(r) is not bool and not (junk.startswith(b'[{"url": "http') and r['state'] == 'stopped') for r in rows): wrong.append((junk[:60], rows[:]))
check('a damaged list: the app opens, and nothing odd gets in', not wrong, wrong)
QUEUE.write_text(json.dumps([{'url': 7}, good[0], None]), encoding='utf-8'); session(look); check('one bad line does not cost the others', len(rows) == 2, rows)
QUEUE.write_text(json.dumps(good), encoding='utf-8'); real_read = Path.read_bytes; tries = []
def held(self):  # OneDrive has it
    if self == QUEUE: tries.append(1)
    if self == QUEUE and len(tries) <= busy: raise PermissionError(13, 'in use')
    return real_read(self)
Path.read_bytes = held; busy = 2; a = app.Api(); a._load_queue(); check('the list is held for a moment: read all the same', len(a._queue.save_rows()) == len(good) and a._safe, a._queue.save_rows())
tries.clear(); busy = 999; a = app.Api(); a._load_queue(); a.add([[dead + '?6', False]], 'mp4', '1080'); a._keep_queue(); check('held for long: what waits in it is not overwritten, and the page may not say that it is kept', json.loads(QUEUE.read_text(encoding='utf-8')) == good and a.keep_list() is False, QUEUE.read_text())
Path.read_bytes = real_read
QUEUE.unlink(missing_ok=True); a = app.Api(); a._load_queue(); a.add([[dead + '?7', False]], 'mp4', '1080')
end = time.time() + 30
while a._queue.busy() and time.time() < end: time.sleep(.05)
a._keep_queue(); s = a.get_state(); QUEUE.unlink(); QUEUE.mkdir(); a._queue.clear_list(); s = a.get_state(); a._keep_queue(); new = a.get_state(s['revision']); QUEUE.rmdir(); QUEUE.write_text('[]')
check('the list can no longer be written: the page hears that at once', s['kept'] is True and new.get('kept') is False, (s, new))
a = app.Api(); a._load_queue(); a.add([[dead + '?9', False]], 'mp4', '1080'); check('right before closing, the page may say that they will be waiting', a.keep_list() is True and len(json.loads(QUEUE.read_text())) == 1)
QUEUE.unlink(); QUEUE.mkdir(); a.add([[dead + '?10', False]], 'mp4', '1080'); check('but not if the list cannot be written', a.keep_list() is False); QUEUE.rmdir(); QUEUE.write_text('[]')
a = app.Api(); a.add([[dead + '?11', False]], 'mp4', '1080'); check('and not in a second window, whose list is not kept', a.keep_list() is False and a.get_state()['kept'] is False and QUEUE.read_text() == '[]')
closed = []; usual_close = downloader.DownloadQueue.close; downloader.DownloadQueue.close = lambda self: closed.append(QUEUE.exists())
session(lambda a: a.add([[dead + '?8', False]], 'mp4', '1080')); downloader.DownloadQueue.close = usual_close; check('closing the window tells the queue, after the list is written', closed == [True], closed)
QUEUE.unlink(); session(lambda a: None); check('nothing left to do: no list is made', not QUEUE.exists() or json.loads(QUEUE.read_text()) == [], QUEUE)

print(sum(ok), 'of', len(ok), 'passed')
