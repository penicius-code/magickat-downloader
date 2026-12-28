<p align="center">
  <img src="Docs/screenshot.png" width="520" alt="The Magickat Downloader window on a Mac: one song is done and a video is downloading">
</p>

# Magickat Downloader for Mac

A small Mac app that saves videos as MP4 or MKV, or just the sound as MP3, M4A or WAV. Paste a link, press Enter, done. It can save just a part of a video, or turn a few seconds into a GIF. It has a history with a few achievements, a download queue, playlists, album covers and a pile of early-2000s themes.

This is a Mac-only fork of [Magickat Downloader by FiZi117](https://github.com/FiZi117/magickat-downloader), who made the app, its look and the cat. **On Windows? Use the original.** Please report Mac problems here and not there.

It uses [yt-dlp](https://github.com/yt-dlp/yt-dlp) for the downloading and FFmpeg for the converting.

Only download videos you made yourself or have permission to save. YouTube's terms generally don't allow downloading without permission.

## Install or update

You need macOS 12 or newer and an internet connection. Both ways do the same, and both also update the app if you already have it. Close the app first. Your settings, history and downloads are kept.

**With Terminal.** Paste this and press Enter:

```bash
D="$(mktemp -d)" && curl -fsSL https://github.com/penicius-code/magickat-downloader/archive/refs/heads/main.tar.gz | tar -xz -C "$D" && bash "$D"/*/setup.command
```

**Without Terminal:**

1. Click **Code > Download ZIP** and unzip the folder.
2. Double-click `setup.command`. macOS will probably refuse, because the file comes from the internet. If you trust it, go to **System Settings > Privacy & Security** and click **Open Anyway**.

If it asks to install [Homebrew](https://brew.sh), type Y. Python, FFmpeg and Deno come from there. Then open **Magickat Downloader** from Applications.

## When to update

The app never updates itself. Click the version number in the app to come back to this page, and update when:

- there is a newer version here, or
- downloads stop working. Websites change often, and setup also gets the newest yt-dlp.

`READ ME FIRST.txt`, in the `Docs` folder, explains what setup installs and how everything works.

## Remove

Close the app. In Finder, choose **Go > Go to Folder**, paste `~/Library/Application Support/MagickatDownloader/app` and double-click `uninstall.command` there. Your downloads are kept.

## Releasing a new version

1. Change the files and add an entry for the new version at the top of `Docs/Patch notes.txt`. The first two numbers are those of the original version, and a third one is for changes that are only in this fork: 1.0, 1.0.1, 1.0.2, 1.1. (`release.py` also writes a second number that is 2 higher, only for comparing, because the test versions before 1.0 went up to 2.11.)
2. Run `python3 tests/run.py`. It needs FFmpeg and Chrome, and must end with "ALL GOOD". Leave the Mac alone while `mac_window` runs.
3. Run `python3 release.py 1.1` with the new version number. It checks the files and writes `manifest.json`.
4. Commit and push to `main`.
