from common import *
import json, sys
from window import THEMES
from looks import CHOICES, DONE, ITEMS, KIND, LAYOUT, SIZES, TIPS
from playwright.sync_api import sync_playwright
bad=0; n=0
with sync_playwright() as p:
    br=browser(p)
    for w,h in SIZES:
        for t in THEMES:
            for filled in (True,'done',False):
                pg=br.new_page(viewport={'width':w,'height':h})
                data=json.dumps(DONE if filled=='done' else ITEMS if filled else []); already='true' if filled=='done' else 'false'
                pg.add_init_script("window.pywebview={api:{get_state:async()=>({items:"+data+",notice:{id:0,text:''},updating:false,version:'10.12',test:true,already:"+already+"}),get_cover:async()=>true,get_choices:async()=>("+CHOICES+"),set_choices:async()=>{},get_theme:async()=>'"+t+"',get_folder:async()=>'C:\\\\Somewhere\\\\quite long\\\\Downloads'}};addEventListener('DOMContentLoaded',()=>setTimeout(()=>dispatchEvent(new Event('pywebviewready')),30));")
                pg.goto(PAGE); pg.wait_for_timeout(500)
                if w==520 and not filled:  # the buttons at the top answer to the mouse (the other three belong to macOS)
                    pg.mouse.move(200,300); pg.wait_for_timeout(200); shot=lambda: pg.screenshot(clip=dict(x=370,y=0,width=150,height=40)); calm=shot(); looks=[calm]
                    tops=('#themes',)
                    for button in tops:
                        pg.hover(button); pg.wait_for_timeout(200); looks.append(shot())
                    n+=1; bad+=len(set(looks))<=len(tops)
                    if len(set(looks))<=len(tops): print(t,'a button does not react to the mouse')
                    for i,x in enumerate(looks): (SHOTS/f'h_{t}_{i}.png').write_bytes(x)
                    pg.mouse.move(200,300)
                if w==520 and filled is True:  # and so does everything else you can click
                    pg.mouse.move(200,12); pg.wait_for_timeout(250); shot=lambda: pg.evaluate("['#go','#clear','#quality','#type','#list li','[value=mp3]','#help'].map(s=>{const c=getComputedStyle(document.querySelector(s));return c.filter+c.boxShadow+c.backgroundColor+c.backgroundImage+c.borderColor})"); calm=shot(); dead=[]
                    for i,s in enumerate(('#go','#clear','#quality','#type','#list li','label:has([value=mp3])','#help')):
                        pg.hover(s,position=dict(x=9,y=9)); pg.wait_for_timeout(220); now=shot(); dead+=[s] if now[i]==calm[i] else []
                        pg.screenshot(path=str(SHOTS/f'm_{t}_{i}.png'))
                    n+=1; bad+=bool(dead); pg.mouse.move(200,12)
                    if dead: print(t,'does not react to the mouse:',dead)
                out=['video: '+x for x in pg.evaluate(LAYOUT)['out']] if filled is True else []
                if filled is True:
                    out+=['video: '+x for x in pg.evaluate(TIPS)[1]]
                    if h!=1000: pg.screenshot(path=str(SHOTS/f't_{t}_v_{w}.png'))
                if filled: pg.evaluate(KIND,'mp3'); pg.wait_for_timeout(150)
                r=pg.evaluate(LAYOUT); tips=pg.evaluate(TIPS) if filled is True else [0,[]]; r['out']+=out+tips[1]
                n+=1; bad+=bool(r['out'] or (filled=='done' and 'Suggestion' not in r['text']))
                if filled=='done':
                    print(f"  tip {w}x{h} {t:11}", '; '.join(r['out']) or 'ok', '' if 'Suggestion' in r['text'] else 'MISSING TIP')
                    if (w,h) in SIZES[:2] or w==777: pg.screenshot(path=str(SHOTS/f"t_{t}_d_{w}.png"))
                    pg.close(); continue
                if filled: print(f"{w}x{h} {t:11} list {r['list']}px cat {r['cat']}px", '; '.join(r['out']) or 'ok')
                elif r['out']: print(f"{w}x{h} {t} EMPTY", r['out'])
                if h!=1000: pg.screenshot(path=str(SHOTS/f"t_{t}_{'f' if filled else 'e'}_{w}.png"))
                pg.close()
    br.close()
print(n-bad,'of',n,'passed')
