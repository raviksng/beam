"""Beam's local Apple TV controller. No web service receives pairing credentials."""
import asyncio, json, os, re, secrets, subprocess, ipaddress, logging, socket
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
import aiohttp
import pyatv
from pyatv.const import Protocol,KeyboardFocusState,PowerState
from aiohttp import web
os.umask(0o077)
logging.basicConfig(level=logging.CRITICAL)
root=Path(__file__).resolve().parent
key=(root/'pair').read_text().strip()
assert len(key)>24
tvfile=root/'tvkey'
if not tvfile.exists():tvfile.write_text(secrets.token_urlsafe(32))
tvkey=tvfile.read_text().strip()
tvhost=None
port=int(os.getenv('BEAM_PORT','18765'))
host=subprocess.check_output(['/usr/sbin/scutil','--get','LocalHostName'],text=True).strip()+'.local'
name='Living Room (2)'
proto=Protocol.Companion
tv=None
apps={}
status='Looking for Apple TV'
lock=asyncio.Lock()
def ip():
 try:return subprocess.check_output(['/usr/sbin/ipconfig','getifaddr','en0'],text=True,stderr=subprocess.DEVNULL).strip()
 except Exception:return '127.0.0.1'
addr=ip()
def clean(x):return re.sub('[^a-z0-9]','',x.lower())
aliases={'disney':'disney','disneyplus':'disney','appletv':'tv','appletvplus':'tv','applemusic':'music','amazonprime':'primevideo','amazonprimevideo':'primevideo','prime':'primevideo','you tube':'youtube','hbomax':'max'}
def appid(x):
 a=clean(x)
 return aliases.get(a,a)
class Listener:
 def __init__(self,obj):self.obj=obj
 def connection_lost(self,exc):self.connection_closed()
 def connection_closed(self):
  if tv is self.obj:drop()
def drop():
 global tv,status
 old,tv=tv,None
 status='Reconnecting'
 if old:old.close()
async def ensure():
 global tv,apps,status,listener,tvhost
 if tv:return tv
 loop=asyncio.get_running_loop()
 found=await pyatv.scan(loop,timeout=3)
 pinfile=root/'device'
 ident=pinfile.read_text().strip() if pinfile.exists() else None
 cfg=next((c for c in found if (c.identifier==ident if ident else c.name==name) and c.get_service(proto)),None)
 if not cfg:raise ValueError('Living Room is offline. Keep the Apple TV and Mac on the same Wi-Fi.')
 cfg.set_credentials(proto,json.loads((root/'livingroom.json').read_text()))
 obj=await asyncio.wait_for(pyatv.connect(cfg,loop,protocol=proto),10)
 try:installed=await asyncio.wait_for(obj.apps.app_list(),7)
 except Exception:obj.close();raise
 if cfg.identifier and not ident:pinfile.write_text(cfg.identifier)
 apps={a.name:a.identifier for a in installed}
 tvhost=str(cfg.address)
 tv=obj;listener=Listener(obj);tv.listener=listener
 status='Connected'
 print('Connected to Living Room',flush=True)
 return tv
def focused():
 return bool(tv and tv.keyboard.text_focus_state==KeyboardFocusState.Focused)
async def monitor():
 global addr,status,apps
 count=0
 while True:
  try:
   addr=ip()
   async with lock:
    if not tv:await ensure()
    elif count%6==0:
     apps={a.name:a.identifier for a in await asyncio.wait_for(tv.apps.app_list(),6)}
  except Exception as e:
   print('Reconnect',type(e).__name__,flush=True)
   drop()
  count+=1
  await asyncio.sleep(10 if tv else 6)
async def videos(q,n=4):
 proc=await asyncio.create_subprocess_exec('/opt/homebrew/bin/yt-dlp','--ignore-config','--no-cache-dir','--flat-playlist','--dump-json',f'ytsearch{n}:'+q,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
 try:out,_=await asyncio.wait_for(proc.communicate(),17)
 except asyncio.TimeoutError:
  proc.kill();await proc.wait();raise ValueError('YouTube timed out. Try a video link.')
 items=[json.loads(x) for x in out.splitlines()]
 return [dict(title=i['title'],channel=i.get('channel') or i.get('uploader') or '',id=i['id']) for i in items if re.fullmatch('[a-zA-Z0-9_-]{11}',i.get('id',''))]
def link(q):
 u=urlsplit(q)
 h=(u.hostname or '').removeprefix('www.').removeprefix('m.')
 if u.scheme!='https' or u.username or u.port:raise ValueError('Use a direct HTTPS title link.')
 if h in ['youtube.com','youtu.be']:
  vid=parse_qs(u.query).get('v',[''])[0] or u.path.split('/')[-1]
  if not re.fullmatch('[a-zA-Z0-9_-]{11}',vid):raise ValueError('Send a specific YouTube video.')
  return 'https://www.youtube.com/watch?v='+vid
 if h not in ['netflix.com','disneyplus.com','tv.apple.com','primevideo.com','hulu.com','peacocktv.com','play.max.com','play.hbomax.com']:raise ValueError('Unsupported title link.')
 return q
commands={'back':'menu','go back':'menu','ok':'select','resume':'play','play pause':'play_pause','louder':'volume_up','quieter':'volume_down','volume up':'volume_up','volume down':'volume_down','go home':'home'}
async def act(q):
 import time
 s=' '.join(q.lower().strip(' .?!').split())
 slideshow={'next photo':'next','previous photo':'previous','pause photos':'pause','stop photos':'stop'}
 if s in slideshow or re.match(r'^(show us|show photos|show me photos|pictures of us|our photos|wedding photos)\b',s):
  tmp=root/'slides.tmp'
  tmp.write_text(json.dumps(dict(cmd=slideshow.get(s,'show'),text=s,time=time.time())))
  os.replace(tmp,root/'slides.json')
  return 'Sent to the slideshow. Keep Beam open on Apple TV.'
 tv=await ensure()
 cmd=commands.get(s,s)
 if cmd in ['home','menu','select','up','down','left','right','play','pause','play_pause','volume_up','volume_down','next','previous']:
  await getattr(tv.remote_control,cmd)()
  return 'Sent '+cmd.replace('_',' ')
 if s in ['sleep','turn off the tv','turn off','tv off','good night']:
  await tv.power.turn_off();return 'Sleep requested'
 if s in ['wake','turn on','turn on the tv','tv on','movie time','wake up']:
  await tv.power.turn_on();return 'Wake requested'
 if s in ['status','check connection']:
  await tv.apps.app_list();return 'Living Room connected'
 if s.startswith('type '):
  if not focused():raise ValueError('Open a search box on the TV first.')
  await tv.keyboard.text_set(q[5:].strip());return 'Text sent to TV'
 if s.startswith('https://'):
  target=link(q)
  if tv.power.power_state==PowerState.Off:await tv.power.turn_on()
  await tv.apps.launch_app(target);return 'Sent link to Apple TV'
 s=re.sub(r'^(please )?(open|launch|play|watch|show me|put on|i want to watch) ','',s)
 a=next((k for k in apps if appid(k)==appid(s)),None)
 if a:
  if tv.power.power_state==PowerState.Off:await tv.power.turn_on()
  await tv.apps.launch_app(apps[a]);return 'Opening '+a
 if focused():
  await tv.keyboard.text_set(q);return 'Text sent to TV'
 for a in apps:
  suffix=' on '+a.lower().replace('+',' plus')
  if s.replace('+',' plus').endswith(suffix):
   await tv.apps.launch_app(apps[a])
   return 'Opening '+a+'. Select Search, then send your title again.'
 raise ValueError('Try an app name, a title link, or “Play jazz on YouTube”.')
def native(req):
 return bool(tvhost and req.remote==tvhost and secrets.compare_digest(req.headers.get('Authorization','').encode(),('Bearer '+tvkey).encode()))
def authorized(req):
 return native(req) or secrets.compare_digest(req.headers.get('Authorization','').encode(),('Bearer '+key).encode())
def local(req):
 try:return ipaddress.ip_address(req.remote).is_loopback
 except Exception:return False
@web.middleware
async def guard(req,handler):
 if req.host.lower() not in {f'{a}:{port}' for a in ['localhost','127.0.0.1',addr,host.lower()]}:raise web.HTTPForbidden()
 if not local(req) and not ipaddress.ip_address(req.remote).is_private:raise web.HTTPForbidden()
 response=await handler(req)
 response.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'"})
 return response
async def page(req):
 if req.path=='/':
  return web.Response(text=(root/'index.html').read_text().replace('LOCAL_KEY',key if local(req) else ''),content_type='text/html')
 if req.path=='/qr' and local(req):return web.FileResponse(root/'code.png')
 if req.path=='/app.js':return web.FileResponse(root/'app.js',headers={'Content-Type':'application/javascript'})
 if req.path=='/icon.png':return web.FileResponse(root/'icon.png')
 if req.path=='/Beam.shortcut':return web.FileResponse(root/'Beam TV.shortcut',headers={'Content-Type':'application/x-apple-shortcuts','Content-Disposition':'attachment; filename="Beam TV.shortcut"'})
 if not authorized(req):raise web.HTTPForbidden()
 if req.path.startswith('/tv/'):
  if not native(req):raise web.HTTPForbidden()
  params={}
  if req.path=='/tv/search':
   sub='/search';params={'q':req.query.get('q','')[:220],'scope':'both','limit':'40'}
  elif req.path=='/tv/remote':
   file=root/'slides.json'
   return web.json_response(json.loads(file.read_text()) if file.exists() else {})
  elif re.fullmatch('/tv/image/[0-9a-f]{14}',req.path):
   sub='/tvimg/'+req.path.split('/')[-1]
   if req.query.get('large')=='1':params={'large':'1'}
  else:raise web.HTTPNotFound()
  async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=50)) as client:
   async with client.get('http://127.0.0.1:18769'+sub,params=params) as r:
    return web.Response(body=await r.read(),status=r.status,content_type=r.content_type)
 if req.path=='/state':
  return web.json_response(dict(tv=name if tv else '',status=status,power=tv.power.power_state.name if tv else '',typing=focused(),apps=sorted(apps),base=f'http://{host}:{port}'))
 raise web.HTTPNotFound()
async def post(req):
 voice=secrets.compare_digest(req.path.encode(),('/say/'+key).encode())
 if not voice and not (req.path=='/command' and authorized(req)):raise web.HTTPForbidden()
 try:
  data=await req.json()
  q=data['query'].strip()
  if not q or len(q)>1500:raise ValueError('Enter a shorter command.')
  if data.get('search') and not voice:return web.json_response(await videos(q))
  match=re.fullmatch(r'(?:(?:please )?(?:play|watch|show me|put on|search for) )?(.+?) on you\s?tube[.!?]?|you\s?tube (.+)',q,re.I)
  title=''
  if match and not q.startswith('https://') and not q.lower().startswith('type '):
   items=await videos(match[1] or match[2],1)
   if not items:raise ValueError('No YouTube match.')
   title=items[0]['title'];q='https://youtu.be/'+items[0]['id']
  async with lock:msg=await asyncio.wait_for(act(q),25)
  return web.Response(text=('Sent to YouTube · '+title) if title else msg)
 except ValueError as e:return web.Response(text=str(e),status=200 if voice else 422)
 except Exception as e:
  print('Command error',type(e).__name__,flush=True)
  if isinstance(e,(TimeoutError,ConnectionError,pyatv.exceptions.ConnectionFailedError)):drop()
  return web.Response(text='Command unavailable. Check the TV or try another control.',status=200 if voice else 503)
async def main():
 app=web.Application(middlewares=[guard],client_max_size=8192)
 app.router.add_get('/{path:.*}',page);app.router.add_post('/{path:.*}',post)
 runner=web.AppRunner(app,access_log=None);await runner.setup()
 await web.TCPSite(runner,'0.0.0.0',port).start()
 await monitor()
if __name__=='__main__':asyncio.run(main())
