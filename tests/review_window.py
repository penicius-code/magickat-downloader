"""What a reviewer tried in the real window that the other tests leave out. Very long and odd titles,
explanations that have to follow what they explain, the lighter drawing, a sharp screen, the keyboard alone,
damaged settings.json and queue.json, and clicks at bad moments.

    python tests/review_window.py            (or only some:  python tests/review_window.py tips drawing)

Like real_window.py: a browser stands in for the window, with the real Api behind it.
"""
from common import *
import json, random, re, sys, time
from realapp import apart
PARTS = ('tips', 'drawing', 'sizes', 'keys', 'broken', 'moments')
results = []
def check(label, cond, extra=''): results.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)

def it(i, name, state, pct=0, tag='MP4 1080p', existed=False, error='', part='', saved=None):
    running = state == 'downloading'
    return dict(id=i, name=name, tag=tag, state=state, percent=pct, speed=3400000 if running else 0, eta=83 if running else 0, part=part, error=error, existed=existed, saved=state == 'done' if saved is None else saved)
def show(app, items=(), **more):
    """Lets the page draw a made-up queue."""
    show.revision += 1
    state = dict(items=list(items), notice=dict(id=0, text='', sticky=False), updating=False, step='', version='3.0', test=False, already=False, kept=True, revision=show.revision) | more
    app.api.get_state = lambda *seen: state
    app.js('refresh()'); app.settle()
show.revision = 1000
def theme(app, name):
    app.js('t=>showTheme(t)', name); app.until(lambda: app.js("t=>{const s=document.getElementById('theme').sheet;return !!s&&s.href.endsWith('/'+t+'.css')}", name)); app.settle()
def size(app, width, height, scale=1):
    """scale 2 is a Retina screen."""
    app.cdp('Emulation.setDeviceMetricsOverride', width=width, height=height, deviceScaleFactor=scale, mobile=False); app.settle()
KEYS = {'Enter': (13, '\r'), 'Escape': (27, ''), 'Tab': (9, ''), ' ': (32, ' '), 'ArrowDown': (40, ''), 'ArrowUp': (38, ''), 'Home': (36, ''), 'End': (35, ''), 'F4': (115, '')}
def press(app, key):
    code, text = KEYS[key]; more = dict(key=key, code=key, windowsVirtualKeyCode=code, nativeVirtualKeyCode=code)
    app.cdp('Input.dispatchKeyEvent', type='keyDown' if text else 'rawKeyDown', **more, **({'text': text} if text else {})); app.cdp('Input.dispatchKeyEvent', type='keyUp', **more); app.wait(60)
def free_port():
    import socket
    with socket.socket() as s: s.bind(('127.0.0.1', 0)); return s.getsockname()[1]

# ---- explanations: long titles, odd titles, and things that change under the mouse ----
TIP = "()=>{const t=document.getElementById('tip');if(t.hidden)return null;const b=t.getBoundingClientRect();return [t.textContent,b.left,b.top,b.right,b.bottom]}"
def rest_on(app, selector, at=None):
    """Rests the mouse on something. Returns its explanation as [text, left, top, right, bottom], or None."""
    app.hover((250, 15)); app.place(selector); app.wait(150); app.hover(selector, at); app.wait(750); return app.js(f'({TIP})()')  # place() scrolls there first, as a person would
def said(app): app.wait(350); box = app.js(f'({TIP})()'); return box and box[0]

def tips(app):
    js = app.js; OPEN = 'Double-click to open'
    caption = ('This caption goes on and on, the way captions on TikTok and X do, with #hashtags #more and a link https://example.com/a/very/long/address?with=things ' * 14).strip()
    why = ('Something the site said that nobody has seen before, word for word. ' * 4)[:250]
    html = '<img src=x onerror="window.HACKED=1"><b>bold</b> &amp; <script>window.HACKED=2</script>'
    rows = [it(1, caption, 'done'), it(2, 'W' * 600, 'failed', error=why), it(3, 'First line' + '\n' * 30 + 'last line', 'done', tag='MP3'), it(4, html, 'done'), it(5, 'Short one', 'done')]
    for w, h in ((460, 460), (520, 570)):
        size(app, w, h); wrong = []
        for t in ('deck', 'bubblegum', 'chrome'):
            theme(app, t); show(app, rows)
            for n, row in enumerate(rows, 1):
                box = rest_on(app, f'#list li:nth-child({n}) .name', at=(20, 6)); at = js("n=>{const r=document.querySelector(`#list li:nth-child(${n})`).getBoundingClientRect();return [r.left,r.top,r.right,r.bottom]}", n)
                if not box: wrong.append((t, n, 'nothing to see')); continue
                text, left, top, right, bottom = box
                if left < 0 or top < 0 or right > w or bottom > h: wrong.append((t, n, 'leaves the window', box[1:]))
                if left < at[2] - 1 and at[0] < right - 1 and top < at[3] - 1 and at[1] < bottom - 1: wrong.append((t, n, 'lies on its own row', box[1:], at))
                if not text.endswith(why if row['state'] == 'failed' else OPEN): wrong.append((t, n, 'the last line is missing', text[-60:]))
                if not text.startswith(' '.join(row['name'].split())[:20]): wrong.append((t, n, 'the title is missing', text[:60]))
                if n == 3 and bottom - top > 80: wrong.append((t, n, 'empty lines in the title make it tall', bottom - top))
        check(f'{w}x{h}: the explanation of a very long title stays in the window, beside its row, and still says what a double-click does', not wrong, wrong[:6])
    # in a wide window the explanation has to be where the mouse is, not in the middle of a long row
    size(app, 1500, 460); far = []
    for selector, at in (('#list li:nth-child(5) .name', (30, 6)), ('#list li:nth-child(5) .name', (900, 6)), ('#folder', (40, 8)), ('#folder', (1200, 8))):
        x = app.place(selector, at)[0]; box = rest_on(app, selector, at)
        if not box or not box[1] - 1 <= x <= box[3] + 1: far.append((selector, x, box and box[1:]))
    js("document.getElementById('list').scrollTop=0;document.getElementById('browse').focus()"); app.wait(200); press(app, 'Tab'); js("document.activeElement.id") == 'list' and press(app, 'Tab')  # a list that scrolls takes the Tab key once itself
    app.wait(700); box = js(f'({TIP})()'); left = js("document.querySelector('#list li').getBoundingClientRect().left")
    if not box or abs(box[1] - left) > 2 or not js("!!document.activeElement.closest('#list li:first-child .name')"): far.append(('with the Tab key', left, box and box[1:]))
    check('in a wide window the explanation of a row or of the folder appears where the mouse is, or under the name the Tab key went to', not far, far); press(app, 'Escape'); app.hover((250, 15))
    # the Tab key goes to a row further down, and the list scrolls to it
    size(app, 520, 570); show(app, [it(n, f'Song number {n}', 'done') for n in range(1, 15)]); js("document.getElementById('list').scrollTop=0"); app.wait(200)
    last = js("(()=>{const b=document.getElementById('list').getBoundingClientRect().bottom;return [...document.querySelectorAll('#list li')].findIndex(li=>li.querySelector('.name span').getBoundingClientRect().bottom>b)})()")  # the first row whose name is cut off, counted from 0
    js("n=>document.querySelector(`#list li:nth-child(${n}) .x`).focus()", last); press(app, 'Tab'); app.wait(700); box = js(f'({TIP})()'); moved = js("document.getElementById('list').scrollTop")
    check('the Tab key goes to a row below the edge: the list scrolls there, and the row still explains itself', moved > 0 and box and box[0] == f'Song number {last + 1}\n' + OPEN, (last, moved, box)); press(app, 'Escape')
    show(app, rows)
    name = js("document.querySelector('#list li:nth-child(4) .name span').textContent"); inside = js("document.querySelectorAll('#list img,#list script,#list b,#tip *').length")
    check('a title with HTML in it is shown letter for letter, in the row and in its explanation, and nothing in it runs', name == html and not inside and js('window.HACKED') is None and rest_on(app, '#list li:nth-child(4) .name', at=(20, 6))[0].startswith(html), (name, inside))

    # what an open explanation says must be true right now
    size(app, 520, 570); theme(app, 'deck'); show(app, [it(1, 'Song', 'downloading', 40)])
    first = rest_on(app, '#list li:nth-child(1) .x'); show(app, [it(1, 'Song', 'done')]); now = said(app)
    check('the mouse rests on the x of a running row, the row finishes: the explanation says what the x does now', first and first[0] == 'Cancel this download' and now == 'Take it off the list. The file stays.', (first, now))
    show(app, [it(1, 'Song', 'downloading', 40)]); first = rest_on(app, '#list li:nth-child(1) .name', at=(20, 6)); show(app, [it(1, 'Song', 'done')]); now = said(app)
    check('the same on its name: now it says that a double-click opens it', first and first[0] == 'Song' and now == 'Song\n' + OPEN, (first, now))
    show(app, [it(1, 'Song', 'done')]); rest_on(app, '#list li:nth-child(1) .name', at=(20, 6)); show(app, [it(1, 'Song', 'failed', error='This video is private.')]); now = said(app)
    check('a row that fails under the mouse says why', now == 'Song\nThis video is private.', now)
    show(app, [it(1, 'Song', 'downloading', 40)]); first = rest_on(app, '#stop'); show(app, [it(1, 'Song', 'stopped')]); now = said(app)
    check('Stop all turns into Start all under the mouse: so does its explanation', first and first[0] == 'Stops every download, but keeps the list. Start all goes on with them later.' and now == 'Downloads everything that is stopped or failed.', (first, now))
    show(app, [it(1, 'Song', 'failed', error='x')]); first = rest_on(app, '#list li:nth-child(1) .retry'); show(app, [it(1, 'Song', 'waiting')]); now = said(app)
    check('a button that goes away takes its explanation along', first and first[0] == 'Try again' and now is None, (first, now))
    show(app, [it(1, 'Song', 'done')]); first = rest_on(app, '#list li:nth-child(1) .show'); show(app, []); now = said(app)
    check('and so does a row that goes away', first and first[0] == 'Show it in its folder' and now is None, (first, now))
    show(app, [it(1, 'Song', 'downloading', 40)]); rest_on(app, '#list li:nth-child(1) .x'); show(app, [it(1, 'Song', 'downloading', 41)]); now = said(app)
    check('an explanation that is still true stays where it is', now == 'Cancel this download', now); app.hover((250, 15))

    # a mouse that is left lying on the list must not keep a box over the rows below for ever
    show(app, [it(n, f'Song number {n}', 'done') for n in range(1, 6)]); first = rest_on(app, '#list li:nth-child(2) .name', at=(20, 6)); app.wait(5000); later = said(app); app.wait(5200); gone = said(app)
    check('an explanation stays long enough to be read, and after ten seconds it is out of the way by itself', first and later == first[0] and gone is None, (first, later, gone))
    app.wait(1500); still = said(app); again = rest_on(app, '#list li:nth-child(2) .name', at=(20, 6))
    check('it stays away while the mouse rests, and comes back when the mouse does', still is None and again and again[0] == first[0], (still, again)); app.hover((250, 15))

# ---- the lighter drawing: only what changed is drawn, so nothing old may stay ----
FACTS = """()=>{const q=s=>document.querySelector(s);return {rows:[...q('#list').children].map(li=>{const n=li.querySelector('.name'),s=n.firstChild,r=li.querySelector('.retry'),x=li.querySelector('.x');
  return [s.textContent,li.querySelector('.tag').textContent,li.className,li.querySelector('.state').textContent,li.dataset.tip,s.getAttribute('role'),s.getAttribute('tabindex'),r.dataset.tip,r.getAttribute('aria-label'),
          x.dataset.tip,x.getAttribute('aria-label'),[...li.querySelectorAll('.icon')].filter(b=>b.offsetWidth).map(b=>b.className).join()]}),
  count:q('#count').textContent,clear:q('#clear').disabled,stop:[q('#stop').textContent,q('#stop').disabled,q('#stop').dataset.tip],go:q('#go').disabled,update:q('#update').disabled,
  status:q('#status').textContent,ver:q('#ver').textContent,bar:[bar.mode,bar.goal]}}"""
AFRESH = "()=>{for(const li of rows.values())li.remove();rows.clear();draw()}"  # throws every row away and draws the same state from nothing
def drawing(app):
    js = app.js; size(app, 520, 570); rng = random.Random(2612)
    names = ['Song', 'A very long title that will not fit. ' * 20, '<b>x</b>', 'Čć 日本 \U0001F408', 'x']; tags = ['MP4 1080p', 'MP3 192', 'Opus, no cover', 'Original', 'WebM 720p']
    def row(i):
        state = rng.choice(['reading', 'waiting', 'downloading', 'processing', 'done', 'failed', 'stopped']); done = state == 'done'
        return it(i, rng.choice(names), state, pct=rng.choice([0, 1, 50, 99, 100]) if state == 'downloading' else 0, tag=rng.choice(tags), existed=done and rng.random() < .3,
                  error=f'Why it failed, {rng.randrange(3)}.' if state == 'failed' else '', part=rng.choice(['', '3/12']) if state == 'downloading' else '', saved=done and rng.random() < .9)
    untrue, stale, compared = [], [], 0
    for step in range(160):
        items = [row(i) for i in rng.sample(range(1, 13), rng.randrange(0, 9))]; updating = rng.random() < .1
        show(app, items, updating=updating, step='Updating\u2026' if updating else '', version=rng.choice(['2.12', '2.13']))
        seen = js(f'({FACTS})()'); done = sum(i['state'] == 'done' for i in items)
        if [r[:2] for r in seen['rows']] != [[i['name'], i['tag']] for i in items] or seen['count'] != (f'{done} of {len(items)} done' if items else '') or seen['go'] != updating: untrue.append((step, seen['count'], len(items)))
        if rng.random() < .5:
            compared += 1; js(f'({AFRESH})()'); fresh = js(f'({FACTS})()')
            if fresh != seen: stale.append((step, [(k, seen[k], fresh[k]) for k in seen if seen[k] != fresh[k] and k != 'rows'], [(a, b) for a, b in zip(seen['rows'], fresh['rows']) if a != b][:2]))
    check('160 made-up turns of the queue: the rows are always the newest ones, in the newest order', not untrue, untrue[:3])
    check(f'and after each turn the page shows exactly what it would show if it were drawn from nothing ({compared} times compared)', not stale and compared > 50, stale[:2])

    # the list follows the downloads, but not when you have scrolled away from them
    size(app, 460, 460); top = lambda: js("document.getElementById('list').scrollTop")
    def turn(running): show(app, [it(i, f'Song {i}', 'done' if i < running else 'downloading' if i == running else 'waiting', 5) for i in range(1, 41)])
    def seen_row(n): return js("n=>{const r=document.querySelector(`#list li:nth-child(${n})`).getBoundingClientRect(),l=document.getElementById('list').getBoundingClientRect();return r.top>=l.top-1&&r.bottom<=l.bottom+1}", n)
    show(app, []); turn(1); lost = []
    for n in range(2, 26):
        turn(n)
        if not seen_row(n): lost.append(n)
    check('the list follows a long playlist from one song to the next', not lost, lost)
    js("document.getElementById('list').scrollTop=0;0"); app.settle(); turn(26); turn(27)
    check('but it stays where you scrolled to, when the next song begins', top() == 0, top())
    js("document.querySelector('#list li:nth-child(27)').scrollIntoView({block:'nearest'});0"); app.settle(); turn(28); turn(29)
    check('and follows again once you are back at the running one', seen_row(29), top())
    size(app, 460, 700); turn(30); turn(31); size(app, 460, 460); lost = []
    for n in range(32, 36):
        turn(n)
        if not seen_row(n): lost.append(n)
    check('a smaller window is not scrolling away: the list still follows', not lost, lost)
    js("document.getElementById('list').scrollTop=0;0"); app.settle(); show(app, [it(i, f'Song {i}', 'done') for i in range(1, 41)]); show(app, [it(i, f'Song {i}', 'downloading' if i == 41 else 'done', 5) for i in range(1, 42)])
    check('a new download after everything was finished is shown', seen_row(41), top())
    show(app, [it(1, 'x', 'failed', error='Why.')], updating=True, step='Updating'); shut = js("document.querySelector('.retry').disabled"); show(app, [it(1, 'x', 'failed', error='Why.')])
    check('the arrow of a row is switched off during an update, and back on after it', shut is True and js("document.querySelector('.retry').disabled") is False, shut)
    size(app, 520, 570)

    # answers can overtake each other: the older one must not win
    old = dict(items=[it(1, 'Old news', 'downloading', 10)], notice=dict(id=0, text='', sticky=False), updating=False, step='', version='2.12', test=False, already=False, kept=True, revision=show.revision + 1)
    new = dict(old, items=[it(1, 'New news', 'done')], revision=show.revision + 2); calls = []
    def answer(*seen):
        calls.append(seen); first = len(calls) == 1
        if first: time.sleep(.7)
        return old if first else new
    app.api.get_state = answer; js('refresh();refresh();0'); app.wait(1500)
    check('an old answer that arrives after a newer one is not shown', len(calls) >= 2 and js("document.querySelector('#list .name').textContent") == 'New news' and js("document.querySelector('#list .state').textContent").startswith('Done'), (len(calls), app.text('#list')))

# ---- a Retina screen, and the questions in the smallest window ----
FITS = """()=>{const o=[],d=document.querySelector('.dialog').getBoundingClientRect();if(d.left<0||d.top<0||d.right>innerWidth||d.bottom>innerHeight)o.push('the question leaves the window');
  for(const b of document.querySelectorAll('#askbuttons button')){const r=b.getBoundingClientRect();if(r.left<d.left+1||r.right>d.right-1||r.bottom>d.bottom-1)o.push('button outside: '+b.textContent);if(b.scrollWidth>b.clientWidth+1)o.push('button cut off: '+b.textContent)}
  const p=document.getElementById('asktext');if(p.scrollWidth>p.clientWidth+1)o.push('text cut off');return o}"""
def sizes(app):
    from looks import ITEMS, KIND, LAYOUT, TIPS
    from window import SMALLEST, THEMES
    js = app.js; js("document.getElementById('folder').value='C:\\\\Somewhere\\\\quite long\\\\Downloads'")
    for scale in (2,):
        for w, h in (SMALLEST, (520, 570)):
            size(app, w, h, scale); wrong, number = [], 0
            for t in THEMES:
                theme(app, t); show(app, ITEMS)
                for kind in ('mp3', 'mp4'):
                    js(KIND, kind); app.settle(); out = js(f'({LAYOUT})()')['out']
                    if out: wrong.append((t, kind, out))
                app.hover('#clear'); n, out = js(f'({TIPS})()'); number += n  # with an explanation on its way, as in real_window.py
                if out: wrong.append((t, 'explanations', out))
            check(f'Retina, {w}x{h}: everything has its place in all {len(THEMES)} themes, and {number} explanations fit', not wrong, wrong[:4])
    closed = []; app.api.close = lambda: closed.append(1); w, h = SMALLEST; wrong = []
    for scale in (1, 2):
        size(app, w, h, scale)
        for t in THEMES:
            theme(app, t); questions = []
            show(app, [it(1, 'Lo-fi beats', 'downloading', 40)], kept=True); app.click('#close'); app.wait(100); questions.append(('closing', app.text('#asktext'), js(f'({FITS})()'))); press(app, 'Escape')
            show(app, []); app.fill('#url', 'https://www.youtube.com/watch?v=abc&list=PL123'); press(app, 'Enter'); app.wait(100); questions.append(('playlist', app.text('#asktext'), js(f'({FITS})()'))); press(app, 'Escape'); app.fill('#url', '')
            wrong += [(scale, t, name, out) for name, text, out in questions if out or len(text) < 20]
            if 'next time' not in questions[0][1]: wrong.append((t, 'closing does not say that the rest will be waiting', questions[0][1]))
    check(f'the two questions fit into the smallest window in all themes, also on a Retina screen', not wrong and not closed and not app.seen('#ask'), (wrong[:4], closed))

# ---- the keyboard alone ----
def keys(app):
    js, api = app.js, app.api; size(app, 520, 570); show(app, [it(1, 'A saved one', 'done'), it(2, 'Stopped one', 'stopped')])
    who = lambda: js("(()=>{const e=document.activeElement,li=e.closest('li');return e.id?'#'+e.id:e.dataset.theme||(e.className||e.tagName.toLowerCase())+(li?' of row '+([...li.parentNode.children].indexOf(li)+1):'')})()")
    tip = lambda: js("document.getElementById('tip').hidden?'':document.getElementById('tip').textContent")
    js("document.getElementById('url').focus()"); walk = []
    for _ in range(26):
        press(app, 'Tab'); app.wait(600); walk.append((who(), tip()))
        if walk[-1][0] == '#url': break
    walk = [w for w in walk if w[0] != 'body']  # outside of the page, in a browser
    told = dict(walk); need = ['#past', '#cut', '#help', '#folder', 'icon show of row 1', 'icon x of row 1', 'icon retry of row 2', 'icon x of row 2', '#clear', '#stop', '#ver']; plain = ['#type', '#quality', '#browse', '#open', '#go', '#themes']
    check('the Tab key goes once round all controls, each one that has an explanation shows it, and the others show none', all(told.get(n) for n in need) and all(told.get(n) == '' for n in plain) and len(told) == len(walk) and walk[-1][0] == '#url'
          and told['span of row 1'].endswith('Double-click to open'), walk)
    press(app, 'Escape'); check('the next key takes the explanation away', not app.seen('#tip'))
    # the theme menu
    now = lambda: js("document.getElementById('theme').href.split('/').pop()"); before = now(); names = js("[...document.querySelectorAll('#menu button')].map(b=>b.dataset.theme)"); shown = js("[...document.querySelectorAll('#menu button')].map(b=>b.textContent)"); check('the themes are listed from A to Z', len(shown) == len(names) > 9 and shown == sorted(shown, key=str.lower), shown); js("document.getElementById('themes').focus()")
    press(app, 'Enter'); path = []
    for key in ('ArrowDown', 'ArrowDown', 'ArrowUp', 'ArrowUp', 'Home', 'End', 'ArrowDown'): press(app, key); path.append(who())
    check('in the theme menu the arrows go round, Home and End jump to the ends', app.seen('#menu') and path == [names[0], names[1], names[0], names[-1], names[0], names[-1], names[0]], path)
    press(app, 'Escape'); check('Escape closes it, changes nothing and goes back to its button', not app.seen('#menu') and now() == before and who() == '#themes', (now(), who()))
    # the boxes and the switch
    pick = lambda box: js("b=>{const e=document.getElementById(b);e.selectedIndex++;for(const n of ['input','change'])e.dispatchEvent(new Event(n,{bubbles:true}))}", box)  # on a Mac the arrow keys open the list
    js("document.getElementById('type').focus()"); pick('type'); app.wait(200)
    check('the next type is picked, and it is remembered', js("document.getElementById('type').value") == 'mkv' == api.get_choices()['type'], api.get_choices())
    press(app, 'Tab'); on = who(); pick('quality'); app.wait(200); check('Tab goes on to the quality', on == '#quality' and js("document.getElementById('quality').value") == '720' == api.get_choices()['quality'], (on, api.get_choices()))
    js("document.querySelector('[name=kind]:checked').focus()"); press(app, 'ArrowDown'); app.wait(200); press(app, 'Tab'); on = who(); press(app, ' '); app.wait(300)
    check('the arrow goes on to Audio, Tab to the cover switch, and Space turns it off', on == '#cover' and api.get_choices()['kind'] == 'mp3' and api.get_cover() is False, (on, api.get_choices(), api.get_cover())); press(app, ' '); app.wait(200)
    press(app, 'Tab'); on = who(); press(app, 'Enter'); opened = app.seen('#about'); press(app, 'Escape'); check('the question mark opens with Enter and closes with Escape', on == '#help' and opened and not app.seen('#about') and api.get_cover() is True, (on, opened))
    # what is behind the question mark says what you get when a site has only one kind
    js("document.querySelector('[value=mp4]').click()"); app.click('#help'); text = app.text('#about'); press(app, 'Escape'); check("the line about Original says which type that usually is", "On YouTube that's usually WebM" in text, text)
    # a finished row: Enter opens it once
    api._saved = lambda i: str(app.downloads / 'A saved one.mp4'); app.opened.clear(); js("document.querySelector('#list .name span').focus()"); press(app, 'Enter'); app.wait(200); check('Enter on the name of a finished row opens it', len(app.opened) == 1 and app.opened[0][0] == 'file', app.opened); del api._saved

# ---- damaged settings.json and queue.json ----
def saved_row(**more):
    return {'url': 'https://example.com/v/1', 'kind': 'mp4', 'quality': '1080', 'folder': os.path.abspath('/x/Downloads'), 'name': 'A row', 'whole': False, 'prefix': '', 'depth': 0, 'read': True, 'cover': False, 'pieces': [], **more}
ODD_SETTINGS = {'theme': 'lime', 'size': [99999, -5], 'folder': os.path.abspath('/nowhere/x'), 'choices': {'kind': 'mp3', 'sound': 'flac', 'type': 'mkv', 'quality': 'best', 'rate': '320', 'more': 1}, 'cover': False}
ODD_ROWS = [saved_row(name='<img src=x onerror="window.HACKED=1">'), saved_row(kind='exe'), saved_row(folder='relative\\path'), saved_row(url='javascript:alert(1)'), saved_row(url='file:///C:/x'), 5, None, 'x', [],
            saved_row(name='x' * 5000), saved_row(name=7), saved_row(quality='9999'), saved_row(kind='mp3', quality='1080', cover=True), saved_row(kind='audio', cover=True), saved_row(url='https://example.com/v/2', name='\u202Ebackwards'),
            saved_row(url='https://example.com/v/3', pieces=['C:\\Windows\\System32\\x.temp-video', 5]), saved_row(prefix='../../'), saved_row(depth=99), saved_row(read='yes')]
DAMAGED = {'empty': b'', 'zeros, as after a power cut': b'\0' * 4096, 'not text': b'\xff\xfe\x00garbage{{{', 'cut off': b'{"theme": "li', 'null': b'null', 'a list': b'[1,2,3]', 'a text': b'"text"', 'a number': b'5',
           'wrong kinds of values': json.dumps({'theme': 5, 'cover': 'no', 'size': ['a', None], 'folder': 123, 'choices': {'kind': 'exe', 'type': [], 'sound': {'x': 1}, 'quality': 1080, 'rate': None}, 'rows': 1}).encode(), 'choices that are a list': b'{"choices": ["mp3"]}',
           '100000 brackets': b'[' * 100000}
def before_broken(app): app.settings.write_text(json.dumps(ODD_SETTINGS), encoding='utf-8'); (app.home / 'queue.json').write_text(json.dumps(ODD_ROWS), encoding='utf-8')
def broken(app):
    js, api, window = app.js, app.api, app.window; queue = app.home / 'queue.json'; app.until("document.querySelector('#list li')"); app.wait(500)
    check('odd but readable settings: what makes sense is used', api.get_theme() == 'lime' and js("document.getElementById('theme').href.endsWith('lime.css')") and api.get_choices() == {'kind': 'mp3', 'type': 'mkv', 'quality': 'best', 'rate': '320'} and js("['type','quality','sound','rate'].map(i=>document.getElementById(i).value)") == ['mkv', 'best', 'mp3', '320'] and app.seen('#sound') and api.get_cover() is False, api.get_choices())
    wide, high = api._size(); check('a size that fits no screen is cut to the screen and to the smallest window', high == window.SMALLEST[1] and window.SMALLEST[0] <= wide <= window.mac.screen_size()[0], (wide, high))
    check('a folder that is gone: Downloads for now, and it says so', api.get_folder() == str(app.home / 'Downloads') == js("document.getElementById('folder').value") and "isn't there" in app.text('#status'), (api.get_folder(), app.text('#status')))
    items = api._queue._items; shown = js("[...document.querySelectorAll('#list li')].map(li=>[li.querySelector('.name span').textContent,li.querySelector('.tag').textContent,li.className])")
    check('of 19 odd rows in queue.json, the 11 that could be downloads are back, stopped', len(shown) == 11 and all(look == 'stopped' for _, _, look in shown) and all(i.url.startswith('https://example.com/') and os.path.isabs(i.folder) for i in items), shown)
    check('their names are shown letter for letter, and nothing in them runs', shown[0][0] == ODD_ROWS[0]['name'] and not js("document.querySelectorAll('#list img').length") and js('window.HACKED') is None, shown[0])
    check('what made no sense in them became the usual', [s[1] for s in shown[3:6]] == ['MP4 1080p', 'MP3 192', 'Original'] and [(i.prefix, i.depth, i.read, i.cover) for i in items[-3:]] == [('', 0, True, False), ('', 0, True, False), ('', 0, False, False)] and not items[7].pieces, (shown[3:6], items[-3:]))

    # every way a file can be damaged, without opening another window for each
    app.until(lambda: api._kept == api._queue.save_rows(), 'the window never saved its own list')  # or it would do so in the middle of this, into the wrong folder
    home = Path(folder('review_damaged')); wrong = []
    usual = dict(theme=window.DEFAULT_THEME, choices={}, cover=True, size=window.SIZE, folder=str(app.home / 'Downloads'), rows=0)
    for where in ('settings.json', 'queue.json'):
        for name, data in DAMAGED.items():
            window.SETTINGS = home / 'settings.json'; [p.unlink() for p in home.iterdir()]; (home / where).write_bytes(data)
            try:
                a = window.Api(); a._load_queue(); got = dict(theme=a.get_theme(), choices=a.get_choices(), cover=a.get_cover(), size=a._size(), folder=a.get_folder(), rows=len(a._queue.snapshot()['items']))
                a.set_theme('aqua'); a._queue.add([('http://127.0.0.1:9/x.mp4', False)], 'mp4', '1080', str(home), False); a._keep_queue()
                kept = [json.loads((home / f).read_text(encoding='utf-8')) for f in ('settings.json', 'queue.json')]
                if got != usual or kept[0].get('theme') != 'aqua' or [r.get('url') for r in kept[1]] != ['http://127.0.0.1:9/x.mp4']: wrong.append((where, name, got, kept))
            except BaseException as error: wrong.append((where, name, repr(error)[:120]))
    window.SETTINGS = app.settings
    check(f'{len(DAMAGED)} kinds of damage to settings.json and to queue.json: the app starts as if it were new, and the next thing to remember makes the file whole again', not wrong, wrong[:3])
    app.click('label:has([value=mp4])'); app.wait(400); kept = json.loads(app.settings.read_text(encoding='utf-8'))
    check('a choice made in the window is added to the odd settings, and the folder that is gone is not forgotten', kept['choices'] == {'kind': 'mp4', 'type': 'mkv', 'sound': 'mp3', 'quality': 'best', 'rate': '320'} and kept['folder'] == ODD_SETTINGS['folder'] and kept['theme'] == 'lime', kept)

# ---- clicks at bad moments, with real downloads from the made-up site ----
def moments(app):
    import made_up
    js, api, window, OUT = app.js, app.api, app.window, app.downloads; size(app, 520, 570); S = made_up.start(free_port()); Site = made_up.Site
    states = lambda: [r['state'] for r in api._queue.snapshot()['items']]
    status, button = lambda: app.text('#status'), lambda: app.text('#stop')
    off = lambda *ids: [js("i=>document.getElementById(i).disabled", i) for i in ids]
    def add(text): app.fill('#url', text); press(app, 'Enter'); app.wait(200)
    def idle(): app.until(lambda: not api._queue.busy(), 'the queue never finished', 90); app.wait(700)
    def clear(): app.click('#clear'); app.until(lambda: not js("document.querySelectorAll('#list li').length"))

    # Stop all before anything has begun, and Start all with a nervous finger
    Site.slow.update(one=3, old=3, mixed=3); add(f'{S}one {S}old {S}mixed'); app.wait(500)
    check('while the links are still being read, Stop all can be clicked', states() == ['reading'] * 3 and button() == 'Stop all' and off('stop') == [False], (states(), button()))
    app.click('#stop'); app.wait(900); check('it stops all three, and the button becomes Start all', states() == ['stopped'] * 3 and button() == 'Start all' and 'Start all' in status(), (states(), status()))
    app.wait(3200); check('nothing is downloaded behind its back', states() == ['stopped'] * 3 and not os.listdir(OUT), (states(), os.listdir(OUT)))
    Site.slow.clear(); Site.drip = .1; app.click('#stop'); app.wait(100); app.click('#stop'); app.wait(900)
    check('Start all with a second click right behind it: they run, and are not stopped again', 'stopped' not in states() and button() == 'Stop all', states())
    idle(); check('all three are saved, nothing is left over', states() == ['done'] * 3 and len(os.listdir(OUT)) == 3, os.listdir(OUT)); clear()

    # minimized until everything is saved, then back
    Site.drip = .25; add(f'{S}p4 {S}p5'); app.until("document.querySelector('#list li.downloading')", seconds=30); app.click('#min'); app.wait(1200); hidden_ = js('document.hidden')
    idle(); began = time.time(); app.win.restore(); app.until("[...document.querySelectorAll('#list li .state')].every(e=>e.textContent.startsWith('Done'))", 'the list never caught up', 10); took = time.time() - began
    check('minimized until everything is saved, then back: the list is right at once', took < 1.5 and status().startswith('All done: 2'), (took, status()))
    app.wait(2300); check('and soon the line is full and the cat rests', '100%' in app.text('#bar') and not js("document.body.classList.contains('busy')") and js('clock') == 0, app.text('#bar'))
    if not hidden_: print('     (this desktop does not tell the page that it is minimized)')
    clear()

    # a playlist of 500
    for n in range(10, 501): made_up.VIDEOS[f'p{n}'] = dict(title=f'Playlist song {n}', formats=made_up.AVC + [made_up.AAC])
    js("window.T=[];const usual=draw;draw=function(){const t=performance.now();usual();T.push(performance.now()-t)};window.TOUCHED=new Set();"
       "new MutationObserver(l=>l.forEach(m=>{const li=(m.target.nodeType===1?m.target:m.target.parentElement).closest('li');TOUCHED.add(li?li.querySelector('.name').textContent:'the list')}))"
       ".observe(document.getElementById('list'),{subtree:true,childList:true,attributes:true,characterData:true});0")
    count = lambda: js("document.querySelectorAll('#list li').length")
    Site.drip = .3; began = time.time(); add(S.replace('/watch/', '/list/') + 'x500'); app.until(lambda: count() == 500, 'the 500 rows never came', 40); took = time.time() - began
    check('a playlist of 500: all rows are in the list within seconds, and it says so', took < 10 and 'Added 500 videos' in status() and app.text('#count') == '0 of 500 done', (took, status()))
    app.until("document.querySelector('#list li.downloading')", seconds=40); js('T.length=0;TOUCHED.clear();0'); app.wait(3000); spent, touched = js('T'), js('[...TOUCHED]')
    check('while one of the 500 downloads, only its own row is drawn again, and a look at the queue takes no time', spent and max(spent) < 50 and 1 <= len(touched) <= 3, (spent, touched))
    began = time.time(); app.click('#stop'); app.until("document.getElementById('stop').textContent==='Start all'", seconds=20); took = time.time() - began
    check('Stop all with 500 rows shows at once', took < 3 and set(states()) <= {'stopped', 'done'} and js("document.querySelectorAll('#list li.stopped').length") >= 498, (took, set(states())))
    app.wait(800); began = time.time(); app.click('#clear'); app.until(lambda: count() == 0, 'the list never got empty', 20); check('and Clear list empties it at once', time.time() - began < 3, time.time() - began)

def main():
    names = sys.argv[1:] or PARTS; good = total = 0
    for name in names:
        code, text = apart([__file__, '--inside', name], 600); text = text.rstrip()
        score = re.search(r'\n(\d+) of (\d+) in this part$', text)
        print(f'--- {name}\n{text}' + ('' if score else f"\nFAIL {name} {'took too long' if code is None else 'broke off'}"), flush=True)
        seen = len(re.findall(r'(?m)^PASS ', text)), len(re.findall(r'(?m)^(?:PASS|FAIL) ', text)); good += seen[0]; total += seen[1] + (not score or code != 0)
    print(good, 'of', total, 'passed'); sys.exit(good != total)

if __name__ == '__main__':
    if sys.argv[1:2] != ['--inside']: main()
    from realapp import App
    def play(app):
        try: globals()[sys.argv[2]](app)
        except Exception:
            import traceback; check('went through to the end', False, '\n' + traceback.format_exc())
            if not app.over.is_set(): app.shot('review_broke_off.png')
        wrong = app.trouble if app.over.is_set() else app.errors(); check('no errors, neither on the page nor behind it', not wrong, wrong); print(sum(results), 'of', len(results), 'in this part')
    app = App('review_' + sys.argv[2])
    if sys.argv[2] == 'broken': before_broken(app)
    app.run(play)
