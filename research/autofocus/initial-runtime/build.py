from pathlib import Path
from hashlib import sha256
from fujimod._native import recovery
import fujimod._native as native
import sys,json
ID='xh1-215'
DAT='FWUP0015.DAT'
HASH={DAT:'98187635e5b3e8356fbd9ad91d2d9b45863f2b451d8ce04f3a418d06e99646d0','ffsys.bin':'d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693','ffboot.bin':'fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0'}
def check(ok,msg):
    if not ok:raise ValueError(msg)
def digest(data):return sha256(data).hexdigest()
def build(dat,folder):
    source=dat.read_bytes()
    check(len(source)==54407600 and digest(source)==HASH[DAT],'unexpected source DAT')
    info=recovery.availability(ID)
    recipe=recovery.recipe(ID)
    check(info['can_build'] and info['generation']=='xpp' and recipe['source_sha256']==HASH[DAT],'wrong recipe')
    files=recovery.build(ID,source,startup=True,internal_flash=False)
    check({k:digest(v) for k,v in files.items()}==HASH,'unexpected file set or hashes')
    check(files[DAT]==source and len(files['ffboot.bin'])==recipe['plan']['size'],'size or DAT mismatch')
    folder.mkdir()
    for name in ('ffsys.bin','ffboot.bin'):
        with (folder/name).open('xb') as f:f.write(files[name])
    check(digest(dat.read_bytes())==HASH[DAT],'original changed')
    return dict(runtime=digest(Path(native.__file__).read_bytes()),availability=info,hashes=HASH,
                bytes={k:len(v) for k,v in files.items()},virtual_card=['ffsys.bin','ffboot.bin'],dat_on_card=False)
if __name__=='__main__':
    print(json.dumps(build(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
