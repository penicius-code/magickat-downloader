from common import *
import os, sys, time, glob, shutil, json
import server, window as app
from playwright.sync_api import sync_playwright
server.start(str(SITE))
B='http://127.0.0.1:8765'; OUT=folder('e2e_out')
app.SETTINGS = TMP/'ui_settings.json'; app.SETTINGS.unlink(missing_ok=True)
api = app.Api(); api._folder = OUT
names = ['add','move','remove','retry','clear_list','stop_all','get_state','get_folder','get_theme','set_theme','get_cover','set_cover','show_file','play_file','open_page','switch_full','start_resize','remember_size','start_all','get_choices','set_choices']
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
    pg.wait_for_timeout(1100); first=pg.locator('#list li').nth(0)
    for part in ('.name span','.name','.tag','.state'): first.locator(part).first.click(); pg.wait_for_timeout(700)
    first.click(position=dict(x=3,y=20)); pg.wait_for_timeout(300); check('one click plays nothing, wherever it is on the row', len(played)==1, played)
    pg.wait_for_timeout(700); first.locator('.name span').dblclick(); pg.wait_for_timeout(300); check('a double-click on the name opens it once', len(played)==2, played); pg.wait_for_timeout(1100)
    first.locator('.state').click(click_count=3); pg.wait_for_timeout(300); check('three quick clicks too', len(played)==3, played); pg.wait_for_timeout(1100)
    first.locator('.name span').focus(); pg.keyboard.press('Enter'); pg.wait_for_timeout(300); check('Enter on the name opens it', len(played)==4, played); pg.wait_for_timeout(1100)
    check('the row says how it is done', pg.evaluate("document.querySelector('#list li').dataset.tip").endswith('\nDouble-click to open')); del played[1:]
    row.locator('.show').dblclick(); pg.wait_for_timeout(300); check('two quick clicks on the folder button play nothing', len(played)==1, played); del shown[1:]
    def broken(path): raise OSError('no player')
    real_saved, played[:] = api._saved, []; endings='mp4 mkv webm mov mp3 m4a wav opus ogg flac'.split()
    for e in endings: api._saved=lambda i,e=e: f'C:/x/Song.{e}'; api.play_file(1)
    check('a double-click opens every type', [f.split('.')[-1] for f in played]==endings, played)
    api._saved=lambda i:'C:/x/Song.exe'; api.play_file(1); pg.wait_for_timeout(600); refreshed=pg.evaluate('refresh()'); check('but nothing that is not a video or a song, and says so', len(played)==len(endings) and "isn't a video or a song" in status(), (played, status())); api._saved=real_saved; played[:]=['one']; api._queue.say('')
    app.mac.open_file=broken; row.dblclick(); pg.wait_for_timeout(300); check('no player: says so', "couldn't open that file" in status(), status()); app.mac.open_file=played.append
    os.rename(shown[0], shown[0]+'x'); row.locator('.show').click(); pg.wait_for_timeout(300); check('moved file: says so, opens nothing', len(shown)==1 and "isn't there anymore" in status(), status()); pg.wait_for_timeout(1100); row.dblclick(); pg.wait_for_timeout(200); check('nor plays it', len(played)==1, played); os.rename(shown[0]+'x', shown[0])
    check('unknown row is harmless', api.show_file(12345) is None and api.play_file(12345) is None and len(shown)==1 and len(played)==1)
    pages=[]; app.webbrowser.open=pages.append; pg.hover('#ver'); under=pg.evaluate("getComputedStyle(document.getElementById('ver')).textDecorationLine"); pg.click('#ver'); pg.wait_for_timeout(200)
    check('version number opens the GitHub page, underlined under the mouse', pages==['https://github.com/penicius-code/magickat-downloader'] and under=='underline', (pages,under))
    line=lambda: pg.inner_text('#bar'); check('progress line is full when all is done', '100%' in line() and '\u2591' not in line() and '\u2588'*20 in line(), line())
    pg.wait_for_timeout(5200)

    # the size of a saved file, and links that are dropped on the window
    sizes=pg.evaluate("[0,1,600,900*1024,1023*1024,1024**2,4.24*1024**2,9.96*1024**2,48.4*1024**2,999*1024**2,1000*1024**2,1.3*1024**3,2500*1024**3].map(sizeText)")
    check('sizes are short and count like Windows', sizes==['1 KB','1 KB','1 KB','900 KB','1.0 MB','1.0 MB','4.2 MB','10 MB','48 MB','999 MB','1.0 GB','1.3 GB','2500 GB'], sizes)
    tags=[t.inner_text() for t in pg.locator('#list .tag').all()]; check('each saved row shows its size', len(tags)==3 and all(app.os.path.getsize(i.path)==i.size and t.endswith(' KB') and ' \u00b7 ' in t for t,i in zip(tags,api._queue._items)), tags)
    DROP="""([types,where,only])=>{const d=new DataTransfer(); for(const [k,v] of Object.entries(types)) d.setData(k,v); const at=document.querySelector(where), go=n=>{const e=new DragEvent(n,{bubbles:true,cancelable:true,dataTransfer:d}); at.dispatchEvent(e); return e.defaultPrevented};
        const over=go('dragover'), lit=document.getElementById('url').classList.contains('drop'); if(only==='leave') go('dragleave'); else if(only!=='over') go('drop'); return [over,lit,document.getElementById('url').classList.contains('drop'),document.getElementById('url').value]}"""
    drop=lambda types,where='#list',only='': pg.evaluate(DROP,[types,where,only]); a,b='https://youtu.be/one','https://youtu.be/two'
    check('a link dropped on the list lands in the box, and nothing starts', drop({'text/uri-list':a})==[True,True,False,a] and len(states())==3 and 'ready' in (pg.get_attribute('#url','class') or '') and 'Press Enter' in status(), (pg.input_value('#url'),status()))
    check('a second one joins it, the same one does not', drop({'text/uri-list':b},'#go')[3]==f'{a} {b}' and drop({'text/uri-list':b,'text/plain':b},'#url')[3]==f'{a} {b}')
    check('it is there to be typed on, and Enter works', pg.evaluate("document.activeElement.id")=='url'); pg.fill('#url','')
    check('text with a link in it works too', drop({'text/plain':f'look at {a} now'},'.title')[3]==a); pg.fill('#url','')
    check('several links, and notes between them', drop({'text/uri-list':f'# a note\r\n{a}\r\n{b}\r\n'})[3]==f'{a} {b}'); pg.fill('#url','')
    check('no link: nothing lands, and it says so', drop({'text/plain':'just words'})[3]=='' and "isn't a link" in status(), status())
    check('other kinds of links stay out', drop({'text/uri-list':'file:///C:/x.exe'})[3]=='' and drop({'text/uri-list':'javascript:alert(1)'})[3]=='')
    check('a file: refused, but the window never opens it', drop({'x/y':'z'})==[True,False,False,''])
    check('dragged away again: the box looks as before', drop({'text/uri-list':a},'#list','leave')==[True,True,False,''])
    pg.evaluate("document.dispatchEvent(new Event('dragstart'))"); mine=drop({'text/plain':a},'#url'); pg.evaluate("document.dispatchEvent(new Event('dragend'))"); check('words picked in the box itself are left to the box', mine[:3]==[False,False,False], mine)
    pg.evaluate("notice.until=0;showStatus()"); pg.wait_for_timeout(200)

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
    pg.click('#list li.failed'); pg.wait_for_timeout(200); check('click failed shows reason', "This video isn't there" in status(), status())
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
    check('says so, the line is empty again, and the button says Start all', status().startswith('Stopped. 0 saved, 3 not downloaded') and '  0%' in line() and pg.inner_text('#stop')=='Start all' and pg.is_enabled('#stop'), (status(), line()))
    check('every stopped one has the arrow', pg.locator('#list li.stopped .retry:visible').count()==3)
    add(f'{B}/slow/big.mp4?b=2 {B}/three.mp4'); pg.wait_for_selector('#list li.downloading', timeout=30000); pg.wait_for_timeout(800); pg.click('#stop'); pg.wait_for_timeout(1500)
    only=pg.locator('#list li').last; name=only.locator('.name').inner_text(); only.locator('.retry').click(); idle()
    got=states(); check('the arrow downloads just that one', got[-1]==('three','done') and [s for _,s in got[:-1]]==['stopped']*4 and os.path.exists(f'{OUT}/three.mp4'), got)
    slow=pg.locator('#list li').nth(1); slow.locator('.retry').click(); pg.wait_for_selector('#list li.downloading', timeout=30000); pg.wait_for_timeout(800); pg.click('#stop'); slow.locator('.retry').click(); pg.wait_for_timeout(1500)
    check('stop and arrow right after each other', [s for _,s in states()].count('downloading')==1 and states()[1][1]=='downloading' and len(glob.glob(f'{OUT}/*.part'))==1, (states(), os.listdir(OUT)))
    pg.click('#stop'); pg.wait_for_timeout(2500); check('pieces are gone again', not glob.glob(f'{OUT}/*.part'), os.listdir(OUT))
    pg.click('#clear'); pg.wait_for_timeout(400); check('Clear list removes the stopped ones', states()==[], states())
    # Start all: the stopped ones go on, in one click
    for name_ in ('two','three'): os.remove(f'{OUT}/{name_}.mp4') if os.path.exists(f'{OUT}/{name_}.mp4') else None
    add(f'{B}/slow/big.mp4 {B}/two.mp4 {B}/three.mp4'); pg.wait_for_selector('#list li.downloading', timeout=30000); pg.click('#stop'); pg.wait_for_timeout(1500); before_=[s for _,s in states()]
    pg.click('#stop'); idle(); check('Start all downloads every stopped one', before_==['stopped']*3 and [s for _,s in states()]==['done']*3, (before_, states())); os.remove(f'{OUT}/big.mp4'); pg.click('#clear'); pg.wait_for_timeout(400)
    pg.select_option('#type','mkv'); add(f'{B}/clip.mp4'); idle(); check('saved as MKV, and the row says so', os.path.exists(f'{OUT}/clip.mkv') and pg.inner_text('#list li .tag').startswith('MKV'), os.listdir(OUT)); os.remove(f'{OUT}/clip.mkv'); pg.click('#clear'); pg.select_option('#type','mp4')
    # a playlist that is stopped keeps its folder and numbers
    [os.remove(f) for f in glob.glob(f'{OUT}/My*/*')]
    slow=(SITE/'list.rss').read_text(); [slow:=slow.replace(f'/{n}.mp4',f'/slow/{n}.mp4') for n in ('one','two','three')]; (SITE/'slowlist.rss').write_text(slow)  # a fast computer would be done before the click
    add(f'{B}/slowlist.rss'); end=time.time()+10
    while len(api._queue.snapshot()['items'])<2 and time.time()<end: time.sleep(.01)
    pg.wait_for_function("!document.querySelector('#stop').disabled"); pg.click('#stop'); pg.wait_for_timeout(1500); kept=[s for _,s in states()]
    pg.locator('#list li.stopped .retry').last.click(); pg.wait_for_timeout(300); idle(); check('playlist: rows stay and can be started again', 'stopped' in kept, kept); pg.click('#clear'); pg.wait_for_function("!document.querySelector('#list li')")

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
    add(f'{B}/c_jpg.html'); idle(); check('off: row is MP3 with no cover asked', api._queue.snapshot()['items'][-1]['tag'].startswith('MP3') and 'cover' not in api._queue.snapshot()['items'][-1]['tag'] and not api._queue._items[-1].cover)
    pg.click('#clear'); os.remove(glob.glob(f'{OUT}/Cover jpg*.mp3')[0])
    pg.click('#coverbox'); add(f'{B}/c_jpg.html'); idle(); check('on: cover asked and saved', api._queue._items[-1].cover and not api._queue._items[-1].bare and api._queue._items[-1].state=='done', states())
    pg.check('[value=mp4]'); check('switch hides again for MP4', pg.is_hidden('#coverbox')); pg.click('#clear')

    pg.wait_for_timeout(1700); check('cat is back to normal when nothing runs', not pg.evaluate("document.body.classList.contains('busy')"))
    place=lambda: pg.evaluate("(()=>{const b=document.getElementById('themes'),c=getComputedStyle(b),r=b.getBoundingClientRect();return [r.x,r.y,c.transform,c.filter,c.boxShadow]})()")
    pg.hover('#themes'); pg.wait_for_timeout(300); still=place(); pg.mouse.down(); pg.wait_for_timeout(300); check('Theme button stays put when pressed', place()==still, (still,place())); pg.mouse.up(); pg.click('#themes')
    # the file types
    kinds=lambda: [i.kind for i in api._queue._items]; about=lambda: pg.is_visible('#about')
    check('MP4 is the first choice', pg.input_value('#type')=='mp4' and pg.evaluate("document.querySelector('#type').options[0].value")=='mp4')
    for kind, tip in (('mkv','MKV: the newest'),('original','Original: keeps the file type'),('mp4','MP4: plays almost')):
        pg.select_option('#type',kind); check(f'{kind}: short tip below', status().startswith(tip), status())
        add(f'{B}/clip.mp4'); check(f'{kind}: asks for that type, and the tip makes room', kinds()[-1]==kind and not status().startswith(tip), (kinds(), status())); idle(); pg.click('#clear')
    pg.select_option('#type','mkv'); pg.check('[value=mp3]'); check('audio has its own file types and MP3 quality', pg.is_hidden('#type') and pg.is_hidden('#quality') and pg.is_visible('#sound') and pg.is_visible('#rate') and pg.input_value('#sound')=='mp3' and pg.input_value('#rate')=='192')
    add(f'{B}/clip.mp4'); check('MP3 stays MP3', kinds()[-1]=='mp3', kinds()); idle(); pg.click('#clear')
    pg.check('[value=mp4]'); check('back to video: the type is still there', pg.is_visible('#type') and pg.input_value('#type')=='mkv'); pg.select_option('#type','mp4')
    check('nothing explained until asked', not about()); pg.click('#help'); text=pg.inner_text('#about') if about() else ''
    check('the question mark explains all three', all(t in text for t in ('MP4','MKV','Original','WebM')) and pg.get_attribute('#help','aria-expanded')=='true', text)
    pg.click('#about'); check('clicking inside keeps it open', about()); pg.click('#help'); check('the question mark closes it too', not about())
    pg.click('#help'); pg.keyboard.press('Escape'); check('Esc closes it', not about() and pg.get_attribute('#help','aria-expanded')=='false')
    for place in ('#list','#url','#type','#status'): pg.click('#help'); pg.click(place, position=dict(x=2,y=8)); check(f'a click on {place} closes it', not about()); pg.keyboard.press('Escape')

    # the audio types
    pg.check('[value=mp3]'); asked=lambda: [(i.kind, i.quality, i.cover) for i in api._queue._items][-1]
    for kind, tip, want in (('m4a','M4A: smaller',('m4a','',True)),('wav','WAV: for editing',('wav','',False)),('audio',"Original: the site's own sound",('audio','',True)),('mp3','MP3: plays on everything',('mp3','192',True))):
        pg.select_option('#sound',kind); check(f'{kind}: short tip below', status().startswith(tip), status()); check(f'{kind}: quality box grey unless MP3', pg.is_visible('#rate') and pg.is_enabled('#rate')==(kind=='mp3'))
        check(f'{kind}: cover switch', pg.is_checked('#cover')==(kind!='wav') and pg.is_disabled('#cover')==(kind=='wav'))
        add(f'{B}/clip.mp4'); check(f'{kind}: asks for exactly that', asked()==want, asked()); idle(); pg.click('#clear')
    pg.select_option('#rate','320'); add(f'{B}/clip.mp4'); check('MP3 at 320', asked()[:2]==('mp3','320'), asked()); idle(); pg.click('#clear'); pg.select_option('#rate','192')
    check('a WAV does not change the cover setting', api.get_cover() is True)
    pg.click('#coverbox'); pg.select_option('#sound','wav'); pg.select_option('#sound','m4a'); check('nor turns it back on', not pg.is_checked('#cover') and api.get_cover() is False); pg.click('#coverbox'); pg.select_option('#sound','mp3')
    pg.click('#help'); text=pg.inner_text('#about'); check('the question mark explains the audio types', all(t in text for t in ('MP3','M4A','WAV','Original','Opus')) and 'More kbps' in text and 'MKV' not in text, text); tips=lambda *w: [pg.get_attribute('#'+x,'data-tip') or '' for x in w]
    check('what Update and Clear list say', tips('update','clear')==['Gets the newest version of the app and its download tools. Try this if downloads stop working.','Takes everything that is saved, failed or stopped off the list. Your files stay.'], tips('update','clear')); check('nothing on Download, Open folder, Browse and Theme', not any(tips('go','open','browse','themes')), tips('go','open','browse','themes')); pg.keyboard.press('Escape')
    pg.check('[value=mp4]'); check('and video again', pg.is_visible('#type') and pg.is_visible('#quality') and pg.is_hidden('#sound') and pg.is_hidden('#rate') and pg.is_hidden('#coverbox'))

    # one button of one width for both, in every theme, and its two explanations
    old=api.get_state; look={}
    def made(*rows,**more): made.n+=1; made.last=dict(items=[dict(id=n,name=f'Row {n}',tag='MP4 1080p',state=s_,percent=0,speed=0,eta=0,part='',error='',existed=False,saved=s_=='done') for n,s_ in enumerate(rows,1)],notice=dict(id=0,text='',sticky=False),already=False,revision=made.n,updating=False,step='',version='3.0',test=False,kept=False)|more; pg.evaluate("s=>{show(s)}",made.last)
    made.n=10**6; spot=lambda: pg.evaluate("[...['clear','stop','count','bar','status','list'].map(i=>{const r=document.getElementById(i).getBoundingClientRect();return [r.left,r.top,r.right,r.bottom].map(x=>Math.round(x*4)/4)})]")
    pg.evaluate("clearTimeout(next);refresh=async()=>{}"); wrong=[]
    for t in app.THEMES:
        pg.evaluate("t=>showTheme(t)",t); pg.wait_for_timeout(150); made('downloading'); a=(pg.inner_text('#stop').lower(),tips('stop')[0],spot()); made('stopped','failed'); b=(pg.inner_text('#stop').lower(),tips('stop')[0],spot())
        if a[2]!=b[2] or a[0]!='stop all' or b[0]!='start all': wrong.append((t,a,b))
    check('Stop all and Start all: one button that keeps its place and size in every theme', not wrong, wrong[:2]); check('what it says, both ways', (a[1],b[1])==('Stops every download, but keeps the list. Start all goes on with them later.','Downloads everything that is stopped or failed.'),(a[1],b[1]))
    pg.evaluate("t=>showTheme(t)",'deck'); made(); pg.reload(); pg.wait_for_timeout(700)
    # a drawing that goes wrong is done again, and an answer that never comes doesn't stop the page
    api._queue.say(''); pg.wait_for_timeout(2500); pg.evaluate("{const usual=showStop;let n=0;showStop=(...a)=>{if(n++<1)throw Error('made up');usual(...a)};0}"); api._queue.say('hello there',sticky=True); pg.wait_for_timeout(6500); seen_=status(); api._queue.say('')
    check('a drawing that breaks is done again', seen_=='hello there' and errs and set(errs)=={'made up'}, (seen_,errs)); errs.clear()
    pg.evaluate("{const real=pywebview.api.get_state;let n=0;pywebview.api.get_state=(...a)=>n++?real(...a):new Promise(()=>{});0}"); pg.wait_for_timeout(2500); api._queue.say('are you there'); pg.wait_for_timeout(16000); check('an answer that never comes does not stop the page for good', pg.evaluate("state.notice.text")=='are you there', pg.evaluate("state.notice.text"))
    # closing: it only promises what is true
    for kept,can in ((True,True),(True,False),(False,True)):
        pg.evaluate("clearTimeout(next);refresh=async()=>{}"); pg.evaluate("c=>{pywebview.api.keep_list=async()=>c}",can); made('downloading','waiting',kept=kept); press(pg,'#close'); pg.wait_for_timeout(150); text=pg.inner_text('#asktext'); check(f'closing, kept {kept}, could be written {can}: says so only if they really will be waiting', ('waiting in the list next time' in text)==(kept and can) and 'still running' in text, text); pg.keyboard.press('Escape')
    made('done','failed','stopped'); press(pg,'#close'); pg.wait_for_timeout(150); check('nothing running: closes without a question', pg.is_hidden('#ask') and pg.evaluate('window.closed_')); pg.evaluate('window.closed_=false'); made(); pg.reload(); pg.wait_for_timeout(700)

    # the link box turns green for links only
    def green(text): pg.fill('#url',text); return pg.evaluate("document.getElementById('url').classList.contains('ready')")
    seen={x:green(x) for x in ('https://youtu.be/abc','https://www.youtube.com/playlist?list=PL1&si=2',' https://a.example/1  http://b.example/2 ','hello','https://','https://x','youtube.com/watch?v=1','https://a.example/1 and this','ftp://a.example/x','')}
    check('green for links, not for anything else', list(seen.values())==[True]*3+[False]*7, seen)
    pg.fill('#url',f'{B}/clip.mp4'); pg.press('#url','Enter'); pg.wait_for_timeout(300); check('and off again once it is added', pg.input_value('#url')=='' and not pg.evaluate("document.getElementById('url').classList.contains('ready')")); idle(); pg.click('#clear')
    # bad input
    add('hello'); check('non-link refused and kept in box', pg.input_value('#url')=='hello' and 'full link' in status(), status())
    # saving only a part, and GIFs
    sent_=[]; real_add=api._queue.add; api._queue.add=lambda links,kind,quality,folder,cover,start,end: sent_.append((links[0][0],kind,quality,start,end))
    times=lambda: (pg.input_value('#from'),pg.input_value('#upto'),pg.inner_text('#length')); lit_=lambda: 'on' in (pg.get_attribute('#cut','class') or ''); here_=lambda: pg.evaluate("[...document.querySelectorAll('#trim .here')].map(e=>e.id).join()")
    def press(name,sign,n=1):
        for _ in range(n): pg.locator('#steps > div').nth(['1 min','15 s','5 s','1 s'].index(name)).locator('button').nth(0 if sign=='+' else 1).click()
    def go_(text='https://youtu.be/abc'): pg.fill('#url',text); pg.press('#url','Enter'); pg.wait_for_timeout(200); return sent_[-1] if sent_ else None
    check('no part unless you ask for one',go_()==('https://youtu.be/abc','mp4','1080',0,0) and not lit_(),sent_)
    pg.click('#cut'); check('the scissors open the panel',pg.is_visible('#trim') and times()==('0:00','','to the end') and pg.is_visible('#gifbox') and pg.inner_text('#becomes')=='MP4 1080p' and here_()=='from' and lit_(),times())
    press('1 min','+'); press('5 s','+'); check('plus and minus change the chosen time',times()[0]=='1:05',times()); pg.click('#upto'); press('1 min','+'); press('15 s','+',2); press('5 s','-'); check('End begins at Start, and has its own length',times()==('1:05','2:30','1 min 25 s') and here_()=='upto',times())
    pg.click('#trimok'); check('OK: the scissors stay lit and the line says it',not pg.is_visible('#trim') and lit_() and '1:05 to 2:30' in status() and pg.evaluate("document.activeElement.id")=='url',status())
    check('only that part is asked for, only once',go_()[3:]==(65,150) and not lit_() and go_()[3:]==(0,0),sent_[-2:])
    pg.click('#cut'); pg.fill('#from','90'); pg.press('#from','Tab'); pg.keyboard.type('1.02.03'); pg.keyboard.press('Enter'); check('times can be typed in many ways',lit_() and go_()[3:]==(90,3723),sent_[-1])
    pg.click('#cut'); pg.fill('#from','soon'); pg.press('#from','Enter'); check('not a time: says so, stays open',pg.is_visible('#trim') and 'like 1:05' in pg.inner_text('#hint') and pg.get_attribute('#from','class')=='odd'); pg.fill('#from',''); pg.press('#from','Enter'); check('nothing typed is no part',not lit_() and not pg.is_visible('#trim'))
    pg.click('#cut'); pg.fill('#from','1:00'); pg.fill('#upto','2:00'); press('1 min','-',2); check('End moved before Start takes Start back',times()[0]=='0:00',times()); press('1 s','-',5); check('nothing goes below zero',times()[0]=='0:00' and times()[1]!='0:00',times())
    pg.fill('#upto','2:00'); pg.click('#from'); press('1 min','+',3); check('Start moved past End takes End along',times()==('3:00','4:00','1 min'),times()); pg.press('#from','ArrowUp'); pg.press('#from','ArrowDown'); pg.press('#from','ArrowDown'); check('the arrow keys: one second',times()[0]=='2:59',times())
    pg.click('#trimno'); check('"Don\'t trim" forgets it',not lit_() and go_()[3:]==(0,0))
    b_=pg.locator('#steps button').nth(6).bounding_box(); pg.click('#cut'); b_=pg.locator('#steps button').nth(6).bounding_box(); pg.mouse.move(b_['x']+8,b_['y']+6); pg.mouse.down(); pg.wait_for_timeout(1500); pg.mouse.up(); held_=times()[0]; pg.wait_for_timeout(400); check('a button that is held keeps counting, and stops',int(held_.split(':')[1])>=5 and times()[0]==held_,(held_,times())); pg.keyboard.press('Escape')
    check('Escape leaves everything as it was',not lit_() and not pg.is_visible('#trim'))
    pg.select_option('#type','gif'); check('GIF opens the panel at once, without the switch',pg.is_visible('#trim') and times()==('0:00','0:15','15 seconds') and not pg.is_visible('#gifbox') and pg.is_disabled('#quality') and pg.inner_text('#becomes')=='',times())
    press('1 min','+',3); press('15 s','+'); check('GIF: End comes along with Start',times()==('3:15','3:30','15 seconds'),times()); pg.click('#upto'); press('5 s','-'); check('GIF: End back makes it shorter',times()==('3:15','3:25','10 seconds'),times()); press('1 min','+'); check('GIF: End far ahead takes Start along, never over 15 seconds',times()==('4:10','4:25','15 seconds'),times()); press('1 min','-',4); check('GIF: and back again',times()==('0:10','0:25','15 seconds'),times())
    pg.fill('#upto',''); pg.press('#upto','Tab'); check('GIF: an empty End is 15 seconds later',times()[1]=='0:25',times())
    pg.click('#trimok'); check('a GIF of that part',go_()==('https://youtu.be/abc','gif','1080',10,25) and pg.input_value('#type')=='gif',sent_[-1])
    was_=len(sent_); go_(); check('GIF is still picked: the next link asks for its part first',len(sent_)==was_ and pg.is_visible('#trim') and times()[0]=='0:00'); press('5 s','+'); pg.click('#trimok'); pg.wait_for_timeout(200); check('and OK starts it',len(sent_)==was_+1 and sent_[-1][1:]==('gif','1080',5,20) and pg.input_value('#url')=='',sent_[-1])
    go_(); pg.click('#trimno'); check('Cancel there starts nothing, and GIF stays',len(sent_)==was_+1 and pg.input_value('#type')=='gif' and pg.input_value('#url')!='')
    pg.select_option('#type','mkv'); pg.select_option('#type','gif'); pg.click('#trimno'); check('Cancel after picking GIF: the format from before is back, also next time',pg.input_value('#type')=='mkv' and api.get_choices()['type']=='mkv' and not lit_() and not pg.is_disabled('#quality'))
    pg.select_option('#type','gif'); pg.click('#status'); check('a click beside the panel means OK',not pg.is_visible('#trim') and lit_()); pg.select_option('#type','mp4'); check('another format: the part that was for the GIF is gone',not lit_() and go_()[1:]==('mp4','1080',0,0),sent_[-1])
    pg.click('#cut'); press('1 min','+'); pg.click('#upto'); press('1 min','+',2); pg.click('#makegif'); check('the switch: 15 seconds, and the format box goes along',times()==('1:00','1:15','15 seconds') and pg.input_value('#type')=='gif' and pg.inner_text('#becomes')=='GIF' and api.get_choices()['type']=='gif',times()); pg.click('#makegif'); check('and back',pg.input_value('#type')=='mp4' and pg.inner_text('#becomes')=='MP4 1080p'); pg.click('#makegif'); pg.click('#cut'); check('the scissors close it too, and it is a GIF',go_()[1:]==('gif','1080',60,75),sent_[-1])
    pg.click('#cut'); check('the scissors while GIF is picked: no switch',not pg.is_visible('#gifbox') and times()[2]=='15 seconds'); pg.keyboard.press('Escape'); pg.select_option('#type','mp4')
    pg.check('[value=mp3]'); pg.click('#cut'); check('a song can be cut too, but is never a GIF',pg.is_disabled('#makegif') and pg.inner_text('#becomes')=='MP3 192 kbps' and 'song' in pg.inner_text('#hint'),(pg.is_disabled('#makegif'),pg.inner_text('#becomes'),pg.inner_text('#hint'))); pg.fill('#from','42'); pg.click('#go'); pg.wait_for_timeout(200)
    pg.fill('#url','https://youtu.be/s'); pg.press('#url','Enter'); pg.wait_for_timeout(200); check('typed, and straight on to Download: it counts',sent_[-1][3:]==(42,0),sent_[-1]); pg.check('[value=mp4]'); pg.fill('#url',''); api._queue.add=real_add
    add(f'{B}/two.mp4'); idle(); pg.click('#clear'); pg.click('#cut'); pg.fill('#from','1'); pg.fill('#upto','2'); pg.click('#trimok'); add(f'{B}/two.mp4'); idle(); i_=api._queue.snapshot()['items'][0]; check('for real: one second of it, and the row says which',i_['state']=='done' and i_['cut']=='0:01 to 0:02' and os.path.exists(f'{OUT}/two (0.01-0.02).mp4') and 'Only this part: 0:01 to 0:02' in pg.locator('#list li').first.get_attribute('data-tip'),i_)

    # dragging what still has to be done to another place
    api._queue.clear_list(); api._queue.load_rows([dict(url=f'{B}/x{n}.mp4',kind='mp4',quality='1080',folder=OUT,name=f'Row {n}',read=True) for n in range(1,31)]); pg.wait_for_timeout(2300)
    order=lambda: [int(i['name'][4:]) for i in api._queue.snapshot()['items']]; seen_=lambda: [int(t[4:]) for t in pg.locator('#list .name').all_inner_texts()]
    mid=lambda n: (lambda b: (b['x']+60,b['y']+b['height']/2))(pg.locator('#list li',has=pg.get_by_text(f'Row {n}',exact=True)).bounding_box())
    def drag_(n,to,steps=8,end=True):
        x,y=mid(n); pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x,(y+to)/2,steps=steps); pg.mouse.move(x,to,steps=steps)
        if end: pg.mouse.up(); pg.wait_for_timeout(300)
    drag_(4,mid(2)[1]-4); check('a row can be dragged up',order()[:5]==[1,4,2,3,5] and seen_()==order(),(order(),seen_()))
    drag_(1,mid(3)[1]+4); check('and down',order()[:5]==[4,2,3,1,5] and seen_()==order(),order())
    was_=order(); drag_(2,mid(5)[1]+4,end=False); shown_=seen_(); lifted=pg.locator('#list li.held').inner_text(); pg.keyboard.press('Escape'); pg.mouse.up(); pg.wait_for_timeout(300)
    check('the list shows it while it is dragged, and Escape puts it back',shown_[:5]==[4,3,1,5,2] and 'Row 2' in lifted and order()==was_==seen_() and pg.locator('#list li.held').count()==0,(shown_,seen_()))
    x,y=mid(3); pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x+3,y+3); pg.mouse.up(); pg.wait_for_timeout(200); check('a click that wobbles moves nothing',order()==was_)
    x,y=mid(4); box_=pg.locator('#list').bounding_box(); pg.mouse.move(x,y); pg.mouse.down(); pg.mouse.move(x,y+30,steps=3); pg.mouse.move(x,box_['y']+box_['height']+20,steps=5); pg.wait_for_timeout(5000); bottom=pg.evaluate("(()=>{const l=document.getElementById('list');return l.scrollTop+l.clientHeight>=l.scrollHeight-2})()"); pg.mouse.up(); pg.wait_for_timeout(300)
    check('held at the bottom, a long list scrolls along, to the very end',bottom and order()[-1]==4 and seen_()==order(),(bottom,order()))
    pg.evaluate("document.getElementById('list').scrollTop=0"); tip_=lambda n: pg.locator('#list li',has=pg.get_by_text(f'Row {n}',exact=True)).get_attribute('data-tip'); check('its explanation says so',tip_(2).endswith('Drag it to change the order'))
    q_=api._queue; q_._items[0].state='downloading'; q_._changed.acquire(); q_._changed.release(); pg.wait_for_timeout(2300); now_=order(); drag_(now_[3],mid(now_[0])[1]-8); check('what is running stays first',order()[0]==now_[0] and order()[1]==now_[3],order())
    drag_(now_[0],mid(now_[2])[1]+4); check('and cannot be dragged itself',order()[0]==now_[0]); check('nor offers it','Drag' not in tip_(now_[0]))
    q_.move(q_._items[5].id,q_._items[0].id); check('asked any other way, the queue keeps to that too',order()[0]==now_[0] and len(order())==30); was_=order(); q_.move(12345,1); q_.move(q_._items[3].id,q_._items[3].id); check('a row that is not there, or in front of itself: nothing happens',order()==was_)
    q_.move(q_._items[3].id,None); check('no row to put it in front of: it goes last',order()[-1]==was_[3])
    drag_(order()[3],mid(order()[1])[1]+4,end=False); moving=q_._items[3]; moving_=moving.name; moving.state='downloading'; pg.wait_for_timeout(900); pg.evaluate('refresh()'); pg.wait_for_timeout(300); check('its turn comes while it is dragged: let go, no error',pg.locator('#list li.held').count()==0 and moving.name==moving_); pg.mouse.up()
    for i in q_._items: i.state='stopped'
    saved_=[r['name'] for r in q_.save_rows()]; check('the new order is kept for next time',saved_==[i['name'] for i in q_.snapshot()['items']]); q_.clear_list(); pg.wait_for_timeout(2300)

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
