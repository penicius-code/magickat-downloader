"""Saves files safely: settings.json, queue.json and history.json. Standard library only.

In the original this file also undoes failed updates. Only these two are needed here.
"""
import os
import time

TEMPORARY = ".updating"


def patiently(action, *args):
    """Cloud drives and antivirus programs hold on to files for a moment, so try for a few seconds."""
    for attempt in range(15):
        try:
            return action(*args)
        except PermissionError:
            if attempt == 14:
                raise
            time.sleep(0.3)


def write(target, data):
    """The target is always the whole old file or the whole new one, even after a power cut."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + TEMPORARY)
    with open(temporary, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    patiently(os.replace, temporary, target)
