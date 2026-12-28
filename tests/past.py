"""The history, the stats and the achievements: what is written down, what isn't, and what the window makes of it."""
from made_up import *
import os, random, re, sys, time
import downloader, history, recovery, window as app
from downloader import DownloadQueue
from history import History, MOST
SITE_ = start(8787); HOME = Path(folder('past')); FILE = HOME / 'history.json'; ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)
def fresh(data=None):
    FILE.unlink(missing_ok=True)
    if data is not None: FILE.write_bytes(data if isinstance(data, bytes) else json.dumps(data).encode())
    return History(FILE)
def kept(): return json.loads(FILE.read_text(encoding='utf-8'))
def row(name='A video', kind='mp4', tag='MP4 1080p', **more): return dict(dict(name=name, tag=tag, url='https://www.youtube.com/watch?v=1', path=str(HOME / f'{name[:50].strip()}.mp4'), folder=str(HOME), kind=kind, quality='1080', prefix='', cut='', size=5 * 2**20, length=90, start=0, end=0, cover=False, whole=False, rescued=False, crowd=1), **more)
def names(h, *more): return [r['name'] for r in h.page(*more)['rows']]
def earned(h): return {n['id'] for n in h.news}
def at(text): return time.mktime(time.strptime(text, '%Y-%m-%d %H:%M'))
class Clock:  # stands in for the time module, in history.py only
    now = at('2027-05-10 14:00'); strftime, localtime = staticmethod(time.strftime), staticmethod(lambda s=None: time.localtime(Clock.now if s is None else s))
    @staticmethod
    def time(): return Clock.now
history.time = Clock

print('--- what is written down')
h = fresh(); check('nothing yet, and no file', h.page() == dict(rows=[], more=False, all=0, on=True) and h.stats()['count'] == 0 and not FILE.exists(), h.page())
h.saved(row('One')); h.saved(row('Two', 'mp3', 'MP3 192', url='https://vm.tiktok.com/x', size=2**20, length=30)); r = h.page()['rows']
check('the newest first, with all that is shown', [x['name'] for x in r] == ['Two', 'One'] and r[0] == dict(id=2, name='Two', tag='MP3 192', site='TikTok', at=int(Clock.now), size=2**20, cut=''), r)
s = h.stats(); check('the stats count it', (s['count'], s['songs'], s['bytes'], s['seconds']) == (2, 1, 6 * 2**20, 120) and s['sites'] == [['YouTube', 1], ['TikTok', 1]] and s['types'] == [['MP4', 1], ['MP3', 1]] and s['busiest'] == ('2027-05-10', 2) and s['longest'] == ['One', 90], s)
check('twelve months, this one last', len(s['months']) == 12 and s['months'][-1] == ['2027-05', 2] and s['months'][0] == ['2026-06', 0], s['months'])
check('it is all there next time', names(History(FILE)) == ['Two', 'One'] and History(FILE).stats() == s)
h.remove(2); check('a row can go, the stats stay', names(h) == ['One'] and h.stats()['count'] == 2 and names(History(FILE)) == ['One'])
h.saved(row('Three')); check('a number is never used twice', [x['id'] for x in h.page()['rows']] == [3, 1])
h.switch(False); h.saved(row('Secret one')); h.pasted(50); h.pet(); h.used_themes('a', 'b'); check('switched off: nothing at all is written down', names(h) == ['Three', 'One'] and h.stats()['count'] == 3 and not kept()['marks'] and not kept()['pets'] and not kept()['themes'] and 'Secret' not in FILE.read_text() and not History(FILE).page()['on'], kept())
h.switch(True); h.saved(row('Four')); check('and on again', names(h)[0] == 'Four' and h.page()['on'])
h.clear(); check('cleared: every title is gone from the file, the stats stay', not names(h) and h.stats()['count'] == 4 and h.stats()['longest'] is None and 'Four' not in FILE.read_text() and 'One' not in FILE.read_text(), kept())
caption = 'Line one\n\nline two \u0007 \ud83d\ude00\ud800 ' + 'x' * 5000; h.saved(row(caption, path=str(HOME / 'c.mp4'))); check('a title that is a whole caption: one line, and it is still there next time', names(h)[0].startswith('Line one line two') and len(names(h)[0]) == 1000 and names(History(FILE)) == names(h), names(h)[0][:60])
sites = fresh(); [sites.saved(row(url=u)) for u in ['https://youtu.be/1'] * 4 + ['https://music.youtube.com/1', 'https://x.com/1', 'https://twitter.com/1', 'https://example.org/v', 'https://www.example.org/w', 'https://vimeo.com/3']]
check('three lines at most, the others together', sites.stats()['sites'] == [['YouTube', 5], ['X', 2], ['Others', 3]] and sites.page()['rows'][1]['site'] == 'example.org', sites.stats()['sites'])

print('--- searching, and a very long history')
h = fresh(); [h.saved(row(f'Video {n}' + (' about Cats' if n % 7 == 0 else ''), site='')) for n in range(1, 251)]
p = h.page(); check('a page at a time', len(p['rows']) == history.PAGE and p['more'] and p['all'] == 250 and p['rows'][0]['name'] == 'Video 250')
got = p['rows'];
while p['more']: p = h.page('', got[-1]['id']); got += p['rows']
check('and the rest follows, nothing twice', [x['id'] for x in got] == list(range(250, 0, -1)))
check('searching: every word, any order, any case, also the site and the type', len(names(h, 'CATS video')) == 35 and names(h, 'cats 245') == ['Video 245 about Cats'] and len(names(h, 'youtube mp4 cats')) == 35 and not names(h, 'cats dogs') and names(h, '  ') == names(h))
big = {**kept(), 'rows': [dict(kept()['rows'][0], id=n, name=f'Video number {n}, with a title that is about as long as they are') for n in range(1, MOST + 1)], 'next': MOST + 1}
h = fresh(big); began = time.perf_counter(); h.saved(row('One more')); took = time.perf_counter() - began; check(f'full: the oldest goes, and it takes only a moment ({took * 1000:.0f} ms, {FILE.stat().st_size / 2**20:.1f} MB)', h.page()['all'] == MOST and names(h)[0] == 'One more' and h.row(1) is None and h.row(2) and took < 1.5, took)
began = time.perf_counter(); h.page('nothing like this'); h.stats(); h.achievements(); took = time.perf_counter() - began; check(f'looking through all of it as well ({took * 1000:.0f} ms)', took < .3)

print('--- achievements')
h = fresh(); check('all of them are shown, and one is a secret', len(h.achievements()) == 16 and [g['name'] for g in h.achievements() if g['id'] == 'secret'] == ['Secret'] and 'cat' not in json.dumps([g for g in h.achievements() if g['id'] == 'secret']).lower() and not any(g['earned'] for g in h.achievements()))
h.saved(row()); check('the first download', earned(h) == {'first'} and h.news == [dict(number=1, id='first', name='First catch', text='Your very first download')] and h.achievements()[0]['earned'], h.news)
h.saved(row()); check('told once', len(h.news) == 1 and not History(FILE).news)
def new(what, goal, *steps):
    h = fresh(); [step(h) for step in steps[:-1]]; before = goal in earned(h); steps[-1](h); check(what, not before and goal in earned(h) and goal in kept()['earned'], (before, earned(h)))
def save(**more): return lambda h: h.saved(row(**more))
def when(text, then):
    def step(h): was, Clock.now = Clock.now, at(text); then(h); Clock.now = was
    return step
new('at night: from 3 to 5', 'night', when('2027-05-10 02:59', save()), when('2027-05-10 05:00', save()), when('2027-05-10 04:59', save()))
new('only a part, but a GIF is not one', 'snip', save(kind='gif', tag='GIF', cut='0:05 to 0:15'), save(cut='0:05 to 0:15'))
new('a GIF', 'gif', save(), save(kind='gif', tag='GIF'))
new('4K', 'eyes', save(tag='MP4 1440p60'), save(tag='MP4 2160p60')); new('a song from a playlist never counts as 4K', 'eyes', save(tag='MP3 320'), save(tag='WebM 4320p'))
new('ten links at once', 'paws', lambda h: h.pasted(9), lambda h: h.pasted(10))
new('nine rescued', 'lives', *[save(rescued=True)] * 8, save(), save(rescued=True))
new('a hundred songs', 'pitch', *[save(kind='m4a')] * 99, save(), save(kind='audio'))
new('every theme', 'themes', *[lambda h, n=n: h.used_themes(n, app.THEMES[0]) for n in app.THEMES]); check('as many as there are', history.THEMES == len(app.THEMES))
new('a long playlist', 'herd', save(crowd=49), save(crowd=50))
new('every file type', 'types', *[save(kind=k) for k in ('mp4', 'mp4', 'mkv', 'original', 'gif', 'mp3', 'm4a', 'wav')], save(kind='audio'))
new('100 GB', 'hoard', save(size=100 * 2**30 - 1), save(size=1)); new('100 hours', 'couch', save(length=359999), save(length=1)); new('a thousand', 'top', *[lambda h: h._change(lambda d: d.update(count=998))], save(), save())
new('five sites', 'alley', *[save(url=f'https://{n}.example/') for n in 'abcd'], save(url='https://www.a.example/2'), save(url='https://e.example/'))
new('and the secret one', 'pet', *[lambda h: h.pet()] * 10); h = fresh(); [h.pet() for _ in range(30)]; check('which has a name once it is earned, and stops counting', h.achievements()[0]['name'] == 'Good human' and kept()['pets'] == 10)
h = fresh(); h.saved(row(size=int(48.69 * 2**30), length=61 * 3600 + 3599)); far = {g['id']: (g['now'], g['goal']) for g in h.achievements()}; check('how far each one is, never rounded up', far['hoard'] == (48.6, 100) and far['couch'] == (61, 100) and far['top'] == (1, 1000) and far['types'] == (1, 8) and far['herd'][1] == 0, far)
h.clear(); check('they stay when the history is cleared', h.achievements()[0]['earned'])

print('--- damaged, held by another program, or used by two windows')
good = (h := fresh(), [h.saved(row(f'Row {n}')) for n in range(3)], FILE.read_bytes())[2]; wrong = []
for data in (b'', b'[]', b'null', b'7', b'{broken', b'\xff\xfe', b'[' * 100000, good[:-9], b'{"rows": 5, "days": [1], "earned": "x", "count": -4, "marks": {"a": 1}, "next": "x", "sites": {"a": "b"}}', b'{"rows": [5, null, {}, {"id": 1}, {"id": "1", "name": "x"}], "count": 1e99, "bytes": true}'):
    h = fresh(data)
    try:
        h.page(); s = h.stats(); h.achievements()
        if s['count'] or names(h): wrong.append((data[:30], s))
        h.saved(row('New'))
        if names(History(FILE)) != ['New'] or History(FILE).stats()['count'] != 1: wrong.append((data[:30], kept()))
    except Exception as error: wrong.append((data[:30], repr(error)))
check('damaged: a new start, never an error', not wrong, wrong)
base = json.loads(good); random.seed(5); wrong = []
for turn in range(400):
    data = json.loads(good); odd = random.choice([None, -1, 1e300, 'x', '\n', [], {}, True, 2**70, '\ud800'])
    where = random.choice([data, random.choice(data['rows']), data['days'], data['sites']]); where[random.choice([*where, 'odd'])] = odd
    try: h = fresh(json.dumps(data).encode()); h.page('row'); h.stats(); h.achievements(); [h.row(n) for n in range(5)]; h.saved(row('New')); assert names(History(FILE))[0] == 'New'; json.dumps([h.page(), h.stats(), h.achievements()], allow_nan=False)
    except Exception as error: wrong.append((odd, repr(error)))
check('400 odd values in odd places: never an error', not wrong, wrong[:3])
h = fresh(good); other = History(FILE); other.saved(row('From the other window')); h.saved(row('From this one')); check('two windows: neither loses what the other wrote', names(h)[:2] == ['From this one', 'From the other window'] and names(other)[:2] == names(h)[:2] and h.stats()['count'] == 5, names(h))
h = History(FILE); usual, usual_write = recovery.patiently, recovery.write
def held(*a): raise PermissionError('held')
recovery.patiently = held; h.saved(row('While held')); check('held while reading: nothing is overwritten', len(kept()['rows']) == 5 and names(h) == [], names(h)); recovery.patiently = usual
h.flush(); check('and it is written later', names(History(FILE))[0] == 'While held' and h.stats()['count'] == 6, names(h))
recovery.write = held; check('a drive that is full: says so', h.remove(h.page()['rows'][0]['id']) is False); h.saved(row('Not written')); recovery.write = usual_write; h.saved(row('Written')); check('what could not be written goes along with the next one', names(History(FILE))[:3] == ['Written', 'Not written', 'From this one'], names(History(FILE)))

print('--- with real downloads')
history.time = time; OUT = folder('past_out'); app.SETTINGS = HOME / 'settings.json'; FILE.unlink(); api = app.Api(); api._folder = str(OUT); q = api._queue; H = api._history
def idle(most=90):
    end = time.time() + most
    while q.busy() and time.time() < end: time.sleep(.02)
    time.sleep(.3); return q.snapshot()['items']
def get(video, kind='mp4', quality='1080', *more, whole=False): q.clear_list(); api.add([[SITE_.replace('/watch/', '/list/') + video if whole else SITE_ + video, whole]], kind, quality, True, *more); return idle()
items = get('both'); r = H.page()['rows']; item = items[0]
check('a download is in the history, as the queue shows it', len(r) == 1 and r[0]['name'] == item['name'] and r[0]['tag'] == item['tag'] and r[0]['size'] == item['size'] > 0 and r[0]['site'].startswith('127.0.0.1'), (r, item))
full = H.row(1); check('with where it is, and how long', os.path.isfile(full['path']) and full['length'] == round(VIDEOS['both'].get('duration') or 0), (full, VIDEOS['both'].get('duration')))
state = api.get_state(); check('the window hears about it, and about the achievement', state['past'] >= 1 and [e['id'] for e in state['earned']] == ['first'] and api.get_state(state['revision']).get('same'), state)
items = get('both'); check('already saved: nothing new', items[0]['existed'] and H.stats()['count'] == 1)
check('the file is there', api.get_gone([1]) == []); os.remove(full['path']); check('and now it is gone', api.get_gone([1]) == [1])
q.clear_list(); api.again_past(1); idle(); check('downloaded again, to the same place', os.path.isfile(full['path']) and len(H.page()['rows']) == 2 and H.row(2)['path'] == full['path'] and 'again' in q.snapshot()['notice']['text'], (H.page(), q.snapshot()))
q.clear_list(); api.again_past(2); items = idle(); check('again while it is still there: already saved', items[0]['existed'] and H.stats()['count'] == 2)
api.again_past(99); api.show_past(99); api.play_past(99); api.remove_past(99); check('a row that is not there: nothing happens', H.stats()['count'] == 2)
get('both', 'mp3', '320', 1, 2); full = H.row(3); check('a part of a song', full['cut'] == '0:01 to 0:02' and full['length'] == 1 and full['tag'].startswith('MP3 320') and '(0.01-0.02)' in full['path'] and H.stats()['songs'] == 1 and 'snip' in earned(H), full)
os.remove(full['path']); q.clear_list(); api.again_past(3); idle(); check('again: the same part, quality and cover', H.row(4) and {n: v for n, v in H.row(4).items() if n not in ('id', 'at')} == {n: v for n, v in full.items() if n not in ('id', 'at')} and os.path.isfile(full['path']), (H.row(4), full))
before = H.stats()['count']; items = get('n3', 'mp3', '192', whole=True); r = [H.row(before + n) for n in (1, 2, 3)]; check('a playlist: every video, in its folder', len(items) == 3 and H.stats()['count'] == before + 3 and all(x['prefix'] == f'0{n} - ' and os.path.basename(x['path']).startswith(x['prefix']) and os.path.dirname(x['path']) != str(OUT) for n, x in enumerate(r, 1)), r)
os.remove(r[1]['path']); q.clear_list(); api.again_past(before + 2); idle(); check('one of them again: with its number, in its folder', os.path.isfile(r[1]['path']) and H.stats()['count'] == before + 4, os.listdir(os.path.dirname(r[1]['path'])))
before = H.stats()['count']; items = get('nowhere-at-all'); check('a failed one is not in there', items[0]['state'] == 'failed' and H.stats()['count'] == before, items)
q.clear_list(); q.add([(SITE_ + 'p1', False)], 'mp4', '1080', str(OUT)); q.stop_all(); i = q._items[0]; i.fell = True; q.start_all(); idle(); check('one that had failed before is a rescue', kept()['rescued'] == 1, kept()['rescued'])
api.keep_past(False); before = H.stats()['count']; get('p2'); check('switched off: a real download leaves nothing', H.stats()['count'] == before and 'Playlist song 2' not in json.dumps(kept()['rows'][-1:]), kept()['rows'][-1:]); api.keep_past(True)
api.set_theme('xp'); check('a theme counts, and so does the one before', set(kept()['themes']) == {'deck', 'xp'}, kept()['themes'])
api.clear_past(); check('cleared', not H.page()['rows'] and H.stats()['count'] == before)
slow = app.os.path.isdir; app.os.path.isdir = lambda p: (time.sleep(9), False)[1] if str(p) == os.sep else slow(p); began = time.time(); lost = app.gone({f'/dead/{n}/x.mp4' for n in range(50)}); took = time.time() - began; app.os.path.isdir = slow; check('50 files on a drive that does not answer: asked once, two seconds', len(lost) == 50 and took < 3, took)

if True:
    print('--- in the window')
    from playwright.sync_api import sync_playwright
    FILE.unlink(); app.SETTINGS.unlink(missing_ok=True); q.clear_list(); H = api._history = History(FILE); q._on_saved = lambda row: H.saved(row); played = []; api.play_past = lambda n: played.append(n); shown = []; api.show_past = lambda n: shown.append(n)
    now = time.time(); Clock.now = now; history.time = Clock
    for n in range(230): Clock.now = now - (230 - n) * 3600; H.saved(row(f'Video {n}' + (' <b>bold</b>' if n == 229 else ''), path=str(HOME / ('there.mp4' if n % 2 else 'not there.mp4'))))
    (HOME / 'there.mp4').write_bytes(b'x'); Clock.now = now; H.news.clear(); names_ = [n for n in dir(api) if not n.startswith('_') and callable(getattr(api, n))]
    with sync_playwright() as p:
        br = browser(p); pg = br.new_page(viewport={'width': 520, 'height': 570}); errs = []; pg.on('pageerror', lambda e: errs.append(str(e)))
        for n in names_: pg.expose_function('py_' + n, lambda *a, n=n: getattr(api, n)(*a))
        pg.add_init_script("window.pywebview={api:{" + ",".join(f"{n}:(...a)=>window.py_{n}(...a)" for n in names_) + "}};addEventListener('DOMContentLoaded',()=>setTimeout(()=>dispatchEvent(new Event('pywebviewready')),50));")
        pg.goto(PAGE); pg.wait_for_timeout(700); rows_ = lambda: pg.locator('#pages li').count(); texts = lambda s='#pages li .name': pg.locator(s).all_inner_texts(); wait = lambda ms=350: pg.wait_for_timeout(ms); open_ = lambda: pg.is_visible('#book')
        check('closed at first', not open_() and pg.is_visible('#queue')); pg.click('#past'); wait(500)
        check('the clock opens the history in place of the boxes above', open_() and not pg.is_visible('#queue') and not pg.is_visible('#url') and pg.is_visible('#bar') and pg.is_visible('#go') and pg.get_attribute('[data-page=history]', 'aria-selected') == 'true')
        check('the newest first, under their days', rows_() == history.PAGE and texts()[0] == 'Video 229 <b>bold</b>' and texts('#pages h3')[0] in ('Today', 'Yesterday') and re.fullmatch(r'\w+, \d+ \w+( \d+)?', texts('#pages h3')[3]), (texts()[:2], texts('#pages h3')[:4]))
        check('a file that is gone is gray, and says so', pg.locator('#pages li').nth(1).evaluate("e=>e.classList.contains('gone')&&e.querySelector('.show').disabled&&e.querySelector('.tag').textContent=='Moved or deleted'") and not pg.locator('#pages li').nth(0).evaluate("e=>e.classList.contains('gone')"))
        for _ in range(12): pg.evaluate("$('pages').scrollTop=1e9"); wait(150)
        check('scrolling brings the rest', rows_() == 230 and texts()[-1] == 'Video 0', rows_()); days = texts('#pages h3'); check('no day twice', len(days) == len(set(days)), days)
        H.saved(row('Fresh')); where = pg.evaluate("$('pages').scrollTop"); wait(2600); check('something new while it is open: it appears, and nothing jumps back', rows_() == 231 and abs(pg.evaluate("$('pages').scrollTop") - where) < 60, (rows_(), where))
        pg.fill('#find', 'video 22'); wait(); check('searching while typing', texts() == ['Video 229 <b>bold</b>'] + [f'Video {n}' for n in range(228, 219, -1)] + ['Video 122', 'Video 22'], texts())
        pg.fill('#find', 'zebra'); wait(); check('nothing found: says so', pg.inner_text('#pages') == 'Nothing found.'); pg.fill('#find', ''); wait()
        first = pg.locator('#pages li').nth(1); first.dblclick(); first.locator('.show').click(); wait(); pg.locator('#pages li').nth(2).dblclick(); wait(); check('double-click opens the file, the folder button shows it, and a lost one does neither', played == [230] and shown == [230], (played, shown))
        first.locator('.x').click(); wait(); check('the cross takes it out', 'Video 229 <b>bold</b>' not in texts() and (HOME / 'there.mp4').exists())
        got_ = []; real = q.add; q.add = lambda links, kind, quality, to, *more: got_.append((links[0][0], kind, quality, to)); pg.locator('#pages li').nth(1).locator('.retry').click(); wait(); q.add = real; check('the arrow downloads it again', got_ == [('https://www.youtube.com/watch?v=1', 'mp4', '1080', str(HOME))] and 'again' in pg.inner_text('#status'), (got_, pg.inner_text('#status')))
        pg.click('#keep', force=True); wait(); check('the switch', kept()['on'] is False); pg.click('#keep', force=True); wait(); check('and back', kept()['on'] is True)
        pg.click('#wipe'); check('clearing asks first', pg.is_visible('#ask')); pg.keyboard.press('Escape'); wait(); check('Escape only closes the question', open_() and rows_() > 1 and H.page()['all'] == 230); pg.click('#wipe'); pg.click('#askbuttons button:nth-child(2)'); wait(600); check('cleared, and it says what comes next', not H.page()['rows'] and 'from now on' in pg.inner_text('#pages') and pg.is_disabled('#wipe'), pg.inner_text('#pages'))
        pg.click('[data-page=stats]'); wait(); text = pg.inner_text('#pages'); check('the stats', '231' in text and 'downloads' in text and 'YouTube' in text and 'Busiest day:' in text and not pg.is_visible('#find') and pg.locator('.months div').count() == 12, text)
        pg.click('[data-page=achievements]'); wait(); check('the achievements', pg.locator('.goals > div').count() == 16 and pg.locator('.goals .not').count() == 16 - len(kept()['earned']) and pg.inner_text('#earned') == f"{len(kept()['earned'])} of 16 earned" and 'Good human' not in pg.inner_text('#pages'))
        pg.click('#back'); check('Back', not open_() and pg.is_visible('#queue') and pg.evaluate("document.activeElement.id") == 'url'); pg.click('#past'); wait(); check('it opens where it was', pg.get_attribute('[data-page=achievements]', 'aria-selected') == 'true'); pg.keyboard.press('Escape'); check('Escape closes it', not open_())
        paste = "t=>{const d=new DataTransfer(); d.setData('text',t); document.activeElement.dispatchEvent(new ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true}))}"
        pg.click('#past'); pg.click('[data-page=history]'); wait(); pg.evaluate(paste, 'cats'); check('words that are pasted are for the search', open_()); pg.evaluate(paste, ' https://youtu.be/abc\n'); check('a link that is pasted goes to the link box', not open_() and pg.input_value('#url') == 'https://youtu.be/abc' and pg.get_attribute('#url', 'class') == 'ready'); pg.fill('#url', '')
        pg.click('#past'); wait(); pg.click('#go'); wait(100); check('Download goes back as well', not open_() and pg.inner_text('#status') == 'Paste a link first.')
        head = lambda: pg.locator('#mascot .head').bounding_box()['width']
        smiling = lambda: pg.evaluate("[...document.querySelectorAll('#mascot .face')].findIndex(f=>f.style.display!='none')")
        for _ in range(9): pg.click('#mascot')
        wait(); check('nothing yet', not pg.is_visible('#toast') and smiling() == 0); pg.click('#mascot'); wait(500); check('the tenth time it smiles, and comes out of its circle', smiling() in (1, 2, 3, 4) and head() > 90 and pg.locator('#mascot').bounding_box()['width'] == 72, (smiling(), head(), pg.locator('#mascot').bounding_box())); check('the tenth time: earned, with a note and a dot on the clock', pg.is_visible('#toast') and 'Good human' in pg.inner_text('#toast') and 'new' in pg.get_attribute('#past', 'class'), pg.inner_text('#toast'))
        H.pasted(12); H.saved(row(kind='gif', tag='GIF')); wait(2500); check('others wait for their turn', 'Good human' in pg.inner_text('#toast')); wait(3200); check('one after the other', 'Quick paws' in pg.inner_text('#toast'), pg.inner_text('#toast')); wait(5000); check('and the next', 'Purrpetual motion' in pg.inner_text('#toast')); pg.click('#toast'); wait(); check('a click opens the achievements, and the dot goes', open_() and pg.get_attribute('[data-page=achievements]', 'aria-selected') == 'true' and pg.get_attribute('#past', 'class') == 'on' and not pg.is_visible('#toast') and 'Good human' in pg.inner_text('#pages'), pg.get_attribute('#past', 'class'))
        check('grumpy again and back in its circle after a moment', smiling() == 0 and head() < 50 and not pg.evaluate("document.querySelector('#mascot').classList.contains('out')"), head()); smiles = []
        for _ in range(5):
            for _ in range(10): pg.click('#mascot')
            smiles.append(smiling()); pg.click('#mascot', force=True); pg.wait_for_function("!document.querySelector('#mascot').classList.contains('out')")
        check('every ten times, never the same smile twice in a row', all(smiles) and all(a != b for a, b in zip(smiles, smiles[1:])), smiles); check('and it is only earned once', kept()['pets'] == 10 and not pg.is_visible('#toast'))
        H._change(lambda data: (data['earned'].pop('pet'), data.update(pets=6))); [pg.click('#mascot') for _ in range(4)]; wait(300); check('earned with fewer, because some were from before: it smiles too', smiling() > 0 and 'pet' in kept()['earned']); pg.wait_for_function("!document.querySelector('#mascot').classList.contains('happy')")
        wait(5500); check('none comes back', not pg.is_visible('#toast')); check('no script errors', not errs, errs); br.close()
print(f'{sum(ok)} of {len(ok)} passed', flush=True); os._exit(not all(ok))
