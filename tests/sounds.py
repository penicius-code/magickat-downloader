"""MP3 quality, M4A, WAV, Original and song details."""
from common import *
import glob, json, os, subprocess, time
import server, downloader, yt_dlp
server.start(str(SITE), 8770)
B = 'http://127.0.0.1:8770'; FILM = f'{B}/mixed/film.mpd'; OUT = folder('sounds')
SONG = {}
real = yt_dlp.YoutubeDL.process_video_result
yt_dlp.YoutubeDL.process_video_result = lambda self, info, download=True: real(self, {**info, **SONG}, download)  # what a site knows about a song
q = downloader.DownloadQueue(); ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra)
def run(kind, link=FILM, quality='192', folder=OUT, cover=False):
    q.stop_all(); q.clear_list(); q.add([(link, False)], kind, quality, folder, cover)
    while q.busy(): time.sleep(.05)
    return q.snapshot()['items'][-1]
def ls(folder=OUT): return sorted(os.listdir(folder))
def probe(path): return json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', path]))
def sound(path): return next(s for s in probe(path)['streams'] if s['codec_type'] == 'audio')
def tags(path): p = probe(path); return {k.lower(): v for s in [*p['streams'], p['format']] if s.get('codec_type') != 'video' for k, v in (s.get('tags') or {}).items()}
def pictures(path): return sum(s['codec_type'] == 'video' for s in probe(path)['streams'])
def plays(path): return not subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-map', '0:a', '-f', 'null', '-'], capture_output=True).stderr

# each type, once
for kind, tag, name, codec in (('mp3', 'MP3 192', 'film.mp3', 'mp3'), ('m4a', 'M4A', 'film.m4a', 'aac'), ('wav', 'WAV', 'film.wav', 'pcm_s16le'), ('audio', 'Opus', 'film.opus', 'opus')):
    r = run(kind); path = f'{OUT}/{name}'
    check(f'{kind}: saved, and the row says so', r['state'] == 'done' and not r['existed'] and r['tag'] == tag and os.path.exists(path), (r, ls()))
    check(f'{kind}: the right sound inside, and it plays', sound(path)['codec_name'] == codec and plays(path), sound(path))
    r = run(kind); check(f'{kind} again: already saved', r['existed'] and r['tag'].split(',')[0].split()[0] == tag.split()[0], (r, ls()))
check('nothing else was left', ls() == ['film.m4a', 'film.mp3', 'film.opus', 'film.wav'], ls())

# MP3 quality
rates = {}
for rate in ('320', '128', '256'):
    r = run('mp3', quality=rate); path = f'{OUT}/film ({rate} kbps).mp3'; rates[rate] = os.path.exists(path) and int(sound(path)['bit_rate'])
    check(f'MP3 {rate}: its own file, really {rate}', r['tag'] == f'MP3 {rate}' and rates[rate] == int(rate) * 1000, (r, rates, ls()))
    r = run('mp3', quality=rate); check(f'MP3 {rate} again: already saved', r['existed'] and r['path'] == path if 'path' in r else r['existed'], r)
check('192 is really 192', int(sound(f'{OUT}/film.mp3')['bit_rate']) == 192000)
one = folder('sounds_one'); run('mp3', quality='320', folder=one); r = run('mp3', folder=one); check('320 first, then 192', ls(one) == ['film (192 kbps).mp3', 'film.mp3'] and not r['existed'], ls(one))
r = run('mp3', quality='1080', folder=one); check('an unknown quality means 192', r['tag'] == 'MP3 192' and r['existed'], r)

# MP3s from before 3.0 have a note without a quality
note = tags(f'{OUT}/film.mp3')['comment']; check('192 is noted the way 2.11 did it', note.endswith('film.mpd:film|'), note)
old = folder('sounds_old'); ffmpeg('-i', SITE / 'clip.mp4', '-vn', '-metadata', f'comment={note}', f'{old}/film.mp3')
r = run('mp3', folder=old); check('an MP3 from an older version still counts', r['existed'] and ls(old) == ['film.mp3'], (r, ls(old)))
r = run('mp3', quality='320', folder=old); check('but not as 320', not r['existed'] and ls(old) == ['film (320 kbps).mp3', 'film.mp3'], (r, ls(old)))
open(f'{old}/clip [clip].mp3', 'w').write('old'); r = run('mp3', f'{B}/clip.mp4', folder=old); check('very old names count as 192', r['existed'], r)
r = run('audio', f'{B}/clip.mp4', folder=old); check('and never as the original sound', not r['existed'] and 'clip.m4a' in ls(old), (r, ls(old)))

# a site that only has AAC
aac = folder('sounds_aac'); r = run('audio', f'{B}/clip.mp4', folder=aac); check('Original of AAC is an M4A', r['tag'] == 'M4A' and ls(aac) == ['clip.m4a'] and sound(f'{aac}/clip.m4a')['codec_name'] == 'aac', (r, ls(aac)))
r = run('m4a', f'{B}/clip.mp4', folder=aac); check('asking for M4A finds the same file', r['existed'] and r['tag'] == 'M4A' and ls(aac) == ['clip.m4a'], (r, ls(aac)))
# and one that only has MP3
ffmpeg('-f', 'lavfi', '-i', 'sine=d=3', '-b:a', '128k', SITE / 'tone.mp3')
r = run('mp3', f'{B}/tone.mp3', quality='320', folder=aac); check("a site's own MP3 is taken as it is, and no quality is claimed", r['tag'] == 'MP3' and int(sound(f'{aac}/tone.mp3')['bit_rate']) == 128000, r)
r = run('mp3', f'{B}/tone.mp3', quality='256', folder=aac); check('in any quality it is the same file', r['existed'], (r, ls(aac)))

# covers
art = folder('sounds_art')
for kind, ending, tag in (('mp3', 'mp3', 'MP3 192'), ('m4a', 'm4a', 'M4A'), ('audio', 'm4a', 'M4A'), ('wav', 'wav', 'WAV')):
    art = folder('sounds_art'); r = run(kind, f'{B}/c_jpg.html', folder=art, cover=True); path = glob.glob(art + '/*')
    check(f'{kind}: cover inside' if kind != 'wav' else 'wav: no cover, and none missed', len(path) == 1 and path[0].endswith(ending) and pictures(path[0]) == (kind != 'wav') and r['tag'] == tag and plays(path[0]), (r, path))
    r = run(kind, f'{B}/c_jpg.html', folder=art, cover=True); check(f'{kind} with a cover: recognised again', r['existed'], r)
# Opus with a cover, as from YouTube
thumb = [{'url': f'{B}/wide.jpg', 'id': '0'}]; SONG.update(thumbnails=thumb); art = folder('sounds_opus')
r = run('audio', folder=art, cover=True); check('Opus: cover inside', ls(art) == ['film.opus'] and pictures(f'{art}/film.opus') == 1 and r['tag'] == 'Opus' and plays(f'{art}/film.opus'), (r, ls(art)))
r = run('audio', folder=art, cover=True); check('Opus with a cover: recognised again', r['existed'] and len(ls(art)) == 1, r)

# song details
KNOWN = {'title': 'Someone & Else - Song: "one" = 1 (Official Video)', 'track': 'Song: "one" = 1', 'artists': ['Someone', 'Else'], 'album': 'The Album'}
for kind, ending in (('mp3', '.mp3'), ('m4a', '.m4a'), ('wav', '.wav'), ('audio', '.opus')):
    SONG.clear(); SONG.update(KNOWN, thumbnails=thumb); there = folder('sounds_known'); r = run(kind, folder=there, cover=True); t = tags(f'{there}/{ls(there)[0]}') if [n[-len(ending):] for n in ls(there)] == [ending] else {}
    check(f'{kind}: title, artist and album inside', (t.get('title'), t.get('artist'), t.get('album')) == ('Song: "one" = 1', 'Someone, Else', 'The Album'), (r, t, ls(there)))
    r = run(kind, folder=there, cover=True); check(f'{kind}: still recognised', r['existed'], r)
SONG.clear(); there = folder('sounds_unknown'); run('mp3', folder=there); t = tags(f'{there}/film.mp3'); check('an ordinary video gets no details at all', not {'title', 'artist', 'album'} & set(t), t)
for missing in ('track', 'artists', 'album'): check(f'no {missing}: nothing is guessed', downloader.song_details(KNOWN) and downloader.song_details({**{k: v for k, v in KNOWN.items() if k != missing}, 'uploader': 'Queen'}) == {})
SONG.update({**KNOWN, 'title': 'My holiday film'}); there = folder('sounds_holiday'); run('mp3', folder=there); t = tags(f'{there}/My holiday film.mp3'); check('a film with that song in it gets no details', not {'title', 'artist', 'album'} & set(t), t); SONG.clear()
SONG.update(KNOWN); there = folder('sounds_video'); run('mp4', folder=there, quality='360'); check('videos stay as they were', not {'title', 'artist', 'album'} & set(tags(f'{there}/{ls(there)[0]}'))); SONG.clear()

# playlists
(SITE / 'songs.rss').write_text('<?xml version="1.0"?><rss version="2.0"><channel><title>Mix</title>' + f'<item><title>one</title><link>{B}/one.mp4</link></item><item><title>two</title><link>{B}/two.mp4</link></item></channel></rss>')
lists = folder('sounds_lists')
for kind, rate, cover in (('mp3', '192', True), ('mp3', '320', True), ('mp3', '320', False), ('m4a', '192', True), ('m4a', '192', False), ('wav', '192', True), ('audio', '192', True)):
    q.clear_list(); q.add([(f'{B}/songs.rss', True)], kind, rate, lists, cover)
    while q.busy(): time.sleep(.05)
check('playlist folders say the type', ls(lists) == ['Mix m4a', 'Mix m4a - no cover', 'Mix mp3', 'Mix mp3 320', 'Mix mp3 320 - no cover', 'Mix original audio', 'Mix wav'] and ls(lists + '/Mix original audio') == ['01 - one.m4a', '02 - two.m4a'], ls(lists))

# cancelling
for kind in ('m4a', 'wav', 'audio'):
    gone = folder('sounds_gone'); q.clear_list(); q.add([(f'{B}/slow/big.mp4', False)], kind, '192', gone, True); end = time.time() + 30
    while time.time() < end and not ls(gone): time.sleep(.02)
    began = ls(gone); q.stop_all(); time.sleep(3); check(f'cancelled {kind} leaves nothing', began and not ls(gone), (began, ls(gone)))
gone = folder('sounds_gone'); pieces = [f'v [id].{x}' for x in ('m4a.temp-audio.m4a', 'm4a.temp-audio.temp.m4a', 'audio.temp-audio.opus', 'wav.temp-audio.jpg')]
for n in pieces + ['v.m4a', 'v.opus', 'v [id].m4a']: open(f'{gone}/{n}', 'w').close()
downloader.remove_leftovers({f'{gone}/v [id].{x}.temp-audio' for x in ('m4a', 'audio', 'wav')} | {f'{gone}/v.m4a'})
check('half-made songs go, finished ones stay', ls(gone) == ['v [id].m4a', 'v.m4a', 'v.opus'], ls(gone))
print(sum(ok), 'of', len(ok), 'passed')
