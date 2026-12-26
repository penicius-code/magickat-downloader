from common import *
import os, sys, time, glob, shutil, json
import server, window as app
from playwright.sync_api import sync_playwright
server.start(str(SITE))
B='http://127.0.0.1:8765'; OUT=folder('e2e_out')
app.SETTINGS = TMP/'ui_settings.json'; app.SETTINGS.unlink(missing_ok=True)
api = app.Api(); api._folder = OUT
names = ['add','remove','retry','clear_list','stop_all','get_state','get_folder','get_theme','set_theme','get_cover','set_cover','show_file','play_file','open_page','switch_full','start_resize','remember_size']
results=[]
def check(label, cond, extra=''):
    results.append(cond); print(('PASS ' if cond else 'FAIL ')+label, extra)
with sync_playwright() as p:
    br = browser(p); pg = br.new_page(viewport={'width':520,'height':570}); errs=[]
    pg.on('pageerror', lambda e: errs.append(str(e)))
    for n in names: pg.expose_function('py_'+n, getattr(api,n))
    pg.add_init_script("window.pywebview={api:{"+",".join(f"{n}:(...a)=>window.py_{n}(...a)" for n in names)+",close:async()=>{window.closed_=true},minimize:async()=>{},open_folder:async()=>{},choose_folder:async()=>'x'}};addEventListener('DOMContentLoaded',()=>setTimeout(()=>dispatchEvent(new Event('pywebviewready')),50));")
    pg.goto(PAGE); pg.wait_for_timeout(700)
    def states(): return [(i['name'], i['state']) for i in api._queue.snapshot()['items']]
    def idle(t=90):
        end=time.time()+t
        while api._queue.busy() and time.time()<end: pg.wait_for_timeout(200)
        pg.wait_for_timeout(600)
    def add(text):
        pg.fill('#url', text); pg.press('#url','Enter'); pg.wait_for_timeout(150)
    status=lambda: pg.inner_text('#status')

    # several links at once, typed one after another, MP3 mixed in
    add(f'{B}/clip.mp4'); check('box clears after adding', pg.input_value('#url')=='')
    pg.check('[value=mp3]'); add(f'{B}/one.mp4 {B}/two.mp4'); pg.check('[value=mp4]'); idle()
    check('three downloads finish', [s for _,s in states()]==['done']*3, states())
    check('files saved, mp3 converted', os.path.exists(f'{OUT}/clip.mp4') and len(glob.glob(f'{OUT}/*.mp3'))==2, os.listdir(OUT))
    check('status says all done', status().startswith('All done: 3'), status())
    # finished rows open their folder
    shown=[]; app.mac.show_in_folder=shown.append
    row=pg.locator('#list li').nth(1); check('finished rows have the folder button, not "try again"', pg.locator('#list .show:visible').count()==3 and pg.locator('#list .retry:visible').count()==0)
    row.locator('.show').click(); pg.wait_for_timeout(200); check('folder button points at that very file', [os.path.basename(x) for x in shown]==['one.mp3'] and os.path.exists(shown[0]), shown)
    played=[]; app.mac.open_file=played.append; pg.locator('#list li').nth(0).dblclick(); pg.wait_for_timeout(200)
    check('double-click opens the video itself, not the folder', [os.path.basename(x) for x in played]==['clip.mp4'] and len(shown)==1, (played,shown))
    row.locator('.show').dblclick(); pg.wait_for_timeout(300); check('two quick clicks on the folder button play nothing', len(played)==1, played); del shown[1:]
    def broken(path): raise OSError('no player')
    app.mac.open_file=broken; row.dblclick(); pg.wait_for_timeout(300); check('no player: says so', "couldn't open that file" in status(), status()); app.mac.open_file=played.append
    os.rename(shown[0], shown[0]+'x'); row.locator('.show').click(); pg.wait_for_timeout(300); check('moved file: says so, opens nothing', len(shown)==1 and "isn't there anymore" in status(), status()); row.dblclick(); pg.wait_for_timeout(200); check('nor plays it', len(played)==1, played); os.rename(shown[0]+'x', shown[0])
    check('unknown row is harmless', api.show_file(12345) is None and api.play_file(12345) is None and len(shown)==1 and len(played)==1)
    pages=[]; app.webbrowser.open=pages.append; pg.hover('#ver'); under=pg.evaluate("getComputedStyle(document.getElementById('ver')).textDecorationLine"); pg.click('#ver'); pg.wait_for_timeout(200)
    check('version number opens the GitHub page, underlined under the mouse', pages==['https://github.com/penicius-code/magickat-downloader'] and under=='underline', (pages,under))
    line=lambda: pg.inner_text('#bar'); check('progress line is full when all is done', '100%' in line() and '\u2591' not in line() and '\u2588'*20 in line(), line())
    pg.wait_for_timeout(5200)

    # window size
    grabs=[]
    app.mac.drag_edge=lambda w,edge: grabs.append(edge)
    for x,y in ((518,300),(2,300),(260,568),(260,1),(518,568),(1,1),(518,1),(2,568)):
        pg.mouse.move(x,y); pg.mouse.down(); pg.wait_for_timeout(40); pg.mouse.up()
    check('all eight edges and corners can be grabbed', grabs==['e','w','s','n','se','nw','ne','sw'], grabs)
    before_=len(line()); pg.set_viewport_size({'width':900,'height':700}); pg.wait_for_timeout(900)
    check('progress line grows with the window', len(line())>before_+40 and pg.evaluate("(()=>{const b=document.getElementById('bar');return b.scrollWidth<=b.clientWidth})()"), line())
    check('size is remembered', app.json.loads(app.SETTINGS.read_text()).get('size')==[900,700] and api._size()==(900,700), app.SETTINGS.read_text())
    pg.set_viewport_size({'width':520,'height':570}); pg.wait_for_timeout(700)
    app.mac.fill_screen=lambda w,before: None if before else 'old place'
    kept=api._settings().get('size'); look=lambda: pg.evaluate("[document.body.classList.contains('full'),document.getElementById('topbar').classList.contains('pywebview-drag-region'),getComputedStyle(document.querySelector('.edge')).display]")
    press(pg,'#full'); pg.wait_for_timeout(200); pg.set_viewport_size({'width':1600,'height':900}); pg.wait_for_timeout(700)
    check('full size: no dragging, no edges, size not remembered', look()==[True,False,'none'] and api._settings().get('size')==kept, (look(), api._settings()))
    pg.dblclick('#topbar'); pg.wait_for_timeout(200); pg.set_viewport_size({'width':520,'height':570}); pg.wait_for_timeout(700); check('double-click on the top bar goes back', look()==[False,True,'block'], look())
    pg.dblclick('#topbar'); pg.wait_for_timeout(200); a=look()[0]; press(pg,'#full'); pg.wait_for_timeout(200); check('and works the other way round', a and not look()[0], look())
    was=app.mac.screen_size; app.mac.screen_size=lambda:(1366,728); sizes=[]
    for odd in ([5000,3000],[10,10],'big',[1,2,3],[700.5,600],None,[True,600]): api._remember(size=odd); sizes.append(api._size())
    app.mac.screen_size=was; check('odd sizes in the settings are put right', sizes==[(1366,728),app.SMALLEST]+[app.SIZE]*5, sizes)

    pg.click('#clear'); pg.wait_for_timeout(400); check('clear done empties list', states()==[] and pg.locator('#list li').count()==0)

    # playlist: own folder, numbered, one broken video does not stop the rest
    pg.wait_for_timeout(1700); pg.evaluate("window.G=[];window.offs=0;new MutationObserver(()=>{if(!document.body.classList.contains('busy'))offs++}).observe(document.body,{attributes:true,attributeFilter:['class']});window.gt=setInterval(()=>G.push([gem.clock,document.querySelector('#mascot .stone').style.getPropertyValue('--stone'),bar.shown]),100)")
    add(f'{B}/list.rss'); idle()
    pg.wait_for_timeout(1900); pg.evaluate('clearInterval(gt)'); G=pg.evaluate('G'); offs=pg.evaluate('offs')
    check('gem runs on through the whole playlist, only the flame starts over', all(b[0]>=a[0] for a,b in zip(G,G[1:])) and offs==1 and len({g[1] for g in G})>10, (offs,len(G)))
    stop=pg.evaluate('gem.clock'); pg.evaluate("atWork(true)"); pg.wait_for_timeout(300); again=pg.evaluate('gem.clock'); pg.evaluate("atWork(false)")
    check('and later goes on where it was', stop<again<stop+900, (stop,again)); check('gem knows every theme', set(pg.evaluate('Object.keys(GEM)'))==set(app.THEMES))
    st=states(); check('playlist unpacked into 4 rows', len(st)==4, st)
    check('3 saved, 1 failed', [s for _,s in st]==['done','done','done','failed'], st)
    sub=glob.glob(f'{OUT}/My*'); files=sorted(os.listdir(sub[0])) if sub else []
    check('playlist folder, numbered files', len(files)==3 and files[0].startswith('01 - ') and files[2].startswith('03 - '), (sub, files))
    pg.wait_for_timeout(5200); check('summary mentions failure', '3 saved, 1 failed' in status(), status())
    pg.screenshot(path=str(SHOTS/'shot_playlist.png'))
    check('Clear list is on',pg.is_enabled('#clear'))
    pg.click('#list li.failed'); pg.wait_for_timeout(200); check('click failed shows reason', '404' in status(), status())
    # retry after the file appears
    shutil.copy(SITE/'clip.mp4',SITE/'gone.mp4'); pg.click('#list li.failed .retry'); idle()
    check('retry works', [s for _,s in states()]==['done']*4, states()); os.remove(SITE/'gone.mp4')
    pg.click('#clear')

    # each format gets its own playlist folder, and "Already saved" comes with a tip
    HINT='Suggestion: Try moving folder or add new location'
    def run(link, kind='mp4'):
        pg.check(f'[value={kind}]'); add(link); idle(); pg.wait_for_timeout(5200)  # let the "Added 2 videos" notice pass
    def inside(folder): return sorted(os.path.splitext(f)[1] for f in os.listdir(folder)) if os.path.isdir(folder) else []
    run(f'{B}/pair.rss'); check('new downloads: no tip', HINT not in status(), status()); pg.click('#clear')
    run(f'{B}/pair.rss','mp3')
    check('MP4 and MP3 go to separate folders', inside(f'{OUT}/Pair mp4')==['.mp4']*2 and inside(f'{OUT}/Pair mp3')==['.mp3']*2 and not os.path.exists(f'{OUT}/Pair'), os.listdir(OUT))
    NC='Pair mp3 - no cover'
    def covered(folder): return [b'APIC' in open(os.path.join(folder,f),'rb').read(4096) for f in sorted(os.listdir(folder))] if os.path.isdir(folder) else []
    pg.click('#clear'); pg.click('#coverbox'); run(f'{B}/pair.rss','mp3')
    check('switch off: own "- no cover" folder, downloaded, no tip', covered(f'{OUT}/{NC}')==[False,False] and HINT not in status(), (os.listdir(OUT), status()))
    check('covered folder untouched', covered(f'{OUT}/Pair mp3')==[True,True], covered(f'{OUT}/Pair mp3'))
    pg.click('#clear'); run(f'{B}/pair.rss','mp3')
    check('same options again: Already saved', pg.locator('#list li .state:has-text("Already saved")').count()==2, states())
    check('tip sits after the summary', status()=='All done: 2 saved. '+HINT, status())
    pg.click('#clear'); pg.click('#coverbox'); run(f'{B}/pair.rss','mp3')
    check('switch back on: Already saved in the covered folder', pg.locator('#list li .state:has-text("Already saved")').count()==2 and HINT in status(), states())
    api._folder=OUT+'/elsewhere'; os.makedirs(api._folder); pg.click('#coverbox'); run(f'{B}/pair.rss','mp3')
    check('new location downloads again, tip gone (old rows still listed)', covered(f'{OUT}/elsewhere/{NC}')==[False,False] and HINT not in status(), status())
    pg.click('#coverbox'); run(f'{B}/pair.rss','mp3')
    check('other order: covers after no-cover gets its own folder', covered(f'{OUT}/elsewhere/Pair mp3')==[True,True] and HINT not in status(), os.listdir(OUT+'/elsewhere'))
    api._folder=OUT; pg.click('#clear'); pg.check('[value=mp4]')
    run(f'{B}/one.mp4'); run(f'{B}/one.mp4'); check('single video already saved shows the tip too', HINT in status(), status())
    pg.click('#clear'); pg.wait_for_timeout(600); check('tip goes with Clear done', status()=='Ready', status())

    # page with several videos and no separate links
    add(f'{B}/two.html'); idle(); st=states()
    check('multi-video page kept as one row, both saved', len(st)==1 and st[0][1]=='done' and '(2 videos)' in st[0][0], st)
    pg.click('#clear')

    # keep adding while downloading; duplicate; cancel the running one
    before=set(glob.glob(f'{OUT}/**/*', recursive=True))
    add(f'{B}/slow/big.mp4'); pg.wait_for_function("[...document.querySelectorAll('#list li.downloading .state')].some(e=>parseInt(e.textContent)>3)", timeout=30000)
    add(f'{B}/three.mp4'); add(f'{B}/three.mp4'); check('duplicate skipped', len(states())==2, states())
    check('cat is at work and its flame follows the download', pg.evaluate("document.body.classList.contains('busy') && +document.getElementById('mascot').style.getPropertyValue('--load')>0"))
    now=line(); check('progress line moves with the download', now.startswith('[') and 0<now.count('\u2588')<now.count('\u2591') and '%' in now, now)
    check('second one waits its turn', states()[1][1]=='waiting', states())
    pg.wait_for_timeout(300); pg.screenshot(path=str(SHOTS/'shot_busy.png')); print('   status while busy:', status())
    check('partial file exists while downloading', bool(glob.glob(f'{OUT}/*.part')))
    api._queue._items.insert(0, type(api._queue._items[0])(900,'x','mp4','1080',OUT,name='old one',state='done')); api._queue._items.insert(1, type(api._queue._items[0])(901,'x','mp4','1080',OUT,name='bad one',state='failed'))
    pg.wait_for_timeout(500); pg.click('#clear'); pg.wait_for_timeout(500); check('Clear list removes finished and failed, leaves the rest running', [s for _,s in states()]==['downloading','waiting'] and pg.is_disabled('#clear') and bool(glob.glob(f'{OUT}/*.part')), states())
    pg.wait_for_timeout(5200)
    print('   status:', status())
    press(pg,'#close'); check('close asks first', pg.is_visible('#ask')); pg.keyboard.press('Escape'); check('escape keeps app open', not pg.evaluate('window.closed_||false') and pg.is_hidden('#ask'))
    pg.click('#list li.downloading .x'); idle()
    check('cancel removes row, next one runs', states()==[('three','done')], states())
    check('cancel leaves no partial file', not glob.glob(f'{OUT}/**/*.part', recursive=True) and not glob.glob(f'{OUT}/*big*'), os.listdir(OUT))

    # stop all
    pg.click('#clear'); add(f'{B}/slow/big.mp4 {B}/slow/big.mp4?b=2 {B}/slow/big.mp4?c=3'); pg.wait_for_selector('#list li.downloading', timeout=30000); pg.wait_for_timeout(500)
    pg.click('#stop'); pg.wait_for_timeout(2500)
    check('Stop all keeps the list and cleans up the pieces', [s for _,s in states()]==['stopped']*3 and not glob.glob(f'{OUT}/**/*.part', recursive=True), (states(), os.listdir(OUT)))
    check('says so, and the line is empty again', status().startswith('Stopped. 0 saved, 3 not downloaded') and '  0%' in line() and pg.is_disabled('#stop'), (status(), line()))
    check('every stopped one has the arrow', pg.locator('#list li.stopped .retry:visible').count()==3)
    add(f'{B}/slow/big.mp4?b=2 {B}/three.mp4'); pg.wait_for_selector('#list li.downloading', timeout=30000); pg.click('#stop'); pg.wait_for_timeout(1500)
    only=pg.locator('#list li').last; name=only.locator('.name').inner_text(); only.locator('.retry').click(); idle()
    got=states(); check('the arrow downloads just that one', got[-1]==('three','done') and [s for _,s in got[:-1]]==['stopped']*4 and os.path.exists(f'{OUT}/three.mp4'), got)
    slow=pg.locator('#list li').nth(1); slow.locator('.retry').click(); pg.wait_for_selector('#list li.downloading', timeout=30000); pg.click('#stop'); slow.locator('.retry').click(); pg.wait_for_timeout(1500)
    check('stop and arrow right after each other', [s for _,s in states()].count('downloading')==1 and states()[1][1]=='downloading' and len(glob.glob(f'{OUT}/*.part'))==1, (states(), os.listdir(OUT)))
    pg.click('#stop'); pg.wait_for_timeout(2500); check('pieces are gone again', not glob.glob(f'{OUT}/*.part'), os.listdir(OUT))
    pg.click('#clear'); pg.wait_for_timeout(400); check('Clear list removes the stopped ones', states()==[], states())
    # a playlist that is stopped keeps its folder and numbers
    [os.remove(f) for f in glob.glob(f'{OUT}/My*/*')]
    slow=(SITE/'list.rss').read_text(); [slow:=slow.replace(f'/{n}.mp4',f'/slow/{n}.mp4') for n in ('one','two','three')]; (SITE/'slowlist.rss').write_text(slow)  # a fast computer would be done before the click
    add(f'{B}/slowlist.rss'); pg.wait_for_timeout(250); pg.click('#stop'); pg.wait_for_timeout(1500); kept=[s for _,s in states()]
    pg.locator('#list li.stopped .retry').last.click(); pg.wait_for_timeout(300); idle(); check('playlist: rows stay and can be started again', 'stopped' in kept, kept); pg.click('#clear'); pg.click('#stop') if pg.is_enabled('#stop') else None; pg.click('#clear') if pg.is_enabled('#clear') else None

    # MP3 of a video already saved as MP4 keeps the MP4; asking again is recognised
    add(f'{B}/clip.mp4'); idle(); pg.wait_for_timeout(200)
    check('existing MP4 says already saved', pg.inner_text('#list li .state')=='Already saved', pg.inner_text('#list li .state'))
    pg.check('[value=mp3]'); add(f'{B}/clip.mp4'); idle()
    check('MP3 does not delete the MP4', os.path.exists(f'{OUT}/clip.mp4') and os.path.exists(f'{OUT}/clip.mp3'), os.listdir(OUT))
    pg.click('#clear'); add(f'{B}/clip.mp4'); idle(); pg.wait_for_timeout(200)
    check('existing MP3 not fetched again', pg.inner_text('#list li .state')=='Already saved', pg.inner_text('#list li .state'))
    pg.check('[value=mp4]'); pg.click('#clear')
    check('no working files left behind', not glob.glob(f'{OUT}/**/*temp*', recursive=True))

    # cancelling an MP3 leaves nothing
    pg.check('[value=mp3]'); add(f'{B}/slow/big.mp4'); pg.wait_for_selector('#list li.downloading', timeout=30000); pg.wait_for_timeout(1500)
    pg.click('#list li.downloading .x'); pg.wait_for_timeout(2500); pg.check('[value=mp4]')
    check('cancelled MP3 leaves nothing', not glob.glob(f'{OUT}/*big*'), os.listdir(OUT))

    # the album cover switch
    check('switch hidden for MP4', pg.is_hidden('#coverbox'))
    pg.check('[value=mp3]'); check('switch appears for MP3, on by default', pg.is_visible('#coverbox') and pg.is_checked('#cover'))
    pg.click('#coverbox'); pg.wait_for_timeout(300); check('clicking turns it off and remembers', not pg.is_checked('#cover') and api.get_cover() is False)
    add(f'{B}/c_jpg.html'); idle(); check('off: row is MP3 with no cover asked', api._queue.snapshot()['items'][-1]['tag']=='MP3' and not api._queue._items[-1].cover)
    pg.click('#clear'); os.remove(glob.glob(f'{OUT}/Cover jpg*.mp3')[0])
    pg.click('#coverbox'); add(f'{B}/c_jpg.html'); idle(); check('on: cover asked and saved', api._queue._items[-1].cover and not api._queue._items[-1].bare and api._queue._items[-1].state=='done', states())
    pg.check('[value=mp4]'); check('switch hides again for MP4', pg.is_hidden('#coverbox')); pg.click('#clear')

    pg.wait_for_timeout(1700); check('cat is back to normal when nothing runs', not pg.evaluate("document.body.classList.contains('busy')"))
    place=lambda: pg.evaluate("(()=>{const b=document.getElementById('themes'),c=getComputedStyle(b),r=b.getBoundingClientRect();return [r.x,r.y,c.transform,c.filter,c.boxShadow]})()")
    pg.hover('#themes'); pg.wait_for_timeout(300); still=place(); pg.mouse.down(); pg.wait_for_timeout(300); check('Theme button stays put when pressed', place()==still, (still,place())); pg.mouse.up(); pg.click('#themes')
    # the link box turns green for links only
    def green(text): pg.fill('#url',text); return pg.evaluate("document.getElementById('url').classList.contains('ready')")
    seen={x:green(x) for x in ('https://youtu.be/abc','https://www.youtube.com/playlist?list=PL1&si=2',' https://a.example/1  http://b.example/2 ','hello','https://','https://x','youtube.com/watch?v=1','https://a.example/1 and this','ftp://a.example/x','')}
    check('green for links, not for anything else', list(seen.values())==[True]*3+[False]*7, seen)
    pg.fill('#url',f'{B}/clip.mp4'); pg.press('#url','Enter'); pg.wait_for_timeout(300); check('and off again once it is added', pg.input_value('#url')=='' and not pg.evaluate("document.getElementById('url').classList.contains('ready')")); idle(); pg.click('#clear')
    # bad input
    add('hello'); check('non-link refused and kept in box', pg.input_value('#url')=='hello' and 'full link' in status(), status())
    # playlist question (no download: cancelled)
    pg.fill('#url','https://www.youtube.com/watch?v=abc&list=PL123'); pg.press('#url','Enter'); pg.wait_for_timeout(200)
    check('asks about playlist', pg.is_visible('#ask') and 'playlist' in pg.inner_text('#asktext')); pg.screenshot(path=str(SHOTS/'shot_ask.png'))
    check('Enter alone does not answer it', pg.is_visible('#ask') and states()==[])
    pg.click('#askbuttons button:has-text("Cancel")'); check('cancel adds nothing', states()==[] and pg.is_hidden('#ask'))
    # multi-line paste
    pg.fill('#url',''); pg.focus('#url')
    pg.evaluate("""()=>{const d=new DataTransfer(); d.setData('text','https://a.example/1\\nhttps://a.example/2'); document.getElementById('url').dispatchEvent(new ClipboardEvent('paste',{clipboardData:d,bubbles:true,cancelable:true}))}""")
    check('multi-line paste keeps links apart', pg.input_value('#url').split()==['https://a.example/1','https://a.example/2'], pg.input_value('#url'))
    check('no script errors', not errs, errs)
    br.close()
print(sum(results), 'of', len(results), 'passed')
