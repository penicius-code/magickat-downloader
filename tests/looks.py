"""What the looks tests check, for a browser (themes.py, messages.py) and for the real window (real_window.py)."""
from downloader import REASONS
from window import SMALLEST
# the usual size, the smallest, and every odd shape someone could drag it into
SIZES=((520,570),SMALLEST,(SMALLEST[0],1000),(1500,SMALLEST[1]),(777,641),(1920,1040))
def it(i,name,state,pct=0,tag="MP4 1080p",existed=False,error=""):
    return dict(id=i,name=name,tag=tag,state=state,percent=pct,speed=3400000 if state=="downloading" else 0,eta=83,part="",error=error,existed=existed,saved=state=="done",size=104448000*i if state=="done" else 0)
ITEMS=[it(1,"01 - How to make sourdough at home","done"),it(2,"A very long video title that will definitely not fit on one single line of the list","done",existed=True,tag="MP3 320, no cover"),
 it(3,"Private one","failed",tag="MP3 320",error="This video is private."),it(4,"Lo-fi beats to study to","downloading",64),it(5,"Cat compilation 2026","waiting",tag="Original 1080p"),it(6,"https://youtu.be/dQw4w9WgXcQ","reading",tag="Original"),it(7,"Stopped one","stopped")]
CHOICES="{kind:'mp4',type:'mp4',sound:'mp3',quality:'1080',rate:'192'}"
DONE=[it(n,f"0{n} - Song number {n}","done",tag="Opus, no cover" if n%2 else "MKV 2160p60",existed=True) for n in range(1,10)]
# picks Video ("mp4") or Audio ("mp3")
KIND="k=>{document.querySelector(`[name=kind][value=${k}]`).checked=true; showOptions()}"
# what the page looks like right now: {out: everything that is wrong, ...}
LAYOUT="""()=>{const out=[];const box=s=>document.querySelector(s).getBoundingClientRect(), $$=s=>[...document.querySelectorAll(s)];
                  const video=!!document.querySelector('[value=mp4]').checked, names=['#url','#cut','#help',...(video?['#type','#quality']:['#sound','#rate','#coverbox']),'#folder','#browse','#queue','.bar','#status','#mascot','#go','#open','#clear','#stop','#list'];
                  for(const n of names){const b=box(n); if(b.right>innerWidth+1||b.bottom>innerHeight+1||b.left<-1||b.top<-1) out.push(n+' outside window'); if(b.width<8||b.height<4) out.push(n+' collapsed '+Math.round(b.width)+'x'+Math.round(b.height));}
                  const hit=(a,b)=>{const x=box(a),y=box(b);return x.left<y.right-1&&y.left<x.right-1&&x.top<y.bottom-1&&y.top<x.bottom-1};
                  for(const o of ['.bar','#status','#go','#open','#queue']) if(hit('#mascot',o)) out.push('cat overlaps '+o);
                  for(const [a,b] of [['#queue','.bar'],['#queue','#status'],['#queue','#go'],['.bar','#status'],['#status','#go'],['#clear','#list']]) if(hit(a,b)) out.push(a+' overlaps '+b);
                  for(const b of $$('button.b')) if(b.getClientRects().length&&(b.scrollHeight>b.clientHeight+3||b.scrollWidth>b.clientWidth+1)) out.push('button text cut off: '+b.textContent);
                  if(new Set($$('main fieldset:not(#book)').map(f=>Math.round(f.getBoundingClientRect().right))).size>1) out.push('boxes uneven');
                  for(const l of $$('fieldset label')) if(l.getBoundingClientRect().height>24) out.push('label wraps: '+l.textContent.trim());
                  // the options: everything beside each other, and nothing moves or changes its size when another one is picked
                  { const line=[...$$('fieldset label'),...['#help','#type','#sound','#rate','#quality'].map(s=>document.querySelector(s))].filter(e=>e.getClientRects().length).map(e=>e.getBoundingClientRect()).sort((a,b)=>a.left-b.left);
                    line.slice(1).forEach((b,i)=>{if(b.left<line[i].right-(b.left>box('#help').left?0:6)) out.push('the options overlap')});
                    if(!video&&box('#coverbox').right>box('#help').left-3) out.push('switch hits the question mark'); if(!video&&box('#rate').width<83) out.push('MP3 quality too narrow');
                    const pen=document.createElement('canvas').getContext('2d'), all=()=>$$('main fieldset, main label, main button, main select, main input, #bar, #status, #list').filter(e=>e.getClientRects().length&&!e.closest('#list li')).map(e=>{const b=e.getBoundingClientRect();return (e.id||e.textContent.trim())+' '+[b.left,b.top,b.right,b.bottom].map(x=>Math.round(x*2)/2)});
                    const before=all(), T=document.querySelector(video?'#type':'#sound'), Q=document.querySelector(video?'#quality':'#rate'), old=[T.value,Q.value];
                    for(const t of [...T.options].map(o=>o.value)) for(const q of [...Q.options].map(o=>o.value)){ T.value=t; Q.value=q; showOptions(); const moved=all().filter((x,i)=>x!=before[i]); if(moved.length) out.push(t+' '+q+' moves '+moved[0]);
                      if(Q.disabled!=(video?t=='gif':t!='mp3')) out.push(t+' quality box'); if(!video&&(document.querySelector('#cover').disabled!=(t=='wav'))) out.push(t+' cover switch');
                      for(const s of [T,Q]){const c=getComputedStyle(s); pen.font=c.fontWeight+' '+c.fontSize+' '+c.fontFamily; const w=pen.measureText(s.selectedOptions[0].text).width, room=s.clientWidth-parseFloat(c.paddingLeft)-parseFloat(c.paddingRight)-20; if(w>room+1) out.push('cut off in its box: '+s.selectedOptions[0].text);} }
                    [T.value,Q.value]=old; showOptions(); }
                  // what opens on top of the window is dark in the dark themes and white in the others, and can be read in all of them
                  const rgb=c=>(c.match(/[\\d.]+/g)||[0,0,0,0]).map(Number), light=c=>{const [r,g,b]=rgb(c).map(v=>(v/=255)<=.03928?v/12.92:((v+.055)/1.055)**2.4); return .2126*r+.7152*g+.0722*b;};
                  const tone=p=>/deck|nightamp|bubblegum|portal|cleargreen|scene/.test($('theme').href)?light(getComputedStyle(p).backgroundColor)<.05:getComputedStyle(p).backgroundColor=='rgb(255, 255, 255)';
                  const pale=(p,name)=>[p,...p.querySelectorAll('*')].filter(e=>e.getClientRects().length&&(e.type=='text'&&e.value||[...e.childNodes].some(t=>t.nodeType==3&&t.data.trim()))).flatMap(e=>{ let on=e; while(on!=p&&rgb(getComputedStyle(on).backgroundColor)[3]===0) on=on.parentElement;
                    const a=light(getComputedStyle(e).color), b=light(getComputedStyle(on).backgroundColor), c=(Math.max(a,b)+.05)/(Math.min(a,b)+.05); return c<(/trimok/.test(e.id)?3.9:4.5)?[name+': '+(e.textContent||e.id).trim().slice(0,20)+' is too pale '+c.toFixed(1)]:[]; });
                  { const m=$('menu'), was=m.hidden; m.hidden=false; if(!tone(m)) out.push('menu: wrong color'); out.push(...pale(m,'menu')); m.hidden=was; $('asktext').textContent='Sure?'; $('ask').hidden=false; { const d=document.querySelector('.dialog'), a=light(getComputedStyle($('asktext')).color), b=light(getComputedStyle(d).backgroundColor); if((Math.max(a,b)+.05)/(Math.min(a,b)+.05)<7) out.push('the question is too pale'); } $('ask').hidden=true; $('asktext').textContent=''; }
                  // the question mark and its panel
                  document.querySelector('#help').click(); { const a=box('#about'), m=box('#help'), p=document.querySelector('#about'); if(a.left<0||a.right>innerWidth||a.bottom>innerHeight||a.width<250||a.top<m.bottom) out.push('explanation outside window');
                    if(!tone(p)) out.push('explanation: wrong color'); out.push(...pale(p,'explanation')); if($$('#about dt').filter(e=>e.getClientRects().length).length!=4) out.push('not every type explained'); } document.querySelector('#help').click();
                  // the panel to pick a part with, opened by the scissors and by GIF
                  for(const by of ['cut',...(video?['box']:[])]){ const T=document.querySelector('#type'), old=T.value; if(by=='box') T.value='gif'; showOptions(); openTrim(by); setTime(true,359999); panel.end=null; showTrim();
                    const p=document.querySelector('#trim'), a=box('#trim'), at=box(by=='box'?'#type':'#cut'); if(a.left<0||a.right>innerWidth||a.bottom>innerHeight||a.top<at.bottom-1&&innerHeight>470) out.push(by+' panel outside window');
                    if(!tone(p)||p.scrollWidth>p.clientWidth+1) out.push(by+' panel: wrong color, or too full'); out.push(...pale(p,by+' panel')); const line=[...p.querySelectorAll('#steps>div')].map(e=>e.getBoundingClientRect()); if(line.length!=4||line.some(b=>b.top!=line[0].top)||line.slice(1).some((b,i)=>b.left<line[i].right+4)) out.push(by+' steps do not fit');
                    for(const e of p.querySelectorAll('button,input,#hint,#length,h2 *')){ if(!e.getClientRects().length||e.id=='makegif') continue; const b=e.getBoundingClientRect(); if(b.left<a.left+8||b.right>a.right-8||b.bottom>a.bottom-6) out.push(by+' panel: '+(e.id||e.textContent)+' sticks out'); if(e.id=='hint'&&b.height>18) out.push(by+' hint wraps');
                      if(e.tagName=='BUTTON'){const c=getComputedStyle(e); if(c.color==c.backgroundColor||e.scrollWidth>e.clientWidth+1) out.push(by+' button '+e.textContent)} }
                    if(document.querySelector('#gifbox').getClientRects().length!=(by=='cut')) out.push(by+' panel: the GIF switch'); closeTrim('back'); part={start:0,end:null,set:false,forGif:false}; T.value=old; showOptions(); showPart(); }
                  // the cat that comes out of its circle when it is petted covers no button, and the circle stays as it is
                  { const m=$('mascot'), c=m.querySelector('.cat'), was=box('#mascot'), ring=box('#mascot .ring'); c.style.transition='none'; comeOut(); m.classList.add('happy');
                    const r=[...m.querySelectorAll('.head,.body,.flame>path')].map(e=>e.getBoundingClientRect()), b={left:Math.min(...r.map(x=>x.left)),right:Math.max(...r.map(x=>x.right)),top:Math.min(...r.map(x=>x.top)),bottom:Math.max(...r.map(x=>x.bottom))};
                    if(b.bottom-b.top<110||b.bottom-b.top>150||b.left<0||b.top<0||b.right>innerWidth||b.bottom>innerHeight) out.push('the happy cat does not fit '+Math.round(b.bottom-b.top));
                    if(b.top>ring.top-20||getComputedStyle(m.querySelector('.frame')).clipPath!='none') out.push('the happy cat stays in its circle'); if(['left','top','width','height'].some(k=>Math.abs(box('#mascot')[k]-was[k])>.1||Math.abs(box('#mascot .ring')[k]-ring[k])>.1)) out.push('the circle changes with the happy cat');
                    for(const o of ['#go','#open','#clear','#stop','#browse','#themes']){ const y=box(o); if(b.left<y.right-1&&y.left<b.right-1&&b.top<y.bottom-1&&y.top<b.bottom-1) out.push('the happy cat covers '+o); } m.classList.remove('happy','out'); m.offsetWidth; c.style.transition=''; }
                  // history, stats and achievements, with a lot in them
                  { const goal=(n,o)=>({id:['first','lives','secret'][n%3],name:'Purrpetual motion',text:'Save 100 hours of playing time',earned:n<6,goal:n%3?1000:0,now:212.5,...o}), ask_=showBook, keep_=state; showBook=()=>{}; $('url').blur();
                    const rows=[...Array(12)].map((_,n)=>({id:n+1,name:n%2?'A very long video title that will definitely not fit on one single line':'Short',tag:n%2?'MP3 320, no cover':'MP4 2160p60',site:'YouTube',at:1.8e9-n*50000,size:1.5e9,cut:''}));
                    const fill={history:()=>{past={rows,more:false,all:4999,on:true}; const g=lookForLost; lookForLost=()=>{}; lost=new Set([3]); drawHistory(); lookForLost=g;}, achievements:()=>drawGoals([...Array(16)].map((_,n)=>goal(n))),
                      stats:()=>drawStats({count:12345,songs:9876,bytes:9.9e14,seconds:9e7,months:[...Array(12)].map((_,n)=>['2027-'+String(n+1).padStart(2,'0'),n==4?1234:n*30]),sites:[['some-long-site-name.example.com',12000],['TikTok',300],['Others',45]],types:[['Original',12000],['MP4',300],['WebM',45]],longest:['A very long video title that will definitely not fit on one single line',11520],busiest:['2027-09-28',1234]})};
                    for(const p of ['history','stats','achievements']){ openBook(p); fill[p](); const b=box('#pages'), q=box('#book');
                      if(b.height<(innerHeight<500?110:150)) out.push(p+': too small '+Math.round(b.height)); if(b.left<0||b.right>innerWidth||q.bottom>box('.bar').top) out.push(p+' does not fit'); if($('pages').scrollWidth>$('pages').clientWidth+1) out.push(p+' is too wide');
                      const line=$$('#tabs button').map(e=>e.getBoundingClientRect()); if(line.some(r=>r.top!=line[0].top||r.right>q.right+1)||line.slice(1).some((r,i)=>r.left<line[i].right+2)) out.push(p+': the tabs do not fit');
                      for(const e of $$('#book button,#book label')) if(e.getClientRects().length&&!e.closest('#pages')&&(e.scrollWidth>e.clientWidth+1||e.getBoundingClientRect().height>31)) out.push(p+': cut off '+e.textContent.trim());
                      for(const e of $$('.nums b,.nums span,.goals b,.line b,.months em,.goals .far')) if(e.scrollWidth>e.clientWidth+1||e.classList.contains('far')&&e.getBoundingClientRect().height>16) out.push(p+': too long '+e.textContent);
                      const c=getComputedStyle($('pages')); if(c.color==c.backgroundColor) out.push(p+' cannot be read'); if(p=='history'){ const x=$$('#pages .icon.x').map(e=>Math.round(e.getBoundingClientRect().left)); if(new Set(x).size>1) out.push('history: columns uneven'); if($$('#pages li').some(l=>l.getBoundingClientRect().height>27)) out.push('history: a row is too high'); } }
                    state={...keep_,earned:[{number:++told,id:'types',name:'Purrpetual motion',text:'Save 100 hours of playing time'}]}; told--; closeBook(); $('toast').style.animation='none'; tell(); const t=box('#toast'); if(!t.width||t.left<0||t.right>innerWidth||t.bottom>innerHeight) out.push('the note about an achievement does not fit'); for(const o of ['#go','#open','#clear','#stop']) if(hit('#toast',o)) out.push('the note about an achievement covers '+o);
                    clearTimeout(telling); telling=0; state=keep_; $('toast').hidden=true; $('toast').style.animation=''; $('past').classList.remove('new'); showBook=ask_; lost=new Set(); const past_=box('#past'), th=box('#themes'), bar_=box('#topbar'); if(past_.right>th.left||past_.left<bar_.left+170) out.push('the history button does not fit'); }
                  if(document.querySelector('#clear').getBoundingClientRect().bottom>box('#queue').bottom+1) out.push('queue buttons spill out');
                  if(!video&&document.querySelector('#coverbox').innerText.trim()!=(innerWidth>(['chrome','bubblegum','scene'].some(t=>document.querySelector('#theme').href.includes(t))?550:519)?'Save album cover':'Cover')) out.push('switch text');
                  { const v=box('#ver'), m=box('#mascot'); if(v.left<m.right || v.bottom>m.bottom || m.bottom-v.bottom>14) out.push('version not beside the cat');
                    if(v.right>innerWidth||v.bottom>innerHeight||v.width<10) out.push('version cut off'); for(const o of ['.bar','#status','#go','#open','#queue']) if(hit('#ver',o)) out.push('version overlaps '+o); }
                  { const b=document.querySelector('.bar'), r=document.createRange(); r.selectNodeContents(b); const used=r.getBoundingClientRect(), all=b.getBoundingClientRect();
                    const spare=all.right-used.right; if(spare<4||spare>26||used.height>all.height) out.push('progress line does not fit: '+Math.round(spare)+' px left'); }
                  for(const b of $$('button,select,input:not([name=kind]):not(#cover):not(#keep)')){ const r=b.getBoundingClientRect(); if(!r.width||b.closest('#list')) continue;  // the window's edges must not cover any button
                    for(const [x,y] of [[r.left+3,r.top+r.height/2],[r.right-3,r.top+r.height/2],[r.left+r.width/2,r.top+2],[r.left+r.width/2,r.bottom-3]]){ const e=document.elementFromPoint(x,y); if(e&&e.classList.contains('edge')) out.push('edge covers '+(b.id||b.className)); } }
                  for(const li of $$('#list li')){ const a=[...li.querySelectorAll('.icon')].filter(x=>x.offsetWidth).pop().getBoundingClientRect(), l=document.querySelector('#list li .icon.x').getBoundingClientRect(); if(Math.abs(a.left-l.left)>1) out.push('columns uneven'); }
                  if(box('#list').height<70) out.push('list too small '+Math.round(box('#list').height));
                  const s=document.querySelector('#status'); if(s.scrollHeight>s.clientHeight+1) out.push('status text cut off');
                  return {out, text:s.textContent, lines:Math.round(s.scrollHeight), list:Math.round(box('#list').height), cat:Math.round(box('#mascot').height)}}"""

# opens every small explanation and says what is wrong with them
TIPS="""()=>{const out=[],inside=(b,what)=>{if(b.left<0||b.top<0||b.right>innerWidth||b.bottom>innerHeight)out.push(what+' leaves the window')};let n=0;
  const cut=e=>e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1;
  for(const s of ['#go','#open','#browse','#themes']) if(document.querySelector(s).dataset.tip) out.push(s+' explains what everybody knows');
  if(document.querySelector('[title]')) out.push('an explanation that Windows draws');
  const known=[...document.querySelectorAll('[data-tip]')].filter(e=>e.getClientRects().length&&e.dataset.tip);
  for(const e of known){const name=(e.id||e.className||e.tagName)+': '; e.scrollIntoView({block:'nearest'}); tip.on=e; tip.x=e.getBoundingClientRect().left+9; showTip(); const box=document.getElementById('tip'), t=box.getBoundingClientRect(), b=e.getBoundingClientRect(); n++;
    if(box.hidden||!t.width){out.push(name+'nothing to see');continue} inside(t,name+'the tip'); if(cut(box))out.push(name+'the tip is cut off');
    if(t.left<b.right-1&&b.left<t.right-1&&t.top<b.bottom-1&&b.top<t.bottom-1)out.push(name+'the tip covers what it explains');
    const c=getComputedStyle(box); if(c.color===c.backgroundColor)out.push(name+'the tip cannot be read'); hideTip(); if(!box.hidden)out.push(name+'the tip stays');}
  tip.on=null; return [n,out]}"""

TEXTS=["Stopped. 112 saved, 13 failed, 375 not downloaded. Click Start all to go on.",
 "Your last folder isn't there, so files go to Downloads for now.","128 downloads from last time are waiting. Click Start all to go on.",
 # what the page and window.py join when the app opens
 "Your last folder isn't there, so files go to Downloads for now. 128 downloads are waiting.",
 "Your settings couldn't be saved. Try again in a moment.","The history couldn't be saved. Is the disk full?",
 "Only this part of the next download: 10:59:59 to 11:59:59.","Only this part of the next GIF: 10:59:45 to 11:00:00.",
 "That isn't a video or a song, so it wasn't opened. Use the folder button instead.","Your Mac couldn't open that file. The free app VLC plays almost anything.",
 "www.instagram.com is blocking this Mac for now, so I stopped its other downloads. Try again in a few hours.",*(text for _,text in REASONS)]
# far too long for the line: the box must stay as it is, and all of it is in the explanation
TOO_LONG=["Something the site said that nobody has seen before, word for word. "*4,"x"*250]
# [the text on the status line, everything that is wrong]. The first call remembers where everything is; no message may move anything.
MESSAGE="""()=>{const o=[],b=s=>document.querySelector(s).getBoundingClientRect(),s=document.querySelector('#status');
                      const hit=(a,c)=>{const x=b(a),y=b(c);return x.left<y.right-1&&y.left<x.right-1&&x.top<y.bottom-1&&y.top<x.bottom-1};
                      const over=s.scrollHeight>s.clientHeight+1||s.scrollWidth>s.clientWidth+1; if(over&&s.dataset.tip!==s.textContent)o.push('cut off'); if(!over&&s.dataset.tip)o.push('explains itself for nothing');
                      const at=['#queue','#list','.bar','#status','#go','#open'].map(c=>{const r=b(c);return c+' '+[r.left,r.top,r.right,r.bottom].map(x=>Math.round(x*2)/2)}), key=innerWidth+document.querySelector('#theme').href; window.PLACES=window.PLACES||{};
                      const was=PLACES[key]=PLACES[key]||at, moved=at.filter((x,i)=>x!==was[i]); if(moved.length) o.push('moves '+moved);
                      for(const c of ['#go','#open','#mascot','#ver','.bar','#queue']) if(hit('#status',c)) o.push('status hits '+c);
                      for(const c of ['#go','#open','#queue','.bar']) if(hit('#ver',c)) o.push('version hits '+c);
                      if(b('#ver').width<10||b('#ver').left<b('#mascot').right) o.push('version misplaced'); if(b('#go').bottom>innerHeight+1) o.push('buttons off screen');
                      return [s.textContent,o,over]}"""
