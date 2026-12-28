"""Prepares a new version for GitHub.

  python3 release.py 1.1      makes this folder version 1.1
  python3 release.py          makes the list again without changing the version
  python3 release.py --check  only looks whether the list still fits the files

It writes manifest.json, which setup.command works from. Never edit that by hand.
"""
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
MANIFEST = HERE / "manifest.json"
APP_FILES = ("*.py", "*.html", "*.svg", "*.icns", "*.command", "requirements.txt", "themes/*.css", "Docs/*.txt")
NOT_APP = {"release.py", "README.md", ".gitignore", ".gitattributes", "manifest.json", "settings.json", "queue.json", "history.json"}
NEEDED = ("app.py", "downloader.py", "history.py", "mac.py", "recovery.py", "window.py", "ui.html", "logo.icns", "requirements.txt",
          "setup.command", "uninstall.command")
PLAIN = r"[A-Za-z0-9_]([A-Za-z0-9 ._()-]*[A-Za-z0-9_()-])?"  # setup.command skips any other file name
PRIVATE = re.compile(rb"(?i)[a-z]:[\\/]+users[\\/]+\w|/home/\w|/Users/\w|gh[pousr]_\w{20}|github_pat_\w"
                     rb"|[\w.+-]+@[\w-]+\.[a-z]{2,}")


UNFINISHED = re.compile(rb"(?m)^(<<<<<<<|>>>>>>>) ")  # what git leaves behind in a merge


def number(version):
    """"2.10" as something that can be compared, so that it is newer than "2.9"."""
    if not re.fullmatch(r"\d{1,4}(\.\d{1,4}){1,3}", version):
        sys.exit("Give a version, like: python3 release.py 1.1")
    parts = [int(part) for part in version.split(".")]
    return parts + [0] * (4 - len(parts))


def compared(version):
    """The number setup.command compares: 1.0 is 3.0 there. The test versions of the original went up to 2.11 before
    it started again at 1.0, and an installed 2.11.1 would otherwise count as newer than 1.0."""
    number(version)
    first, rest = version.split(".", 1)
    return f"{int(first) + 2}.{rest}"


def app_files():
    found = {p.relative_to(HERE).as_posix(): p for pattern in APP_FILES for p in HERE.glob(pattern)}
    return {name: found[name] for name in sorted(found) if name not in NOT_APP}


def extras():
    names = ["README.md", ".gitignore", ".gitattributes"]
    return [HERE / n for n in names] + [p for p in HERE.glob("tests/**/*") if p.suffix in (".py", ".html", ".rss")]


def problems(files, version):
    for name, path in files.items():
        data = path.read_bytes()
        if not all(re.fullmatch(PLAIN, part) for part in name.split("/")):
            yield f"{name}: setup.command doesn't accept this file name"
        if name.endswith(".py"):
            try:
                compile(data, name, "exec")
            except (SyntaxError, ValueError) as error:
                yield f"{name}: {error}"
        if name.endswith(".command"):
            if b"\r" in data:
                yield f"{name}: needs Mac line endings (LF)"
            if not os.access(path, os.X_OK):
                yield f"{name}: a Mac can't open it yet. Run this once: chmod +x {name}"
        if not name.endswith(".icns"):
            if UNFINISHED.search(data):
                yield f"{name}: a merge isn't finished in here"
            if leak := PRIVATE.search(data):
                yield f"{name}: looks like private information: {leak[0].decode(errors='replace')}"
    for path in extras():  # not in the app, but just as public
        if UNFINISHED.search(path.read_bytes()):
            yield f"{path.relative_to(HERE)}: a merge isn't finished in here"
        if leak := PRIVATE.search(path.read_bytes()):
            yield f"{path.relative_to(HERE)}: looks like private information: {leak[0].decode(errors='replace')}"
    notes = files.get("Docs/Patch notes.txt")
    if not notes or not re.search(rf"(?m)^{re.escape(version)} - ", notes.read_text(encoding="utf-8")):
        yield f"Patch notes.txt has no entry for {version}"
    for needed in NEEDED:
        if needed not in files:
            yield f"{needed} is missing"


def main(version, only_check):
    try:
        old = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except FileNotFoundError:
        old = {"version": "", "files": {}}
    except ValueError:
        sys.exit("manifest.json can't be read. After a merge, take either one whole: git checkout --theirs manifest.json")
    shown = old.get("shown", old["version"])
    version = version or shown
    if number(compared(version)) < number(old["version"] or "0.0"):
        sys.exit(f"{version} is older than {shown}. setup.command never goes back to an older version.")
    files = app_files()
    wrong = list(problems(files, version))
    if wrong:
        sys.exit("Not ready yet:\n- " + "\n- ".join(wrong))

    entries, before = {}, old["files"]
    for name, path in files.items():
        data = path.read_bytes()
        entries[name] = {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}
    if only_check:
        sys.exit(None if entries == before else "The files changed. Run: python3 release.py")
    MANIFEST.write_bytes((json.dumps({"version": compared(version), "shown": version, "files": entries}, indent=1) + "\n").encode())

    print(f"Version {version}, {len(files)} files.")
    for title, names in (("New", files.keys() - before.keys()), ("Removed", before.keys() - files.keys()),
                         ("Changed", {n for n in files if n in before and entries[n] != before[n]})):
        if names:
            print(f"{title}: {', '.join(sorted(names))}")


if __name__ == "__main__":
    arguments = sys.argv[1:]
    if len(arguments) > 1 or (arguments and arguments[0].startswith("-") and arguments != ["--check"]):
        sys.exit(__doc__)
    main("" if arguments in ([], ["--check"]) else arguments[0], arguments == ["--check"])
