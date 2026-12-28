from common import *
import os, sys, time, shutil, subprocess, glob
import server, downloader, yt_dlp
server.start(str(SITE), 8767)
OUT=folder('quality')
q = downloader.DownloadQueue(); url='http://127.0.0.1:8767/dash/movie.mpd'; ok=[]
def check(label, cond, extra=''):
    ok.append(cond); print(('PASS ' if cond else 'FAIL ')+label, extra)
def run(quality, link=url, kind='mp4'):
    q.stop_all(); q.clear_list()
    q.add([(link, False)], kind, quality, OUT)
    while q.busy(): time.sleep(.1)
    return q.snapshot()['items'][-1]
def height(path):
    return int(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=height','-of','csv=p=0',path]).split()[0])
for quality in downloader.QUALITIES:
    want = 2160 if quality=='best' else int(quality)
    row = run(quality)
    path = f'{OUT}/movie.mp4' if quality=='best' else f'{OUT}/movie.mp4' if want==2160 else f'{OUT}/movie ({want}p).mp4'
    check(f'{quality:>4}: saved {want}p, row says so', row['state']=='done' and os.path.exists(path) and height(path)==want and row['tag']==f'MP4 {want}p', (row['state'], row['tag'], row['error']))
    check(f'{quality:>4}: has sound', os.path.exists(path) and b'audio' in subprocess.check_output(['ffprobe','-v','error','-show_entries','stream=codec_type','-of','csv=p=0',path]))
row = run('2160'); check('asking again says already saved', row['existed'], row)
check('no leftover pieces', not glob.glob(f'{OUT}/*.f*') and not glob.glob(f'{OUT}/*.part'), os.listdir(OUT))
row = run('2160', 'http://127.0.0.1:8767/clip.mp4'); check('4K asked, size unknown: saves it, claims nothing', row['state']=='done' and row['tag']=='MP4', row['tag'])
row = run('2160', 'http://127.0.0.1:8767/clip.mp4', 'mp3'); check('MP3 unaffected', row['state']=='done' and os.path.exists(f'{OUT}/clip.mp3'), os.listdir(OUT))

# YouTube-shaped format list: which video and audio does each setting pick?
def v(i, h, codec, note=None, tbr=1000, w=None):
    return dict(format_id=i, url='https://x/'+i, ext='mp4' if codec.startswith(('avc','av01')) else 'webm', vcodec=codec, acodec='none',
                height=h, width=w or h*16//9, tbr=tbr, format_note=note or f'{h}p60', protocol='https')
formats = [dict(format_id='140', url='https://x/140', ext='m4a', vcodec='none', acodec='mp4a.40.2', tbr=130, protocol='https'),
           dict(format_id='251', url='https://x/251', ext='webm', vcodec='none', acodec='opus', tbr=140, protocol='https'),
           v('136',720,'avc1.4d401f'), v('299',1080,'avc1.64002a',tbr=4000), v('303',1080,'vp9',tbr=2700),
           v('616',1080,'vp9', note='1080p Premium', tbr=9000), v('308',1440,'vp9',tbr=9000), v('400',1440,'av01.0.12M.08',tbr=8000),
           v('315',2160,'vp9',tbr=18000), v('401',2160,'av01.0.13M.08',tbr=16000)]
def pick(quality, fmts):
    opts = dict(downloader.QUIET, format=downloader.video_format(quality),
                format_sort=['res' if quality=='best' else f'res:{quality}', 'vcodec:h264', 'acodec:aac'], simulate=True)
    with yt_dlp.YoutubeDL(opts) as y:
        r = y.process_ie_result({'id':'x','title':'t','extractor':'t','extractor_key':'T','webpage_url':'https://x','formats':[dict(f) for f in fmts]}, download=False)
    return r['format_id'], downloader.quality_label(r)
for quality, expect in (('best',('315+140','2160p60')), ('2160',('315+140','2160p60')), ('1440',('308+140','1440p60')), ('1080',('299+140','1080p60')), ('720',('136+140','720p60'))):
    got = pick(quality, formats); check(f'YouTube-like {quality}: {expect[0]}', got==expect, got)
no_h264 = [f for f in formats if f['format_id']!='299']
got = pick('1080', no_h264); check('Premium never picked, even without H.264', got==('303+140','1080p60'), got)
wide = [formats[0], v('a',800,'avc1',note='1080p',w=1920), v('b',534,'avc1',note='720p',w=1280)]
got = pick('720', wide); check('widescreen film: label follows YouTube', got==('b+140','720p'), got)
# widescreen trailer: the "1440p" picture is only 1072 pixels tall
trailer = [formats[0], v('t720',536,'avc1',note='720p',w=1280), v('t1080',804,'avc1',note='1080p',w=1920),
           v('t1440',1072,'vp9',note='1440p',w=2560), v('t2160',1608,'vp9',note='2160p',w=3840)]
for quality, expect in (('1080','t1080+140'), ('1440','t1440+140'), ('720','t720+140'), ('best','t2160+140'), ('144','t720+140')):
    got = pick(quality, trailer); check(f'trailer {quality}: {expect}', got[0]==expect, got)
# the other types on the same YouTube-like list: which streams, and which container do they end up in?
def pick_type(kind, quality, fmts=formats):
    """The app's own options, taken from a real queue that stops just before it would download."""
    seen = {}
    class Stop(yt_dlp.YoutubeDL):
        def process_info(self, info): seen.update(id=info['format_id'], ext=info['ext']); raise ValueError('enough')
        def extract_info(self, url, **k): return dict(id='x', title='t', extractor='t', extractor_key='T', webpage_url='https://x', formats=[dict(f) for f in fmts])
        def download(self, urls): self.process_ie_result(self.extract_info(urls[0]), download=True)
    usual, yt_dlp.YoutubeDL = yt_dlp.YoutubeDL, Stop
    try: run(quality, 'https://x/' + kind + quality, kind)
    finally: yt_dlp.YoutubeDL = usual
    return seen.get('id'), seen.get('ext')
for kind, quality, want in (('original','1080',('303+251','webm')), ('original','1440',('400+251','webm')), ('original','best',('401+251','webm')), ('mkv','1080',('303+251','mkv')), ('mkv','best',('401+251','mkv')),
        ('mp4','1080',('299+140','mp4')), ('mp4','best',('315+140','mp4')), ('mp3','192',('251','webm')), ('wav','',('251','webm')), ('m4a','',('140','m4a')), ('audio','',('251','webm'))):
    got = pick_type(kind, quality); check(f'YouTube-like, {kind} {quality}: {want[0]} in {want[1]}', got == want, got)
only_mp4 = [f for f in formats if f['ext'] in ('mp4', 'm4a') and f['format_id'] not in ('400', '401')]
for kind, want in (('original', ('299+140', 'mp4')), ('mkv', ('299+140', 'mkv')), ('audio', ('140', 'm4a')), ('m4a', ('140', 'm4a')), ('mp3', ('140', 'm4a'))):
    got = pick_type(kind, '1080', only_mp4); check(f'a site with MP4 only, {kind}: {want[0]} in {want[1]}', got == want, got)
no_m4a = [f for f in formats if f['format_id'] != '140']
got = pick_type('m4a', '', no_m4a); check('no M4A on the site: made from the best sound', got == ('251', 'webm'), got)
print(sum(ok), 'of', len(ok), 'passed')
