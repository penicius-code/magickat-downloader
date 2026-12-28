"""Starting the app, repairing it, and release.py."""
from common import *
import json, stat, time, types
import app, mac, window
ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra)

# app.py, with a window that works, crashes, or misses a package
def run(crash=None, repaired=True, args=()):
    said, opened = [], []
    def main():
        if crash: raise crash
    fake, real = types.ModuleType('window'), sys.modules['window']; fake.main = main
    keep = app.tell, app.repair, mac.launch, sys.argv
    app.tell, app.repair, mac.launch, sys.argv = said.append, (lambda: repaired), (lambda *a: opened.append(a)), ['app.py', *args]
    sys.modules['window'] = fake
    try: app.main()
    finally: sys.modules['window'] = real; app.tell, app.repair, mac.launch, sys.argv = keep
    return said, opened
check('a normal start says nothing', run() == ([], []))
check('missing packages are repaired, then it opens again', run(ImportError('x')) == ([], [(app.HERE, '--repaired')]))
said, opened = run(ImportError('x'), args=['--repaired']); check('but only once', not opened and 'setup.command' in said[0], said)
said, opened = run(ImportError('x'), repaired=False); check('a failed repair points to setup.command', not opened and str(APP) in said[0], said)
said, opened = run(RuntimeError('odd')); check('any other crash too', not opened and 'odd' in said[0], said)

# opening it again goes through the launcher of the .app
home = Path(folder('start')); launcher = home / 'launcher'; seen = home / 'seen.txt'
launcher.write_text(f'#!/bin/bash\necho "$@" > "{seen}"\n'); launcher.chmod(0o755); os.environ['MAGICKAT_LAUNCHER'] = str(launcher)
mac.launch(home, '--repaired'); end = time.time() + 10
while not (seen.exists() and seen.read_text()) and time.time() < end: time.sleep(.1)
check('opens again through the launcher', seen.exists() and seen.read_text() == '--repaired\n'); del os.environ['MAGICKAT_LAUNCHER']

# version number
have = json.loads((APP / 'manifest.json').read_text()); check('shows its version', window.version() == have['shown'] != '')
real, window.HERE = window.HERE, home; check('no list of files: no version, no crash', window.version() == '')
(home / 'manifest.json').write_text('[]'); check('damaged list too', window.version() == ''); window.HERE = real

# release.py, on a copy
copy = Path(folder('release')) / 'app'; shutil.copytree(APP, copy, ignore=shutil.ignore_patterns('.git', '__pycache__', 'settings.json'))
def release(*args): r = subprocess.run([sys.executable, 'release.py', *args], cwd=copy, capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
check('the list fits the files', release('--check')[0] == 0, release('--check'))
listed = json.loads((copy / 'manifest.json').read_text())['files']
check('nothing for Windows or updating is left', not [n for n in listed if n.endswith(('.bat', '.ico')) or n in ('taskbar.py', 'updater.py', 'shortcut.py')], listed.keys())
def spoil(name, change, want):
    path = copy / name; old, mode = path.read_bytes(), stat.S_IMODE(path.stat().st_mode); change(path); code, text = release(); check(f'refuses: {want}', code and want in text, text); path.write_bytes(old); path.chmod(mode)
def more(extra): return lambda path: path.write_bytes(path.read_bytes() + extra)
spoil('ui.html', more(b'\n<<<<<<< HEAD\n'), "a merge isn't finished"); spoil('window.py', more(b'\ndef ('), 'window.py'); spoil('setup.command', more(b'\r\n'), 'Mac line endings')
spoil('setup.command', lambda path: path.chmod(0o644), 'chmod +x'); spoil('mac.py', more(b'# /Us' + b'ers/someone\n'), 'private information'); spoil('README.md', more(b'\n>>>>>>> x\n'), "a merge isn't finished"); spoil('manifest.json', more(b'>>>>>>> x'), "can't be read"); spoil('README.md', more(b'me' + b'@example.com'), 'private information')
check('refuses an older version', release('0.9')[0]); check('1.0 counts as newer than the 2.11.1 before it', have['version'].startswith('3.') if have['shown'].startswith('1.') else True, have['version']); check('refuses a version without notes', 'no entry' in release('99.1')[1]); check('refuses nonsense', release('abc')[0] and release('--what')[0])
more(b'\n')(copy / 'ui.html'); check('--check notices a change, and changes nothing', release('--check')[0] and release('--check')[0]); check('a new list fixes that', release()[0] == release('--check')[0] == 0)
print(sum(ok), 'of', len(ok), 'passed')
