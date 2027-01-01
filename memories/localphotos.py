from core import *
import sqlite3,numpy as np
folder=home/'Jharokha/catalog'
db=sqlite3.connect('file:'+str(folder/'jharokha.db')+'?immutable=1',uri=True)
def local_vectors():
 p=folder/'vectors'
 return dict(zip(map(str,np.load(p/'siglip2-so400m.ids.npy')),np.load(p/'siglip2-so400m.f16.npy').astype('float32')))
def addlocal():
 refs=np.load('refs.npz')['refs'].transpose(1,0,2)
 emb=dict(zip(map(str,np.load(folder/'faces.ids.npy')),np.load(folder/'faces.f32.npy')))
 result={}
 for sha,date in db.execute("select sha,taken_at from photos where tier in ('everyone','just_us')"):
  if not (home/'Jharokha/library/derived'/sha[:2]/sha/'model_1024.jpg').is_file():continue
  fs=[emb[i] for i, in db.execute('select id from faces where sha=?',(sha,)) if i in emb]
  score=0
  if len(fs)>=2:
   sim=np.sort(refs@np.array(fs).T,axis=1)[:,-3:,:].mean(axis=1)
   both=np.minimum(sim[0,:,None],sim[1,None,:]);np.fill_diagonal(both,-1);score=float(both.max())
  result[sha]=[date,len(fs),score]
 Path('local.json').write_text(json.dumps(result))
 print(len(result),'indexed,',sum(r[2]>=.4 for r in result.values()),'likely together,',sum(.32<=r[2]<.4 for r in result.values()),'possible')
if __name__=='__main__':addlocal()
