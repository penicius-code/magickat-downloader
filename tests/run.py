"""Runs every test:  python tests/run.py          (or only some:  python tests/run.py cover quality)

Needs FFmpeg and Google Chrome (or Chromium), on a Mac. The Python packages are installed
into a temporary folder. Ends with "ALL GOOD" and exit code 0 only if everything passed.
"""
import os, re, subprocess, sys, time, venv
from common import APP, HERE, TMP, make_site
ALL = ('shapes', 'names', 'same_title', 'start', 'themes', 'messages', 'cover', 'quality', 'filetypes', 'sounds', 'choices', 'cancel', 'kinds', 'trim', 'rows', 'lookups', 'remember', 'past', 'window_ui', 'real_window', 'review_window', 'mac_window')
home = TMP / 'venv'; python = home / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
print('Getting ready...', flush=True)
if not python.exists(): venv.create(home, with_pip=True)
subprocess.run([python, '-m', 'pip', 'install', '-q', '-U', '-r', APP / 'requirements.txt', 'playwright', 'pillow'], check=True)
make_site()
failed = []
for name in sys.argv[1:] or ALL:
    began = time.time()
    try:
        r = subprocess.run([python, HERE / f'{name}.py'], cwd=TMP, capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL, env={**os.environ, 'PYTHONUNBUFFERED': '1'})
        out, code = r.stdout + r.stderr, r.returncode
    except subprocess.TimeoutExpired as e: out, code = f'{e.stdout or ""}\ntook too long', 1
    score = re.findall(r'^(\d+) of (\d+) passed$', out, re.M)
    good = code == 0 and len(score) == 1 and score[0][0] == score[0][1] != '0'
    print(f"{'ok    ' if good else 'FAILED'} {name:11} {' of '.join(score[0]) if score else 'no result'}  ({time.time() - began:.0f} s)", flush=True)
    if not good:
        failed.append(name); lines = [l for l in out.splitlines() if not l.startswith('PASS')]; print('    ' + '\n    '.join(lines[-25:]), flush=True)
print('NOT GOOD: ' + ', '.join(failed) if failed else 'ALL GOOD'); sys.exit(bool(failed))
