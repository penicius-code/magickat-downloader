from common import *
import os, sys, time
import downloader, yt_dlp
from yt_dlp.utils import PagedList, OnDemandPagedList

def vid(i): return {"_type": "url", "ie_key": "Youtube", "url": f"https://www.youtube.com/watch?v=id{i}", "title": f"Video {i}"}
PAGES = {
  "https://www.youtube.com/watch?v=id1&list=PL": {"_type": "url", "url": "https://www.youtube.com/watch?v=id1", "ie_key": "Youtube"},
  "https://www.youtube.com/watch?v=id1": {"id": "id1", "title": "The one video"},
  "https://www.youtube.com/playlist?list=PL": {"_type": "playlist", "title": "Mix: %TEMP% / best?", "entries": (vid(i) for i in (1, 2, 3))},
  "https://www.youtube.com/@channel": {"_type": "playlist", "title": "Channel", "entries": [
        {"_type": "playlist", "title": "Videos", "entries": [vid(1), vid(2)]}, {"_type": "playlist", "title": "Shorts", "entries": [vid(3)]}]},
  "https://www.youtube.com/@tabs": {"_type": "playlist", "title": "Tabs", "entries": [
        {"_type": "url", "ie_key": "YoutubeTab", "url": "https://www.youtube.com/playlist?list=SUB", "title": "Sub"}]},
  "https://www.youtube.com/playlist?list=SUB": {"_type": "playlist", "title": "Sub", "entries": [vid(7), vid(8)]},
  "https://x.test/paged": {"_type": "playlist", "title": "Paged", "entries": OnDemandPagedList(lambda n: [vid(n*10+i) for i in range(10)] if n < 3 else [], 10)},
  "https://x.test/huge": {"_type": "playlist", "title": "Huge", "entries": (vid(i) for i in range(10**6))},
  "https://x.test/empty": {"_type": "playlist", "title": "Empty", "entries": []},
}
class Fake:
    cookiejar = []
    def __init__(self, opts): self.opts = opts
    def __enter__(self): return self
    def __exit__(self, *a): pass
    def extract_info(self, url, download=False, process=False, ie_key=None): return PAGES[url]
yt_dlp.YoutubeDL = Fake
q = downloader.DownloadQueue.__new__(downloader.DownloadQueue)   # reader only, no workers
import threading, itertools
q._batch = 0
q._items, q._ids, q._changed, q._notice = [], itertools.count(1), threading.Condition(), {"id": 0, "text": "", "sticky": False}
def read(url, whole=False):
    q._items = []
    q.add([(url, whole)], "mp4", "1080", "/out")
    try:
        while any(i.state == "reading" for i in q._items):
            q._read(next(i for i in q._items if i.state == "reading"))
    except Exception as e:
        return "error: " + str(e)
    return q._items

ok = []
MIX = "Mix %TEMP% best mp4" if os.path.expandvars("%TEMP%") == "%TEMP%" else "Mix TEMP best mp4"  # Windows would swap it for a real folder
def check(label, got, want): ok.append(got == want); print('PASS' if ok[-1] else 'FAIL', label, '' if ok[-1] else got)
r = read("https://www.youtube.com/watch?v=id1&list=PL"); check("video inside playlist", [(i.name, i.state) for i in r], [("The one video", "waiting")])
r = read("https://www.youtube.com/playlist?list=PL"); check("playlist", [(i.prefix + i.name, i.folder) for i in r], [(f"0{n} - Video {n}", os.path.join("/out", MIX)) for n in (1, 2, 3)])
r = read("https://www.youtube.com/@channel"); check("channel with tabs", [i.name for i in r], ["Video 1", "Video 2", "Video 3"])
r = read("https://www.youtube.com/@tabs"); check("playlist inside a playlist", [(i.prefix + i.name, i.folder) for i in r], [(f"0{n} - Video {n + 6}", os.path.join("/out", "Tabs mp4", "Sub")) for n in (1, 2)])
r = read("https://x.test/paged"); check("long list in pages", (len(r), r[-1].prefix + r[-1].name), (30, "30 - Video 29"))
r = read("https://x.test/huge"); check("endless list stops at 500", (len(r), r[0].prefix, r[-1].prefix, "first 500" in q._notice["text"]), (500, "001 - ", "500 - ", True))
check("empty playlist", read("https://x.test/empty"), "error: That playlist is empty.")
print(sum(ok), "of", len(ok), "passed")
