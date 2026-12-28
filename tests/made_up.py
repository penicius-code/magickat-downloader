"""A made-up video site for the engine tests: YouTube-like lists of streams, but every file is a small test clip on this Mac."""
from common import *
import http.server, json, re, threading, time, urllib.parse
import yt_dlp
from yt_dlp.extractor.common import InfoExtractor
from yt_dlp.networking.exceptions import HTTPError
from yt_dlp.utils import ExtractorError

MEDIA = Path(folder('made_up_' + Path(sys.argv[0]).stem))  # one each, so tests can run side by side
def lavfi(*what): return [x for w in what for x in ('-f', 'lavfi', '-i', w)]
def make_media():
    """240p and 360p as separate streams (H.264 and VP9; AAC and Opus), and some files in one piece."""
    quick = ('-threads', 2, '-pix_fmt', 'yuv420p', '-g', 25)
    for h in (240, 360):
        picture = lavfi(f'testsrc=s={h * 16 // 9 // 2 * 2}x{h}:d=3:r=25')
        ffmpeg(*picture, *quick, '-c:v', 'libx264', '-preset', 'ultrafast', MEDIA / f'h{h}.mp4')
        ffmpeg(*picture, *quick, '-c:v', 'libvpx-vp9', '-deadline', 'realtime', '-cpu-used', 8, '-b:v', '200k', MEDIA / f'v{h}.webm')
    sound = lavfi('sine=440:d=3:r=48000')
    ffmpeg(*sound, '-c:a', 'aac', '-b:a', '128k', MEDIA / 'aac.m4a'); ffmpeg(*sound, '-c:a', 'libopus', '-b:a', '96k', MEDIA / 'opus.webm')
    ffmpeg(*sound, '-ac', 2, '-c:a', 'vorbis', '-strict', 'experimental', MEDIA / 'vorbis.webm')
    for kind in ('mp3', 'flac', 'wav'): ffmpeg(*sound, MEDIA / f'song.{kind}')
    ffmpeg('-i', MEDIA / 'h240.mp4', '-i', MEDIA / 'aac.m4a', '-c', 'copy', MEDIA / 'full.mp4')
    ffmpeg('-i', MEDIA / 'v240.webm', '-i', MEDIA / 'opus.webm', '-c', 'copy', MEDIA / 'full.webm')
    ffmpeg(*lavfi('testsrc=s=321x241:d=3:r=25'), '-i', MEDIA / 'vorbis.webm', *quick, '-c:v', 'libvpx', '-deadline', 'realtime', '-cpu-used', 8, '-c:a', 'copy', MEDIA / 'small.webm')
    ffmpeg('-i', MEDIA / 'small.webm', '-an', '-c', 'copy', MEDIA / 'silent.webm')
    from PIL import Image; Image.new('RGB', (640, 360), 'red').save(MEDIA / 'wide.webp')  # Homebrew's FFmpeg can read WebP, but not write it
    ffmpeg(*lavfi('color=red:s=640x360'), '-frames:v', 1, MEDIA / 'wide.jpg')

def f(id, file, vcodec='none', acodec='none', height=None, **more):
    size = dict(height=height, width=height * 16 // 9 // 2 * 2, format_note=f'{height}p') if height else {}
    return dict(format_id=id, file=file, ext=file.rpartition('.')[2], vcodec=vcodec, acodec=acodec, tbr=(height or 100), **size, **more)
AVC = [f('133', 'h240.mp4', 'avc1.4d400d', height=240), f('134', 'h360.mp4', 'avc1.4d401e', height=360)]
VP9 = [f('242', 'v240.webm', 'vp09.00.21.08', height=240), f('243', 'v360.webm', 'vp09.00.21.08', height=360)]
AAC, OPUS = f('140', 'aac.m4a', acodec='mp4a.40.2', container='m4a_dash'), f('251', 'opus.webm', acodec='opus')
SONG = dict(track='Little Song', artists=['Žuti Čamac', 'Bo'], album='First Album', track_number=4)
VIDEOS = {  # id -> what the site knows
    'both':  dict(title='Žuti Čamac - Little Song (Official Video)', formats=AVC + VP9 + [AAC, OPUS], **SONG),
    'old':   dict(title='Only MP4 here', formats=AVC + [AAC]),
    'mixed': dict(title='H264 and Opus', formats=AVC + [OPUS]),
    'one':   dict(title='In one piece', formats=[f('18', 'full.mp4', 'avc1.42001E', 'mp4a.40.2', 240)]),
    'mute':  dict(title='No sound at all', formats=AVC),
    'opus':  dict(title='Just Opus', formats=[OPUS]),
    'vorbis': dict(title='Just Vorbis', formats=[f('171', 'vorbis.webm', acodec='vorbis')]),
    'mp3':   dict(title='Just MP3', formats=[f('0', 'song.mp3', acodec='mp3')]),
    'flac':  dict(title='Just FLAC', formats=[f('0', 'song.flac', acodec='flac')]),
    'wav':   dict(title='Just WAV', formats=[f('0', 'song.wav', acodec='pcm_s16le')]),
    'songs': dict(title='Žuti Čamac - Little Song (Official Video)', formats=[AAC], **SONG),
    'songflac': dict(title='Žuti Čamac - Little Song (Official Video)', formats=[f('0', 'song.flac', acodec='flac')], **SONG),
    'vp8':   dict(title='Small old clip', formats=[f('0', 'small.webm', 'vp8', 'vorbis', 241)]),
    'vp8mute': dict(title='Small silent clip', formats=[f('0', 'silent.webm', 'vp8', height=241)]),
    'film':  dict(title='My holiday film', formats=[AAC, OPUS] + AVC, **SONG),
}
for n in range(1, 10): VIDEOS[f'p{n}'] = dict(title=f'Playlist song {n}', formats=AVC + VP9 + [AAC, OPUS])
class Site:
    """What the tests can look at and change."""
    port = 0
    looks = []          # every lookup: (time, id)
    requests = []       # every file that was asked for: (time, path)
    slow = {}           # id -> seconds that a lookup takes
    broken = {}         # id -> errors that the next lookups give, one after the other
    old = 0             # links from the first so many lookups are refused, like links that ran out
    cookie = False      # files need the cookie that the lookup got
    drip = 0            # seconds between the pieces of a file
    cut = False         # the connection breaks off in the middle of a file
    refuse = []         # paths that fail once with an error of the server
    picture = 'wide.webp'
    titles = True       # a playlist names its videos
class MadeUpIE(InfoExtractor):
    _VALID_URL = r'https?://127\.0\.0\.1:\d+/(?P<kind>watch|list|set)/(?P<id>\w+)'
    def _real_extract(self, url):
        kind, video = self._match_valid_url(url).groups()
        base = f'http://127.0.0.1:{Site.port}'
        if kind == 'list':
            return self.playlist_result([self.url_result(f'{base}/watch/p{n}', video_title=f'Playlist song {n}' if Site.titles else None) for n in range(1, int(video[1:]) + 1)], video, 'Made-up list')
        Site.looks.append((time.time(), video)); number = len(Site.looks)
        if kind == 'set':  # several videos in one post, without links of their own
            return self.playlist_result([self._known(f'p{n}', number) for n in range(1, int(video[1:]) + 1)], video, 'One post')
        time.sleep(Site.slow.get(video, 0))
        if Site.broken.get(video): raise ExtractorError(Site.broken[video].pop(0), expected=True)
        self._set_cookie('127.0.0.1', 'pass', 'yes')
        return self._known(video, number)
    def _known(self, video, number):
        known, base = VIDEOS[video], f'http://127.0.0.1:{Site.port}'
        return dict(known, id=known.get('id', video), thumbnail=f'{base}/{Site.picture}', automatic_captions={'en': [{'url': 'x' * 1000, 'ext': 'vtt'}] * 100},
                    formats=[dict({k: v for k, v in x.items() if k != 'file'}, url=f'{base}/{x["file"]}?look={number}') for x in known['formats']])
class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        path, _, query = self.path.partition('?'); Site.requests.append((time.time(), path))
        look = re.search(r'look=(\d+)', query)
        if look and int(look[1]) <= Site.old: return self.send_error(403)
        if look and Site.cookie and 'pass=yes' not in (self.headers.get('Cookie') or ''): return self.send_error(403)
        if path in Site.refuse: Site.refuse.remove(path); return self.send_error(503)
        if Site.cut: return self.wfile.close()
        if not Site.drip or not look: return super().do_GET()
        data = (MEDIA / path[1:]).read_bytes(); step = max(len(data) // 20, 1)
        self.send_response(200); self.send_header('Content-Length', str(len(data))); self.end_headers()
        try:
            for i in range(0, len(data), step):
                if Site.cut: return
                self.wfile.write(data[i:i + step]); self.wfile.flush(); time.sleep(Site.drip)
        except OSError: pass
def start(port):
    Site.port = port; make_media()
    s = http.server.ThreadingHTTPServer(('127.0.0.1', port), lambda *a: Handler(*a, directory=str(MEDIA))); s.handle_error = lambda *a: None
    threading.Thread(target=s.serve_forever, daemon=True).start()
    usual = yt_dlp.YoutubeDL.add_default_info_extractors
    def ours_first(self): self.add_info_extractor(MadeUpIE()); usual(self)
    yt_dlp.YoutubeDL.add_default_info_extractors = ours_first
    return f'http://127.0.0.1:{port}/watch/'

def probe(path):
    got = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_format', '-show_streams', '-of', 'json', path], capture_output=True, encoding='utf-8').stdout)
    tags = {k.lower(): v for part in (*got['streams'], got['format']) for k, v in (part.get('tags') or {}).items()}
    real = [s for s in got['streams'] if not s['disposition']['attached_pic']]
    return dict(type=got['format']['format_name'], codecs='+'.join(s['codec_name'] for s in real), tags=tags,
                height=next((s['height'] for s in real if s['codec_type'] == 'video'), None), seconds=float(got['format'].get('duration', 0)),
                picture=next(((s['codec_name'], s['width'], s['height']) for s in got['streams'] if s['disposition']['attached_pic']), None), streams=real)
def same_stream(one, two, what):
    """True if the picture ("v") or sound ("a") of two files is the very same data, so nothing was converted."""
    def sums(path): return subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-map', f'0:{what}:0', '-c', 'copy', '-f', 'streamhash', '-hash', 'md5', '-'], capture_output=True, text=True).stdout.strip().split('\n')[-1].replace('=', ' ').split(' ')[-1]  # the last word, in the old layout and in that of FFmpeg 9
    first = sums(str(one)); return bool(first) and first == sums(str(two))
def plays(path): return not subprocess.run(['ffmpeg', '-v', 'error', '-xerror', '-i', path, '-map', '0', '-f', 'null', '-'], capture_output=True).stderr.strip()
