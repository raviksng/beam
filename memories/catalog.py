from pathlib import Path
import sys,json,os,hashlib
os.umask(0o077)
sys.path.insert(0,str(Path.home()/'Downloads/wedding-archive-viewer'))
import server
server.LIB.read_meta=lambda n:None
server.LIB.scan()
assert server.LIB.state=='ready'
data={}
for id,f in server.LIB.files.items():
 if f['kind'] not in 'ir' or not f.get('album'):continue
 t=hashlib.sha1(f"{f['rel']}|{f['size']}|{f['mtime']}|480".encode()).hexdigest()
 data[id]=[f['rel'],t,f['kind']]
print(len(data),sum(v[2]=='r' for v in data.values()),flush=True)
Path('catalog.tmp').write_text(json.dumps(data));os.replace('catalog.tmp','catalog.json')
