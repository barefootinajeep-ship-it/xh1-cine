from pathlib import Path
from PIL import Image
for f in Path('native').glob('frame-*.rgba'):
 _,tm,wh=f.stem.split('-')
 dest=Path('native')/(tm+'.png')
 if dest.exists():continue
 im=Image.frombytes('RGBA',tuple(map(int,wh.split('x'))),f.read_bytes())
 im.save(dest)
 im.thumbnail((360,240))
 im.save('last_'+tm+'.png')
