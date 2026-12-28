"""A cancel leaves nothing behind, whatever is going on at that moment, and never touches a finished file."""
from made_up import *
import os, sys, time, shutil, glob, random
import server, downloader
PART, OF = map(int, os.environ.get('PART', '0/1').split('/'))  # PART=1/3: only a third of the many cancels, so three can run side by side
PORT = 8768 if OF == 1 else 8800 + 2 * PART
server.start(str(SITE), PORT)
OUT=folder('cancel')
q = downloader.DownloadQueue()
q.add([(f'http://127.0.0.1:{PORT}/slow/dash/movie.mpd', False)], 'mp4', '2160', OUT)
end=time.time()+60
while time.time()<end and not glob.glob(OUT+'/*.part'): time.sleep(.05)
time.sleep(1); print('during:', os.listdir(OUT)); assert os.listdir(OUT)
q.stop_all(); time.sleep(3); print('after cancel:', os.listdir(OUT), 'PASS' if (one := not os.listdir(OUT)) else 'FAIL')
# the moment after the picture is complete and the sound is still arriving
names=['v [id] 1080p.temp-video.f137.mp4','v [id] 1080p.temp-video.f140.m4a','v [id] 2160p60.temp-video.f315.webm','v [id].temp-video.mp4','v (720p).mp4','holiday.final.mp4']
for n in names: open(f'{OUT}/{n}','w').close()
downloader.remove_leftovers({f'{OUT}/{n}' for n in names})
print('kept:', sorted(os.listdir(OUT)), 'PASS' if (two := sorted(os.listdir(OUT))==['holiday.final.mp4','v (720p).mp4']) else 'FAIL')
# every type, cancelled at any moment: while it downloads, joins, converts, notes or adds the cover
site = start(8784 if OF == 1 else PORT + 1); ok = [one, two]; random.seed(int(os.environ.get('SEED', time.time()))); moments = {}
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra)
def wait(what):
    end = time.time() + 60
    while not what():
        if time.time() > end: raise SystemExit(f'waited too long, line {sys._getframe(1).f_lineno}: {os.listdir(OUT)} {q.snapshot()}')
        time.sleep(.005)
def free(): wait(lambda: q._saving is None and not any(i.looking for i in q._items))
ffmpeg('-stream_loop', 39, '-i', MEDIA / 'opus.webm', '-c', 'copy', MEDIA / 'opus5.webm'); ffmpeg('-stream_loop', 39, '-i', MEDIA / 'aac.m4a', '-c', 'copy', MEDIA / 'aac5.m4a'); ffmpeg('-stream_loop', 9, '-i', MEDIA / 'full.mp4', '-c', 'copy', MEDIA / 'thirty.mp4')
(MEDIA / 'hls').mkdir(); ffmpeg('-i', MEDIA / 'thirty.mp4', '-c', 'copy', '-hls_time', 1, '-hls_playlist_type', 'vod', '-hls_segment_filename', (MEDIA / 'hls/s%d.ts').as_posix(), (MEDIA / 'hls/v.m3u8').as_posix())
VIDEOS['long'] = dict(VIDEOS['both'], formats=AVC + VP9 + [f('140', 'aac5.m4a', acodec='mp4a.40.2', container='m4a_dash'), f('251', 'opus5.webm', acodec='opus')])
VIDEOS['v'] = {}; NAME = {'long': VIDEOS['long']['title'], 'v': 'v'}; LINK = {'long': site + 'long', 'v': f'http://127.0.0.1:{Site.port}/hls/v.m3u8'}
Site.drip = .01
for video in ('long', 'v'):
    for turn, kind in enumerate(downloader.VIDEO + downloader.AUDIO, 5 * (video == 'v')):
        if turn % OF != PART: continue
        OUT = folder('cancel'); mine = f'{NAME[video]}.{kind if kind not in ("video", "audio") else "txt"}'; open(f'{OUT}/{mine}', 'w').write('mine')
        def go(): q.stop_all(); q.clear_list(); free(); q.add([(LINK[video], False)], kind, '1080', OUT, True)
        go(); began = time.time(); wait(lambda: not q.busy()); took = time.time() - began; free(); row = q.snapshot()['items'][0]
        if row['state'] != 'done': check(f'{video} {kind}: works at all', False, row); continue
        kept = q._items[0].path; full = sorted(os.listdir(OUT)); os.remove(kept); bad = []
        for n in range(6):
            go(); wait(lambda: q._items[0].state == 'downloading'); time.sleep(random.uniform(0, took)); row = q._items[0]; seen = row.state + ' ' + ' '.join(sorted({f.rpartition('.temp-')[2] for f in os.listdir(OUT) if '.temp-' in f}))
            if n % 2: q.stop_all()
            else: q.remove(row.id)
            free(); left = sorted(os.listdir(OUT)); moments[seen.split()[0]] = moments.get(seen.split()[0], 0) + 1
            if left == full: os.remove(kept)     # it was just finished
            elif left != [mine]: bad.append((seen, left))
        check(f'{video} as {kind}: 6 cancels leave nothing, my own file is untouched', not bad and open(f'{OUT}/{mine}').read() == 'mine', bad)
print('     cancelled while:', moments)
if PART: print(sum(ok), 'of', len(ok), 'passed'); sys.exit()  # the rest is done by part 0
# a title that looks like a working name
VIDEOS['odd'] = dict(VIDEOS['both'], title='My .temp-video test'); OUT = folder('cancel'); Site.drip = 0; q.add([(site + 'odd', False)], 'mp4', '1080', OUT); wait(lambda: not q.busy()); Site.drip = .1
q.add([(site + 'odd', False)], 'mkv', '1080', OUT); wait(lambda: len(os.listdir(OUT)) > 1); time.sleep(.3); q.stop_all(); free(); check('a finished file whose title looks like a working name is kept', os.listdir(OUT) == ['My .temp-video test.mp4'], os.listdir(OUT))
# a failure keeps what is there, a retry goes on from it, and leaves nothing
OUT = folder('cancel'); Site.drip = .02
q.clear_list(); q.add([(site + 'long', False)], 'mp3', '192', OUT, True); wait(lambda: glob.glob(OUT + '/*.part')); time.sleep(.15); Site.broken['long'] = ['Gone'] * 2; Site.old = 10 ** 6; Site.cut = True; wait(lambda: not q.busy()); Site.cut = False; Site.broken = {}; Site.old = 0
left = os.listdir(OUT); check('a failed song keeps its started piece, not its picture', q.snapshot()['items'][0]['state'] == 'failed' and len(left) == 1 and left[0].endswith('.part'), (left, q.snapshot()))
q.retry(q._items[0].id); wait(lambda: not q.busy()); free(); check('the retry finishes it', [f[-4:] for f in os.listdir(OUT)] == ['.mp3'] and q.snapshot()['items'][0]['state'] == 'done', (os.listdir(OUT), q.snapshot()))
# a failed row that is taken away takes its pieces along; also after the app was closed in the middle
def breaks():
    q.clear_list(); free(); q.add([(site + 'long', False)], 'mkv', '1080', OUT); wait(lambda: glob.glob(OUT + '/*.part')); time.sleep(.1); Site.broken['long'] = ['Gone'] * 2; Site.old = 10 ** 6; Site.cut = True; wait(lambda: not q.busy()); Site.cut = False; Site.broken = {}; Site.old = 0
OUT = folder('cancel'); open(f'{OUT}/mine.mkv', 'w').close(); breaks(); before = os.listdir(OUT); q.clear_list(); time.sleep(.5); check('clearing a failed row removes its pieces', len(before) > 1 and os.listdir(OUT) == ['mine.mkv'], (before, os.listdir(OUT)))
breaks(); saved = q.save_rows(); before = os.listdir(OUT); q._items.clear(); q.load_rows(json.loads(json.dumps(saved))); same = os.listdir(OUT) == before; q.remove(q._items[0].id); time.sleep(.5); check('after a restart too', len(before) > 1 and same and os.listdir(OUT) == ['mine.mkv'], (before, os.listdir(OUT)))
breaks(); saved = q.save_rows(); q._items.clear(); q.load_rows(saved); q.start_all(); wait(lambda: not q.busy()); free(); check('and a restart can go on with them', sorted(os.listdir(OUT)) == sorted([NAME['long'] + '.mkv', 'mine.mkv']), os.listdir(OUT))
# a cancel that comes in the moment before FFmpeg starts still ends it
Site.drip = 0; ffmpeg('-stream_loop', 1200, '-i', MEDIA / 'opus.webm', '-c', 'copy', MEDIA / 'hour.webm'); VIDEOS['hour'] = dict(title='An hour', formats=[f('251', 'hour.webm', acodec='opus')])
from yt_dlp.postprocessor import FFmpegExtractAudioPP
OUT = folder('cancel'); usual = FFmpegExtractAudioPP.run_ffmpeg
def late(self, *a): q.remove(q._items[0].id); return usual(self, *a)
FFmpegExtractAudioPP.run_ffmpeg = late; q.clear_list(); q.add([(site + 'hour', False), (site + 'p1', False)], 'wav', '', OUT); wait(lambda: len(q._items) == 1); FFmpegExtractAudioPP.run_ffmpeg = usual; began = time.time(); wait(lambda: not q.busy()); free()
check('a cancel just before a conversion starts: it is ended, and the next row goes on', time.time() - began < 5 and os.listdir(OUT) == ['Playlist song 1.wav'], (time.time() - began, os.listdir(OUT)))
# a cancel while the app looks into the file that has the same name already
OUT = folder('cancel'); q.clear_list(); q.add([(site + 'long', False)], 'mp4', '240', OUT); wait(lambda: not q.busy()); before = os.listdir(OUT); usual_read = downloader.Stamp.read; reads = []
def read(self, path):
    if '.temp-' not in path and sys._getframe(1).f_code.co_name == 'final_name': reads.append(path); q.stop_all(); return None, None  # what comes back when the cancel ends ffprobe
    return usual_read(self, path)
downloader.Stamp.read = read; q.clear_list(); q.add([(site + 'long', False)], 'mp4', '1080', OUT); wait(lambda: not q.busy()); free(); downloader.Stamp.read = usual_read
check('a cancel while the final name is chosen: no file under a wrong name', reads and os.listdir(OUT) == before and q._items[0].state == 'stopped', (reads, os.listdir(OUT)))
# a failed row is removed in the very moment in which its pieces are kept for a retry
OUT = folder('cancel'); Site.drip = .02; tidy = downloader.remove_leftovers
def tidy_then_remove(files, keep_started=False):
    tidy(files, keep_started)
    if keep_started: seen.append(os.listdir(OUT)); q.remove(q._items[0].id)
seen = []; downloader.remove_leftovers = tidy_then_remove; q.clear_list(); q.add([(site + 'long', False)], 'mkv', '1080', OUT); wait(lambda: glob.glob(OUT + '/*.part')); Site.broken['long'] = ['Gone'] * 2; Site.old = 10 ** 6; Site.cut = True; wait(lambda: not q._items); Site.cut = False; Site.broken = {}; Site.old = 0; free(); time.sleep(.5); downloader.remove_leftovers = tidy
check('a failed row removed while it is tidied up leaves nothing', seen and seen[0] and not os.listdir(OUT), (seen, os.listdir(OUT)))
# fast clicking on everything, while it reads, looks ahead, downloads, converts and adds covers: it always comes to an end
for turn in range(4):
    OUT = folder('cancel'); q.stop_all(); q.clear_list(); free(); Site.drip = .02; Site.slow = {'p2': .5, 'old': .3}; rows = lambda: q.snapshot()['items']
    for video, kind in (('both', 'mp4'), ('p1', 'mp3'), ('p2', 'm4a'), ('p3', 'original')): q.add([(site + video, False)], kind, '1080', OUT, True)
    for n in range(50):
        time.sleep(random.uniform(0, .2)); now = rows(); luck = random.random()
        if luck < .25: q.stop_all()
        elif luck < .5: [q.retry(r['id']) for r in now]
        elif luck < .65: q.start_all()
        elif luck < .72: q.clear_list()
        elif luck < .82 and now: q.remove(random.choice(now)['id'])
        elif luck < .9: q.add([(f'http://127.0.0.1:{Site.port}/list/n3', True)], random.choice(['mp3', 'wav']), '320', OUT, True)
        else: q.add([(site + random.choice(['p4', 'p5', 'old', 'songs']), False)], random.choice(downloader.VIDEO + downloader.AUDIO), '1080', OUT, True)
    q.start_all(); end = time.time() + 100
    while q.busy() and time.time() < end: time.sleep(.05)
    free(); time.sleep(.3); pieces = [n for _, _, found in os.walk(OUT) for n in found if '.temp-' in n]
    check(f'50 fast clicks, turn {turn + 1}: every row is saved, no pieces are left', not q.busy() and {r['state'] for r in rows() if r['error'] != downloader.NO_PICTURE} <= {'done'} and not pieces, (rows(), pieces))
Site.drip, Site.slow = 0, {}
# the app is closed right after a row was taken off the list: that still tidies up
OUT = folder('cancel'); Site.drip = .1; q.stop_all(); q.clear_list(); free(); breaks(); q.add([(site + 'p1', False)], 'mp4', '1080', OUT); wait(lambda: len(q._items) == 2 and q._items[1].state == 'downloading' and any('p1' in n for n in os.listdir(OUT)))
q.remove(q._items[0].id); q.close(); left = [n for n in os.listdir(OUT) if '[long]' in n]; check('closing right after removing a failed row takes its pieces along', not left, left)
q = downloader.DownloadQueue(); OUT = folder('cancel'); q.add([(site + 'p1', False)], 'mp4', '1080', OUT); wait(lambda: glob.glob(OUT + '/*.part')); q.remove(q._items[0].id); q.close(); check('or a running one', not os.listdir(OUT), os.listdir(OUT))
print(sum(ok), 'of', len(ok), 'passed')
