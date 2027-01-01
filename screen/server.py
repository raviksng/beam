import os, secrets, json, re, threading, time, subprocess, ipaddress, uuid, mimetypes, shutil, socket
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit,unquote
import pychromecast as pc
from adapters import screens,run,intent,youtube,apps
from pychromecast.quick_play import quick_play

root=Path(__file__).resolve().parent
cache=root.parents[1]/'work'
port=18765
keyfile=cache/'pair'
if not keyfile.exists():
    keyfile.touch(mode=0o600)
    keyfile.write_text(secrets.token_urlsafe(24))
key=keyfile.read_text()
def address():
    for iface in ['en0','en1','en2','en3']:
        p=subprocess.run(['ipconfig','getifaddr',iface],capture_output=True,text=True)
        if p.stdout.strip(): return p.stdout.strip()
    return '127.0.0.1'
ip=address()
base=f'http://{ip}:{port}'
cc=None
devices={}
media={}
lock=threading.RLock()
note='Looking for your TV…'
def library():
    return sorted([p for p in (root/'Library').iterdir() if p.is_file() and not p.is_symlink() and p.suffix.lower() in ['.mp4','.m4v','.mp3','.webm','.m4a','.wav','.jpg','.png']],key=lambda p:p.name.lower())
def local(host):
    a=ipaddress.IPv4Address(host)
    return any(a in ipaddress.ip_network(n) for n in ['10.0.0.0/8','192.168.0.0/16','172.16.0.0/12'])
def connect(host):
    global cc,note
    if not local(host): raise ValueError('Enter a private IPv4 address from Google Home.')
    c=pc.get_chromecast_from_host((host,8009,uuid.uuid4(),None,devices.get(host,'TV')),tries=1,timeout=5)
    try: c.wait(timeout=9)
    except Exception:
        c.disconnect(timeout=1)
        raise ValueError('No Cast response. Check the address and Wi-Fi, then try again.')
    old=cc
    cc=c
    if old: old.disconnect(timeout=1)
    note='Connected to '+c.name
    print(note)
def wake():
    if not cc: raise ValueError('Connect a Cast receiver first.')
    if not cc.status or cc.status.app_id in (None,'E8C28D3C'):
        cc.start_app('CC1AD845')
        return 'Cast receiver requested. TV power depends on HDMI-CEC.'
    return 'Receiver already running '+str(cc.status.display_name)
def discover():
    global devices,note
    while True:
        try:
            items,b=pc.discovery.discover_chromecasts(timeout=6)
            b.stop_discovery()
            devices={str(i.host):i.friendly_name for i in items if i.cast_type not in ('audio','group') and i.port==8009}
            print('Cast displays', devices)
            with lock:
                if not cc and (not screens.active or screens.active[1] in devices):
                    note='Choose your TV' if devices else 'No Cast display found yet'
                    if len(devices)==1 or screens.active:
                        connect(screens.active[1] if screens.active else next(iter(devices)))
                        note=wake()
        except Exception as e: note='Discovery or wake failed. Try connecting by IP.'; print(repr(e))
        time.sleep(8 if not cc else 90)
def norm(s):return ' '.join(re.findall(r'\w+',s.lower().replace('_',' ')))
def act(q):
    s=norm(q)
    app,title,vid=intent(q)
    if not cc and not screens.active:raise ValueError('Waiting for Google TV. Check Wi-Fi or pair by IP under Connect Google TV.')
    if app:
        link=title if title.startswith('https://') else ''
        if app=='youtube' and (vid or title):
            if not vid:vid,title=youtube(title)
            if screens.active:run(screens.launch(app,'https://www.youtube.com/watch?v='+vid))
            else:quick_play(cc,'youtube',{'media_id':vid})
            return 'Sent YouTube video '+(title or vid)
        if not screens.active:raise ValueError('Pair Google TV under Connect for app control. Cast-only dongles need the streaming app on your phone.')
        run(screens.launch(app,link))
        if title and not link:return 'Sent '+app+' launch. Select “'+title+'” in the app or send a direct title link.'
        return 'Sent '+app+' launch request'
    if screens.active and s in ['wake','turn on','turn on the tv','wake up','pause','stop','resume','play','louder','quieter','home','menu','select','ok','up','down','left','right','back']:
        return run(screens.control(s))
    if not cc or (screens.active and screens.active[1]!=cc.cast_info.host):raise ValueError('Connect Cast on this same receiver for local files and exact volume.')

    m=cc.media_controller
    if s in ['wake','turn on','turn on the tv','wake up']:return wake()
    actions={'pause':m.pause,'stop':m.stop,'resume':m.play,'play':m.play,'mute':lambda:cc.set_volume_muted(True),'unmute':lambda:cc.set_volume_muted(False),'louder':lambda:cc.volume_up(.05),'quieter':lambda:cc.volume_down(.05)}
    if s in actions: actions[s]();return q+' sent'
    match=re.fullmatch(r'(?:set )?volume (?:to )?(\d+)',s)
    if match:
        v=int(match[1])
        if v>100:raise ValueError('Choose a volume from 0 to 100.')
        cc.set_volume(v/100);return f'Volume {v}%'
    files=library()
    title=re.sub(r'^(?:please )?(?:play|show me|watch|put on|i want to watch) ','',s)
    hits=[p for p in files if norm(p.name)==title or norm(p.stem)==title] or [p for p in files if title and title in norm(p.stem)]
    if not hits:raise ValueError('No match in Library. Add a file on your Mac or try another title.')
    if len(hits)>1:raise ValueError('Say more of the title. Matches include '+', '.join(p.stem for p in hits[:3]))
    p=hits[0]
    path='/stream/'+secrets.token_urlsafe(24)+p.suffix
    media.clear();media[path]=(p,cc.cast_info.host)
    m.play_media(base+path,'video/mp4' if p.suffix.lower()=='.m4v' else mimetypes.guess_type(p.name)[0],title=p.stem)
    return 'Sent '+p.stem+' to '+cc.name
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def reply(self,data,typ='application/json',code=200):
        if not isinstance(data,bytes):data=json.dumps(data).encode()
        self.send_response(code);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.send_header('X-Frame-Options','DENY');self.end_headers()
        if self.command!='HEAD':self.wfile.write(data)
    def stream(self):
        p,h=media[self.path]
        if self.client_address[0]!=h or p.is_symlink():return self.send_error(403)
        size=p.stat().st_size
        r=self.headers.get('Range')
        start,end=0,size-1
        if r:
            g=re.fullmatch(r'bytes=(\d*)-(\d*)',r)
            if not g:return self.send_error(416)
            start=int(g[1]) if g[1] else max(0,size-int(g[2] or 0))
            if g[1] and g[2]:end=min(end,int(g[2]))
        if start>end:return self.send_error(416)
        self.send_response(206 if r else 200)
        self.send_header('Accept-Ranges','bytes')
        self.send_header('Access-Control-Allow-Origin','*')
        self.send_header('Content-Type',mimetypes.guess_type(p.name)[0])
        if r:self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
        self.send_header('Content-Length',str(end-start+1));self.end_headers()
        if self.command!='HEAD':
            with p.open('rb') as f:
                f.seek(start)
                while start<=end:
                    buf=f.read(min(65536,end-start+1))
                    if not buf:break
                    self.wfile.write(buf);start+=len(buf)
    def do_GET(self):
        if self.path in media:return self.stream()
        if self.headers.get('Host') not in [f'{h}:{port}' for h in ['127.0.0.1','localhost',ip]]:return self.send_error(403)
        admin=self.client_address[0]=='127.0.0.1'
        if self.path=='/':return self.reply((root/'index.html').read_text().replace('LOCAL_KEY',key if admin else '').encode(),'text/html; charset=utf-8')
        if admin and self.path=='/qr' and (cache/'code.png').exists():return self.reply((cache/'code.png').read_bytes(),'image/png')
        if not secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+key):return self.send_error(403)
        if self.path=='/state':
            status=cc.media_controller.status if cc else None
            return self.reply(dict(tv=screens.active[0] if screens.active else (cc.name if cc else ''),android=dict(screens.found),pending=bool(screens.pending),paired=bool(screens.active),note=note,devices=devices,base=base,files=[p.name for p in library()],playing=(status.title or '')+' · '+status.player_state if status and status.title else ''))
        return self.send_error(404)
    do_HEAD=do_GET
    def do_POST(self):
        global note
        voice=self.path=='/say/'+key
        if not voice and (self.path!='/command' or self.headers.get('Authorization')!='Bearer '+key):return self.send_error(403)
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<4096: raise ValueError('Expected a short command.')
            d=json.loads(self.rfile.read(n))
            with lock:
                if 'direct' in d and not voice:
                    h=d['direct'].strip()
                    if not local(h):raise ValueError('Enter the local IP of your Google TV.')
                    screens.found['direct']=('Google TV',h)
                    note=run(screens.begin('direct'))
                elif 'android' in d and not voice:note=run(screens.begin(d['android']))
                elif 'pin' in d and not voice:note=run(screens.finish(d['pin']))
                elif 'ip' in d and not voice:
                    if screens.active and screens.active[1]!=d['ip']:raise ValueError('Choose the same Google TV for Cast.')
                    connect(d['ip']);note=wake()
                else:note=act(d['query'])
                result=note
        except ValueError as e:result=str(e)
        except Exception as e:
            print(type(e).__name__)
            result={'CannotConnect':'No Google TV remote response. Check the IP and Wi-Fi.','InvalidAuth':'Code rejected. Request a new code and retry.','ConnectionClosed':'Google TV disconnected. Pair again.'}.get(type(e).__name__,'Could not send that command. Check the receiver and try again.')
        self.reply(result.encode(),'text/plain; charset=utf-8')
if __name__=='__main__':
    server=ThreadingHTTPServer(('',port),Handler)
    subprocess.run(['swift','qr.swift'],input=base+'/#'+key+'\n',text=True)
    screens.start()
    threading.Thread(target=discover,daemon=True).start()
    print('Open http://127.0.0.1:18765')
    server.serve_forever()
