from common import *
import os, sys, time, shutil, subprocess, glob, json
import server, downloader, window as app
server.start(str(SITE), 8769)
B='http://127.0.0.1:8769'; OUT=folder('cover'); ok=[]
def check(label, cond, extra=''): ok.append(cond); print(('PASS ' if cond else 'FAIL ')+label, '' if cond else extra)
def fresh():
    q.stop_all(); q.clear_list(); shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
def run(link, cover=True, kind='mp3'):
    q.add([(link, False)], kind, '1080', OUT, cover)
    while q.busy(): time.sleep(.1)
    return q.snapshot()['items']
def files(): return sorted(os.path.relpath(f, OUT) for f in glob.glob(OUT+'/**/*', recursive=True) if os.path.isfile(f))
def picture(mp3):
    """(width, height, its colours) of the picture in a song, or None."""
    size=subprocess.run(['ffprobe','-v','error','-select_streams','v','-show_entries','stream=width,height','-of','csv=p=0',mp3],capture_output=True,text=True).stdout.strip()
    if not size: return None
    return (*map(int,size.split(',')[:2]), subprocess.run(['ffmpeg','-v','error','-i',mp3,'-an','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True).stdout)
def red_square(im):
    if not im or im[:2]!=(720,720): return False
    at=lambda x,y: im[2][(y*720+x)*3:][:3]
    return all(at(*p)[0]>200 and at(*p)[2]<80 for p in [(5,5),(714,5),(5,714),(714,714),(360,360)])
def audio_ok(mp3):
    return subprocess.run(['ffmpeg','-v','error','-i',mp3,'-map','0:a','-f','null','-'], capture_output=True).returncode==0
q = downloader.DownloadQueue()
for name in ('webp','jpg','tall'):
    fresh(); rows=run(f'{B}/c_{name}.html'); f=files()
    check(f'{name}: one MP3, nothing else left', len(f)==1 and f[0].endswith('.mp3') and 'temp' not in f[0], (f, rows[-1]['error']))
    if f: check(f'{name}: square middle of the picture is the cover', red_square(picture(os.path.join(OUT,f[0]))) and audio_ok(os.path.join(OUT,f[0])))
    check(f'{name}: row says MP3', rows[-1]['state']=='done' and rows[-1]['tag']=='MP3 192', rows[-1])
for name, link in (('broken picture','c_broken.html'), ('missing picture','c_gone.html'), ('site with no picture','clip.mp4')):
    fresh(); rows=run(f'{B}/{link}'); f=files()
    check(f'{name}: song still saved, nothing else left', rows[-1]['state']=='done' and len(f)==1 and f[0].endswith('.mp3') and audio_ok(os.path.join(OUT,f[0])), (f, rows[-1]))
    check(f'{name}: row says no cover', rows[-1]['tag']=='MP3 192, no cover', rows[-1]['tag'])
fresh(); rows=run(f'{B}/c_jpg.html', cover=False); f=files()
check('switch off: plain MP3, no picture saved anywhere', len(f)==1 and picture(os.path.join(OUT,f[0])) is None and rows[-1]['tag']=='MP3 192', f)
fresh(); rows=run(f'{B}/c_jpg.html', kind='mp4'); f=files()
check('MP4 ignores the switch', len(f)==1 and f[0].endswith('.mp4'), f)
fresh(); run(f'{B}/c_jpg.html'); rows=run(f'{B}/c_jpg.html')
check('asking again says already saved', rows[-1]['existed'] and len(files())==1, (rows[-1], files()))
fresh(); rows=run(f'{B}/covers.rss'); f=files()
check('playlist: every song gets its cover', len(f)==2 and all(x.startswith(os.path.join('Covers mp3','0')) and red_square(picture(os.path.join(OUT,x))) for x in f), (f, rows))
fresh(); q.add([(f'{B}/c_slowcover.html', False)], 'mp3', '1080', OUT, True)
end=time.time()+40
while time.time()<end and not glob.glob(OUT+'/*.part'): time.sleep(.05)
time.sleep(1); during=files(); q.stop_all(); time.sleep(3)
check('cancel removes the song pieces and the picture', any(x.endswith('.jpg') for x in during) and files()==[], (during, files()))
app.SETTINGS = app.Path(TMP/'cover_settings.json'); app.SETTINGS.write_text('{"theme": "nightamp"}')
a = app.Api()
check('switch is on by default', a.get_cover() is True)
a.set_cover(False); check('switch is remembered, theme kept', a.get_cover() is False and a.get_theme()=='nightamp', app.SETTINGS.read_text())
a.set_theme('xp'); check('changing theme keeps the switch', a.get_cover() is False and a.get_theme()=='xp')
app.SETTINGS.unlink()
page = (APP/'ui.html').read_text(encoding='utf-8')
check('first start: Blue Glass Deck, and the page agrees', a.get_theme()=='deck' and 'href="themes/deck.css"' in page and 'showTheme("deck");' in page, a.get_theme())
print(sum(ok), 'of', len(ok), 'passed')
