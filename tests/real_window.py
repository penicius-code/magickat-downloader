"""Clicks through the whole app: file types, playlists, Stop and Start all, closing in the middle and coming back.

    python tests/real_window.py            (or only some:  python tests/real_window.py clicks choices)

A browser stands in for the window (see realapp.py), but it is the real Api behind the page. How everything looks is in
themes.py and messages.py, and what only macOS can do is in mac_window.py.
"""
from common import *
import glob, json, re, sys, time
from realapp import apart
# part -> how often the app opens for it, and with what each time
PARTS = {'clicks': ['clicks'], 'choices': ['choices'], 'again': ['leave', 'come_back', 'gone']}
results = []
def check(label, cond, extra=''): results.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)

# ---- clicking through the real thing ----
def clicks(app):
    import shutil, server
    window, api, OUT, js = app.window, app.api, str(app.downloads), app.js
    site = folder('real_site'); shutil.copytree(SITE, site, dirs_exist_ok=True); port = server.start(site, 0).server_address[1]; B = f'http://127.0.0.1:{port}'
    for f in glob.glob(f'{site}/*.rss'): Path(f).write_bytes(re.sub(rb'127\.0\.0\.1:\d+', f'127.0.0.1:{port}'.encode(), Path(f).read_bytes()))
    app.size(520, 570)
    states = lambda: [(i['name'], i['state']) for i in api._queue.snapshot()['items']]
    status, line = lambda: app.text('#status'), lambda: app.text('#bar')
    shown = lambda: js("[...document.querySelectorAll('#list li .state')].map(e=>e.textContent)")
    def idle(seconds=90): app.until(lambda: not api._queue.busy(), 'the queue never finished', seconds); app.wait(600)
    def add(text): app.fill('#url', text); app.press('Enter'); app.wait(150)
    def pick(kind): app.click(f'[name=kind][value={kind}]')
    def clear(): app.click('#clear'); app.until(lambda: not js("document.querySelectorAll('#list li').length"))
    def row(n, inside=''): return f'#list li:nth-child({n}) {inside}'.strip()
    def last(kind): return [w for k, w in app.opened if k == kind]
    def quiet(): app.until(lambda: time.time() > quiet.until); js('notice.until=0;draw()')   # lets a notice pass
    quiet.until = 0
    exists = lambda name: os.path.exists(f'{OUT}/{name}')

    # several links at once, one after another, MP3 mixed in
    add(f'{B}/clip.mp4'); check('the box is empty after adding', js("document.getElementById('url').value") == '')
    pick('mp3'); add(f'{B}/one.mp4 {B}/two.mp4'); pick('mp4'); idle()
    check('three downloads finish', [s for _, s in states()] == ['done'] * 3, states())
    check('files saved, two of them as MP3', sorted(os.listdir(OUT)) == ['clip.mp4', 'one.mp3', 'two.mp3'], os.listdir(OUT))
    check('says all done', status().startswith('All done: 3'), status())
    check('the line is full', '100%' in line() and '\u2591' not in line() and '\u2588' * 20 in line(), line())

    # finished rows open their folder and their file
    check('finished rows have the folder button, not "try again"', app.seen('#list .show') == 3 and app.seen('#list .retry') == 0)
    app.click(row(2, '.show')); app.wait(200)
    check('the folder button shows that very file', last('folder') == [str(Path(OUT, 'one.mp3'))], app.opened)
    app.opened.clear(); app.click(row(1), count=2, at=(90, 9)); app.wait(300)
    check('a double-click opens the video itself, once', app.opened == [('file', str(Path(OUT, 'clip.mp4')))], app.opened)
    app.opened.clear(); app.click(row(2, '.show'), count=2); app.wait(300); check('two quick clicks on the folder button play nothing', not last('file'), app.opened)
    def broken(path): raise OSError('no player')
    real, window.mac.open_file = window.mac.open_file, broken; app.click(row(2), count=2, at=(90, 9)); app.wait(500); check('no player: says so', "couldn't open that file" in status(), status()); window.mac.open_file = real
    app.opened.clear(); os.rename(f'{OUT}/one.mp3', f'{OUT}/moved.mp3'); app.click(row(2, '.show')); app.wait(500)
    check('a moved file: says so, opens nothing', not app.opened and "isn't there anymore" in status(), (status(), app.opened)); os.rename(f'{OUT}/moved.mp3', f'{OUT}/one.mp3')
    check('an unknown row is harmless', api.show_file(12345) is None and api.play_file(12345) is None and not app.opened)
    app.hover('#ver'); under = js("getComputedStyle(document.getElementById('ver')).textDecorationLine"); app.click('#ver'); app.wait(200)
    check('the version number opens the page, and is underlined under the mouse', app.opened == [('page', '')] and under == 'underline', (app.opened, under)); app.opened.clear()
    app.click('#open'); app.wait(200); check('Open folder opens the save folder', app.opened == [('file', OUT)], app.opened); app.opened.clear()

    # the window's edges and size (mac_window.py really drags one)
    grabs = []; window.mac.drag_edge = lambda w, edge: grabs.append(edge)
    for x, y in ((518, 300), (2, 300), (260, 568), (260, 1), (518, 568), (1, 1), (518, 1), (2, 568)): app.click((x, y))
    app.wait(200); check('all eight edges and corners can be grabbed', sorted(grabs) == sorted(window.EDGES), grabs)
    short = len(line()); app.size(900, 700); app.wait(900)
    check('the line grows with the window', len(line()) > short + 40 and js("(()=>{const b=document.getElementById('bar');return b.scrollWidth<=b.clientWidth})()"), line())
    kept = lambda: json.loads(app.settings.read_text(encoding='utf-8')).get('size') if app.settings.exists() else None
    check('the size is remembered', kept() == [900, 700] and api._size() == (900, 700), kept())
    app.size(520, 570); app.wait(700); before = kept()
    look = lambda: js("[document.body.classList.contains('full'),document.getElementById('topbar').classList.contains('pywebview-drag-region'),getComputedStyle(document.querySelector('.edge')).display]")
    was = app.form.Bounds.Width; app.click('#full'); app.wait(400); app.size(1600, 900); app.wait(700)
    check('full size: really fills the screen; no dragging, no edges, size not remembered', app.form.Bounds.Width > was and look() == [True, False, 'none'] and kept() == before, (app.form.Bounds.Width, was, look(), kept()))
    app.click('#topbar', count=2, at=(200, 15)); app.wait(400); app.size(520, 570); app.wait(700)
    check('a double-click on the top bar goes back', app.form.Bounds.Width == was and look() == [False, True, 'block'], (app.form.Bounds.Width, look()))
    app.click('#min'); app.wait(500); small = str(app.form.WindowState); app.win.restore(); app.wait(500); check('minimize works', small == 'Minimized' and str(app.form.WindowState) == 'Normal', small)
    clear(); check('Clear list empties it', states() == [])

    # a playlist: its own folder, numbered, and one broken video doesn't stop the rest
    app.until("!document.body.classList.contains('busy')"); js("window.G=[];window.offs=0;new MutationObserver(()=>{if(!document.body.classList.contains('busy'))offs++}).observe(document.body,{attributes:true,attributeFilter:['class']});window.gt=setInterval(()=>G.push([gem.clock,document.querySelector('#mascot .stone').style.getPropertyValue('--stone')]),100)")
    add(f'{B}/list.rss'); idle(); app.wait(1900); js('clearInterval(gt)'); G, offs = js('G'), js('offs')
    check('the gem runs on through the whole playlist', all(b[0] >= a[0] for a, b in zip(G, G[1:])) and offs == 1 and len({g[1] for g in G}) > 5, (offs, len(G)))
    check('four rows: 3 saved, 1 failed', [s for _, s in states()] == ['done'] * 3 + ['failed'], states())
    check('its own folder, numbered files', len(glob.glob(f'{OUT}/My*')) == 1 and [f[:5] for f in sorted(os.listdir(glob.glob(f'{OUT}/My*')[0]))] == ['01 - ', '02 - ', '03 - '], os.listdir(OUT))
    quiet(); check('the summary mentions it', '3 saved, 1 failed' in status(), status()); app.shot('real_playlist.png')
    app.click(row(4, '.name')); app.wait(200); check('a click on the failed one shows why', "This video isn't there" in status(), status())
    shutil.copy(f'{site}/clip.mp4', f'{site}/gone.mp4'); app.click(row(4, '.retry')); idle(); check('its arrow tries again', [s for _, s in states()] == ['done'] * 4, states()); os.remove(f'{site}/gone.mp4'); clear()

    # already saved
    HINT = 'Suggestion: Try moving folder or add new location'
    add(f'{B}/clip.mp4'); idle(); quiet(); check('already saved: says so, with the tip', shown() == ['Already saved'] and status() == 'All done: 1 saved. ' + HINT, (shown(), status())); clear(); app.wait(500)
    check('the tip goes with Clear list', status() == 'Ready', status())
    add(f'{B}/two.html'); idle(); check('a page with two videos stays one row, both saved', len(states()) == 1 and states()[0][1] == 'done' and '(2 videos)' in states()[0][0], states()); clear()

    # adding while it downloads, the same link twice, cancelling
    add(f'{B}/slow/big.mp4'); app.until("[...document.querySelectorAll('#list li.downloading .state')].some(e=>parseInt(e.textContent)>3)", 'the slow one never got going', 40)
    add(f'{B}/three.mp4'); add(f'{B}/three.mp4'); check('the same link twice is skipped', len(states()) == 2 and 'already in the queue' in status(), (states(), status()))
    check('the cat is at work and its flame follows', js("document.body.classList.contains('busy')&&+document.getElementById('mascot').style.getPropertyValue('--load')>0"))
    now = line(); check('the line moves', now.startswith('[') and 0 < now.count('\u2588') < now.count('\u2591') and '%' in now, now)
    quiet(); app.wait(300); check('says what it is doing', re.match(r'Downloading 1 of 2 \u00b7 [\d.]+ MB/s', status()), status()); app.shot('real_busy.png')
    app.click('#close'); asked = app.seen('#ask'); app.press('Escape'); check('closing asks first, Escape keeps the app open', asked == 1 and not app.seen('#ask'))
    app.click('#clear') if js("!document.getElementById('clear').disabled") else None; check('Clear list leaves what is still to do', [s for _, s in states()] == ['downloading', 'waiting'] and glob.glob(f'{OUT}/*.part'), states())
    app.click('#list li.downloading .x'); idle(); check('cancelling removes the row, and the next one runs', states() == [('three', 'done')], states())
    check('and leaves no pieces', not glob.glob(f'{OUT}/**/*.part', recursive=True) and not glob.glob(f'{OUT}/*big*'), os.listdir(OUT)); clear()

    # Stop all, and the arrow on a stopped one
    add(f'{B}/slow/big.mp4 {B}/slow/big.mp4?b=2 {B}/slow/big.mp4?c=3'); app.until("document.querySelector('#list li.downloading')", seconds=40); app.wait(500); app.click('#stop'); app.wait(2500)
    check('Stop all keeps the list and cleans up', [s for _, s in states()] == ['stopped'] * 3 and not glob.glob(f'{OUT}/*big*'), (states(), os.listdir(OUT)))
    check('says so, and the line is empty again', status().startswith('Stopped. 0 saved, 3 not downloaded') and '  0%' in line() and app.text('#stop') == 'Start all', (status(), line(), app.text('#stop')))
    check('every stopped one has the arrow', app.seen('#list li.stopped .retry') == 3)
    add(f'{B}/three.mp4'); idle(); check('others still work', states()[-1] == ('three', 'done') and [s for _, s in states()[:3]] == ['stopped'] * 3, states())
    app.click(row(2, '.retry')); app.until("document.querySelector('#list li.downloading')", seconds=40); app.wait(800); app.click('#stop'); app.until(lambda: app.seen(row(2, '.retry'))); app.click(row(2, '.retry')); app.wait(1500)
    check('stop and arrow right after each other', [s for _, s in states()][:3] == ['stopped', 'downloading', 'stopped'] and len(glob.glob(f'{OUT}/*.part')) == 1, (states(), os.listdir(OUT)))
    app.click('#stop'); app.wait(2500); check('the pieces are gone again', not glob.glob(f'{OUT}/*.part'), os.listdir(OUT)); clear()

    # MP3 and MP4 of the same video, and the cover switch
    check('no cover switch for MP4', not app.seen('#coverbox')); pick('mp3'); check('it appears for MP3, switched on', app.seen('#coverbox') and js("document.getElementById('cover').checked"))
    add(f'{B}/clip.mp4'); idle(); check('the MP3 leaves the MP4 alone', exists('clip.mp4') and exists('clip.mp3'), os.listdir(OUT)); clear()
    app.click('#coverbox'); app.wait(300); check('a click turns it off and remembers', not js("document.getElementById('cover').checked") and api.get_cover() is False)
    add(f'{B}/c_jpg.html'); idle(); check('off: no cover', 'cover' not in api._queue.snapshot()['items'][-1]['tag'] and b'APIC' not in Path(glob.glob(f'{OUT}/Cover jpg*.mp3')[0]).read_bytes()[:4096]); clear()
    os.remove(glob.glob(f'{OUT}/Cover jpg*.mp3')[0]); app.click('#coverbox'); add(f'{B}/c_jpg.html'); idle(); check('on: with cover', b'APIC' in Path(glob.glob(f'{OUT}/Cover jpg*.mp3')[0]).read_bytes()[:4096]); clear()
    add(f'{B}/slow/big.mp4'); app.until("document.querySelector('#list li.downloading')", seconds=40); app.wait(1000); app.click('#list li.downloading .x'); app.wait(2500); check('a cancelled MP3 leaves nothing', not glob.glob(f'{OUT}/*big*'), os.listdir(OUT)); pick('mp4')
    check('no working files left behind', not glob.glob(f'{OUT}/**/*temp*', recursive=True))

    # the small things
    app.wait(1700); check('the cat rests when nothing runs', not js("document.body.classList.contains('busy')"))
    app.click('#themes'); open_ = app.seen('#menu'); app.click('#menu [data-theme=xp]'); app.wait(300); check('the theme menu opens, changes the look and remembers it', open_ and not app.seen('#menu') and api.get_theme() == 'xp' and js("document.getElementById('theme').href.endsWith('xp.css')"))
    app.picked = [str(app.home)]; app.click('#browse'); app.wait(300); check('Browse changes the folder', js("document.getElementById('folder').value") == str(app.home) == api.get_folder() and app.opened[-1] == ('dialog', OUT), app.opened)
    app.picked = None; app.click('#browse'); app.wait(300); check('Browse, then Cancel: the folder stays', js("document.getElementById('folder').value") == str(app.home) == api.get_folder())
    green = lambda text: app.fill('#url', text) or js("document.getElementById('url').classList.contains('ready')")
    seen = {x: green(x) for x in ('https://youtu.be/abc', 'https://www.youtube.com/playlist?list=PL1&si=2', ' https://a.example/1  http://b.example/2 ', 'hello', 'https://', 'https://x', 'youtube.com/watch?v=1', 'https://a.example/1 and this', 'ftp://a.example/x', '')}
    check('the box turns green for links, not for anything else', list(seen.values()) == [True] * 3 + [False] * 7, seen)
    add('hello'); app.wait(300); check('no link: refused, and it stays in the box', js("document.getElementById('url').value") == 'hello' and 'full link' in status(), status())
    app.fill('#url', 'https://www.youtube.com/watch?v=abc&list=PL123'); app.press('Enter'); app.wait(200); check('asks about the playlist, and Enter alone does not answer', app.seen('#ask') == 1 and 'playlist' in app.text('#asktext') and states() == []); app.shot('real_ask.png')
    app.click('#askbuttons button:nth-child(3)'); check('Cancel adds nothing', states() == [] and not app.seen('#ask'))
    app.fill('#url', ''); js("(()=>{const d=new DataTransfer();d.setData('text','https://a.example/1\\nhttps://a.example/2');document.getElementById('url').dispatchEvent(new ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true}))})()")
    check('several lines pasted: the links stay apart', js("document.getElementById('url').value").split() == ['https://a.example/1', 'https://a.example/2']); app.fill('#url', '')

# ---- file types, explanations, the click on a name, Start all, the Dock ----
def free_port():
    import socket
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); return s.getsockname()[1]
class Person:
    """What the parts below do with the mouse and the keyboard again and again."""
    def __init__(self, app): self.app = app; app.size(520, 570)
    def rows(self): return self.app.api._queue.snapshot()['items']
    def states(self): return [r['state'] for r in self.rows()]
    def idle(self): self.app.until(lambda: not self.app.api._queue.busy(), 'the queue never finished', 90); self.app.wait(700)
    def add(self, text): self.app.fill('#url', text); self.app.press('Enter'); self.app.wait(200)
    def sort(self, which): self.app.click(f'[name=kind][value={dict(video="mp4", audio="mp3")[which]}]')
    def pick(self, box, value):
        """Picks a line of a box. (On a Mac the arrow keys open its list, and that belongs to macOS.)"""
        self.app.js("(b,v)=>{const e=document.getElementById(b);e.focus();if(e.value!==v){e.value=v;for(const n of ['input','change'])e.dispatchEvent(new Event(n,{bubbles:true}))}}", box, value)
        self.app.wait(150)
    def type(self, value): self.pick('type' if self.now()[0] == 'mp4' else 'sound', value)
    def quality(self, value): self.pick('quality' if self.now()[0] == 'mp4' else 'rate', value)
    def now(self):
        """[Video or Audio, the type, the quality, whether its box is grayed out], as the person sees them."""
        return self.app.js("(()=>{const k=document.querySelector('[name=kind]:checked').value,a=i=>document.getElementById(i),q=a(k==='mp4'?'quality':'rate');return [k,a(k==='mp4'?'type':'sound').value,q.value,q.disabled]})()")
    def tip(self, selector):
        self.app.hover((250, 15)); self.app.wait(80); self.app.hover(selector); self.app.wait(750); return self.app.js("document.getElementById('tip').hidden?'':document.getElementById('tip').textContent")

def choices(app):
    import made_up
    js, api, OUT, me, dock = app.js, app.api, app.downloads, Person(app), app.dock; S = made_up.start(free_port())
    seen = lambda *ids: [i for i in ids if app.seen('#' + i)]
    check('at first: MP4 video at 1080p, no cover switch', me.now() == ['mp4', 'mp4', '1080', False] and seen('type', 'quality', 'sound', 'rate', 'coverbox') == ['type', 'quality'], me.now())

    # explanations
    tips = {s: me.tip(s) for s in ('#help', '#clear', '#ver', '#folder', '#past')}
    check('a moment under the mouse, and what is not obvious explains itself', all(len(t) > 4 for t in tips.values()) and 'New versions are there' in tips['#ver'], tips); app.shot('real_tip.png')
    tips = {s: me.tip(s) for s in ('#go', '#open', '#browse', '#themes')}; check('what everybody knows does not', not any(tips.values()), tips)
    me.tip('#clear'); app.hover((250, 15)); app.wait(100); check('and it stops when the mouse leaves', not app.seen('#tip'))
    app.hover('#clear'); app.wait(200); check('not at once', not app.seen('#tip')); app.click('#themes'); app.hover('#clear'); app.wait(700); check('and never on top of an open list', app.seen('#menu') and not app.seen('#tip')); app.press('Escape'); app.hover((250, 15))

    # the file types, and what is behind the question mark
    lines = lambda: js("[...document.querySelectorAll('#about dt')].filter(e=>e.getClientRects().length).map(e=>[e.textContent,e.nextElementSibling.textContent])")
    app.click('#help'); got = lines(); check('the question mark explains the four types for video', [n for n, _ in got] == ['MP4', 'MKV', 'Original', 'GIF'] and all(len(t) > 25 for _, t in got), got); app.shot('real_types.png')
    app.click('#help'); check('a second click closes it', not app.seen('#about')); app.click('#help'); app.press('Escape'); check('Escape too', not app.seen('#about')); app.click('#help'); app.click('#status'); check('and a click somewhere else', not app.seen('#about') and me.now()[1] == 'mp4')
    me.type('mkv'); check('a type is picked, explained in one line, and remembered', me.now() == ['mp4', 'mkv', '1080', False] and app.text('#status').startswith('MKV: ') and api.get_choices()['type'] == 'mkv', (me.now(), app.text('#status'), api.get_choices()))
    me.quality('720'); check('the quality is remembered', me.now()[2] == '720' == api.get_choices()['quality'], (me.now(), api.get_choices()))
    me.sort('audio'); check('audio: MP3 at 192, with the cover switch', me.now() == ['mp3', 'mp3', '192', False] and seen('type', 'quality', 'sound', 'rate', 'coverbox') == ['sound', 'rate', 'coverbox'] and js("document.getElementById('cover').checked"), me.now())
    me.quality('320'); check('its sound quality is remembered', me.now()[2] == '320' == api.get_choices()['rate'], me.now())
    app.click('#help'); got = lines(); app.press('Escape'); check('and the four types for audio', [n for n, _ in got] == ['MP3', 'M4A', 'WAV', 'Original'] and all(len(t) > 25 for _, t in got) and 'More kbps makes a bigger file, but hardly a better sound.' in got[0][1], got)
    cover = lambda: js("[document.getElementById('cover').checked,document.getElementById('cover').disabled]")
    me.type('m4a'); check('M4A has no quality to pick, and says why', me.now()[3] is True and cover() == [True, False] and me.tip('#rate') == 'Only an MP3 has a quality to pick', (me.now(), cover()))
    me.type('wav'); check('nor has a WAV, and it has no cover, and says why', me.now()[3] is True and cover() == [False, True] and 'no place for a cover' in me.tip('#coverbox') and api.get_cover() is True, (me.now(), cover()))
    me.type('audio'); check('nor has Original', me.now()[3] is True and cover() == [True, False], me.now())
    me.type('mp3'); check('back to MP3: the switch is still on, and so is 320', cover() == [True, False] and me.now() == ['mp3', 'mp3', '320', False], me.now())
    me.sort('video'); check('back to video: the last type and quality', me.now() == ['mp4', 'mkv', '720', False], me.now()); me.sort('audio'); check('and to audio', me.now()[1:3] == ['mp3', '320'], me.now())

    # every type once, from the click to the file
    for sort, name, ending, tag in (('video', 'mp4', 'mp4', 'MP4 360p'), ('video', 'mkv', 'mkv', 'MKV 360p'), ('video', 'original', 'webm', 'WebM 360p'), ('audio', 'mp3', 'mp3', 'MP3'), ('audio', 'm4a', 'm4a', 'M4A'),
                                    ('audio', 'wav', 'wav', 'WAV'), ('audio', 'audio', 'opus', 'Opus')):
        me.sort(sort); me.type(name); me.add(S + 'both'); me.idle(); r = me.rows()[-1]; path = api._queue.path_of(r['id'])
        check(f'{sort} as {name}: saved, and the row says what it is', r['state'] == 'done' and path.endswith('.' + ending) and os.path.exists(path) and js("document.querySelector('#list li:last-child .tag').textContent.split(' \u00b7 ')[0]") == r['tag'] and r['size'] == os.path.getsize(path) and r['tag'].startswith(tag) and 'cover' not in r['tag'], (r, path))
    check('seven files, nothing else', len(os.listdir(OUT)) == 7, os.listdir(OUT)); app.shot('real_kinds.png')

    # a double-click opens the file, once; one click never does
    first = api._queue.path_of(me.rows()[0]['id']); name = '#list li:nth-child(1) .name span'; app.opened.clear()
    for part in ('.name span', '.name', '.tag', '.state'): app.click('#list li:nth-child(1) ' + part); app.wait(700)
    check('one click opens nothing, wherever it is on the row', not app.opened, app.opened); check('the row says how it is done', me.tip('#list li:nth-child(1)').endswith('Double-click to open'))
    for part in ('.name span', '.tag'):
        app.click('#list li:nth-child(1) ' + part, count=2); app.wait(400); check(f'a double-click on {part} opens the file once', app.opened == [('file', first)], app.opened); app.wait(1100); app.opened.clear()
    app.click(name, count=2); app.click(name, count=2); app.wait(400); check('four quick clicks too', app.opened == [('file', first)], app.opened); app.wait(1100); app.opened.clear()
    js("s=>document.querySelector(s).focus()", name); app.press('Enter'); app.wait(300); check('Enter on the name opens it too', app.opened == [('file', first)], app.opened); app.opened.clear()
    app.click('#list li:nth-child(1) .show'); app.wait(300); check('the folder button still shows the folder', app.opened == [('folder', str(first))], app.opened); app.opened.clear()
    Item = type(api._queue._items[0]); odd = [OUT / 'run.exe', OUT / 'page.html', OUT / 'link.url', OUT / 'song.mp3.bat', OUT / 'script.js']; there = len(me.rows())
    for n, p in enumerate(odd): p.write_text('x'); api._queue._items.append(Item(900 + n, 'x', 'original', '1080', str(OUT), name=p.name, state='done', path=str(p)))
    app.wait(2500); [app.click(f'#list li:nth-child({there + 1 + n}) .name span', count=2) for n in range(len(odd))]; app.wait(400); check('only video and audio is ever opened, and it says so', not app.opened and "isn't a video or a song" in app.text('#status'), (app.opened, app.text('#status'))); [p.unlink() for p in odd]; app.opened.clear()
    app.click('#clear'); app.until(lambda: not js("document.querySelectorAll('#list li').length"))

    # when nothing happens, nothing is drawn, and hardly anything is asked
    asked, real = [], api.get_state; api.get_state = lambda *seen: (lambda answer: asked.append(answer) or answer)(real(*seen)); js('notice.until=0;showStatus()'); app.wait(2500); asked.clear()
    js("window.DRAWN=0;window.what=[];window.eye=new MutationObserver(l=>{DRAWN+=l.length;what.push(...l.slice(0,3).map(m=>m.type+' '+(m.target.id||m.target.className||m.target.nodeName)))});eye.observe(document,{subtree:true,childList:true,attributes:true,characterData:true})"); app.wait(5000)
    check('an idle window: a question every few seconds, a short answer, nothing drawn', js('DRAWN') == 0 and 1 <= len(asked) <= 6 and all(a.get('same') for a in asked), (js('DRAWN'), js('what.slice(0,9)'), asked[:3])); js('eye.disconnect()')

    # Start all; the Dock shows it; a minimized window rests
    me.sort('video'); me.type('mp4'); made_up.Site.drip = .8; made_up.Site.broken['mute'] = ['This one is broken.'] * 9; dock.clear()
    me.add(f'{S}one {S}old {S}mixed'); app.until("document.querySelector('#list li.downloading')", seconds=30); app.wait(2500); told = list(dock)
    check('the cat in the Dock shows how far it is', any(k == 'badge' and v.endswith('%') and 0 < int(v[:-1]) < 100 for k, v in told), told)
    app.click('#min'); app.wait(1500); hidden_ = js('document.hidden'); clock = js('clock'); app.win.restore(); app.wait(800)
    check('minimized: the cat and the line stand still', hidden_ and clock == 0, (hidden_, clock)) if hidden_ else print('     (this desktop does not tell the page that it is minimized, so that was not tested)')
    check('back again: they move', js('clock') != 0 and not js('document.hidden'))
    check('while something runs, the button says Stop all', app.text('#stop') == 'Stop all'); app.click('#stop'); app.click('#stop'); app.wait(1500)
    check('Stop all, even with a second quick click: everything is stopped, and the button now says Start all', me.states() == ['stopped'] * 3 and app.text('#stop') == 'Start all' and not js("document.getElementById('stop').disabled"), (me.states(), app.text('#stop')))
    check('nothing is left on the cat in the Dock', [t for t in dock if t[0] == 'badge'][-1] == ('badge', ''), dock[-4:])
    made_up.Site.drip = 0; made_up.Site.slow['mute'] = 2.5; me.add(S + 'mute'); me.idle(); check('one fails', me.states() == ['stopped'] * 3 + ['failed'], me.states()); app.wait(1500)
    check('the cat jumps when it is over', ('bounce', 1) in dock, dock[-6:])
    made_up.Site.broken.clear(); dock.clear(); app.click('#stop'); app.wait(300); app.until(lambda: me.states() == ['done'] * 4, f'not all of them finished', 60); app.wait(1500)
    check('Start all: the stopped and the failed ones are all saved', len([f for f in os.listdir(OUT) if f.endswith('.mp4')]) == 5, os.listdir(OUT))
    check('and the cat rests, after one jump', [t for t in dock if t[0] == 'badge'][-1:] in ([], [('badge', '')]) and 1 <= len([t for t in dock if t[0] == 'bounce']) <= 2, dock)
    check('nothing left over', not [f for f in os.listdir(OUT) if 'temp' in f or f.endswith('.part')], os.listdir(OUT))

# ---- closing in the middle, and what is there next time ----
def leave(app):
    import made_up
    js, me, port = app.js, Person(app), free_port(); S = made_up.start(port); (app.home / 'port').write_text(str(port)); music = app.home / 'Music \u0161\u0111'; music.mkdir(); queue = app.home / 'queue.json'
    app.picked = [str(music)]; app.click('#browse'); app.wait(300); me.type('mkv'); me.quality('720'); me.add(S + 'one'); me.idle(); check('one is saved in the new folder', os.listdir(music) == ['In one piece.mkv'], os.listdir(music))
    made_up.Site.drip = 1; me.sort('audio'); me.type('audio'); me.add(S + 'opus'); me.sort('video'); me.add(f'{S}old {S}both'); app.until("document.querySelector('#list li.downloading')", seconds=30); app.wait(5000)
    kept = json.loads(queue.read_text(encoding='utf-8')) if queue.exists() else []; check('a few seconds later they are written down, in case the Mac crashes', [r.get('kind') for r in kept] == ['audio', 'mkv', 'mkv'], kept)
    app.click('#close'); check('closing asks first, and says that they will be waiting', 'next time' in app.text('#asktext'), app.text('#asktext')); app.click('#askbuttons button:nth-child(2)')
    check('then it closes', app.over.wait(15)); kept = json.loads(queue.read_text(encoding='utf-8')); check('three are left for next time', len(kept) == 3 and kept[1]['quality'] == '720', kept)
def come_back(app):
    import made_up
    js, api, me = app.js, app.api, Person(app); S = made_up.start(int((app.home / 'port').read_text())); music = app.home / 'Music \u0161\u0111'; queue = app.home / 'queue.json'; app.until("document.querySelector('#list li')")
    check('they are back, stopped', me.states() == ['stopped'] * 3 and [r['tag'].split()[0] for r in me.rows()] == ['Original', 'MKV', 'MKV'], me.rows()); check('and it says so', 'last time' in app.text('#status') or 'Stopped' in app.text('#status'), app.text('#status')); app.shot('real_back.png')
    check('so are the folder, the type and the quality', me.now()[:3] == ['mp4', 'mkv', '720'] and js("document.getElementById('folder').value") == str(music) == api.get_folder(), (me.now(), api.get_folder()))
    app.wait(1500); check('nothing starts by itself', me.states() == ['stopped'] * 3 and not made_up.Site.looks, (me.states(), made_up.Site.looks))
    app.wait(800); app.click('#stop'); app.wait(300); app.until(lambda: me.states() == ['done'] * 3, 'Start all did not finish', 60); check('Start all gets them after all, into their folder', sorted(os.listdir(music)) == ['In one piece.mkv', 'Just Opus.opus', 'Only MP4 here.mkv', '\u017duti \u010camac - Little Song (Official Video).mkv'] or len(os.listdir(music)) == 4, os.listdir(music))
    check('no pieces are left of the first try', not [f for f in os.listdir(music) if '.part' in f or 'temp' in f], os.listdir(music))
    app.until(lambda: not queue.exists() or json.loads(queue.read_text(encoding='utf-8')) == [], 'the list never got empty', 10); check('nothing is left for next time', True)
    made_up.Site.drip = .4; me.add(S + 'mixed'); app.until("document.querySelector('#list li.downloading')", seconds=30); app.wait(5000); print('     now the app crashes')
def before_gone(home): os.rename(home / 'Music \u0161\u0111', home / 'unplugged')
def gone(app):
    me = Person(app); app.until("document.querySelector('#list li')"); check('after a crash the running one is back too', me.states() == ['stopped'] and me.rows()[0]['name'] == 'H264 and Opus', me.rows())
    said = app.text('#status'); app.wait(5500); check('it says so and keeps saying it, together with the one that is waiting', "isn't there" in said and '1 download is waiting' in said and app.text('#status') == said, (said, app.text('#status')))
    check('the folder is gone: Downloads for now', app.api.get_folder() == str(app.downloads) == app.js("document.getElementById('folder').value"), app.api.get_folder()); print('     it says:', said)
    check('but it is not forgotten', json.loads(app.settings.read_text(encoding='utf-8'))['folder'].endswith('Music \u0161\u0111'), app.settings.read_text(encoding='utf-8'))
    app.wait(800); app.click('#clear'); app.wait(500); check('Clear list removes it, and nothing is waiting any more', me.states() == [] and 'waiting' not in app.text('#status') and "isn't there" in app.text('#status'), app.text('#status'))
    me.add('http://127.0.0.1:9/a.mp4'); me.idle()
    app.click('#close'); check('with nothing running it closes without a question', app.over.wait(15))
    kept = json.loads((app.home / 'queue.json').read_text(encoding='utf-8')); check('what was in the queue is there afterwards', [r['url'] for r in kept] == ['http://127.0.0.1:9/a.mp4'], kept)

def main():
    names = sys.argv[1:] or PARTS; good = total = 0
    for name in [run for part in names for run in PARTS.get(part, [part])]:
        code, text = apart([__file__, '--inside', name], 900); text = text.rstrip()
        score = re.search(r'\n(\d+) of (\d+) in this part$', text)
        print(f'--- {name}\n{text}' + ('' if score else f"\nFAIL {name} {'took too long' if code is None else 'broke off'}"), flush=True)
        seen = len(re.findall(r'(?m)^PASS ', text)), len(re.findall(r'(?m)^(?:PASS|FAIL) ', text)); good += seen[0]; total += seen[1] + (not score or code != 0)
    print(good, 'of', total, 'passed'); sys.exit(good != total)

if __name__ == '__main__':
    if sys.argv[1:2] != ['--inside']: main()
    from realapp import App
    import subprocess
    if not (SITE / 'dash' / 'movie.mpd').exists(): make_site()
    def play(app):
        try: globals()[sys.argv[2]](app)
        except Exception:
            import traceback; check('went through to the end', False, '\n' + traceback.format_exc())
            if not app.over.is_set(): app.shot('real_broke_off.png')
        # a window that is gone can't answer any more, and pywebview calls that an error in the script
        wrong = [t for t in app.trouble if t != 'Error occurred in script'] if app.over.is_set() else app.errors()
        check('no errors, neither on the page nor behind it', not wrong, wrong); print(sum(results), 'of', len(results), 'in this part')
    part = sys.argv[2]; keep = part in ('come_back', 'gone'); name = 'again' if keep or part == 'leave' else 'real_' + part
    if part == 'gone': before_gone(TMP / name)
    App(name, keep=keep).run(play)
