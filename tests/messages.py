"""Messages and version label in every theme, at both window sizes."""
from common import *
import json, sys
from window import SMALLEST, THEMES
from playwright.sync_api import sync_playwright

TEXTS=["Paste a full link that starts with https://","Some of that wasn't a link, so I skipped it.",
 "Stopped. 112 saved, 13 failed, 375 not downloaded. Click \u21BB to download one.","That folder isn't there anymore. Pick another one with Browse.",
 "That file isn't there anymore. It was moved, renamed or deleted.","Your Mac couldn't open that file. Use the folder button instead."]
bad=0; n=0
with sync_playwright() as p:
    br=browser(p)
    for w,h in ((520,570),SMALLEST,(1200,800)):
        for t in THEMES:
            pg=br.new_page(viewport={'width':w,'height':h}); errs=[]; pg.on('pageerror',lambda e:errs.append(str(e)))
            pg.add_init_script("window.S={items:[],notice:{id:0,text:''},version:'10.12.1'};window.pywebview={api:{get_state:async()=>S,get_cover:async()=>true,get_theme:async()=>'"+t+"',get_folder:async()=>'C:\\\\Downloads',close:async()=>{window.closed_=1}}};addEventListener('DOMContentLoaded',()=>setTimeout(()=>dispatchEvent(new Event('pywebviewready')),30));")
            pg.goto(PAGE); pg.wait_for_timeout(500)
            for mode in ('notice',):
                for i,x in enumerate(TEXTS):
                    pg.evaluate("([x,i])=>{S={...S,notice:{id:i+1,text:x,sticky:true}}; return refresh()}",[x,i])
                    r=pg.evaluate("""()=>{const o=[],b=s=>document.querySelector(s).getBoundingClientRect(),s=document.querySelector('#status');
                      const hit=(a,c)=>{const x=b(a),y=b(c);return x.left<y.right-1&&y.left<x.right-1&&x.top<y.bottom-1&&y.top<x.bottom-1};
                      if(s.scrollHeight>s.clientHeight+1||s.scrollWidth>s.clientWidth+1)o.push('cut off');
                      for(const c of ['#go','#open','#mascot','#ver','.bar','#queue']) if(hit('#status',c)) o.push('status hits '+c);
                      for(const c of ['#go','#open','#queue','.bar']) if(hit('#ver',c)) o.push('version hits '+c);
                      if(b('#ver').width<10||b('#ver').left<b('#mascot').right) o.push('version misplaced'); if(b('#go').bottom>innerHeight+1) o.push('buttons off screen');
                      return [s.textContent,o]}""")
                    n+=1
                    if r[1] or r[0]!=x: bad+=1; print(w,h,t,mode,r)
            if w==520: pg.screenshot(path=str(SHOTS/f'u_{t}.png'))
            if errs: bad+=1; print(t,errs)
            pg.close()
    br.close()
print(n-bad,'of',n,'passed')
