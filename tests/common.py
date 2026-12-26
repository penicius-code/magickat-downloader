"""Where everything is, for all tests. Import this first."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
sys.dont_write_bytecode = True
os.environ['no_proxy'] = os.environ['NO_PROXY'] = '127.0.0.1,localhost'
HERE = Path(__file__).resolve().parent
APP = HERE.parent
TMP = Path(tempfile.gettempdir()) / 'magickat-tests'
SITE = TMP / 'site'
SHOTS = TMP / 'pictures'
PAGE = (APP / 'ui.html').as_uri()
sys.path[:0] = [str(HERE), str(APP)]
SHOTS.mkdir(parents=True, exist_ok=True)

def folder(name):
    """A new, empty folder."""
    path = TMP / name; shutil.rmtree(path, ignore_errors=True); path.mkdir(parents=True); return str(path)

def ffmpeg(*args): subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, args)], check=True)

def browser(p):
    for name in ('google-chrome', 'chromium', 'chromium-browser'):
        if shutil.which(name): return p.chromium.launch(executable_path=shutil.which(name))
    if sys.platform == 'darwin' and os.path.exists('/Applications/Google Chrome.app'): return p.chromium.launch(channel='chrome')
    return p.chromium.launch()

def press(page, button):
    """Clicks one of the page's own window buttons. They are hidden, but window.py clicks #close like this and the top bar uses #full."""
    page.evaluate("button => document.querySelector(button).click()", button)

def make_site():
    """The made-up website: test patterns and beeps, made here so that no videos sit in the repository."""
    shutil.rmtree(SITE, ignore_errors=True); shutil.copytree(HERE / 'site', SITE); (SITE / 'dash').mkdir()
    def clip(path, size, seconds, *more):
        ffmpeg('-f', 'lavfi', '-i', f'testsrc=s={size}:d={seconds}:r=25', '-f', 'lavfi', '-i', f'sine=d={seconds}', '-pix_fmt', 'yuv420p', *more, path)
    clip(SITE / 'clip.mp4', '320x240', 3)
    for name in ('one', 'two', 'three'): shutil.copy(SITE / 'clip.mp4', SITE / f'{name}.mp4')
    clip(SITE / 'big.mp4', '640x480', 30, '-b:v', '400k', '-minrate', '400k', '-maxrate', '400k', '-bufsize', '400k', '-x264-params', 'nal-hrd=cbr')
    heights = (144, 240, 360, 480, 720, 1080, 1440, 2160)
    streams = [x for i, h in enumerate(heights) for x in ('-map', '0:v', f'-filter:v:{i}', f'scale={round(h * 16 / 9 / 2) * 2}:{h}', f'-b:v:{i}', f'{h * 8}k')]
    ffmpeg('-f', 'lavfi', '-i', 'testsrc2=s=1280x720:d=2:r=30,noise=alls=40:allf=t', '-f', 'lavfi', '-i', 'sine=d=2', *streams, '-map', '1:a', '-c:v', 'libx264',
           '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-f', 'dash', '-adaptation_sets', 'id=0,streams=v id=1,streams=a', SITE / 'dash' / 'movie.mpd')
