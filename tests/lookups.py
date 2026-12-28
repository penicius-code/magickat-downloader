"""A site is asked once per video, the next row is looked up while one downloads, and nothing of that shows when it goes wrong."""
from made_up import *
import os, sys, time
import downloader
SITE_ = start(8782); OUT = Path(folder('lookups')); ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra)
q = downloader.DownloadQueue(); count = 0
def fresh(**site):
    """A new folder and a site without problems."""
    global count
    q.stop_all(); q.clear_list(); quiet()
    Site.looks.clear(); Site.requests.clear(); Site.slow = {}; Site.broken = {}; Site.old = 0; Site.cookie = False; Site.drip = 0; Site.refuse = []
    for name, value in site.items(): setattr(Site, name, value)
    count += 1; return Path(folder(f'lookups/{count}'))
def quiet():
    """Waits until the workers have nothing left to do."""
    until(lambda: q._saving is None and not any(i.looking for i in q._items)); time.sleep(.05)
def until(what, most=60):
    end = time.time() + most
    while time.time() < end:
        if what(): return True
        time.sleep(.01)
    return False
def add(out, *videos, kind='mp4', cover=False): q.add([(SITE_ + v, False) for v in videos], kind, '1080', str(out), cover)
def rows(): return q.snapshot()['items']
def states(): return [r['state'] for r in rows()]
def done(): until(lambda: not q.busy()); return rows()
def looks(): return [v for _, v in Site.looks]
def names(out): return sorted(p.name for p in out.iterdir())

out = fresh(cookie=True); add(out, 'both'); r = done()
check('one link: the site is asked once, and the files get its cookie', states() == ['done'] and looks() == ['both'], (r, looks()))
out = fresh(cookie=True); add(out, 'both', kind='mp3', cover=True); r = done(); check('one song with a cover: asked once', r[0]['tag'] == 'MP3 192' and looks() == ['both'], (r, looks()))
out = fresh(); add(out, *'both old one mixed film'.split()); r = done(); check('five links: five questions', states() == ['done'] * 5 and sorted(looks()) == sorted('both old one mixed film'.split()), (r, looks()))
check('used lookups are gone from memory', not any(i.look for i in q._items))
out = fresh(cookie=False); q.add([(f'http://127.0.0.1:{Site.port}/set/n3', False)], 'mp4', '1080', str(out)); r = done()
check('a post with three videos: one row, one question, three files', states() == ['done'] and looks() == ['n3'] and names(out) == [f'Playlist song {n}.mp4' for n in (1, 2, 3)], (r, looks(), names(out)))

out = fresh(slow={f'p{n}': .6 for n in range(1, 5)}, drip=.05)
q.add([(f'http://127.0.0.1:{Site.port}/list/n4', True)], 'mp3', '192', str(out)); began = time.time(); r = done(); took = time.time() - began
check('playlist of four: four questions, in order', states() == ['done'] * 4 and looks() == ['p1', 'p2', 'p3', 'p4'], (r, looks()))
sounds = [t for t, path in Site.requests if path == '/opus.webm']; gaps = [round(b - a, 2) for a, b in zip(sounds, sounds[1:])]
check('the next song is looked up while one downloads', all(t < s2 for t, s2 in zip([t for t, _ in Site.looks][1:], sounds[1:])) and [t for t, _ in Site.looks][1] < sounds[0] + 1, (gaps, took))
print('     playlist of 4 songs, lookups of 0.6 s:', round(took, 2), 's; from song to song', gaps)

out = fresh(titles=False); q.add([(f'http://127.0.0.1:{Site.port}/list/n2', True)], 'mp3', '192', str(out)); until(lambda: len(rows()) == 2); first = [x['name'] for x in rows()]; r = done(); Site.titles = True
check('a playlist that does not name its videos: each row gets its title when the site is asked', all(n.startswith('http') for n in first) and [x['name'] for x in r] == ['Playlist song 1', 'Playlist song 2'], (first, r))
out = fresh(); q.add([(f'http://127.0.0.1:{Site.port}/list/n1', True)], 'mp3', '192', str(out)); done(); check('a playlist of one', q.snapshot()['notice']['text'] == 'Added 1 video from \u201cMade-up list\u201d.', q.snapshot()['notice'])
out = fresh(old=1); add(out, 'both'); r = done()
check('addresses ran out: asked again, saved after all', states() == ['done'] and looks() == ['both', 'both'], (r, looks()))
out = fresh(); downloader.LOOK_AGE = 0; add(out, 'both'); r = done(); downloader.LOOK_AGE = 900
check('an old lookup is not used', states() == ['done'] and looks() == ['both', 'both'], looks())
out = fresh(old=9); add(out, 'both'); r = done(); check('refused both times: failed, with a reason', states() == ['failed'] and 'refused' in r[0]['error'] and len(looks()) == 2, (r, looks()))
out = fresh(broken={'both': ['Boom one']}); add(out, 'both'); r = done(); first = r[0]['error']; q.retry(r[0]['id']); r = done()
check('a failed row and its retry', 'Boom one' in first and states() == ['done'], (first, r))
out = fresh(drip=.1); add(out, 'both'); until(lambda: 'downloading' in states() and Site.requests); n = len(looks()); q.stop_all(); stopped = rows()[0]; quiet(); left = names(out); Site.drip = 0; q.retry(stopped['id']); r = done()
check('a retry always asks again', stopped['state'] == 'stopped' and left == [] and states() == ['done'] and len(looks()) == n + 1, (looks(), left, r))

out = fresh(drip=.05, broken={'p2': ['Boom ahead']}); q.add([(f'http://127.0.0.1:{Site.port}/list/n4', True)], 'mp4', '240', str(out)); r = done()
check('an error while looking ahead changes nothing', states() == ['done'] * 4 and looks().count('p2') == 2 and looks().count('p4') == 1, (r, looks()))
out = fresh(drip=.05, broken={'p2': ['Boom ahead', 'Boom again']}); q.add([(f'http://127.0.0.1:{Site.port}/list/n3', True)], 'mp4', '240', str(out)); r = done()
check('an error both times: only that row fails', states() == ['done', 'failed', 'done'] and 'Boom again' in r[1]['error'], (r, looks()))

# cancelling around a lookup that is on its way
out = fresh(drip=.05, slow={'p2': 1.5}); q.add([(f'http://127.0.0.1:{Site.port}/list/n3', True)], 'mp3', '192', str(out))
until(lambda: 'p2' in looks()); ids = [r['id'] for r in rows()]; q.remove(ids[1]); r = done()
check('removing the row that is being looked up', [x['name'] for x in r] == ['Playlist song 1', 'Playlist song 3'] and states() == ['done'] * 2 and names(out / 'Made-up list mp3 - no cover') == ['01 - Playlist song 1.mp3', '03 - Playlist song 3.mp3'], (r, looks()))
out = fresh(drip=.05, slow={'p2': 1.5}); q.add([(f'http://127.0.0.1:{Site.port}/list/n3', True)], 'mp3', '192', str(out))
until(lambda: 'p2' in looks()); q.stop_all(); check('stop all while looking ahead', states() == ['stopped'] * 3, rows()); quiet()
check('nothing left behind, nothing starts again', not [p for p in out.rglob('*') if p.is_file()] and states() == ['stopped'] * 3 and not any(i.look for i in q._items), names(out))
Site.slow = {}; Site.looks.clear(); q.start_all(); r = done(); check('then start all', states() == ['done'] * 3 and sorted(looks()) == ['p1', 'p2', 'p3'], (r, looks()))
out = fresh(drip=.1, slow={'p2': 1.5}); q.add([(f'http://127.0.0.1:{Site.port}/list/n2', True)], 'mp3', '192', str(out)); until(lambda: 'p2' in looks()); q.remove(rows()[0]['id'])
until(lambda: states() == ['downloading'], 5); waits = states(); r = done(); check('the first is cancelled: the second waits for its lookup, not for a new one', waits == ['downloading'] and looks().count('p2') == 1 and states() == ['done'], (waits, r, looks()))

out = fresh(drip=.3); add(out, *(['both'] + [f'p{n}' for n in range(1, 10)])); downloader.LOOKS = 4; until(lambda: states().count('waiting') == 9)
kept = sum(i.look is not None for i in q._items); downloader.LOOKS = 20; check('only so many lookups are kept', kept <= 4, kept)
check('without the parts nobody needs', not any('automatic_captions' in i.look.info for i in q._items if i.look)); q.stop_all()
out = fresh(refuse=['/h360.mp4', '/aac.m4a']); add(out, 'both'); r = done(); check('one hiccup of the site: tried again by itself', states() == ['done'] and looks() == ['both'], (r, looks()))
VIDEOS['live'] = dict(VIDEOS['both'], is_live=True); out = fresh(); add(out, 'live'); r = done(); check('a stream that is still live is refused at once', states() == ['failed'] and 'live right now' in r[0]['error'] and len(looks()) == 1, (r, looks()))
VIDEOS['p2'] = dict(VIDEOS['live']); out = fresh(); q.add([(f'http://127.0.0.1:{Site.port}/list/n3', True)], 'mp3', '192', str(out)); r = done(); check('also inside a playlist', states() == ['done', 'failed', 'done'] and 'live right now' in r[1]['error'], (r, looks())); VIDEOS['p2'] = dict(VIDEOS['p1'], title='Playlist song 2')
downloader.SECOND_TRY = .5
bot = "Sign in to confirm you\u2019re not a bot. Use --cookies-from-browser"
out = fresh(broken={f'p{n}': [bot] * 9 for n in range(2, 10)}); q.add([(f'http://127.0.0.1:{Site.port}/list/n9', True)], 'mp3', '192', str(out)); q.add([(f'http://localhost:{Site.port}/full.mp4', False)], 'mp4', '1080', str(out)); r = done()
check('a site that blocks us: after six in a row the rest of that site is stopped', states() == ['done'] + ['failed'] * 6 + ['stopped'] * 2 + ['done'] and all('not a bot' in x['error'] for x in r[1:7]) and 'blocking' in q.snapshot()['notice']['text'] and len(looks()) <= 8, (states(), looks()))

out = fresh(broken={f'p{n}': [bot] * 3 for n in range(1, 10)}); add(out, *(f'p{n}' for n in range(1, 10)), kind='mp3'); r = done()
check('the same with nine separate links: asked six times, not nine', states() == ['failed'] * 6 + ['stopped'] * 3 and 'blocking' in q.snapshot()['notice']['text'] and len(looks()) == 6, (states(), looks()))
out = fresh(broken={f'p{n}': [bot] * 9 for n in (1, 2, 3)}); add(out, 'p1', 'p2', kind='mp3'); done(); q.add([(f'http://localhost:{Site.port}/full.mp4', False)], 'mp4', '1080', str(out)); done(); add(out, 'p3', kind='mp3'); r = done()
check('another site in between does not make it forget', states() == ['failed'] * 2 + ['done', 'failed'] and 'blocking' in q.snapshot()['notice']['text'], (states(), looks()))
# YouTube often refuses one video and gives the next: a refused one gets one more try, after all the others
out = fresh(broken={'p2': [bot] * 2, 'p4': [bot] * 2}); q.add([(f'http://127.0.0.1:{Site.port}/list/n5', True)], 'mp3', '192', str(out)); until(lambda: any(i.again for i in q._items)); said = q.snapshot()['notice']['text']; r = done()
check('refused now and then: tried once more at the end, by itself', states() == ['done'] * 5 and looks()[-2:] == ['p2', 'p4'] and 'once more' in said, (states(), looks(), said))
out = fresh(broken={'p1': [bot]}); add(out, 'p1', 'p2', 'p3'); r = done(); check('the same with separate links', states() == ['done'] * 3 and looks().count('p1') == 2 and looks()[-1] == 'p1', (states(), looks()))
out = fresh(broken={'p1': [bot] * 9}); add(out, 'p1'); r = done(); check('refused twice: failed, with the reason', states() == ['failed'] and 'not a bot' in r[0]['error'] and looks() == ['p1'] * 2, (r, looks()))
Site.broken = {'p1': [bot]}; q.retry(r[0]['id']); r = done(); check('the round arrow gives it both tries again', states() == ['done'] and looks() == ['p1'] * 4, (r, looks()))
downloader.SECOND_TRY = 3; out = fresh(broken={'p1': [bot]}); add(out, 'p1'); until(lambda: any(i.again for i in q._items)); waits = states(); add(out, 'p2'); began = time.time(); until(lambda: states()[1] == 'done'); took = time.time() - began; q.stop_all(); time.sleep(3.2)
check('meanwhile a new link goes first, and Stop all ends the waiting too', waits == ['reading'] and took < 2.5 and states() == ['stopped', 'done'] and looks() == ['p1', 'p2'], (waits, took, states(), looks())); q.start_all(); check('and Start all goes on', done() and states() == ['done'] * 2, rows())
out = fresh(broken={'p1': [bot]}); add(out, 'p1'); until(lambda: any(i.again for i in q._items)); saved = q.save_rows(); q.remove(rows()[0]['id']); check('closed meanwhile: it is there next time', len(saved) == 1 and saved[0]['url'].endswith('p1') and not q.busy(), saved); downloader.SECOND_TRY = .5

# the block rule: only the site that blocks, all of its addresses, and never the download that is running
for one, two in (('https://youtu.be/a', 'https://www.youtube.com/watch?v=b'), ('https://m.youtube.com/watch?v=a', 'https://music.youtube.com/watch?v=b'), ('HTTPS://WWW.YouTube.com/a', 'https://youtube.com?x=1'), ('https://vm.tiktok.com/x/', 'https://www.tiktok.com/@a'), ('https://twitter.com/a', 'https://x.com/a')):
    check(f'one site: {one} and {two}', downloader.site_of(one) == downloader.site_of(two), (downloader.site_of(one), downloader.site_of(two)))
check('and its name', downloader.site_of('https://youtu.be/a') == 'youtube.com' and downloader.site_of('http://[x/') and downloader.site_of('https://me' '@vimeo.com/1') == 'vimeo.com', downloader.site_of('https://youtu.be/a'))
check('other sites are not that site', len({downloader.site_of(u) for u in ('https://youtube.com/a', 'https://notyoutube.com/a', 'https://vimeo.com/youtube.com', 'https://youtube.com.evil.net/', 'http://127.0.0.1:1/', 'http://127.0.0.1:2/')}) == 6)
usual_look = downloader.look_up
def tubes(ydl, url):  # the first youtube.com row is a real one, the others are refused
    if 'youtu' not in url: return usual_look(ydl, url)
    raise ValueError(bot)
downloader.look_up = tubes; out = fresh(drip=.15); add(out, 'both'); until(lambda: 'downloading' in states()); q._items[0].url = 'https://www.youtube.com/watch?v=1'  # so it counts as one of them
q.add([(u, False) for u in ('https://youtu.be/2', 'https://m.youtube.com/watch?v=3', 'https://www.youtube.com/watch?v=4', *(f'https://youtu.be/{n}' for n in range(5, 9)), f'http://localhost:{Site.port}/full.mp4')], 'mp4', '1080', str(out)); until(lambda: 'stopped' in states()); running = states()[0]; r = done(); downloader.look_up = usual_look
check('six refusals on three addresses of one site: its other rows stop, the running one and other sites go on', running in ('downloading', 'processing') and states() == ['done'] + ['failed'] * 6 + ['stopped', 'done'] and 'youtube.com is blocking' in q.snapshot()['notice']['text'], (running, r, q.snapshot()['notice']))

# videos in pieces: HLS and DASH, with pieces that fail once, stay away, or an internet that is gone for a moment
def frames(path): return int(subprocess.run(['ffprobe', '-v', 'error', '-count_packets', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', path], capture_output=True, text=True).stdout.split()[0].strip(','))
ffmpeg(*lavfi('testsrc=s=320x240:d=10:r=25', 'sine=d=10'), '-pix_fmt', 'yuv420p', '-g', 25, '-c:v', 'libx264', '-preset', 'ultrafast', '-c:a', 'aac', MEDIA / 'ten.mp4')
(MEDIA / 'hls').mkdir(); (MEDIA / 'dash').mkdir()
ffmpeg('-i', MEDIA / 'ten.mp4', '-c', 'copy', '-hls_time', 1, '-hls_playlist_type', 'vod', '-hls_segment_filename', MEDIA / 'hls/s%d.ts', MEDIA / 'hls/v.m3u8')
ffmpeg('-i', MEDIA / 'ten.mp4', '-c', 'copy', '-f', 'dash', '-seg_duration', 1, '-use_template', 1, '-use_timeline', 0, '-init_seg_name', 'i$RepresentationID$.m4s', '-media_seg_name', 's$RepresentationID$-$Number$.m4s', MEDIA / 'dash/v.mpd')
slow_get = Handler.do_GET
def pieces_take_time(self):
    if re.match('/(hls|dash)/s', self.path): time.sleep(.3)
    slow_get(self)
Handler.do_GET = pieces_take_time
def asked(part): return sum(part in path for _, path in Site.requests)
for name, link, piece, all_of in (('HLS', 'hls/v.m3u8', '/hls/s4.ts', '/hls/s'), ('DASH', 'dash/v.mpd', '/dash/s0-5.m4s', '/dash/s0-')):
    link = f'http://127.0.0.1:{Site.port}/{link}'
    def begin(**site):
        global out; out = fresh(**site); q.add([(link, False)], 'mp4', '1080', str(out))
    def whole(): return names(out) == ['v.mp4'] and frames(out / 'v.mp4') == 250
    begin(refuse=[piece, piece]); r = done(); check(f'{name}: a piece that fails twice is asked for again', states() == ['done'] and whole() and asked(piece) == 3, (r, names(out), asked(piece)))
    begin(refuse=[piece] * 99); r = done(); left = names(out); check(f'{name}: a piece that stays away: the row fails, and no video with a hole is saved', states() == ['failed'] and r[0]['error'] and not [n for n in left if n.endswith('v.mp4')], (r, left))
    Site.refuse = []; q.retry(r[0]['id']); r = done(); check(f'{name}: the retry gives all 250 frames', states() == ['done'] and whole(), (r, names(out), whole() or names(out) and frames(out / names(out)[0])))
    begin(refuse=[piece] * 99); done(); q.remove(rows()[0]['id']); until(lambda: not names(out), 5); check(f'{name}: and a failed one that is removed leaves nothing', names(out) == [], names(out))
    begin(); until(lambda: asked(all_of) >= 4); Site.cut = True; time.sleep(3); Site.cut = False; r = done(); check(f'{name}: the internet is gone for three seconds: whole, without a retry', states() == ['done'] and whole(), (r, names(out)))
    # the app is closed (or the PC goes off) in the middle, so nothing was tidied up: what yt-dlp noted is too far on
    begin(); until(lambda: asked(all_of) >= 6); until(lambda: any(n.endswith('.ytdl') for n in names(out))); time.sleep(.2); kept = {n: (out / n).read_bytes() for n in names(out) if (out / n).exists()}; saved = q.save_rows(); q.stop_all(); quiet(); q.clear_list()
    [(out / n).write_bytes(data) for n, data in kept.items()]; q.load_rows(json.loads(json.dumps(saved))); q.start_all(); r = done(); check(f'{name}: closed in the middle, and whole after the next start', any('.part' in n for n in kept) and states() == ['done'] and whole(), (list(kept), r, names(out)))
# one piece stays away while the piece before it is still on its way: yt-dlp notes that one as written, but it isn't
link = f'http://127.0.0.1:{Site.port}/hls/v.m3u8'; late, missing = [], [1, 1]
def pieces_go_missing(self):
    if self.path == '/hls/s3.ts' and late: time.sleep(late.pop())
    if self.path == '/hls/s4.ts' and missing: missing.pop(); Site.requests.append((time.time(), self.path)); return self.send_error(404)
    slow_get(self)
Handler.do_GET = pieces_go_missing; begin(); r = done(); check('HLS: a piece that is not there twice is asked for again', states() == ['done'] and whole() and not missing, (r, names(out)))
late, missing = [13, 13], [1] * 99; begin(); r = done(); check('HLS: a piece that is never there: the reason is plain', states() == ['failed'] and 'every piece' in r[0]['error'], r); first = states(); late.clear(); missing.clear(); q.retry(r[0]['id']); r = done()
check('HLS: two pieces in trouble at once, and the retry still gives all 250 frames', first == ['failed'] and states() == ['done'] and whole(), (first, r, names(out), names(out) and frames(out / names(out)[0])))
Handler.do_GET = slow_get

# FFmpeg: how it runs, and that a cancel ends it
ffmpeg('-stream_loop', 1200, '-i', MEDIA / 'opus.webm', '-c', 'copy', MEDIA / 'long.webm'); VIDEOS['long'] = dict(title='An hour', formats=[f('251', 'long.webm', acodec='opus')])
out = fresh(); add(out, 'long', 'both', kind='mp3'); until(lambda: 'processing' in states()); until(lambda: any('.mp3' in n for n in names(out))); time.sleep(.3); began = time.time(); q.remove(rows()[0]['id'])
until(lambda: q._saving and q._saving.name.startswith('Žuti')); took = time.time() - began; r = done()
check('a cancel ends a long conversion at once, and the next row goes on', took < 2 and states() == ['done'] and len(names(out)) == 1, (took, r, names(out)))
# closing the app: a conversion that is still running must not go on without it
out = fresh(); add(out, 'long', kind='mp3'); until(lambda: 'processing' in states()); until(lambda: any('.mp3' in n for n in names(out))); tool = downloader.TOOLS[q._saver.ident]; alive = tool.poll() is None; q.close()
check('closing ends a conversion that is running', alive and until(lambda: tool.poll() is not None, 3), (alive, tool.poll())); done()
check('the row stays to do, with only what was downloaded', states() == ['failed'] and [n[-5:] for n in names(out)] == ['.webm'] and len(q.save_rows()) == 1, (rows(), names(out)))
add(out, 'both'); time.sleep(1); check('and a closed list begins nothing new', states() == ['failed', 'waiting'] and len(names(out)) == 1, (rows(), names(out))); q.stop_all(); q = downloader.DownloadQueue()
# yt-dlp asks FFmpeg only once which version it is, and believes the answer for good: a cancel must never end that question
from yt_dlp.postprocessor import FFmpegPostProcessor
usual_wait = downloader.Popen.communicate_or_kill
def stop_then_wait(self, *a, **k):
    if '-bsfs' in self.args: q.stop_all()  # the cancel arrives at that very moment
    return usual_wait(self, *a, **k)
out = fresh(); FFmpegPostProcessor._version_cache, FFmpegPostProcessor._features_cache = {None: None}, {}; downloader.Popen.communicate_or_kill = stop_then_wait
add(out, 'both'); until(lambda: states() == ['stopped'], 20); quiet(); downloader.Popen.communicate_or_kill = usual_wait; first = states(); q.start_all(); r = done()
check('a cancel while FFmpeg is asked for its version: the next download still finds FFmpeg', first == ['stopped'] and states() == ['done'], (first, r))
again = fresh(); add(out, 'both'); r = done(); check('and ffprobe: the file is recognised afterwards', r[0]['existed'], r)

# trouble on this PC and at the site that must not cost a download
real_replace = os.replace; tries = []
def held(a, b):  # antivirus looks at the finished file for a moment
    if '.temp-' in str(a) and '.temp-' not in str(b):
        tries.append(time.time())
        if time.time() - tries[0] < 1: raise PermissionError(13, 'The process cannot access the file because it is being used by another process')
    real_replace(a, b)
os.replace = held
for kind in ('mp4', 'mp3'): tries.clear(); out = fresh(); add(out, 'both', kind=kind); r = done(); check(f'{kind}: another program holds the finished file for a second: saved all the same', states() == ['done'] and len(names(out)) == 1 and len(tries) > 1, (r, names(out), len(tries)))
os.replace = real_replace
usual_get, page = Handler.do_GET, []
def web_page(self):  # the site sends a page that says "not now" instead of the file
    if page and self.path.startswith(page[0]): page.clear(); self.send_response(200); self.send_header('Content-Type', 'text/html'); self.send_header('Content-Length', '4000'); self.end_headers(); return self.wfile.write(b'<html>' + b' ' * 3994)
    usual_get(self)
Handler.do_GET = web_page
for kind, file in (('mp4', '/h360.mp4'), ('mp3', '/opus.webm')):
    out = fresh(); page[:] = [file]; add(out, 'both', kind=kind); r = done(); first, left = states(), names(out); q.retry(r[0]['id']); r = done()
    check(f'{kind}: a useless file from the site: failed, not kept, and the retry fetches it again', first == ['failed'] and not [n for n in left if file[-5:] in n] and states() == ['done'] and plays(next(out.iterdir())), (first, left, r, names(out)))
def silent(self):  # the connection is dead: every piece hangs a while and then breaks off
    if self.path.startswith('/hls/s'): Site.requests.append((time.time(), self.path)); time.sleep(1); return self.wfile.close()
    usual_get(self)
Handler.do_GET = silent; out = fresh(); q.add([(f'http://127.0.0.1:{Site.port}/hls/v.m3u8', False)], 'mp4', '1080', str(out)); until(lambda: asked('/hls/s') >= 3); began = time.time(); q.stop_all(); quiet(); took = time.time() - began
check('Stop all with a dead connection: free again right after the running tries', took < 8 and states() == ['stopped'], (took, rows())); n = len(Site.requests); time.sleep(3); check('and nothing goes on asking', len(Site.requests) == n, Site.requests[n:]); Handler.do_GET = usual_get
import shutil
out = fresh(drip=.15); add(out, 'both'); until(lambda: 'downloading' in states() and names(out)); shutil.rmtree(out); r = done(); check('the folder is gone in the middle: a plain sentence, or saved after all', states() == ['done'] or 'Errno' not in r[0]['error'] and str(out) not in r[0]['error'], r)
check('and in words', 'went away' in downloader.explain("Unable to rename file: [Errno 2] No such file or directory: 'x'"))
print(sum(ok), 'of', len(ok), 'passed')
