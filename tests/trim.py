"""Saving only a part, and GIFs: is it that very part, right to the second, in every type of file? The picture's brightness and
the sound's pitch say which second it is. Also: only that part is downloaded if it is short, and a site that won't do that."""
from made_up import *
import os, sys, time
import downloader
from downloader import DownloadQueue, clock, usual_part
SITE_ = start(8785); OUT = Path(folder('trim')); ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra, flush=True)

# second n is n + 20 bright, and its sound is 300 + 10 n Hz
def media(name, seconds):
    ffmpeg(*lavfi(f"nullsrc=s=640x360:r=10:d={seconds},geq=lum='floor(T)+20':cb=128:cr=128"), '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-g', 70, MEDIA / f'{name}.mp4')
    ffmpeg('-i', MEDIA / f'{name}.mp4', '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', 8, '-b:v', '300k', '-g', 70, MEDIA / f'{name}.webm')
    sound = lavfi(f"aevalsrc='0.5*sin(2*PI*(300+10*floor(t))*t)':s=48000:d={seconds}")
    ffmpeg(*sound, '-c:a', 'aac', '-b:a', '64k', MEDIA / f'{name}.m4a'); ffmpeg(*sound, '-c:a', 'libopus', '-b:a', '64k', MEDIA / f'{name}a.webm')
media('short', 40); media('long', 180)
ffmpeg(*lavfi("nullsrc=s=640x360:r=10:d=20,geq=lum='floor(T)*6+20':cb=128:cr=128"), '-c:v', 'libx264', '-pix_fmt', 'yuv420p', MEDIA / 'steps.mp4')
for ending in ('mp3', 'flac', 'wav'): ffmpeg('-i', MEDIA / 'short.m4a', MEDIA / f'short.{ending}')
ffmpeg('-i', MEDIA / 'long.mp4', '-i', MEDIA / 'long.m4a', '-c', 'copy', MEDIA / 'whole.mp4')
def streams(name): return [f('134', f'{name}.mp4', 'avc1.4d401e', height=360), f('243', f'{name}.webm', 'vp09.00.21.08', height=360), f('140', f'{name}.m4a', acodec='mp4a.40.2'), f('251', f'{name}a.webm', acodec='opus')]
VIDEOS.update(short=dict(title='Short film', formats=streams('short'), duration=40, chapters=[dict(start_time=0, title='One'), dict(start_time=12, title='Two'), dict(start_time=20, title='Three')]),
              long=dict(title='Long film', formats=streams('long'), duration=180), piece=dict(title='In one piece', formats=[f('18', 'whole.mp4', 'avc1.42001E', 'mp4a.40.2', 360)], duration=180),
              steps=dict(title='Steps', formats=[f('134', 'steps.mp4', 'avc1.4d401e', height=360)], duration=20), unknown=dict(title='No length', formats=streams('short')), **{'s' + e: dict(title='A ' + e, formats=[f('0', f'short.{e}', acodec=c)], duration=40) for e, c in (('mp3', 'mp3'), ('flac', 'flac'), ('wav', 'pcm_s16le'))})

def seconds_in(path):
    """[the second that each picture shows]"""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-map', '0:v:0', '-vf', 'scale=16:16,format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    return [round(sum(raw[at:at + 256]) / 256 * 219 / 255 - 4) for at in range(0, len(raw), 256)]
def pitch(path, at):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ss', str(at), '-t', '0.5', '-map', '0:a:0', '-ac', '1', '-ar', '48000', '-f', 's16le', '-'], capture_output=True).stdout
    data = memoryview(raw).cast('h'); return (sum(a < 0 <= b for a, b in zip(data, data[1:])) / (len(data) / 48000) - 300) / 10 if len(data) > 100 else None
q = DownloadQueue()
def run(video, kind, start, end, quality='1080', out=None, whole=False, cover=False):
    out = out or folder('trim/one'); q.stop_all(); q.clear_list(); Site.requests.clear(); q.add([(SITE_ + video, whole)], kind, quality, str(out), cover, start, end); seen = []
    while q.busy(): seen.append(q.snapshot()['items'][0]); time.sleep(.01)
    run.seen = seen; return q.snapshot()['items'][0], sorted(Path(out).rglob('*.*'))
def near(a, b, most=1.01): return a is not None and abs(a - b) <= most

# ---- the part itself, in every type: a cut in a whole download
for video, kind, start_, end_, name, codecs in (
        ('short', 'mp4', 5, 15, 'Short film (0.05-0.15).mp4', 'h264+aac'), ('short', 'mkv', 11, 14, 'Short film (0.11-0.14).mkv', 'h264+opus'), ('short', 'original', 5, 15, 'Short film (0.05-0.15).webm', 'vp9+opus'),
        ('short', 'mp4', 33, 0, 'Short film (0.33-end).mp4', 'h264+aac'), ('short', 'mp4', 0, 7, 'Short film (0.00-0.07).mp4', 'h264+aac'), ('piece', 'original', 5, 170, 'In one piece (0.05-2.50).mp4', 'h264+aac'), ('unknown', 'mp4', 9, 12, 'No length (0.09-0.12).mp4', 'h264+aac'),
        ('short', 'mp3', 5, 15, 'Short film (0.05-0.15).mp3', 'mp3'), ('short', 'm4a', 5, 15, 'Short film (0.05-0.15).m4a', 'aac'), ('short', 'wav', 5, 15, 'Short film (0.05-0.15).wav', 'pcm_s16le'), ('short', 'audio', 7, 0, 'Short film (0.07-end).opus', 'opus'),
        ('smp3', 'audio', 5, 15, 'A mp3 (0.05-0.15).mp3', 'mp3'), ('sflac', 'audio', 5, 15, 'A flac (0.05-0.15).flac', 'flac'), ('swav', 'audio', 5, 15, 'A wav (0.05-0.15).wav', 'pcm_s16le'), ('piece', 'mp3', 5, 170, 'In one piece (0.05-2.50).mp3', 'mp3')):
    row, files = run(video, kind, start_, end_); label = f'{video} as {kind}, {row["cut"]}'
    check(f'{label}: saved, and the name says which part', row['state'] == 'done' and [p.name for p in files] == [name], (row, files))
    if len(files) != 1: continue
    path, inside = files[0], probe(files[0]); length = (end_ or VIDEOS[video].get('duration', 40)) - start_
    check(f'{label}: the right length and type, plays without an error', near(inside['seconds'], length, .15) and inside['codecs'].replace('+bin_data', '') == codecs and plays(path), (inside['seconds'], length, inside['codecs']))
    if inside['height']: s = seconds_in(path); check(f'{label}: from the first picture to the last', near(s[0], start_) and near(s[-1], start_ + length - 1) and near(len(s), length * 10, 2), (s[0], s[-1], len(s)))
    p1, p2 = pitch(path, .2), pitch(path, length - .8); check(f'{label}: the sound too', near(p1, start_, .7) and near(p2, start_ + length - 1, .7), (p1, p2))
    note = inside['tags'].get('comment', ''); check(f'{label}: the note inside says which part', note.startswith(f'MadeUp:{video}#{start_}-{end_}|'), note)
    was = path.stat().st_mtime_ns; row, files = run(video, kind, start_, end_, out=path.parent); check(f'{label}: found again', row['existed'] and len(files) == 1 and path.stat().st_mtime_ns == was, (row, files))
def chapters(path): return [(round(float(c['start_time'])), round(float(c['end_time'])), c['tags']['title']) for c in json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_chapters', '-of', 'json', path], capture_output=True, encoding='utf-8').stdout)['chapters']]
for kind in ('mp4', 'mkv', 'original'):
    row, files = run('short', kind, 5, 15); check(f'{kind}: the chapters move along with the cut', chapters(files[0]) == [(0, 7, 'One'), (7, 10, 'Two')], chapters(files[0]))
    row, files = run('short', kind, 13, 18); check(f'{kind}: a part inside one chapter has none', chapters(files[0]) == [], chapters(files[0]))

# ---- GIFs
row, files = run('short', 'gif', 5, 15); path = files[0]; inside = probe(path); s = seconds_in(path)
check('a GIF of that part', row['state'] == 'done' and row['tag'] == 'GIF' and row['cut'] == '0:05 to 0:15' and path.name == 'Short film (0.05-0.15).gif' and inside['codecs'] == 'gif' and near(inside['seconds'], 10, .15) and near(s[0], 5, 2) and near(s[-1], 14, 3.5), (row, files, inside['seconds'], s[0], s[-1]))
check('small, 15 pictures a second, plays without an error, over and over', (inside['streams'][0]['width'], inside['height']) == (480, 270) and near(len(s), 150, 3) and plays(path) and b'NETSCAPE2.0\x03\x01\x00\x00' in path.read_bytes()[:2000], inside['streams'])
check('the sound was not even downloaded', {r[1] for r in Site.requests} == {'/short.mp4'}, Site.requests)
check('found again by the note inside it', downloader.gif_note(path) == 'MadeUp:short#5-15|' and path.read_bytes()[-1:] == b';' and run('short', 'gif', 5, 15, out=path.parent)[0]['existed'], downloader.gif_note(path))
# a GIF has few colors, so its pictures can be a shade off: here the seconds are further apart
row, files = run('steps', 'gif', 5, 15); raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', files[0], '-vf', 'scale=16:16,format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
shown = [round((sum(raw[at:at + 256]) / 256 * 219 / 255 - 4) / 6, 1) for at in range(0, len(raw), 256)]; check('a GIF: every second is there, for as long as it should be', len(shown) == 150 and all(near(second, 5 + at // 15, .4) for at, second in enumerate(shown)), shown)
row, files = run('short', 'gif', 20, 25, out=path.parent); check('another part of the same video is another GIF', len(files) == 2 and not row['existed'], files)
row, files = run('short', 'gif', 30, 39, quality='best'); check('at most what was asked, whatever quality was picked', near(probe(files[0])['seconds'], 9, .15))
row, files = run('short', 'gif', 35, 50); check('the video ends sooner: up to its end', near(probe(files[0])['seconds'], 5, .15), (row, files))
row, files = run('smp3', 'gif', 0, 5); check('only sound: says so, and nothing is downloaded', row['state'] == 'failed' and row['error'] == downloader.NO_PICTURE and not files and not Site.requests, (row, files, Site.requests))
row, files = run('unknown', 'gif', 0, 0); check('no part given: the first 15 seconds', near(probe(files[0])['seconds'], 15, .15) and row['cut'] == '0:00 to 0:15', (row, files))
for w, h, size in ((360, 640, (270, 480)), (320, 240, (320, 240)), (321, 241, (321, 241))):
    ffmpeg(*lavfi(f'testsrc=s={w}x{h}:r=30:d=3'), '-c:v', 'libx264', '-pix_fmt', 'yuv444p', MEDIA / 'odd.mp4'); VIDEOS['odd'] = dict(title='Odd', formats=[f('1', 'odd.mp4', 'avc1', height=h)], duration=3)
    row, files = run('odd', 'gif', 0, 3); g = probe(files[0])['streams'][0]; check(f'{w}x{h} becomes {size}', (g['width'], g['height']) == size, (g['width'], g['height']))
long_note = 'MadeUp:' + 'š' * 400 + '|'
files[0].write_bytes(b'GIF89a...;'); downloader.sign_gif(files[0], long_note); check('a very long note comes back whole', downloader.gif_note(files[0]) == long_note, downloader.gif_note(files[0])[:80])
files[0].write_bytes(b'GIF89a...;'); check('a GIF from elsewhere has no note', downloader.gif_note(files[0]) == '' and downloader.gif_note(files[0].with_name('gone.gif')) == '')

# ---- a short part of a long video: only that is downloaded
sent = []; usual_worth = 240
class Part(Handler):
    """Like real sites: hands out any part of a file that is asked for."""
    def do_GET(self):
        path = self.path.partition('?')[0]; asked = re.match(r'bytes=(\d+)-(\d*)', self.headers.get('Range') or ''); name = MEDIA / path[1:]
        if not asked or not name.is_file(): return super().do_GET()
        if Site.refuse_parts: Site.requests.append((time.time(), 'refused')); return self.send_error(403)
        size = name.stat().st_size; first = int(asked[1]); last = min(int(asked[2] or size), size - 1); Site.requests.append((time.time(), path))
        self.send_response(206); self.send_header('Content-Range', f'bytes {first}-{last}/{size}'); self.send_header('Content-Length', str(last - first + 1)); self.send_header('Accept-Ranges', 'bytes'); self.end_headers()
        with open(name, 'rb') as file:
            file.seek(first); left = last - first + 1
            try:
                while left > 0: data = file.read(min(left, 16384)); self.wfile.write(data); sent.append(len(data)); left -= len(data); time.sleep(Site.wait)
            except OSError: pass
Site.refuse_parts, Site.wait = False, 0
server = http.server.ThreadingHTTPServer(('127.0.0.1', 8786), lambda *a: Part(*a, directory=str(MEDIA))); server.handle_error = lambda *a: None; threading.Thread(target=server.serve_forever, daemon=True).start()
usual_known = MadeUpIE._known
def by_part(self, video, number):
    info = usual_known(self, video, number)
    if video in ('long', 'piece'): info['duration'] = 1000; info['formats'] = [dict(x, url=x['url'].replace(f':{Site.port}/', ':8786/')) for x in info['formats']]
    return info
MadeUpIE._known = by_part; asked_ = []; usual_fd = yt_dlp.downloader.external.FFmpegFD._call_downloader
def spy(self, tmp, info): asked_.append((info['section_start'], info['section_end'])); return usual_fd(self, tmp, info)
yt_dlp.downloader.external.FFmpegFD._call_downloader = spy
for video, kind, codecs in (('long', 'mp4', 'h264+aac'), ('long', 'mkv', 'h264+opus'), ('long', 'original', 'vp9+opus'), ('piece', 'mp4', 'h264+aac'), ('piece', 'mkv', 'h264+aac'), ('piece', 'original', 'h264+aac'), ('long', 'gif', 'gif'), ('piece', 'gif', 'gif'), ('long', 'mp3', 'mp3'), ('long', 'audio', 'opus'), ('long', 'm4a', 'aac'), ('piece', 'mp3', 'mp3')):
    asked_.clear(); row, files = run(video, kind, 124, 134); label = f'{video} as {kind}, only the part'
    check(f'{label}: fetched like that, once', asked_ == [(124, 134)] and row['state'] == 'done' and len(files) == 1, (asked_, row, files))
    if len(files) != 1: continue
    path, inside = files[0], probe(files[0]); check(f'{label}: right length and type', near(inside['seconds'], 10, .15) and inside['codecs'] == codecs and plays(path), (inside['seconds'], inside['codecs']))
    if inside['height']: s = seconds_in(path); few = 2 if kind == 'gif' else 1.01; check(f'{label}: right pictures', near(s[0], 124, few) and near(s[-1], 133, few), (s[0], s[-1]))
    if kind != 'gif': p1, p2 = pitch(path, .2), pitch(path, 9.2); check(f'{label}: right sound', near(p1, 124, .7) and near(p2, 133, .7), (p1, p2))
    check(f'{label}: note inside, found again', downloader.Stamp(None).read(str(path))[0] == f'MadeUp:{video}#124-134' and run(video, kind, 124, 134, out=path.parent)[0]['existed'], downloader.Stamp(None).read(str(path)))
asked_.clear(); row, files = run('long', 'mp4', 20, 170); check('a long part: downloaded the usual way, then cut', not asked_ and row['state'] == 'done' and near(probe(files[0])['seconds'], 150, .2), (asked_, row))
Site.refuse_parts = True; asked_.clear(); row, files = run('long', 'mp4', 124, 134); Site.refuse_parts = False
check("the site doesn't allow parts: all of it is downloaded, and cut here", len(asked_) >= 1 and row['state'] == 'done' and near(probe(files[0])['seconds'], 10, .15) and near(seconds_in(files[0])[0], 124), (asked_, row, files))
Site.wait = .02; out = folder('trim/one'); q.clear_list(); q.add([(SITE_ + 'long', False)], 'mp4', '1080', out, False, 60, 170 + 0); end = time.time() + 8
while not os.listdir(out) and time.time() < end: time.sleep(.01)
state_ = q.snapshot()['items'][0]['state']; q.remove(q.snapshot()['items'][0]['id']); end = time.time() + 8
while (os.listdir(out) or q._saving) and time.time() < end: time.sleep(.05)
check('cancelled while it fetches the part: ends soon, leaves nothing', state_ == 'downloading' and not os.listdir(out) and not q._saving, (state_, os.listdir(out))); Site.wait = 0; MadeUpIE._known = usual_known

# ---- the percentage, cancelling and what makes no sense
row, files = run('piece', 'mp4', 1, 175); steps = [r['percent'] for r in run.seen if r['state'] == 'downloading']
check('the percentage goes on while it cuts, and never back', steps == sorted(steps) and any(60 < p < 99 for p in steps) and row['percent'] == 100, sorted(set(steps)))
out = folder('trim/one'); q.clear_list(); q.add([(SITE_ + 'piece', False)], 'original', '1080', out, False, 1, 175); end = time.time() + 20
while not (q._items and q._items[0].clock) and time.time() < end: time.sleep(.005)
q.stop_all(); stopped = q.snapshot()['items'][0]; end = time.time() + 8
while (os.listdir(out) or q._saving) and time.time() < end: time.sleep(.05)
check('stopped while it cuts: nothing is left', stopped['state'] == 'stopped' and not os.listdir(out), (stopped, os.listdir(out))); q.start_all()
while q.busy(): time.sleep(.02)
check('and Start all saves the same part', near(probe(next(Path(out).iterdir()))['seconds'], 174, .2) and q.snapshot()['items'][0]['cut'] == '0:01 to 2:55', q.snapshot()['items'])
for video in ('short', 'unknown'): row, files = run(video, 'mp4', 45, 50); check(f'{video}: the video is shorter than that: a plain reason, no file', row['state'] == 'failed' and 'ends at 0:40' in row['error'] and '0:45' in row['error'] and not files, (row, files))
row, files = run('short', 'mp4', 30, 90); check('only the end is too late: up to the end of the video', near(probe(files[0])['seconds'], 10, .15), row)
out = folder('trim/both')
for part in ((0, 0), (5, 9), (5, 10)): run('short', 'mp4', *part, out=out)
check('the whole video and two parts of it live side by side', sorted(os.listdir(out)) == ['Short film (0.05-0.09).mp4', 'Short film (0.05-0.10).mp4', 'Short film.mp4'], os.listdir(out))
check('and each is found again', all(run('short', 'mp4', *part, out=out)[0]['existed'] for part in ((0, 0), (5, 9), (5, 10))) and len(os.listdir(out)) == 3, os.listdir(out))
q.clear_list(); Site.slow['short'] = .5; [q.add([(SITE_ + 'short', False)], 'mp4', '1080', out, False, *part) for part in ((1, 2), (1, 2), (1, 3))]; check('the same part twice is one row, another part is another', len(q.snapshot()['items']) == 2, q.snapshot()['items']); q.stop_all(); Site.slow.clear()
rows = json.loads(json.dumps(q.save_rows())); q2 = DownloadQueue(); q2.load_rows(rows); check('the part is still known next time', [(i.start, i.end) for i in q2._items] == [(1, 2), (1, 3)] and [r['cut'] for r in q2.snapshot()['items']] == ['0:01 to 0:02', '0:01 to 0:03'], rows)
q2.clear_list(); q2.load_rows([{**rows[0], 'start': a, 'end': b} for a, b in (('x', None), (-5, 3), (5, 3), (True, 9), (10**9, 10**10))]); check('odd times in the list are put right', [(i.start, i.end) for i in q2._items] == [(0, 0), (0, 3), (5, 0), (0, 9), (0, 0)], [(i.start, i.end) for i in q2._items])
old = {k: v for k, v in rows[0].items() if k not in ('start', 'end')}; q2.clear_list(); q2.load_rows([old]); check('a list from before this version still works', [(i.start, i.end) for i in q2._items] == [(0, 0)])
check('a GIF never gets longer than 15 seconds', [usual_part('gif', *x) for x in ((0, 0), (10, 100), (10, 12), (30, 10))] == [(0, 15), (10, 25), (10, 12), (30, 45)]); check('times read well', [clock(x) for x in (0, 65, 3599, 3600, 36065)] == ['0:00', '1:05', '59:59', '1:00:00', '10:01:05'])
VIDEOS['p1'].update(duration=3); VIDEOS['p2'].update(duration=3); out = folder('trim/list'); q.clear_list(); q.add([(f'http://127.0.0.1:{Site.port}/list/n2', True)], 'gif', '', out, False, 1, 3)
while q.busy(): time.sleep(.02)
check('a playlist: that part of each video, in a folder of its own', sorted(str(p.relative_to(out)) for p in Path(out).rglob('*.gif')) == [os.path.join('Made-up list gif (0.01-0.03)', f'0{n} - Playlist song {n} (0.01-0.03).gif') for n in (1, 2)], (list(Path(out).rglob('*')), q.snapshot()['items']))
row, files = run('short', 'mp3', 5, 15, cover=True); check('a cut song gets its cover', row['tag'] == 'MP3 192' and probe(files[0])['picture'], (row, probe(files[0])))
print(sum(ok), 'of', len(ok), 'passed', flush=True); os._exit(0)
