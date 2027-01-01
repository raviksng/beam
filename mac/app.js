const $=id=>document.getElementById(id), all=s=>[...document.querySelectorAll(s)],admin=document.querySelector('meta[name=beam]').content
const key=admin||location.hash.slice(1)||localStorage.beam
if(!admin&&key)localStorage.beam=key
if(location.hash)history.replaceState(null,'','/')
const paths={up:'M6 15l6-6 6 6',down:'M6 9l6 6 6-6',left:'M15 6l-6 6 6 6',right:'M9 6l6 6-6 6',power:'M12 2v9 M6 5a9 9 0 1 0 12 0',home:'M3 10l9-8 9 8v11h-6v-7H9v7H3z',back:'M10 5l-7 7 7 7 M3 12h18',vol:'M3 9h4l6-5v16l-6-5H3z M17 8q4 4 0 8',play:'M4 5l9 7-9 7z M16 5v14 M21 5v14'}
for(const b of all('[data-icon]'))b.insertAdjacentHTML('afterbegin','<svg viewBox="0 0 24 24"><path d="'+paths[b.dataset.icon]+'"/></svg>')
const headers={Authorization:'Bearer '+key,'Content-Type':'application/json'}
let mode=0,expanded=false,installed=[],prev='',last='',busy=false
const msg=x=>$('msg').textContent=x
function browse(on){
 document.body.classList.toggle('browse',on)
 all('#mobilebar button').forEach((b,i)=>b.classList.toggle('active',i===+on))
}
all('#mobilebar button').forEach((b,i)=>b.onclick=()=>browse(!!i))
function choose(i){
 mode=i; all('.modes button').forEach((b,j)=>b.classList.toggle('active',i===j))
 $('query').placeholder=['Play jazz on YouTube','Search YouTube','Type into active TV field'][i]
 $('send').textContent=['Send','Find','Type'][i];$('results').replaceChildren()
}
all('.modes button').forEach((b,i)=>b.onclick=()=>{choose(i);$('query').focus()})
$('typeBtn').onclick=()=>{browse(true);choose(2);$('query').focus()}
$('setup').onclick=()=>{$('help').open=true;$('help').scrollIntoView({behavior:'smooth'})}
if(admin){$('galleryLink').hidden=false;$('desktop').hidden=false;$('qr').src='/qr'}
$('copy').onclick=async()=>{let t=$('watchlink');t.type='text';t.focus();t.select();try{await navigator.clipboard.writeText(t.value);$('copy').textContent='Copied'}catch{$('copy').textContent='Tap Copy in the selection'}}
const colors={YouTube:'#4b222d',Netflix:'#521b27','Disney+':'#105170','Prime Video':'#12518a',Hulu:'#143e37',Peacock:'#48385a',TV:'#33384f',Music:'#a52d55',Photos:'#674c49'}
function render(){
 const names=[...new Set([...Object.keys(colors).filter(x=>installed.includes(x)),...installed])]
 $('apps').replaceChildren()
 for(let a of names.slice(0,expanded?99:9)){
  let b=document.createElement('button');b.className='tile';b.dataset.name=a
  b.textContent=a==='TV'?'Apple TV':a;b.style.setProperty('--brand',colors[a]||'#38374b')
  b.onclick=()=>send('open '+a);$('apps').append(b)
 }
 $('more').textContent=expanded?'Less':'All apps'
}
$('more').onclick=()=>{expanded=!expanded;render()}
async function refresh(){
 try{
 let r=await fetch('/state',{headers,signal:AbortSignal.timeout(6000)})
 if(!r.ok)throw Error('Scan the QR code on your Mac to pair this phone.')
 let d=await r.json()
 $('state').textContent=d.tv?(d.power==='Off'?'Standby':'Connected'):d.status
 $('state').className=d.tv?'on':''
 $('watchlink').value=d.base+'/say/'+key
 $('typeBtn').textContent=d.typing?'Type now':'Keyboard'
 $('typeBtn').classList.toggle('accent',d.typing)
 if(prev!==d.status){msg(d.tv?'Ready · Apple TV 4K':d.status);prev=d.status}
 if(last!==JSON.stringify(d.apps)){installed=d.apps;last=JSON.stringify(installed);render()}
 }catch(e){$('state').textContent='Offline';$('state').className='';prev='';msg(e.message.startsWith('Scan')?e.message:'Mac unavailable. Check Wi-Fi and wake your Mac.')}
}
async function send(query,search=false){
 if(!query.trim())return
 if(query==='sleep'&&!confirm('Put the Apple TV to sleep?'))return
 msg(search?'Searching YouTube…':'Sending…')
 try{
 let r=await fetch('/command',{headers,method:'POST',body:JSON.stringify({query,search}),signal:AbortSignal.timeout(38000)})
 if(!r.ok){msg(await r.text());return}
 if(search){
  let items=await r.json();$('results').replaceChildren()
  for(let v of items){let b=document.createElement('button'),sub=document.createElement('small');b.textContent=v.title;sub.textContent=v.channel;b.append(sub);b.onclick=()=>send('https://youtu.be/'+v.id);$('results').append(b)}
  msg(items.length?'Choose a video to send to Living Room.':'No matches.')
 }else msg(await r.text())
 }catch{msg('Could not reach Beam. Check Wi-Fi.')}
}
document.querySelector('form').onsubmit=e=>{e.preventDefault();send((mode===2?'type ':'')+$('query').value,mode===1)}
for(let b of all('[data-q]'))if(!b.closest('#pad'))b.onclick=()=>send(b.dataset.q)
let pointer=null
$('pad').onpointerdown=e=>{if(!e.isPrimary)return;pointer=[e.clientX,e.clientY,e.target.closest('button')?.dataset.q||'select'];$('pad').setPointerCapture(e.pointerId)}
$('pad').onpointercancel=()=>pointer=null
$('pad').onpointerup=e=>{
 if(!pointer||!e.isPrimary)return
 let [x,y,q]=pointer;pointer=null;x=e.clientX-x;y=e.clientY-y
 if(Math.max(Math.abs(x),Math.abs(y))>22)q=Math.abs(x)>Math.abs(y)?(x>0?'right':'left'):(y>0?'down':'up')
 send(q)
}
$('pad').onclick=e=>{if(!e.detail&&e.target.closest('button'))send(e.target.closest('button').dataset.q)}
document.onkeydown=e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||e.target.matches('input,textarea,select'))return
 if(e.target.matches('button,summary,a')&&['Enter',' '].includes(e.key))return
 let q={ArrowLeft:'left',ArrowRight:'right',ArrowUp:'up',ArrowDown:'down',Enter:'select',Escape:'back',' ':'play_pause',h:'home'}[e.key]
 if(q){e.preventDefault();if(!e.repeat)send(q)}
}
refresh();setInterval(()=>{if(!document.hidden)refresh()},4500);window.onfocus=refresh
