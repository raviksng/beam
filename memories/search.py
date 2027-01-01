from core import *
import sqlite3,re,threading,subprocess,random,time,io,html,secrets
import numpy as np
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlsplit,parse_qs
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
sys.path.insert(0,str(home/'Downloads/wedding-archive-viewer'))
import content
mutex=threading.Lock();model=None;vectors={};mtime=0
refs=list(map(str,np.load('refs.npz')['ids']))
camera=json.loads((cache/'camera-data.json').read_text())
import os
from localphotos import local_vectors
review_lock=threading.Lock()
reviewfile=Path('review.json')
reviews=json.loads(reviewfile.read_text()) if reviewfile.exists() else {}

extra=json.loads(Path('local.json').read_text())
wedding_count=len(photos)
for i,(date,n,score) in extra.items():
 photos[i]=['Private/Personal library/Photo','','i'];camera[i]=[0,0,date]
def counts():
 with sqlite3.connect('file:matches.db?mode=ro',uri=True) as db:
  return db.execute('select count(*),sum(n<0),sum(score>=.4),sum(score>=.32 and score<.4) from photos').fetchone()
def search(query,scope='both',limit=30):
 global model,mtime,vectors
 q=query.strip().lower()
 with sqlite3.connect('file:matches.db?mode=ro',uri=True) as db:
  if scope=='refs':return refs,len(refs),'The recurring pair from the edited pre-wedding photos.'
  rows=db.execute('select id,score,n from photos where score>=? and score<? order by score desc',(.32 if scope=='review' else .40,.4 if scope=='review' else 2)).fetchall()
 rows=[(i,s,n) for i,s,n in rows if i not in reviews]
 if scope in ['both','review','hidden','favorites']:
  decisions={'both':['yes','star'],'review':[],'hidden':['no'],'favorites':['star']}
  if scope in ['hidden','favorites']:rows=[]
  marked=[i for i,v in list(reviews.items()) if v in decisions[scope] and len(i)==14]
  if marked:
   with sqlite3.connect('file:matches.db?mode=ro',uri=True) as db:
    rows=[(i,1.,n) for i,n in db.execute('select id,n from photos where id in (select value from json_each(?))',(json.dumps(marked),))]+rows
 if scope=='personal':rows=[(i,s,n) for i,(date,n,s) in extra.items() if s>=.4]
 candidates={i:s for i,s,n in rows if i in photos and (not re.search(r'\b(just us|only us|just the two|no one else)\b',q) or n==2)}
 def keep(pred):
  nonlocal candidates
  candidates={i:s for i,s in candidates.items() if pred(i)}
 for term,fragment in [('pre-wedding','pre-wed'),('pre wedding','pre-wed'),('day 1','day 1'),('day one','day 1'),('day 2','day 2'),('day two','day 2'),('edited','edit')]:
  if term in q:
   keep(lambda i:fragment in photos[i][0].lower());q=q.replace(term,'')
 year=re.search(r'\b20[12]\d\b',q)
 if year:
  keep(lambda i:((camera.get(i) or [0,0,None])[2] or '').startswith(year[0]))
  q=q.replace(year[0],'')
 for word,n in [('january','01'),('april','04')]:
  if word in q:
   keep(lambda i:(camera.get(i) or [0,0,''])[2] and camera[i][2][5:7]==n)
   q=q.replace(word,'')
 if 'shuffle' in q or 'surprise' in q:
  return random.sample(list(candidates),min(limit,len(candidates))),len(candidates),'Shuffled'
 q=re.sub(r'\b(how|many|count|did|take|during|which|show|find|give|me|us|the|my|our|photos?|pictures?|pics?|of|ravi|sam|and|both|together|please|where|we|are|in|from|just|only|two|no one else|with|2024)\b',' ',q)
 q=' '.join(q.strip(' .,!?').split())
 if not q or not candidates:return list(candidates)[:limit],len(candidates),f'{len(candidates):,} photos in this selection.'
 with mutex:
  stamp=content.INDEX.stat().st_mtime
  if stamp!=mtime:
   ids,vec,_=content.load_index()
   if ids:vectors={i:j for i,j in zip(ids,vec)};vectors.update(local_vectors());mtime=stamp
  ids=[i for i in candidates if i in vectors]
  if not ids:return [],len(candidates),'Waiting for the local scene index'
  if model is None:model=content.Model()
  query_vec=model.text(['a photo of the couple '+q])[0]
  mat=np.stack([vectors[i] for i in ids])
  order=np.argsort(-(mat@query_vec))
  pick=[]
  for n in order:
   if pick and np.max(mat[pick]@mat[n])>.955:continue
   pick.append(int(n))
   if len(pick)>=limit:break
 return [ids[n] for n in pick],len(candidates),f'Ranked {len(ids):,} candidate photos by scene. Similar shots are grouped.'
base='127.0.0.1:18769'
class Handler(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def send(self,b,typ):
  self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store');self.send_header('X-Frame-Options','DENY');self.send_header('Cross-Origin-Resource-Policy','same-origin');self.send_header('Referrer-Policy','no-referrer');self.end_headers();self.wfile.write(b)
 def do_POST(self):
  if self.path!='/review' or self.headers.get('Host')!=base or self.headers.get('Origin')!='http://'+base or self.headers.get('Content-Type')!='application/json':return self.send_error(403)
  size=int(self.headers.get('Content-Length',0))
  if not 1<size<512:return self.send_error(400)
  data=json.loads(self.rfile.read(size));i=data.get('id');value=data.get('value')
  if not (i=='pair' and value in ('confirmed','reset') or i in photos and len(i)==14 and value in ('star','yes','no','reset')):return self.send_error(400)
  with review_lock:
   if value=='reset':reviews.pop(i,None)
   else:reviews[i]=value
   Path('review.tmp').write_text(json.dumps(reviews));os.replace('review.tmp',reviewfile)
  return self.send(b'{}','application/json')
 def do_GET(self):
  if self.headers.get('Host')!=base or self.headers.get('Sec-Fetch-Site')=='cross-site' and self.path!='/':return self.send_error(403)
  u=urlsplit(self.path);p=parse_qs(u.query)
  if u.path=='/':return self.send(Path(__file__).with_name('gallery.html').read_bytes(),'text/html; charset=utf-8')
  if u.path.startswith('/tvimg/'):
   i=u.path.split('/')[-1]
   if len(i)!=14 or i not in photos or reviews.get(i)=='no':return self.send_error(403)
   with sqlite3.connect('file:matches.db?mode=ro',uri=True) as db:
    score=db.execute('select score from photos where id=?',(i,)).fetchone()
   if (not score or score[0]<.4) and reviews.get(i) not in ['yes','star']:return self.send_error(403)
   u=u._replace(path='/image/'+i)
  if u.path=='/remote':
   path=home/'Library/Application Support/Beam/slides.json'
   return self.send(path.read_bytes() if path.exists() else b'{}','application/json')
  if u.path=='/stats':return self.send(json.dumps([*counts(),wedding_count]).encode(),'application/json')
  if u.path=='/search':
   try:
    ids,n,note=search(p.get('q',[''])[0][:250],p.get('scope',['both'])[0],min(20000,int(p.get('limit',[30])[0])))
    return self.send(json.dumps(dict(items=[dict(id=i,date=(camera.get(i) or [0,0,None])[2],review=reviews.get(i,''),label=photos[i][0].split('/')[1].strip(),name=Path(photos[i][0]).name) for i in ids],n=n,note=note,confirmed=reviews.get("pair")=="confirmed")).encode(),'application/json')
   except Exception as e:print(type(e).__name__,flush=True);return self.send_error(500)
  if u.path.startswith('/image/'):
   i=u.path.split('/')[-1]
   if i not in photos:return self.send_error(404)
   if len(i)==14:
    with sqlite3.connect('file:matches.db?mode=ro',uri=True) as db:
     score=db.execute('select score from photos where id=?',(i,)).fetchone()
    if (not score or score[0]<.32) and i not in refs and i not in reviews:return self.send_error(403)
   elif i not in extra or extra[i][2]<.4:return self.send_error(403)
   try:
    im=read(i,1920 if 'large' in p else 440)
    b=io.BytesIO();im.save(b,'JPEG',quality=88);return self.send(b.getvalue(),'image/jpeg')
   except Exception:return self.send_error(404)
  self.send_error(404)
if __name__=='__main__':ThreadingHTTPServer(('127.0.0.1',18769),Handler).serve_forever()
