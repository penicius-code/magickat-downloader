from common import *
from downloader import folder_name
for title in ['Angel', 'x'*200, 'CON', '', 'Long mix name. '*8]:
    for tail in [' mp4', ' mp3', ' mp3 - no cover', ' mp3 320 - no cover', ' original audio', ' original audio - no cover', ' source audio - no cover']:
        n = folder_name(title, tail)
        assert len(n) <= 60 and n.endswith(tail) and n == n.strip(' .'), n
print('PASS', folder_name('Angel',' mp3 - no cover'), '|', folder_name('CON',' mp3'))
print('1 of 1 passed')
