"""Opt-in LAN controls for Echo devices supporting Hue v1 discovery."""
import json,os,socket,secrets,threading,subprocess,sys,ipaddress,re,time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler
os.umask(0o077)
root=Path.home()/'Library/Application Support/Beam'
choices=[('Movie Time','open Netflix','sleep'),('Video Time','open YouTube','home'),('Disney Time','open Disney+','home'),('Prime Time','open Prime Video','home'),('Living Room Playback','play','pause'),('Beam TV','wake','sleep')]
states={str(i):False for i in range(1,7)}
auth=root/'echo-client.json'
lock=threading.Lock()
http=build_opener(ProxyHandler({}))
def send(q):
 req=Request('http://127.0.0.1:18765/command',data=json.dumps({'query':q}).encode(),headers={'Content-Type':'application/json','Authorization':'Bearer '+(root/'pair').read_text().strip()})
 with http.open(req,timeout=30) as res:return res.status==200
def lights():
 return {str(i):dict(state=dict(on=states[str(i)],bri=254,reachable=True,alert='none'),type='Dimmable light',name=a,modelid='LWB010',manufacturername='Philips',uniqueid='02:42:47:11:12:27:bb:%02x-0b'%i,swversion='1.0') for i,(a,_,__) in enumerate(choices,1)}
def ssdp():
 s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM,socket.IPPROTO_UDP)
 s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
 if hasattr(socket,'SO_REUSEPORT'):s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEPORT,1)
 s.bind(('',1900));s.setsockopt(socket.IPPROTO_IP,socket.IP_ADD_MEMBERSHIP,socket.inet_aton('239.255.255.250')+socket.inet_aton(ip))
 out=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);out.bind((ip,0))
 while True:
  msg,addr=s.recvfrom(4096)
  if ipaddress.ip_address(addr[0]) not in net or addr[0]==ip:continue
  if not msg.upper().startswith(b'M-SEARCH ') or b'ssdp:discover' not in msg.lower():continue
  if allowed and addr[0]!=allowed:continue
  for typ in ['upnp:rootdevice','urn:schemas-upnp-org:device:basic:1']:
   payload=f'HTTP/1.1 200 OK\r\nCACHE-CONTROL: max-age=100\r\nEXT:\r\nLOCATION: http://{ip}/description.xml\r\nSERVER: Beam/1 UPnP/1.0 IpBridge/1.24.0\r\nST: {typ}\r\nUSN: uuid:{uid}::{typ}\r\nhue-bridgeid: {bridge}\r\n\r\n'
   out.sendto(payload.encode(),addr)
def description():
 return f'''<?xml version="1.0" encoding="UTF-8"?><root xmlns="urn:schemas-upnp-org:device-1-0"><specVersion><major>1</major><minor>0</minor></specVersion><URLBase>http://{ip}/</URLBase><device><deviceType>urn:schemas-upnp-org:device:Basic:1</deviceType><friendlyName>Beam ({ip})</friendlyName><manufacturer>Royal Philips Electronics</manufacturer><modelDescription>Philips hue Personal Wireless Lighting</modelDescription><modelName>Philips hue bridge 2012</modelName><modelNumber>929000226501</modelNumber><serialNumber>{serial}</serialNumber><UDN>uuid:{uid}</UDN></device></root>'''
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*a):pass
 def reply(self,data,code=200):
  xml=isinstance(data,str)
  b=(data if xml else json.dumps(data)).encode()
  self.send_response(code);self.send_header('Content-Type','text/xml' if xml else 'application/json');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):
  global allowed
  peer=self.client_address[0]
  if ipaddress.ip_address(peer) not in net or self.connection.getsockname()[0]!=ip or self.headers.get('Origin'):return self.reply({},403)
  if self.path=='/description.xml' and self.command=='GET':return self.reply(description())
  if not self.path.startswith('/api'):return self.reply({},404)
  with lock:
   if not allowed and time.monotonic()<deadline and peer not in denied:
    print('Echo setup request from',peer,flush=True)
    if input('If you just asked Alexa to discover devices, type YES to authorize this device: ').strip()=='YES':
     allowed=peer;auth.write_text(json.dumps({'ip':peer}))
     print('Approved. If necessary, repeat discovery.',flush=True)
    else:denied.add(peer)
  if peer!=allowed:return self.reply({},403)
  if self.command=='POST' and self.path.rstrip('/')=='/api':return self.reply([dict(success=dict(username='beamremote'))])
  if self.command=='GET':
   if re.fullmatch(r'/api/[^/]+/lights/?',self.path):return self.reply(lights())
   if re.fullmatch(r'/api/[^/]+/lights/[1-6]',self.path):return self.reply(lights()[self.path[-1]])
   if self.path.endswith('/config'):return self.reply({'name':'Beam','bridgeid':bridge,'ipaddress':ip,'modelid':'BSB001','apiversion':'1.24.0'})
   return self.reply({'lights':lights(),'groups':{},'scenes':{}})
  m=re.fullmatch('/api/[^/]+/lights/([1-6])/state',self.path)
  if not m or self.command!='PUT':return self.reply({},400)
  try:
   length=int(self.headers.get('Content-Length','0'))
   if not 0<length<=2048:raise ValueError
   data=json.loads(self.rfile.read(length));on=data['on']
   if type(on) is not bool:raise ValueError
   i=m[1];cmd=choices[int(i)-1][1 if on else 2]
   if send(cmd):
    states[i]=on;return self.reply([{'success':{'/lights/'+i+'/state/on':on}}])
  except Exception:pass
  return self.reply([{'error':{'type':901,'description':'Beam unavailable'}}])
 do_PUT=do_GET
 do_POST=do_GET
def run():
 global ip,net,bridge,serial,uid,allowed,deadline,denied
 ip=subprocess.check_output(['ipconfig','getifaddr','en0'],text=True).strip()
 mask=subprocess.check_output(['ipconfig','getoption','en0','subnet_mask'],text=True).strip()
 net=ipaddress.ip_network(ip+'/'+mask,strict=False)
 if not net.is_private:raise SystemExit('Use private home Wi-Fi.')
 serial='024247111227';bridge='024247FFFE111227';uid='2f402f80-da50-11e1-9b23-'+serial
 allowed=json.loads(auth.read_text())['ip'] if auth.exists() and '--pair' not in sys.argv else None
 deadline=time.monotonic()+180;denied=set()
 server=ThreadingHTTPServer(('',80),Handler)
 threading.Thread(target=ssdp,daemon=True).start()
 print('Beam for Alexa is on. Keep this window open. Control-C stops sharing.')
 print('Say “Alexa, discover devices” now.' if not allowed else 'Using the approved Echo address '+allowed)
 server.serve_forever()
if __name__=='__main__':run()
