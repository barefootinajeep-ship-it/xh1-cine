from pathlib import Path
import sys
from PIL import Image
for dr in sys.argv[1:]:
 for path in Path(dr).glob('frame*.rgba'):
  w,h=map(int,path.stem.split('-')[-1].split('x'))
  target=path.with_suffix('.png')
  if target.exists():continue
  image=Image.frombytes('RGBA',(w,h),path.read_bytes())
  image.thumbnail((408,272))
  image.save(target)
