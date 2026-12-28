from pathlib import Path
import difflib, subprocess, tarfile, json, hashlib
base=Path('before')
src=Path('../v6/source')
dest=Path('../../outputs/XH1-Cine10')
dest.mkdir(exist_ok=True)
code=dest/'source'
code.mkdir(exist_ok=True)
sha=lambda x:hashlib.sha256(x).hexdigest()
paths=[line.split()[0] for line in Path('diff-files.txt').read_text().splitlines()[1:]]
extra={'crates/emulator-boot/examples/cine10.rs',
       'crates/emulator-boot/examples/cine10/profile.rs',
       'crates/emulator-xpp/src/native_movie.rs',
       'crates/emulator-xpp/src/scope_motion.rs',
       'catalog/soc/xpp/blocks/block-fffcc000.json'}
def emit(before,tag):
 verify=Path('check-'+tag)
 verify.mkdir(exist_ok=True)
 patch=code/('cine10-from-'+tag+'.patch')
 patched={}
 with patch.open('w') as fp:
  for name,a in sorted(before.items()):
   b=(src/name).read_bytes()
   if b==a: continue
   if name in ['crates/emulator-boot/examples/cine08.rs','crates/emulator-boot/examples/cine06.rs']:continue
   if a:
    p=verify/name
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_bytes(a)
   fp.writelines(difflib.unified_diff(a.decode().splitlines(True),b.decode().splitlines(True),
                         fromfile='a/'+name if a else '/dev/null',tofile='b/'+name))
   patched[name]=dict(original=sha(a) if a else None,modified=sha(b))
 (code/('files-from-'+tag+'.json')).write_text(json.dumps(patched,sort_keys=True,indent=2)+'\n')
 for op in [['--check'],[],['--reverse','--check']]:
  subprocess.run(['git','apply','--no-index',*op,str(patch.resolve())],cwd=verify,check=True)
 for name in patched:
  if (verify/name).read_bytes() != (src/name).read_bytes():raise ValueError(name)
 # Keep this scratch tree suitable for another pass.
 subprocess.run(['git','apply','--reverse','--no-index',str(patch.resolve())],cwd=verify,check=True)
 print(patch.name, len(patched), 'verified against all changed files')
before09={p:(base/p).read_bytes() if (base/p).exists() else b'' for p in paths if (base/p).exists() or p in extra}
emit(before09,'09')
a=Path('../../outputs/XH1-Cine06/source.tar.gz')
before06={name:b'' for name in paths}
with tarfile.open(a,'r|gz') as t:
 for info in t:
  if not info.isfile(): continue
  name=info.name.partition('/')[2]
  if name in before06:before06[name]=t.extractfile(info).read()
emit(before06,'06')
print('Base 06 archive',sha(a.read_bytes()))
