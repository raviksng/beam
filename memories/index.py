from core import *
import time,cv2,numpy as np,sqlite3,onnxruntime as ort,random
from jharokha.providers.local.faces_insightface import InsightFaceBuffaloL
from concurrent.futures import ThreadPoolExecutor
cv2.setNumThreads(1)
opts=ort.SessionOptions();opts.log_severity_level=3;opts.intra_op_num_threads=2;opts.inter_op_num_threads=1
ort.disable_telemetry_events()
old=ort.InferenceSession
ort.InferenceSession=lambda *a,**kw:old(*a,sess_options=opts,**kw)
model=InsightFaceBuffaloL(home/'Jharokha/models/insightface-buffalo_l/models/buffalo_l')
model.input_size=416
def load(i):
 try:
  p=source(i)
  im=cv2.imread(str(p),cv2.IMREAD_REDUCED_COLOR_4 if p.suffix.lower() in ['.jpeg','.jpg'] and p.stat().st_size>600000 else cv2.IMREAD_COLOR)
  if im is None:return np.asarray(read(i))
  return cv2.cvtColor(im,cv2.COLOR_BGR2RGB)
 except Exception:return None
def features(rgb):
 faces=model.detect(rgb,thresh=.55,embed=False)
 faces=[f for f in faces if f.size_px>=max(20,max(rgb.shape)*.033)]
 return [(f,model.embed(rgb,f.kps) if len(faces)>1 else None) for f in faces]
def seed():
 pairs=[]
 ids=[i for i,v in photos.items() if 'pre-wed' in v[0].lower() and 'edit' in v[0].lower()]
 print('Edited pre-wedding',len(ids))
 for i,rgb in zip(ids,pool.map(load,ids[:120])):
  if rgb is None:continue
  fs=features(rgb)
  if len(fs)==2:pairs.append((i,fs[0][1],fs[1][1]))
  if len(pairs)>=42:break
 print('Reference candidates',len(pairs))
 assert len(pairs)>=5
 a=np.array([[x,y] for _,x,y in pairs])
 t=a.reshape(-1,512);s=(t@t.T).reshape(len(a),2,len(a),2)
 score=np.maximum(np.minimum(s[:,0,:,0],s[:,1,:,1]),np.minimum(s[:,0,:,1],s[:,1,:,0]))
 best=int((score>.40).sum(axis=1).argmax())
 refs=[];ids=[]
 for n in np.argsort(-score[best]):
  if score[best,n]<.38 or len(ids)>=14:break
  ids.append(pairs[n][0]);refs.append(a[n] if s[best,0,n,0]>s[best,0,n,1] else a[n,::-1])
 print('Recurring pair in',len(ids),'examples')
 assert len(ids)>=3
 np.savez('refs.npz',refs=refs,ids=ids)
with ThreadPoolExecutor(max_workers=3) as pool:
 if not Path('refs.npz').exists():seed()
 refs=np.load('refs.npz')['refs'].transpose(1,0,2)
 db=sqlite3.connect('matches.db',timeout=45)
 db.execute('create table if not exists photos(id text primary key,n int,score real)')
 todo=list(photos);random.Random(22).shuffle(todo)
 done={r[0] for r in db.execute('select id from photos where n>=0')}
 todo=sorted([i for i in todo if i not in done],key=lambda i:'edit' not in photos[i][0].lower())
 if len(sys.argv)>1:todo=[i for i in todo if int(i[:8],16)%3==int(sys.argv[1])]
 start=time.time()
 for j in range(0,len(todo),40):
  if not root.is_dir():break
  batch=todo[j:j+40]
  results=[]
  for i,rgb in zip(batch,pool.map(load,batch)):
   if rgb is None:results.append((i,-1,0));continue
   fs=features(rgb);score=0.
   if len(fs)>=2:
    sim=refs@np.array([x for _,x in fs]).T
    sim=np.sort(sim,axis=1)[:,-3:,:].mean(axis=1)
    both=np.minimum(sim[0,:,None],sim[1,None,:]);np.fill_diagonal(both,-1);score=float(both.max())
   results.append((i,len(fs),score))
  db.executemany('insert or replace into photos values(?,?,?)',results)
  db.commit()
  if j%200==0:print(j+len(batch),round((j+len(batch))/(time.time()-start),2),'photos/sec',db.execute('select count(*) from photos where score>=.40').fetchone()[0],'matches')
