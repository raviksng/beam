import asyncio,threading,json,re,subprocess,os
from androidtvremote2 import AndroidTVRemote
from pathlib import Path
from zeroconf import Zeroconf,ServiceBrowser
from urllib.parse import urlparse,parse_qs
private=Path(__file__).resolve().parents[2]/'work'/'receivers'
private.mkdir(mode=0o700,exist_ok=True)
loop=asyncio.new_event_loop()
threading.Thread(target=loop.run_forever,daemon=True).start()
def run(c):
    f=asyncio.run_coroutine_threadsafe(c,loop)
    try:return f.result(35)
    except TimeoutError:
        f.cancel();raise ValueError('Receiver timed out. Check power and Wi-Fi.')
apps={'netflix':'com.netflix.ninja','disney+':'com.disney.disneyplus','prime video':'com.amazon.amazonvideo.livingroom','youtube':'com.google.android.youtube.tv','hulu':'com.hulu.livingroomplus','max':'com.wbd.stream','peacock':'com.peacocktv.peacockandroid'}
def intent(q):
    q=q.strip().rstrip('.').lower() if '://' not in q else q.strip()
    if '://' in q:
        u=urlparse(q)
        host=(u.hostname or '').removeprefix('www.').removeprefix('m.')
        if u.scheme!='https':raise ValueError('Use an HTTPS link.')
        if host in ['youtube.com','youtu.be']:
            vid=parse_qs(u.query).get('v',[''])[0] or u.path.split('/')[-1]
            if re.fullmatch('[A-Za-z0-9_-]{11}',vid):return 'youtube','',vid
        if host in ['netflix.com','disneyplus.com','primevideo.com','hulu.com','max.com'] and not u.username:return host.split('.')[0],q,None
        raise ValueError('Paste a YouTube video or supported service link.')
    q=re.sub(r'^(please )?(open|launch|play|watch|show me|put on|i want to watch) ','',q)
    q=re.sub(r'\bdisney( plus|\+)?','disney+',q).replace('amazon prime video','prime video').replace('hbo max','max')
    for app in apps:
        if q==app:return app,'',None
        if q.endswith(' on '+app):return app,q[:-len(app)-4],None
        if q.startswith(app+' '):return app,q[len(app):].strip(),None
    return None,q,None
def youtube(title):
    try:
        p=subprocess.run(['/opt/homebrew/bin/yt-dlp','--ignore-config','--no-cache-dir','--flat-playlist','--dump-json','ytsearch1:'+title],capture_output=True,text=True,timeout=16,check=True)
        obj=json.loads(p.stdout)
        return obj['id'],obj['title']
    except Exception:raise ValueError('YouTube search failed. Try a direct video link.')
class Screens:
    def __init__(self):
        self.found={};self.active=None;self.pending=None;self.tv=None
    def start(self):
        self.z=Zeroconf()
        self.b=ServiceBrowser(self.z,['_androidtvremote2._tcp.local.','_googlecast._tcp.local.'],self)
    def add_service(self,z,t,n):
        i=z.get_service_info(t,n,timeout=2500)
        if not i or not i.parsed_addresses():return
        if t.startswith('_googlecast'):
            print('Google Cast announcement:',n,i.parsed_addresses())
            return
        self.found[n]=(n.split('._')[0],i.parsed_addresses()[0])
    update_service=add_service
    def remove_service(self,z,t,n):self.found.pop(n,None)
    async def begin(self,n):
        if n not in self.found:raise ValueError('Receiver no longer visible.')
        name,h=self.found[n]
        self.pending=None
        p=AndroidTVRemote('Beam',str(private/'tv.crt'),str(private/'tv.key'),h)
        await p.async_generate_cert_if_missing()
        try:await p.async_connect()
        except Exception:
            await p.async_start_pairing()
            self.pending=(name,h,p)
            return 'Enter the pairing code shown on '+name
        self.tv=p;self.active=(name,h)
        return 'Connected to '+name
    async def finish(self,pin):
        if not self.pending:raise ValueError('Select a receiver first.')
        name,h,p=self.pending
        await p.async_finish_pairing(pin.upper());await p.async_connect()
        self.tv=p;self.active=(name,h);self.pending=None
        return 'Paired with '+name
    async def launch(self,app,link=''):
        self.tv.send_launch_app_command(link or apps[app])
    async def control(self,s):
        cmd={'turn on':'wake','turn on the tv':'wake','wake up':'wake','resume':'play','louder':'volume_up','quieter':'volume_down'}.get(s,s)
        self.tv.send_key_command({'wake':'WAKEUP','play':'MEDIA_PLAY','pause':'MEDIA_PAUSE','stop':'MEDIA_STOP','select':'DPAD_CENTER','ok':'DPAD_CENTER','up':'DPAD_UP','left':'DPAD_LEFT','right':'DPAD_RIGHT','down':'DPAD_DOWN','menu':'BACK','mute':'VOLUME_MUTE'}.get(cmd,cmd.upper()))
        return 'Sent '+s
screens=Screens()
