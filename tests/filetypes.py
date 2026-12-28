"""MP4, MKV and Original: what is picked, what is saved, and what the row says."""
from common import *
import glob, json, os, shutil, subprocess, time
import server, downloader
server.start(str(SITE), 8769)
B = 'http://127.0.0.1:8769'; FILM = f'{B}/mixed/film.mpd'; OUT = folder('filetypes')
q = downloader.DownloadQueue(); ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra)
def run(kind, link=FILM, quality='720', folder=OUT):
    q.stop_all(); q.clear_list(); q.add([(link, False)], kind, quality, folder)
    while q.busy(): time.sleep(.05)
    return q.snapshot()['items'][-1]
def ls(folder=OUT): return sorted(os.listdir(folder))
def probe(name): return json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', f'{OUT}/{name}']))
def codecs(name): return [s['codec_name'] for s in probe(name)['streams']]
def note(name): return {k.lower(): v for k, v in probe(name)['format'].get('tags', {}).items()}.get('comment', '')

r = run('mp4'); check('MP4 takes what plays everywhere', r['tag'] == 'MP4 720p' and ls() == ['film.mp4'] and codecs('film.mp4') == ['h264', 'aac'], (r, ls()))
r = run('mkv'); check('MKV is saved next to it, with the newest formats', r['tag'] == 'MKV 720p' and not r['existed'] and ls() == ['film.mkv', 'film.mp4'] and codecs('film.mkv') == ['vp9', 'opus'], (r, ls()))
r = run('original'); check("Original keeps the site's type, and the row says which", r['tag'] == 'WebM 720p' and not r['existed'] and ls() == ['film.mkv', 'film.mp4', 'film.webm'] and codecs('film.webm') == ['vp9', 'opus'], (r, ls()))
check('each file says which video it is', len({note(n) for n in ls()}) == 1 and note('film.webm').endswith('|720p'), [note(n) for n in ls()])
check('they are what their name says', ['matroska' in probe('film.mkv')['format']['format_name'], open(f'{OUT}/film.webm', 'rb').read(64).find(b'webm') > 0, open(f'{OUT}/film.mkv', 'rb').read(64).find(b'matroska') > 0] == [True] * 3)
for kind, tag in (('mp4', 'MP4 720p'), ('mkv', 'MKV 720p'), ('original', 'WebM 720p')):
    r = run(kind); check(f'{kind} again: already saved', r['existed'] and r['tag'] == tag and len(ls()) == 3, (r, ls()))
for kind, name in (('mkv', 'film (360p).mkv'), ('original', 'film (360p).webm')):
    r = run(kind, quality='360'); check(f'{kind} in another quality is labelled', name in ls() and not r['existed'] and '360p' in r['tag'], (r, ls()))

# a site with only one plain MP4
r = run('original', f'{B}/clip.mp4'); check('Original of an MP4 stays an MP4', r['tag'] == 'MP4' and 'clip.mp4' in ls() and codecs('clip.mp4') == ['h264', 'aac'], (r, ls()))
r = run('mkv', f'{B}/clip.mp4'); check('MKV is always an MKV', r['tag'] == 'MKV' and 'clip.mkv' in ls() and codecs('clip.mkv') == ['h264', 'aac'], (r, ls()))
r = run('mkv', f'{B}/clip.mp4'); check('and is recognised', r['existed'], r)
r = run('original', f'{B}/clip.mp4'); check('so is the Original', r['existed'], r)

# somebody else's file with the same name is never touched
own = folder('filetypes_own'); open(f'{own}/film.webm', 'w').write('mine'); r = run('original', folder=own)
check('your own file is left alone', ls(own) == ['film (2).webm', 'film.webm'] and open(f'{own}/film.webm').read() == 'mine', (r, ls(own)))

# while it runs, and after a failure
row = lambda **k: downloader.Item(1, 'x', 'original', '1080', OUT, name='x', **k).public()['tag']
check('Original says so until the type is known', [row(), row(ext='webm', got='1080p'), row(ext='mkv', got='720p', state='done')] == ['Original 1080p', 'WebM 1080p', 'MKV 720p'], [row(), row(ext='webm', got='1080p')])
q.add([(FILM, False)], 'original', '720', OUT); item = q._items[-1]; item.ext = 'webm'; q.stop_all(); check('a stopped one forgets the type', q._items[-1].ext == '' and q._items[-1].public()['tag'] == 'Original 720p', q._items[-1])
time.sleep(1)

# playlists
rss = '<?xml version="1.0"?><rss version="2.0"><channel><title>Mix</title>' + ''.join(f'<item><title>{n}</title><link>{B}/{n}.mp4</link></item>' for n in ('one', 'two')) + '</channel></rss>'
(SITE / 'types.rss').write_text(rss); lists = folder('filetypes_lists')
for kind, quality in (('mkv', '1080'), ('original', '1080'), ('mkv', '720')):
    q.clear_list(); q.add([(f'{B}/types.rss', True)], kind, quality, lists)
    while q.busy(): time.sleep(.05)
check('playlist folders say the type', ls(lists) == ['Mix mkv', 'Mix mkv 720p', 'Mix original'] and ls(lists + '/Mix mkv') == ['01 - one.mkv', '02 - two.mkv'] and ls(lists + '/Mix original') == ['01 - one.mp4', '02 - two.mp4'], [ls(lists)] + [ls(f'{lists}/{d}') for d in ls(lists)])

# cancelling leaves nothing, whatever the type
for kind in ('mkv', 'original'):
    gone = folder('filetypes_gone'); q.clear_list(); q.add([(f'{B}/slow/mixed/film.mpd', False)], kind, '720', gone); end = time.time() + 30
    while time.time() < end and not ls(gone): time.sleep(.02)
    began = ls(gone); q.stop_all(); time.sleep(3); check(f'cancelled {kind} leaves nothing', began and not ls(gone), (began, ls(gone)))
gone = folder('filetypes_gone')
pieces = ['v [id] 720p.mkv.temp-video.mkv', 'v [id] 720p.mkv.temp-video.temp.mkv', 'v [id] 720p.original.temp-video.webm', 'v [id] 720p.original.temp-video.f303.webm']
for n in pieces + ['v.mkv', 'v.webm', 'v [id].webm']: open(f'{gone}/{n}', 'w').close()
downloader.remove_leftovers({f'{gone}/v [id] 720p.mkv.temp-video.f303.webm', f'{gone}/{pieces[-1]}', f'{gone}/v.webm'})
check('half-joined pieces go, finished files stay', ls(gone) == ['v [id].webm', 'v.mkv', 'v.webm'], ls(gone))
check('nothing left behind anywhere', not [n for n in ls() if 'temp-video' in n or n.endswith('.part')], ls())
print(sum(ok), 'of', len(ok), 'passed')
