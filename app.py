"""Starts Magickat Downloader. The window is window.py, the queue is downloader.py, and mac.py talks to macOS."""
import os
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # keeps a __pycache__ folder out of the app folder

import mac

HERE = Path(__file__).resolve().parent


def tell(text):
    """A plain Mac alert, for when there is no window of our own to say it in."""
    subprocess.run(["osascript", "-e", "on run words", "-e", "activate", "-e",
                    'display alert "Magickat Downloader" message (item 1 of words)', "-e", "end run", text],
                   capture_output=True, stdin=subprocess.DEVNULL)


def repair():
    """Downloads the Python packages again if some are gone."""
    tell("Some parts of the app are missing. Click OK to download them again.\n"
         "It takes a minute or two, then the app opens by itself.")
    command = [sys.executable, "-m", "pip", "install", "--force-reinstall", "-r", str(HERE / "requirements.txt")]
    return subprocess.run(command, capture_output=True, stdin=subprocess.DEVNULL).returncode == 0


def main():
    try:
        import window
        window.main()
    except Exception as error:
        if isinstance(error, ImportError) and "--repaired" not in sys.argv and repair():
            mac.launch(HERE, "--repaired")
        else:
            tell("Magickat Downloader couldn't start. Check your internet, then run setup.command "
                 f"in {HERE}. It won't touch your downloads.\n\n({error})")


if __name__ == "__main__":
    main()
    os._exit(0)  # the closed window can leave a thread waiting forever, and with it a dead app in the Dock
