from pathlib import Path
import os,json,hashlib,sys
os.umask(0o077)
home=Path.home()
root=Path('/Volumes/Photos/Wedding archive')
cache=home/'Library/Caches/wedding-archive-viewer'
photos=json.loads(Path('catalog.json').read_text())
def source(i):
 if len(i)==64:return home/'Jharokha/library/derived'/i[:2]/i/'model_1024.jpg'
 rel,t,k=photos[i]
 thumb=cache/'thumbs'/t[:2]/(t+'.jpg')
 if k=='r' and thumb.exists():return thumb
 return root/rel
def read(i,size=900):
 from PIL import Image,ImageOps
 with Image.open(source(i)) as im:
  im.draft('RGB',(size,size))
  im=ImageOps.exif_transpose(im).convert('RGB')
  im.thumbnail((size,size))
  return im
