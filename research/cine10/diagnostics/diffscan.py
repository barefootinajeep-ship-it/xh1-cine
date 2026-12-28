from pathlib import Path
import tarfile,hashlib
archive=Path('../v6/src.tar.gz')
src=Path('../v6/source')
def collect():
 with tarfile.open(archive) as t:
  root=t.getnames()[0].split('/')[0]
  for f in sorted(src.rglob('*')):
   if not f.is_file() or f.is_symlink():continue
   name=f.relative_to(src).as_posix()
   if '/vendor/' in name or name.startswith(('vendor/','target/','.git/')): continue
   try:
    member=t.getmember(root+'/'+name)
    if not member.isfile():continue
    a=t.extractfile(member).read()
   except KeyError: a=b''
   b=f.read_bytes()
   if a!=b: yield name,a,b
if __name__=='__main__':
 print(hashlib.sha256(archive.read_bytes()).hexdigest())
 for name,a,b in collect():
  print(name,len(a),len(b))
