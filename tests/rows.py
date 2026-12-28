"""The list itself: remembering rows, taking them back from a damaged file, start all, the revision number, and plain messages."""
from made_up import *
import copy, os, sys, time
import downloader
from downloader import DownloadQueue, explain
SITE_ = start(8783); OUT = Path(folder('rows')); ok = []
def check(label, cond, extra=''): ok.append(bool(cond)); print(('PASS ' if cond else 'FAIL ') + label, '' if cond else extra)
def until(what, most=60):
    end = time.time() + most
    while time.time() < end:
        if what(): return True
        time.sleep(.01)
    return False
def rows(q): return q.snapshot()['items']

# ---- remembering
Site.drip = .8; q = DownloadQueue(); gone = f'http://127.0.0.1:{Site.port}/none.mp4'; url = f'http://127.0.0.1:{Site.port}/list/n3'
q.add([(url, True)], 'mp3', '320', str(OUT), True); until(lambda: len(rows(q)) == 3); q.add([(SITE_ + 'both', False)], 'mkv', '720', str(OUT)); q.add([(gone, False)], 'audio', '', str(OUT), True)
until(lambda: rows(q)[0]['state'] == 'downloading' and rows(q)[4]['state'] == 'failed', 30)
saved = json.loads(json.dumps(q.save_rows())); q.stop_all(); Site.drip = 0
check('all unfinished and failed rows are remembered', len(saved) == 5 and [r['kind'] for r in saved] == ['mp3'] * 3 + ['mkv', 'audio'], saved)
until(lambda: q._saving is None); new = DownloadQueue(); new.load_rows(saved); time.sleep(.5); back = rows(new)
check('they come back stopped, and nothing starts by itself', [r['state'] for r in back] == ['stopped'] * 5 and not [p for p in OUT.rglob('*') if p.is_file()], back)
check('with their names and types', [r['name'] for r in back][:4] == ['Playlist song 1', 'Playlist song 2', 'Playlist song 3', 'Žuti Čamac - Little Song (Official Video)'] and [r['tag'] for r in back] == ['MP3 320'] * 3 + ['MKV 720p', 'Original'], back)
check('saving them again gives the same', new.save_rows() == saved, new.save_rows())
new.start_all(); until(lambda: not new.busy()); r = rows(new)
check('start all: they land in the same folder with the same numbers', [x['state'] for x in r] == ['done'] * 4 + ['failed'] and sorted(p.name for p in (OUT / 'Made-up list mp3 320').iterdir()) == [f'0{n} - Playlist song {n}.mp3' for n in (1, 2, 3)], r)
check('finished rows are not remembered', [x['url'] for x in new.save_rows()] == [gone], new.save_rows())
new.start_all(); check('start all takes failed rows too', rows(new)[4]['state'] in ('reading', 'waiting', 'downloading', 'failed') and new.snapshot()['items'][0]['state'] == 'done'); until(lambda: not new.busy())
new.start_all(); new.stop_all(); check('start all, then stop all', rows(new)[4]['state'] == 'stopped', rows(new))

# ---- a damaged or edited file
good = saved[3]; q = DownloadQueue()
def takes(change):
    """What is left of a good row after one change: the row, or None if it was refused."""
    row = copy.deepcopy(good); row.update(change); q.clear_list(); q.load_rows([row]); left = q.save_rows(); return left[0] if left else None
check('a good row', takes({}) == good, takes({}))
for bad in (None, 7, 'x', {}, {'url': 'http://x.y/'}, [None, 1, 'x', [], {}, [good]], {'items': [good]}):
    q.clear_list(); q.load_rows(bad); check(f'not rows at all: {str(bad)[:30]}', q.save_rows() == [], q.save_rows())
for change in ({'url': 'file:///C:/Windows/win.ini'}, {'url': 'javascript:alert(1)'}, {'url': 'C:/x.exe'}, {'url': None}, {'url': ['http://x.y/']}, {'url': 'http://'}, {'url': 'http://x.y/' + 'a' * 5000},
               {'url': 'http://x.y/a b'}, {'url': 'http://x.y/\n'}, {'url': 'https:///x'}, {'kind': 'exe'}, {'kind': 'MP4'}, {'kind': 'source'}, {'kind': 'opus'}, {'kind': {}}, {'kind': None}, {'kind': ['mp4']}, {'folder': ''}, {'folder': 'Music'}, {'folder': '../x'}, {'folder': 5}, {'folder': str(OUT) + '\x00'}, {'folder': str(OUT) + 'x' * 500}):
    check(f'refused: {str(change)[:45]}', takes(change) is None, takes(change))
for change, want in (({'quality': '9999'}, {'quality': '1080'}), ({'quality': None}, {'quality': '1080'}), ({'kind': 'mp3', 'quality': '1080'}, {'quality': '192'}), ({'kind': 'audio'}, {'quality': ''}), ({'kind': 'm4a', 'quality': '320'}, {'quality': ''}), ({'kind': 'wav', 'cover': True}, {'quality': '', 'cover': False}), ({'kind': 'm4a', 'cover': True}, {'cover': True}), ({'kind': 'mp3', 'quality': '320'}, {'quality': '320'}),
                     ({'kind': 'original'}, {'kind': 'original', 'quality': '720'}), ({'kind': 'video'}, {'kind': 'original', 'quality': '720'}), ({'kind': 'webm', 'quality': 'best'}, {'kind': 'original', 'quality': 'best'}), ({'whole': 'yes'}, {'whole': False}), ({'read': 1}, {'read': False}),
                     ({'prefix': '../../'}, {'prefix': ''}), ({'prefix': '%(id)s'}, {'prefix': ''}), ({'prefix': '007 - '}, {'prefix': '007 - '}), ({'depth': 99}, {'depth': 0}), ({'depth': True}, {'depth': 0}), ({'cover': True}, {'cover': False}),
                     ({'kind': 'audio', 'cover': True}, {'cover': True}), ({'name': None}, {'name': good['url']}), ({'name': 'x' * 2000}, {'name': good['url']}), ({'name': '👩\u200d🎤 日本\xa0Ž'}, {'name': '👩\u200d🎤 日本\xa0Ž'}), ({'name': '\ud800'}, {'name': good['url']}), ({'pieces': [str(OUT / 'a [x].temp-video'), 'C:/Windows/a.temp-audio', str(OUT / 'sub' / 'a.temp-audio'), str(OUT / 'song.mp3'), str(OUT / 'a.temp-audio.mp3'), 5, None]}, {'pieces': [str(OUT / 'a [x].temp-video')]}), ({'pieces': 'x'}, {'pieces': []}), ({'state': 'downloading', 'path': 'C:/x.exe', 'evil': 1}, {})):
    got = takes(change) or {}; check(f'put right: {str(change)[:45]!a}', all(got.get(k) == v for k, v in want.items()) and set(got) == set(good), got)
q.clear_list(); q.load_rows([good] * 6000); check('not endlessly many', len(q.save_rows()) == downloader.MAX_ROWS, len(q.save_rows()))
began = time.perf_counter(); q.snapshot(); print('     snapshot of', downloader.MAX_ROWS, 'rows:', round((time.perf_counter() - began) * 1000, 1), 'ms'); q.clear_list()

# ---- a list from 2.12 with its own names for the types, and a wrong one in between
q.load_rows([{**good, 'kind': k, 'quality': n} for k, n in (('video', '1080'), ('webm', '720'), ('exe', ''), ('mp3', '320'), ('audio', ''), ('mkv', 'best'))])
check('a list from 2.12: every row is there, and the wrong one goes without a word', [r['tag'] for r in rows(q)] == ['Original 1080p', 'Original 720p', 'MP3 320', 'Original', 'MKV best'] and not q.snapshot()['notice']['text'], (rows(q), q.snapshot()['notice']))
everything = [(k, n) for k in downloader.VIDEO if k != 'gif' for n in downloader.QUALITIES] + [('mp3', n) for n in downloader.SOUNDS] + [(k, '') for k in ('gif', 'm4a', 'wav', 'audio')]
q.clear_list(); q.load_rows([{**good, 'kind': k, 'quality': n} for k, n in everything]); kept = q.save_rows(); new = DownloadQueue(); new.load_rows(json.loads(json.dumps(kept)))
check('every type and quality comes back as it was', [(r['kind'], r['quality']) for r in kept] == everything and new.save_rows() == kept, kept); q.clear_list()
folder('rows/odd'); q.add([(gone, False)] , 'mp3', '1080', str(OUT / 'odd')); q.add([(gone, False)], 'mp4', '', str(OUT / 'odd')); q.add([(gone, False)], 'm4a', '320', str(OUT / 'odd'), True); q.add([(gone, False)], 'wav', None, str(OUT / 'odd'), True)
check('a wrong or empty quality is the usual one, and a WAV never asks for a cover', [(i.quality, i.cover) for i in q._items] == [('192', False), ('1080', False), ('', True), ('', False)], [(i.quality, i.cover) for i in q._items]); q.stop_all(); q.clear_list()

# ---- a worker never ends, and no row gets stuck, whatever breaks
class Odd(BaseException): pass
def breaks(name, error, where=downloader, times=1):
    """The next calls of one function go wrong in a way that nobody thought of."""
    usual, left = getattr(where, name), [times]
    def broken(*a, **k):
        if left[0]: left[0] -= 1; raise error
        return usual(*a, **k)
    setattr(where, name, broken); return lambda: setattr(where, name, usual)
for label, name, error, where in (('looking up', 'look_up', Odd(), downloader), ('looking up, without a word', 'look_up', KeyError(), downloader), ('explaining', 'explain', RuntimeError('x'), downloader), ('cleaning up', 'remove_leftovers', OSError('x'), downloader),
        ('asking FFmpeg for its version', 'get_versions', PermissionError('x'), downloader.FFmpegPostProcessor), ('saving', '_download', Odd(), DownloadQueue), ('naming', 'video_of', Odd(), downloader), ('counting blocks', '_mind_blocks', ValueError('x'), DownloadQueue), ('naming a site', 'site_of', ValueError('x'), downloader)):
    q = DownloadQueue(); out = folder('rows/broken'); right = breaks(name, error, where)
    q.add([(gone if name in ('explain', '_mind_blocks', 'site_of') else SITE_ + 'both', False)], 'mp3', '192', out); ended = until(lambda: not q.busy(), 30); first = rows(q)[0]; right()
    q.retry(first['id']); until(lambda: not q.busy(), 30); q.add([(SITE_ + 'old', False)], 'mp3', '192', out); after = until(lambda: not q.busy(), 30); r = rows(q)
    check(f'something unknown goes wrong while {label}: the row ends, and the next one works', ended and after and r[1]['state'] == 'done' and (first['state'] == 'done' or first['error']), (first, r))
for name in ('look_up', 'explain'):  # and if it stays broken, a link isn't read for ever
    q = DownloadQueue(); right = breaks(name, Odd(), times=10 ** 6); q.add([(gone, False)], 'mp3', '192', str(OUT)); check(f'{name} stays broken: the row fails and says something', until(lambda: not q.busy(), 10) and rows(q)[0]['error'] == downloader.UNKNOWN, rows(q)); q.clear_list(); right()
q = DownloadQueue(); q.add([('http://[x/', False)], 'mp3', '192', str(OUT)); until(lambda: not q.busy()); q.add([(SITE_ + 'old', False)], 'mp3', '192', str(OUT)); until(lambda: not q.busy()); check('a link that is no link', [r['state'] for r in rows(q)] == ['failed', 'done'], rows(q))

# ---- revision
q = DownloadQueue(); a = q.snapshot(); b = q.snapshot(); check('nothing changed: same number', a == b)
q.say('Hello'); c = q.snapshot(); check('a message changes it', c['revision'] > b['revision'])
Site.drip = .03; q.add([(SITE_ + 'old', False)], 'mp4', '1080', str(OUT)); seen = [q.snapshot()]
while q.busy(): seen.append(q.snapshot()); time.sleep(.002)
seen.append(q.snapshot()); Site.drip = 0; bare = lambda s: {k: v for k, v in s.items() if k != 'revision'}
check('it grows exactly when something changed', len({s['revision'] for s in seen}) > 5 and all((x['revision'] == y['revision']) == (bare(x) == bare(y)) and x['revision'] <= y['revision'] for x, y in zip(seen, seen[1:])), [s['revision'] for s in seen][:50])
steps = [s['items'][0]['percent'] for s in seen]; check('the percentage never runs backwards', steps == sorted(steps) and steps[-1] == 100, steps)

# ---- the order can be changed while it runs
q = DownloadQueue(); out = folder("rows/order"); Site.drip = .1; done_ = []; usual_finish = q._finish
def note_(item, state, error=''): done_.append(item.url[-2:]); usual_finish(item, state, error)
q._finish = note_; q.add([(f'{SITE_}p{n}', False) for n in range(1, 6)], 'mp3', '192', out)
end = time.time() + 30
while time.time() < end and not (q._items[0].state == 'downloading' and all(i.state == 'waiting' for i in q._items[1:])): time.sleep(.02)
rows_ = [i.id for i in q._items]; q.move(rows_[4], rows_[0]); q.move(rows_[1], None)
while q.busy(): time.sleep(.02)
Site.drip = 0; q._finish = usual_finish; check('rows are downloaded in their new order', done_ == ['p1', 'p5', 'p3', 'p4', 'p2'] and all(i['state'] == 'done' for i in q.snapshot()['items']), (done_, q.snapshot()['items']))

# ---- messages: what yt-dlp, FFmpeg, Windows and the sites really say
for said, want in (
        ("ERROR: [youtube] abc: Sign in to confirm you\u2019re not a bot. Use --cookies-from-browser or --cookies for the authentication. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ", 'refused this one'),
        ('ERROR: [youtube] abc: Unable to download API page: HTTP Error 429: Too Many Requests (caused by <HTTPError 429: Too Many Requests>)', 'too many requests'),
        ("ERROR: [youtube] abc: Video unavailable. This content isn't available, try again later. The current session has been rate-limited by YouTube for up to an hour. It is recommended to use `-t sleep`", 'too many requests'),
        ('ERROR: unable to write data: [Errno 28] No space left on device', 'drive is full'), ('ERROR: Postprocessing: Error writing trailer: No space left on device', 'drive is full'), ('[WinError 112] There is not enough space on the disk', 'drive is full'),
        ('ERROR: Postprocessing: ffmpeg not found. Please install or provide the path using --ffmpeg-location', 'setup.command'), ('ERROR: You have requested merging of multiple formats but ffmpeg is not installed. Aborting due to --abort-on-error', 'setup.command'), ('ERROR: Postprocessing: ffprobe and ffmpeg not found. Please install', 'setup.command'),
        ('ERROR: [youtube] abc: Sign in to confirm your age. This video may be inappropriate for some users. Use --cookies', 'age limit'), ('ERROR: [youtube] abc: The uploader has not made this video available in your country\nThis video is available in Germany.', 'country'),
        ('ERROR: [x] This video is not available from your location due to geo restriction\nYou might want to use a VPN', 'country'), ('ERROR: [youtube] a: Video unavailable. This video contains content from X, who has blocked it in your country on copyright grounds', 'country'),
        ('ERROR: [youtube] abc: This live event will begin in 3 days.', "hasn't started"), ('ERROR: [youtube] abc: Premieres in 5 hours', "hasn't started"), ('ERROR: [youtube] abc: Premiere will begin shortly', "hasn't started"), ('ERROR: [twitch:stream] x: The channel is not currently live', "hasn't started"),
        ('ERROR: [youtube] abc: This live stream recording is not available.', 'no recording'), ("ERROR: [youtube] abc: Join this channel to get access to members-only content like this video, and other exclusive perks.", 'paying members'),
        ('ERROR: [youtube] abc: This video is available to this channel\'s members on level: Fan (or any higher level).', 'paying members'), ('ERROR: [x] abc: This video is DRM protected', 'copy-protected'),
        ('ERROR: [vimeo] 1: This video is only available for registered users. Use --cookies', 'needs an account'), ('ERROR: [youtube] abc: Video unavailable. This video is no longer available because the YouTube account associated with this video has been terminated.', "isn't there"),
        ('ERROR: [generic] Unable to download webpage: HTTP Error 404: Not Found (caused by <HTTPError 404: Not Found>)', "isn't there"), ('ERROR: Unsupported URL: https://example.com/', 'Open the video itself'), ('ERROR: \r[download] Got error: HTTP Error 404: Not Found. Giving up after 5 retries', 'every piece'), ('write to closed file', 'every piece'), ('', 'Something went wrong'),
        ("ERROR: [youtube] abc: Unable to download webpage: [Errno 11001] getaddrinfo failed (caused by TransportError('[Errno 11001] getaddrinfo failed'))", 'internet'), ("ERROR: [youtube] a: Unable to download API page: Failed to resolve 'www.youtube.com' ([Errno 11001] getaddrinfo failed)", "can't be reached"),
        ('ERROR: [youtube:tab] MPREb_abc: Failed to resolve album to playlist; please report this issue on  https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template.', 'Update the app'),
        ('ERROR: unable to download video data: The read operation timed out', 'broke off'), ("('Connection aborted.', ConnectionResetError(10054, 'An existing connection was forcibly closed by the remote host', None, 10054, None))", 'broke off'), ('ERROR: 1000 bytes read, 5000 more expected', 'broke off'),
        ('ERROR: unable to download video data: HTTP Error 403: Forbidden', 'Update the app'), ('ERROR: [x] a: Unable to download webpage: HTTP Error 503: Service Unavailable', 'Try again later'), ('ERROR: [youtube] a: Requested format is not available. Use --list-formats for a list of available formats', 'Update the app'),
        ("ERROR: [x] a: Unable to extract title; please report this issue on  https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template.", 'Update the app'), ("ERROR: unable to open for writing: [Errno 13] Permission denied: 'C:\\\\x.part'", 'Pick another folder'),
        ("ERROR: unable to create directory [WinError 3] The system cannot find the path specified: 'Q:\\\\'", 'Connect its drive'), ('ERROR: [Instagram] a: Requested content is not available, rate-limit reached or login required', 'Instagram'), ('ERROR: [youtube] a: Private video. Sign in if you\'ve been granted access to this video', 'private'),
        ('ERROR: [TikTok] 7206382937372134662: Your IP address is blocked from accessing this post', 'private or removed'), ('ERROR: [vimeo] 76979871: Got HTTP Error 403 when using impersonate target "chrome-152:windows-10". If you are using a data center IP or VPN/proxy, your IP may be blocked; please report this issue on  https://github.com/yt-dlp/yt-dlp/issues?q=', "doesn't let apps in"),
        ('ERROR: [Bandcamp] a: Got client challenge webpage response with chrome-152:windows-10; please report this issue on', "doesn't let apps in"), ('ERROR: [vimeo] 1: Got HTTP Error 429 when using impersonate target "chrome"', 'too many requests'),
        ('ERROR: [TikTok] Unsupported URL: https://www.tiktok.com/@a/photo/1', 'photo posts'), ('ERROR: \x1b[0;31mSomething new\x1b[0m', 'Something new'), ("This is live right now. Try again when it's over.", 'live right now')):
    got = explain(said); check(f'says "{want}": {said[:60]!a}', want in got and len(got) < 165 and '--' not in got and '\x1b' not in got, got)
# a row keeps the folder it was added with, so "pick another folder, then try again" would fail again in the old one
import re; check('no message says that another folder helps the same row', not [text for _, text in downloader.REASONS if re.search(r'another folder,? then try again', text)], [text for _, text in downloader.REASONS if 'another folder' in text])
def fails(link, kind='mp4', out=OUT):
    q.clear_list(); q.add([(link, False)], kind, '', str(out)); until(lambda: not q.busy(), 120); return rows(q)[0]['error']
q = DownloadQueue(); check('really asked for a page that is not there', "isn't there" in fails(f'http://127.0.0.1:{Site.port}/none.mp4'), rows(q))
check('really no such site', "can't be reached" in fails('http://no-such-site.invalid/x'), rows(q)); check('really nobody answers', 'broke off' in fails('http://127.0.0.1:1/x'), rows(q))
from yt_dlp.postprocessor import FFmpegPostProcessor
where, os.environ['PATH'] = os.environ['PATH'], ''; FFmpegPostProcessor._version_cache = {None: None}
for kind in ('mp4', 'mp3', 'audio'): check(f'really no FFmpeg: {kind}', 'setup.command' in fails(SITE_ + 'both', kind, folder('rows/bare')), rows(q))
os.environ['PATH'] = where; FFmpegPostProcessor._version_cache = {None: None}; check('and with FFmpeg back it works', fails(SITE_ + 'both', 'mp3') == '', rows(q))
# FFmpeg's last line after a write that failed is only "Conversion failed!", and that line is all yt-dlp passes on
from yt_dlp.postprocessor.ffmpeg import FFmpegPostProcessorError
def no_room(self, *a, **k): raise FFmpegPostProcessorError('Conversion failed!')
real_run, FFmpegPostProcessor.real_run_ffmpeg = FFmpegPostProcessor.real_run_ffmpeg, no_room; real_room = downloader.shutil.disk_usage
for kind in ('mp4', 'mp3'):
    downloader.shutil.disk_usage = lambda folder: real_room(folder)._replace(free=300_000); full = fails(SITE_ + 'both', kind, folder('rows/full')); downloader.shutil.disk_usage = real_room
    check(f'the drive runs full while FFmpeg works on the {kind}', 'drive is full' in full and 'drive is full' not in fails(SITE_ + 'both', kind, folder('rows/full')), (full, rows(q)))
FFmpegPostProcessor.real_run_ffmpeg = real_run
print(sum(ok), 'of', len(ok), 'passed')
