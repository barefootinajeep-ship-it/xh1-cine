import hashlib,json,zipfile,sys,re
from pathlib import Path
out=Path('../../outputs/XH1-Cine10')
def files():
 return sorted(p for p in out.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.name not in ('.DS_Store','SHA256SUMS'))
def checksum(path):return hashlib.sha256(path.read_bytes()).hexdigest()
for p in files():
 if p.suffix == '.md':
  for link in re.findall(r'\]\(([^)]+)\)',p.read_text()):
   if not (p.parent/link).exists():raise RuntimeError('bad link '+link)
 if p.suffix not in ('.MOV','.md','.rs','.patch','.json','.py','.gz','.log','.swift','.sh',''):raise RuntimeError(p)
checks=out/'SHA256SUMS'
checks.write_text(''.join(checksum(f)+'  '+f.relative_to(out).as_posix()+'\n' for f in files()))
zpath=out.with_suffix('.zip')
with zipfile.ZipFile(zpath,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=3) as z:
 for f in files()+[checks]:
  z.write(f,f.relative_to(out.parent),compress_type=zipfile.ZIP_STORED if f.suffix=='.gz' else zipfile.ZIP_DEFLATED)
with zipfile.ZipFile(zpath,'r') as z:
 assert z.testzip() is None
 for p in files()+[checks]:
  assert hashlib.sha256(z.read(p.relative_to(out.parent).as_posix())).hexdigest()==checksum(p)
 print('Verified',len(z.namelist()),'items',zpath.stat().st_size,checksum(zpath))
