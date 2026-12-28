"""Every type of file: what is inside it, what it is called, what the row says, and that "original" really is a copy."""
from made_up import *
import os, sys, time
import downloader
from downloader import AUDIO, VIDEO
SITE_ = start(8781); OUT = Path(folder('kinds')); ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra)
q = downloader.DownloadQueue()
def run(video, kind, quality='1080', cover=False, out=OUT):
    q.stop_all(); q.clear_list(); q.add([(video if '://' in video else SITE_ + video, False)], kind, quality, str(out), cover)
    while q.busy(): time.sleep(.02)
    return q.snapshot()['items'][-1]
def names(out=OUT): return sorted(p.name for p in Path(out).iterdir())
def one(video, kind, quality='1080', cover=False):
    """Saves into an empty folder and returns (row, path, what is inside)."""
    out = Path(folder('kinds/one')); row = run(video, kind, quality, cover, out); files = list(out.iterdir())
    if len(files) != 1: check(f'{video} {kind}: exactly one file', False, (row, names(out))); return row, None, None
    return row, files[0], probe(files[0])

# ---- what comes out: site, type, quality -> ending, container, codecs, height, tag
for video, kind, quality, ending, box, codecs, height, tag in (
        ('both', 'mp4', '1080', 'mp4', 'mp4', 'h264+aac', 360, 'MP4 360p'), ('both', 'mp4', '240', 'mp4', 'mp4', 'h264+aac', 240, 'MP4 240p'),
        ('both', 'original', '1080', 'webm', 'webm', 'vp9+opus', 360, 'WebM 360p'), ('both', 'original', '240', 'webm', 'webm', 'vp9+opus', 240, 'WebM 240p'),
        ('both', 'mkv', 'best', 'mkv', 'matroska', 'vp9+opus', 360, 'MKV 360p'), ('both', 'mkv', '240', 'mkv', 'matroska', 'vp9+opus', 240, 'MKV 240p'),
        ('both', 'original', 'best', 'webm', 'webm', 'vp9+opus', 360, 'WebM 360p'), ('old', 'original', '1080', 'mp4', 'mp4', 'h264+aac', 360, 'MP4 360p'),
        ('old', 'original', '240', 'mp4', 'mp4', 'h264+aac', 240, 'MP4 240p'), ('old', 'mkv', '1080', 'mkv', 'matroska', 'h264+aac', 360, 'MKV 360p'),
        ('mixed', 'original', '1080', 'mkv', 'matroska', 'h264+opus', 360, 'MKV 360p'), ('mixed', 'mp4', '1080', 'mp4', 'mp4', 'h264+opus', 360, 'MP4 360p'),
        ('one', 'original', '1080', 'mp4', 'mp4', 'h264+aac', 240, 'MP4 240p'), ('one', 'mkv', '1080', 'mkv', 'matroska', 'h264+aac', 240, 'MKV 240p'),
        ('one', 'mp4', '1080', 'mp4', 'mp4', 'h264+aac', 240, 'MP4 240p'), ('mute', 'original', '1080', 'mp4', 'mp4', 'h264', 360, 'MP4 360p'),
        ('mute', 'mkv', '1080', 'mkv', 'matroska', 'h264', 360, 'MKV 360p'), ('mute', 'mp4', '1080', 'mp4', 'mp4', 'h264', 360, 'MP4 360p'),
        ('both', 'mp3', '192', 'mp3', 'mp3', 'mp3', None, 'MP3 192'), ('both', 'mp3', '320', 'mp3', 'mp3', 'mp3', None, 'MP3 320'), ('both', 'mp3', '1080', 'mp3', 'mp3', 'mp3', None, 'MP3 192'),
        ('both', 'mp3', '256', 'mp3', 'mp3', 'mp3', None, 'MP3 256'), ('both', 'mp3', '128', 'mp3', 'mp3', 'mp3', None, 'MP3 128'),
        ('both', 'm4a', '', 'm4a', 'mp4', 'aac', None, 'M4A'), ('one', 'm4a', '', 'm4a', 'mp4', 'aac', None, 'M4A'), ('opus', 'm4a', '', 'm4a', 'mp4', 'aac', None, 'M4A'), ('mp3', 'm4a', '', 'm4a', 'mp4', 'aac', None, 'M4A'),
        ('both', 'wav', '', 'wav', 'wav', 'pcm_s16le', None, 'WAV'), ('old', 'wav', '', 'wav', 'wav', 'pcm_s16le', None, 'WAV'), ('wav', 'wav', '', 'wav', 'wav', 'pcm_s16le', None, 'WAV'), ('flac', 'wav', '', 'wav', 'wav', 'pcm_s16le', None, 'WAV'),
        ('both', 'audio', '', 'opus', 'ogg', 'opus', None, 'Opus'), ('old', 'audio', '', 'm4a', 'mp4', 'aac', None, 'M4A'), ('one', 'audio', '', 'm4a', 'mp4', 'aac', None, 'M4A'),
        ('vorbis', 'audio', '', 'ogg', 'ogg', 'vorbis', None, 'OGG'), ('mp3', 'audio', '', 'mp3', 'mp3', 'mp3', None, 'MP3'), ('mp3', 'mp3', '320', 'mp3', 'mp3', 'mp3', None, 'MP3'),
        ('flac', 'audio', '', 'flac', 'flac', 'flac', None, 'FLAC'), ('wav', 'audio', '', 'wav', 'wav', 'pcm_s16le', None, 'WAV'),
        ('opus', 'audio', '', 'opus', 'ogg', 'opus', None, 'Opus'), ('flac', 'mp3', '192', 'mp3', 'mp3', 'mp3', None, 'MP3 192'), ('old', 'mp3', '192', 'mp3', 'mp3', 'mp3', None, 'MP3 192')):
    row, path, inside = one(video, kind, quality)
    if not path: continue
    got = (path.suffix[1:], inside['codecs'], inside['height'], row['tag'], row['state'])
    check(f'{video} as {kind} {quality}: {ending} with {codecs}, row says "{tag}"', got == (ending, codecs, height, tag, 'done') and box in inside['type'].split(','), (got, inside['type'], row['error']))
    note = f'MadeUp:{video}|' + (f'{height}p' if height else 'original' if kind == 'audio' else f'{quality} kbps' if tag in ('MP3 320', 'MP3 256', 'MP3 128') else '')
    check(f'{video} as {kind} {quality}: note inside, plays without an error, right length', inside['tags'].get('comment') == note and plays(path) and abs(inside['seconds'] - 3) < .2, (inside['tags'], inside['seconds']))
    source = {'h264': 'h360.mp4' if height != 240 else 'h240.mp4', 'vp9': f'v{height}.webm', 'aac': 'aac.m4a', 'opus': 'opus.webm', 'vorbis': 'vorbis.webm', 'mp3': 'song.mp3', 'flac': 'song.flac', 'pcm_s16le': 'song.wav'}
    copied = kind in VIDEO or kind == 'audio' or (video, kind) in (('mp3', 'mp3'), ('both', 'm4a'), ('one', 'm4a'), ('wav', 'wav'))
    if copied:
        same = all(same_stream(path, MEDIA / source[codec], what) for codec, what in zip(inside['codecs'].split('+'), 'va' if height else 'a'))
        check(f'{video} as {kind}: a real copy, the same data as on the site', same)
    if ending == 'wav': check(f'{video} as {kind}: ready to grow past 4 GB', b'JUNK' in path.read_bytes()[:60], path.read_bytes()[:60])
    if kind == 'mp3' and quality in downloader.SOUNDS and not copied: check(f'{quality} kbps', inside['streams'][0]['bit_rate'] == quality + '000', inside['streams'][0]['bit_rate'])
row = run('mute', 'mp3', out=folder('kinds/one')); check('no sound: the song fails with a plain reason', row['state'] == 'failed' and 'no sound' in row['error'], row['error'])

# ---- a picture that an MP4 can't hold is converted, only for MP4
for video, sound in (('vp8', '+aac'), ('vp8mute', '')):
    row, path, inside = one(video, 'mp4')
    check(f'{video}: MP4 really is one that plays everywhere, whole, with the note inside', path and path.suffix == '.mp4' and inside['codecs'] == 'h264' + sound and inside['streams'][0]['pix_fmt'] == 'yuv420p' and plays(path) and abs(inside['seconds'] - 3) < .2 and inside['tags'].get('comment', '').startswith(f'MadeUp:{video}|'), (row, inside))
    row, path, inside = one(video, 'mkv'); check(f'{video}: MKV keeps it as it is', path and path.suffix == '.mkv' and inside['codecs'] == 'vp8' + ('+vorbis' if sound else '') and same_stream(path, MEDIA / 'small.webm', 'v'), (row, inside))
    row, path, inside = one(video, 'original'); check(f'{video}: so does the original', path and path.suffix == '.webm' and same_stream(path, MEDIA / 'small.webm', 'v'), (row, inside))
old = folder('kinds/one'); run('vp8', 'mp4', out=old); row = run('vp8', 'mp4', out=old); check('and it is recognised as already saved', row['existed'] and len(names(old)) == 1, (row, names(old)))

# ---- the app closes in the middle of repacking: no conversion may start that would outlive it
out = folder('kinds/closing'); q2 = downloader.DownloadQueue(); tries = []; usual = downloader.FFmpegVideoRemuxerPP.run
def ended(self, info): tries.append(1); q2.close(); raise downloader.FFmpegPostProcessorError('ended')
downloader.FFmpegVideoRemuxerPP.run = ended; q2.add([(SITE_ + 'one', False)], 'mp4', '1080', str(out), False)
while q2.busy(): time.sleep(.02)
downloader.FFmpegVideoRemuxerPP.run = usual; check('closing while a film is put into its MP4 starts no conversion, and the download stays for next time', len(tries) == 1 and len(names(out)) == 1, (tries, names(out)))
q2.clear_list(); end = time.time() + 10
while names(out) and time.time() < end: time.sleep(.05)
check('and it goes when the row is taken off the list', not names(out), names(out))

# ---- chapters, and how big the saved file is
CHAPTERS = [dict(start_time=0, title='Intro'), dict(start_time=1, end_time=2, title='A = b; #1 \\ "š" \n two'), dict(start_time=2, title='')]
def chapters(path): return [(float(c['start_time']), float(c['end_time']), c.get('tags', {}).get('title', '')) for c in json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_chapters', '-of', 'json', path], capture_output=True, encoding='utf-8').stdout)['chapters']]
runs = []; usual_run = downloader._run_files
def counted(self, *a, **k): runs.append(type(self).__name__); return usual_run(self, *a, **k)
downloader._run_files = counted
for video, kind, passes in (('both', 'mp4', ['FFmpegMerger']), ('both', 'mkv', ['FFmpegMerger']), ('both', 'original', ['FFmpegMerger']), ('mixed', 'original', ['FFmpegMerger']), ('one', 'mp4', None), ('one', 'mkv', None), ('one', 'original', None), ('mute', 'mp4', None), ('vp8', 'mp4', None), ('vp8', 'original', None)):
    VIDEOS[video + 'c'] = dict(VIDEOS[video], chapters=[dict(c) for c in CHAPTERS], duration=3); runs.clear()
    row, path, inside = one(video + 'c', kind); found = path and chapters(path)
    check(f'{video} as {kind}: all chapters are inside, with their names', path and [c[2] for c in found] == ['Intro', 'A = b; #1 \\ "š" two', '<Untitled Chapter 3>'] and [c[0] for c in found] == [0, 1, 2], (row, found))
    if not path: continue
    check(f'{video} as {kind}: note, sound and picture are still right', inside['tags'].get('comment', '').startswith(f'MadeUp:{video}c|') and plays(path) and abs(inside['seconds'] - 3) < .2 and len([s for s in inside['streams'] if s['codec_type'] in ('video', 'audio')]) == (1 if video == 'mute' else 2), (inside['tags'], inside['streams']))
    check(f'{video} as {kind}: only copied once', len(runs) == (2 if (video, kind) == ('vp8', 'mp4') else 1), runs)
    check(f'{video} as {kind}: the row knows its size', row['size'] == path.stat().st_size, (row['size'], path.stat().st_size))
    row = run(video + 'c', kind, out=path.parent); check('found again, with its size', row['existed'] and row['size'] == path.stat().st_size and len(names(path.parent)) == 1, row)
row, path, inside = one('bothc', 'mp3'); check('a song gets no chapters', path and not chapters(path) and row['size'] == path.stat().st_size, row)
for label, odd in (('only one', [dict(start_time=0, end_time=3, title='All')]), ('times that make no sense', [dict(start_time=2, end_time=1, title='x'), dict(start_time='a', end_time=3)]), ('none', [])):
    VIDEOS['odd'] = dict(VIDEOS['both'], chapters=odd, duration=3); row, path, inside = one('odd', 'mp4'); check(f'{label}: saved without chapters', row['state'] == 'done' and not chapters(path), (row, path and chapters(path)))
VIDEOS['odd'] = dict(VIDEOS['both'], chapters=[dict(start_time=n / 400, end_time=(n + 1) / 400, title='x' * 5000) for n in range(1200)], duration=3); row, path, inside = one('odd', 'mp4'); check('very many with very long names', row['state'] == 'done' and len(chapters(path)) == 1200 and plays(path), row)
downloader._run_files = usual_run; usual_merge = downloader.FFmpegMergerPP.run_ffmpeg_multiple_files; downloader.FFmpegMergerPP.run_ffmpeg_multiple_files = usual_run
row, path, inside = one('bothc', 'mp4'); check("if yt-dlp ever changes how it joins files, they still get in", len(chapters(path)) == 3 and inside['tags']['comment'] == 'MadeUp:bothc|360p', (row, chapters(path))); downloader.FFmpegMergerPP.run_ffmpeg_multiple_files = usual_merge
row = run('mute', 'mp3', out=folder('kinds/one')); check('nothing saved, no size', row['state'] == 'failed' and row['size'] == 0, row)

# ---- details and covers
import mutagen
def details(path):
    """Read by another program than FFmpeg: (title, artist, album, track, size of the picture)."""
    m = mutagen.File(path); t = {k.lower(): v for k, v in dict(m.tags or {}).items()}
    first = lambda *keys: next((str(t[k][0] if isinstance(t[k], list) else t[k]) for k in keys if k in t), None)
    if path.suffix == '.mp3': pic = [p.data for p in m.tags.getall('APIC')]
    elif path.suffix == '.m4a': pic = [bytes(p) for p in t.get('covr', [])]
    elif path.suffix == '.flac': pic = [p.data for p in m.pictures]
    else:
        import base64; from mutagen.flac import Picture
        pic = [Picture(base64.b64decode(p)).data for p in t.get('metadata_block_picture', [])]
    track = t['trkn'][0][0] if 'trkn' in t else first('trck', 'tracknumber')
    return first('tit2', '\xa9nam', 'title'), first('tpe1', '\xa9art', 'artist'), first('talb', '\xa9alb', 'album'), track and int(track), pic
def size(picture):
    if not picture: return None
    (TMP / 'pic.jpg').write_bytes(picture[0]); s = probe(TMP / 'pic.jpg')['streams'][0]; return s['codec_name'], s['width'], s['height']
for video, kind in (('both', 'mp3'), ('both', 'audio'), ('songs', 'audio'), ('songflac', 'audio')):  # MP3, and Opus, M4A and FLAC as they come
    row, path, inside = one(video, kind, '320', cover=True); label = f'{kind} from {video}'
    *said, picture = details(path)
    check(f'{label}: title, artist and album, and nothing else', said == ['Little Song', 'Žuti Čamac, Bo', 'First Album', None], said)
    check(f'{label}: square cover, nothing else left', size(picture) == ('mjpeg', 360, 360) and len(picture) == 1 and 'cover' not in row['tag'], (size(picture), row))
    check(f'{label}: note survives the cover', inside['tags'].get('comment', '').startswith(f'MadeUp:{video}|') or any(f'MadeUp:{video}|' in str(v) for v in mutagen.File(path).tags.values()), inside['tags'])
    check(f'{label}: with cover it still plays, and is found again', plays(path) and run(video, kind, '320', True, path.parent)['existed'] and len(names(path.parent)) == 1, names(path.parent))
row, path, inside = one('vorbis', 'audio', cover=True); check('ogg: cover', size(details(path)[4]) == ('mjpeg', 360, 360) and row['tag'] == 'OGG', row)
row, path, inside = one('film', 'mp3'); check("a song that only plays in a film isn't written into it, and nothing else is", details(path)[:4] == (None,) * 4, details(path)[:4])
Site.picture = 'gone.webp'
for kind, type_ in (('mp3', 'MP3 192'), ('m4a', 'M4A'), ('audio', 'Opus')): row, path, inside = one('both', kind, cover=True); check(f'{kind}: no picture on the site, song saved, row says so', row['state'] == 'done' and row['tag'] == f'{type_}, no cover', row)
row, path, inside = one('wav', 'audio', cover=True); check('an original that is a WAV: no picture, and nothing reported as missing', row['tag'] == 'WAV' and not inside['picture'], (row, inside))
Site.picture = 'wide.jpg'; row, path, inside = one('songs', 'audio', cover=True); check('jpg picture', size(details(path)[4]) == ('mjpeg', 360, 360)); Site.picture = 'wide.webp'
# what the site's own file already said stays in it, and a picture in it is replaced, not joined
from mutagen.id3 import APIC, ID3, TIT2, TPE1
import base64, shutil; from mutagen.flac import FLAC, Picture; from mutagen.oggopus import OggOpus; from mutagen.mp4 import MP4, MP4Cover
blue = MEDIA / 'blue.jpg'; ffmpeg(*lavfi('color=blue:s=50x50'), '-frames:v', 1, blue)
shutil.copy(MEDIA / 'song.mp3', MEDIA / 'own.mp3'); t = ID3(); [t.add(x) for x in (TIT2(encoding=3, text=['Own title']), TPE1(encoding=3, text=['Own artist']), APIC(mime='image/jpeg', type=3, desc='', data=blue.read_bytes()))]; t.save(MEDIA / 'own.mp3')
shutil.copy(MEDIA / 'aac.m4a', MEDIA / 'own.m4a'); t = MP4(MEDIA / 'own.m4a'); t['\xa9nam'], t['\xa9ART'], t['covr'] = 'Own title', 'Own artist', [MP4Cover(blue.read_bytes(), MP4Cover.FORMAT_JPEG)]; t.save()
pic = Picture(); pic.type, pic.mime, pic.data = 3, 'image/jpeg', blue.read_bytes()
shutil.copy(MEDIA / 'song.flac', MEDIA / 'own.flac'); t = FLAC(MEDIA / 'own.flac'); t['title'], t['artist'] = 'Own title', 'Own artist'; t.add_picture(pic); t.save()
ffmpeg('-i', MEDIA / 'opus.webm', '-c', 'copy', MEDIA / 'own.opus'); t = OggOpus(MEDIA / 'own.opus'); t['title'], t['artist'], t['metadata_block_picture'] = 'Own title', 'Own artist', base64.b64encode(pic.write()).decode(); t.save()
for ending, codec in (('mp3', 'mp3'), ('m4a', 'mp4a.40.2'), ('flac', 'flac'), ('opus', 'opus')):
    VIDEOS['own' + ending] = dict(title='Some upload', formats=[f('0', 'own.' + ending, acodec=codec)])
    for kind in {'mp3': ('mp3', 'audio'), 'm4a': ('m4a', 'audio')}.get(ending, ('audio',)):
        for cover in (False, True):
            row, path, inside = one('own' + ending, kind, '320', cover=cover)
            if not path: continue
            *said, picture = details(path)
            check(f"the site's own {ending} as {kind}{' with a cover' if cover else ''}: keeps its details, one picture", said[:3] == ['Own title', 'Own artist', None] and size(picture) == ('mjpeg', *((360, 360) if cover else (50, 50))) and len(picture) == 1 and 'cover' not in row['tag'] and plays(path), (said, size(picture), len(picture), row))
            check('and it is found again', run('own' + ending, kind, '320', cover, path.parent)['existed'] and len(names(path.parent)) == 1, names(path.parent))

# ---- is the video that song? Only then its details are written: (yes or no, title of the video, song, artists)
for song, title, track, artists in (
        (1, 'Band - Song X', 'Song X', 'Band'), (1, 'Band - Song X (Official Video)', 'Song X', 'Band'), (1, 'Band - Song X [Official Music Video] (4K)', 'Song X', 'Band'), (1, 'Song X (Lyrics)', 'Song X', 'Band'),
        (1, 'Song X', 'Song X', 'Band'), (1, 'Go', 'Go', 'Go'), (1, 'Go - Go', 'Go', 'Go'), (1, 'Live and Let Die', 'Live and Let Die', 'Wings'),  # "Artist - Topic": the title is just the song
        (1, 'Umbrella (feat. J)', 'Umbrella (feat. J)', 'R'), (1, 'R - Umbrella', 'Umbrella (feat. J)', 'R'), (1, 'R - Umbrella ft. J (Official Video)', 'Umbrella (feat. J)', 'R'), (1, 'R - Umbrella ft. J', 'Umbrella', 'R|J'), (1, 'R feat. J - Umbrella', 'Umbrella', 'R|J'),
        (1, 'R x J - Umbrella', 'Umbrella', 'R|J'), (1, 'R - Umbrella [Remix] (feat. J)', 'Umbrella (feat. J) [Remix]', 'R'), (1, 'R - Umbrella (feat. J) [Remix]', 'Umbrella (feat. J) [Remix]', 'R'), (1, 'Band - 6 Ft. Under', '6 Ft. Under', 'Band'),
        (1, 'Band - Song X (Dub Remix)', 'Song X (Dub Remix)', 'Band'), (1, 'Band - Song X (Live at Wembley)', 'Song X (Live at Wembley)', 'Band'), (1, 'Song X - Remastered 2011', 'Song X - Remastered 2011', 'Band'),
        (1, 'AC/DC - Thunderstruck (Official Video)', 'Thunderstruck', 'AC/DC'), (1, 'AC/DC - T.N.T.', 'T.N.T.', 'AC/DC'), (1, 'P!nk - So What', 'So What', 'P!nk'), (1, 'Ed - Don\u2019t (Official Video)', "Don't", 'Ed'), (1, "R - (I Can\u2019t) Go", "(I Can't) Go", 'R'), (1, 'Guns N\' Roses - Sweet Child O\' Mine', 'Sweet Child O\u2019 Mine', "Guns N\u2019 Roses"),
        (1, 'Žuti Čamac - Little Song (Official Video)', 'Little Song', 'Žuti Čamac|Bo'), (1, 'ŽUTI ČAMAC \u2013 LITTLE SONG', 'Little Song', 'Žuti Čamac'), (1, 'YOASOBI「夜に駆ける」 Official Music Video', '夜に駆ける', 'YOASOBI'), (1, '米津玄師  MV「Lemon」', 'Lemon', '米津玄師'),
        (1, 'IU(아이유) - 좋은 날 M/V', '좋은 날', 'IU(아이유)'), (1, 'Кино - Группа крови', 'Группа крови', 'Кино'), (1, 'عمرو دياب - تملي معاك', 'تملي معاك', 'عمرو دياب'), (1, 'Band - Ｓｏｎｇ Ｘ ᴴᴰ', 'Song X', 'Band'),
        (1, 'Band - Song X (Official Video) (4K Remaster)', 'Song X', 'Band'), (1, 'Band \u2013 Song X (Official Video Remastered)', 'Song X', 'Band'), (1, 'Band - Song X [Remastered in 4K]', 'Song X', 'Band'), (1, 'Band - Song X (Official Music Video) [4K UPGRADE]', 'Song X', 'Band'),  # a better copy is the same song
        (1, 'Band - Song X (Official Audio)', 'Song X (2004 Remaster)', 'Band'), (1, 'Band - Song X (Remastered 2011)', 'Song X', 'Band'), (1, 'B - Upgrade U', 'Upgrade U', 'B'), (0, 'Band - Song X (2004 Remaster) (Live)', 'Song X', 'Band'), (0, 'Restored car, 4K', 'Car', 'Band'), (0, 'Remastered', 'Song X', 'Band'),
        (0, 'My holiday film', 'Song X', 'Band'), (0, 'Summer in Rome', 'Summer', 'Band'), (0, 'We go to Rome', 'Go', 'Band'), (0, 'Rome', 'Rom', 'Band'), (0, '夏休みの動画', '夏', 'Band'),  # a film with a hit in it
        (0, 'Song X - piano cover', 'Song X', 'Band'), (0, 'Song X (Cover by Someone)', 'Song X', 'Band'), (0, 'Band - Song X (Karaoke)', 'Song X', 'Band'), (0, 'Reacting to Band - Song X', 'Song X', 'Band'), (0, 'Best of 2020: Song X, Song Y', 'Song X', 'Band'), (0, 'Band - Song X (sped up)', 'Song X', 'Band'),
        (0, 'Band - Song X (Live at Wembley)', 'Song X', 'Band'), (0, 'Live and Let Die (Live)', 'Live and Let Die', 'Wings'), (0, 'Band - Song X (Remix)', 'Song X', 'Band'), (0, 'Band - Song X', 'Song X (Dub Remix)', 'Band'), (0, 'Band - Song X', 'Song X (Live)', 'Band'), (0, 'R - Umbrella', 'Umbrella (feat. J) [Remix]', 'R'),
        (0, 'Band - Song X', 'Song', 'Band'), (0, 'Band - Song V', 'Song', 'Band'), (0, 'Band - Song 2', 'Song', 'Band'), (0, 'R - Umbrella ft. Somebody', 'Umbrella', 'R'), (0, '!!!', '???', 'Band'), (0, '', 'Song X', 'Band'), (0, None, 'Song X', 'Band')):
    got = downloader.song_details(dict(title=title, track=track, artists=artists.split('|'), album='A')); want = dict(title=track, artist=artists.replace('|', ', '), album='A') if song else {}
    check(f"{'that song' if song else 'not that song'}: {title} | {track}", got == want, got)
full = dict(title='Band - Song X', track='Song X', artists=['Band'], album='A')
for gone in ('track', 'artists', 'album'): check(f'no {gone}: no details, whatever the title says', downloader.song_details({k: v for k, v in full.items() if k != gone}) == {} == downloader.song_details({**full, gone: None}))
check('an older way of naming the artist', downloader.song_details(dict(title='Song X', track='Song X', artist='Band', album='A')) == dict(title='Song X', artist='Band', album='A'))

# ---- names and "already saved", all in one folder
title = 'Žuti Čamac - Little Song (Official Video)'; out = Path(folder('kinds/names'))
first = {kind: run('both', kind, out=out) for kind in VIDEO + AUDIO}
want = [f'{title} (0.00-0.15).gif'] + [f'{title}.{e}' for e in ('m4a', 'mkv', 'mp3', 'mp4', 'opus', 'wav', 'webm')]
check('one clean name per type', names(out) == want and not any(r['existed'] for r in first.values()), (names(out), first))
again = {kind: run('both', kind, out=out) for kind in VIDEO + AUDIO}
check('everything again: already saved, nothing added', all(r['existed'] and r['saved'] for r in again.values()) and names(out) == want, {k: r['existed'] for k, r in again.items()})
check('row says the type of the file that was there', [again[k]['tag'] for k in ('original', 'audio', 'mp3', 'm4a', 'wav')] == ['WebM 360p', 'Opus', 'MP3 192', 'M4A', 'WAV'], again)
for kind, quality, more in (('mp3', '320', ' (320 kbps).mp3'), ('mp4', '240', ' (240p).mp4'), ('original', '240', ' (240p).webm'), ('mkv', '240', ' (240p).mkv')):
    row = run('both', kind, quality, out=out); there = f'{title}{more}' in names(out)
    check(f'{kind} in another quality gets its own name', there and not row['existed'] and run('both', kind, quality, out=out)['existed'], (names(out), row))
only = Path(folder('kinds/names2')); run('both', 'mp3', '320', out=only); row = run('both', 'mp3', '192', out=only)
check('320 first, then 192', names(only) == [f'{title} (192 kbps).mp3', f'{title}.mp3'] and run('both', 'mp3', '192', out=only)['existed'] and run('both', 'mp3', '320', out=only)['existed'], names(only))
mp3s = Path(folder('kinds/names3')); run('mp3', 'mp3', '192', out=mp3s); check('an MP3 on the site is one file, whatever is asked', run('mp3', 'mp3', '320', out=mp3s)['existed'] and run('mp3', 'audio', out=mp3s)['existed'] and names(mp3s) == ['Just MP3.mp3'], names(mp3s))
made = Path(folder('kinds/names4')); run('both', 'mp3', out=made); row = run('both', 'audio', out=made); check('a converted MP3 is not the original', not row['existed'] and len(names(made)) == 2, names(made))
made = Path(folder('kinds/names5')); run('opus', 'm4a', out=made); row = run('opus', 'audio', out=made); check('nor is a converted M4A', not row['existed'] and names(made) == ['Just Opus.m4a', 'Just Opus.opus'], (row, names(made)))
# files from every earlier version: what is noted inside -> as which type and quality it counts
same = Path(folder('kinds/versions')); Site.titles = True
def counts(video, ending, note, kind, quality=''):
    [p.unlink() for p in same.iterdir()]; name = VIDEOS[video]['title']
    ffmpeg('-i', {'mp3': MEDIA / 'song.mp3', 'm4a': MEDIA / 'aac.m4a', 'opus': MEDIA / 'opus.webm', 'wav': MEDIA / 'song.wav', 'mp4': MEDIA / 'h360.mp4', 'mkv': MEDIA / 'h360.mp4', 'webm': MEDIA / 'v360.webm'}[ending], '-c', 'copy', '-metadata', f'comment=MadeUp:{video}|{note}', same / f'{name}.{ending}')
    return run(video, kind, quality, out=same)['existed']
for video, ending, note, yes, no in (
        ('both', 'mp3', '', ['mp3 192', 'mp3 '], ['mp3 320', 'mp3 128', 'audio ', 'm4a ']), ('both', 'mp3', '192 kbps', ['mp3 192'], ['mp3 256']), ('both', 'mp3', '320 kbps', ['mp3 320'], ['mp3 192', 'audio ']),
        ('mp3', 'mp3', '', ['mp3 192', 'mp3 320', 'audio '], ['m4a ']), ('mp3', 'mp3', 'original', ['mp3 192', 'mp3 320', 'audio '], ['wav ']), ('mp3', 'mp3', 'source', ['mp3 192', 'mp3 128', 'audio '], []),
        ('both', 'opus', 'original', ['audio '], ['mp3 192']), ('both', 'opus', 'source', ['audio '], ['m4a ']), ('old', 'm4a', 'original', ['audio ', 'm4a '], ['mp3 192']), ('old', 'm4a', 'source', ['audio ', 'm4a '], []), ('old', 'm4a', '', ['audio ', 'm4a '], []),
        ('both', 'm4a', '', ['m4a '], ['audio ']), ('both', 'wav', '', ['wav '], ['audio ']), ('wav', 'wav', 'original', ['wav ', 'audio '], []), ('wav', 'wav', 'source', ['wav ', 'audio '], []),
        ('both', 'mp4', '360p', ['mp4 1080', 'mp4 360'], ['mp4 240', 'original 1080', 'mkv 1080']), ('both', 'webm', '360p', ['original 1080'], ['original 240', 'mp4 1080']), ('both', 'mkv', '360p', ['mkv 1080'], ['original 1080']), ('old', 'mp4', '360p', ['mp4 1080', 'original 1080'], ['mkv 1080'])):
    got = {k: counts(video, ending, note, *k.split(' ')) for k in yes + no}
    check(f'{video}, a {ending} noted "{note}": counts as {", ".join(yes)}', got == {**dict.fromkeys(yes, True), **dict.fromkeys(no, False)}, got)
# very old files have the video's code in the name, and nothing inside: MP4 with its quality, and MP3
for kind, quality, name, yes in (('mp4', '1080', ' 360p.mp4', True), ('mp3', '192', '.mp3', True), ('mp3', '320', '.mp3', False), ('m4a', '', '.m4a', False), ('mkv', '1080', ' 360p.mkv', False)):
    out = Path(folder('kinds/oldest')); (out / f'{title} [both]{name}').write_text('old'); row = run('both', kind, quality, out=out)
    check(f'a very old {name}, asked as {kind} {quality}: {"already saved" if yes else "not the same"}', row['existed'] == yes and row['state'] == 'done' and len(names(out)) == 2 - yes, (row, names(out)))
# the same title for two different videos
twin = Path(folder('kinds/twins')); VIDEOS['twin'] = dict(VIDEOS['both'])
for kind in VIDEO + AUDIO: run('both', kind, out=twin)
rows = {kind: run('twin', kind, out=twin) for kind in VIDEO + AUDIO}
check('another video with the same title is numbered in every type', names(twin) == sorted(want + [' (2).'.join(w.rsplit('.', 1)) for w in want]), names(twin))
# more than 99 files with one title (Instagram calls every video "Video by <name>")
many = Path(folder('kinds/many')); mine = {f'{title}{n}.mp4' for n in [''] + [f' ({n})' for n in range(2, 100)]}
for name in mine: (many / name).write_text('mine')
usual_read = downloader.Stamp.read; downloader.Stamp.read = lambda self, path: (None, None) if os.path.basename(path) in mine else usual_read(self, path)  # 99 times ffprobe would take long
row = run('both', 'mp4', out=many); check('the 100th file with the same title is saved too', row['state'] == 'done' and f'{title} (100).mp4' in names(many) and len(names(many)) == 100, (row, len(names(many))))
check('and is found again', run('both', 'mp4', out=many)['existed'] and len(names(many)) == 100 and not [n for n in names(many) if 'temp' in n], len(names(many))); downloader.Stamp.read = usual_read
# a title of nothing but dots (TikTok has many) is named by the video's code
VIDEOS['dots'] = dict(VIDEOS['both'], title='...'); dots = Path(folder('kinds/dots')); first = [run('dots', kind, out=dots)['state'] for kind in ('mp4', 'mp3', 'audio')]
check('a title of only dots: named by its code', first == ['done'] * 3 and names(dots) == ['dots.mp3', 'dots.mp4', 'dots.opus'], (first, names(dots)))
check('and found again in every type', all(run('dots', kind, out=dots)['existed'] for kind in ('mp4', 'mp3', 'audio')) and len(names(dots)) == 3, names(dots))
# ... and that code comes from the site: it must not be able to lead out of the folder
deep = Path(folder('kinds/deep')); inner = deep / 'a' / 'Music'; inner.mkdir(parents=True)
for n, (name, code) in enumerate((('...', '..\\out'), ('   ', '..\\..\\out2'), ('.', str(deep / 'anywhere')), ('. .', 'a/b'), ('...', 'CON'))):
    VIDEOS[f'path{n}'] = dict(VIDEOS['both'], title=name, id=code); [run(f'path{n}', kind, out=inner) for kind in ('mp4', 'mp3')]
outside = sorted(str(p.relative_to(deep)) for p in deep.rglob('*') if p.is_file() and p.parent != inner)
check('a video code that is a path stays a name inside the folder', not outside and len(names(inner)) == 10 and not [n for n in names(inner) if 'temp' in n], (outside, names(inner)))
# a direct link: the site says nothing about what is inside
direct = Path(folder('kinds/direct')); link = f'http://127.0.0.1:{Site.port}/'
for file, kind, name in (('full.mp4', 'audio', 'full.m4a'), ('full.webm', 'audio', 'full.opus'), ('song.mp3', 'audio', 'song.mp3'), ('song.flac', 'audio', 'song.flac'), ('full.mp4', 'original', 'full.mp4'), ('full.webm', 'original', 'full.webm')):
    row = run(link + file, kind, out=direct); check(f'direct link {file} as {kind}: {name}, and found again', name in names(direct) and row['state'] == 'done' and run(link + file, kind, out=direct)['existed'], (names(direct), row))
# playlist folders
lists = Path(folder('kinds/lists')); url = f'http://127.0.0.1:{Site.port}/list/n2'
for kind, quality, cover in [(k, '1080', True) for k in VIDEO + AUDIO] + [('mp3', '320', False), ('original', '720', True), ('audio', '', False)]:
    q.stop_all(); q.clear_list(); q.add([(url, True)], kind, quality, str(lists), cover)
    while q.busy(): time.sleep(.02)
    rows = q.snapshot()['items']; check(f'playlist as {kind} {quality}', len(rows) == 2 and all(r['state'] == 'done' for r in rows), rows)
check('playlist folders', names(lists) == sorted(['Made-up list ' + n for n in ('mp4', 'mkv', 'original', 'gif (0.00-0.15)', 'mp3', 'm4a', 'wav', 'original audio', 'mp3 320 - no cover', 'original 720p', 'original audio - no cover')]), names(lists))
check('numbered names in them, no pieces left', names(lists / 'Made-up list original') == ['01 - Playlist song 1.webm', '02 - Playlist song 2.webm'] and names(lists / 'Made-up list mp3 320 - no cover') == ['01 - Playlist song 1.mp3', '02 - Playlist song 2.mp3'], names(lists / 'Made-up list original'))
# 2.12 called them "source": a list that began in such a folder goes on in it
old = Path(folder('kinds/lists212')); (old / 'Made-up list source').mkdir(); (old / 'Made-up list source audio').mkdir(); (old / 'Made-up list original audio').mkdir()
for kind in ('original', 'audio'):
    q.clear_list(); q.add([(url, True)], kind, '1080', str(old), True)
    while q.busy(): time.sleep(.02)
check('a list from 2.12 goes on in its own folder', [len(names(old / f'Made-up list {n}')) for n in ('source', 'source audio', 'original audio')] == [2, 0, 2] and len(names(old)) == 3, [(d, names(old / d)) for d in names(old)])
check('no working files anywhere', not [p for p in OUT.rglob('*') if '.temp' in p.name], [p.name for p in OUT.rglob('*') if '.temp' in p.name])
VIDEOS['dolby'] = dict(title='Dolby too', formats=[dict(f('328', 'dolby.m4a', acodec='ec-3'), audio_channels=6), dict(AAC, audio_channels=2), OPUS]); Site.requests.clear(); r = run('dolby', 'm4a')
check('M4A: the ready AAC, not the Dolby sound that is called M4A too', r['state'] == 'done' and [p for _, p in Site.requests] == ['/aac.m4a'], (r, Site.requests))
print(sum(ok), 'of', len(ok), 'passed')
