"""Verify and package the tested 24p application in a fresh local directory only."""
from pathlib import Path
import json,sys
from hashlib import sha256
from zipfile import ZipFile,ZIP_DEFLATED
from application import get_image,apply
from mode_data import need
def sha(b):return sha256(b).hexdigest()
def package(base,delta,out):
    out=out.resolve()
    need(not out.exists() and not any(q in out.parents for q in (Path('/Volumes'),Path('/dev'),base.resolve())),'fresh local output required')
    app=get_image(base/'ffboot.bin')
    head=(base/'ffsys.bin').read_bytes()
    need(sha(head)=='d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693','2.15 startup header')
    patch=delta.read_bytes()
    need(sha(patch)=='e9320103c5dc2f0e15bca3a7d1a79a141090d955817486ec0510a62479d909ee','24p delta')
    trial=bytes(apply(app,json.loads(patch)))
    need(sha(trial)=='c0365fab7873c6b3fd49dd3526a3303247727b424ff742300bba962a466fbcf1','24p test identity')
    for start,end in [(0,0x40000),(0x1a71000,0x1a85000),(0x18d5100,0x18dca10),(0x18dca24,0x18e2000),(0x1cf385c,0x1cf385c+118*56),(0x1c2e608,0x1c2e608+71*28)]:
        need(app[start:end]==trial[start:end],'unexpected timing or recovery change')
    files={'ffsys.bin':head,'ffboot.bin':trial}
    card=out/'SD-card'
    card.mkdir(parents=True)
    dest=out/'XH1-2.15-R7-239-24p-50Mbps-experimental.zip'
    with ZipFile(dest,'x',ZIP_DEFLATED,compresslevel=5) as z:
        for name,data in files.items():
            (card/name).write_bytes(data)
            z.writestr(name,data)
    with ZipFile(dest)as z:
        need(z.namelist()==list(files) and z.testzip() is None,'archive')
        for name,data in files.items():
            need(z.read(name)==data==(card/name).read_bytes(),'readback failed')
    (out/'SHA256SUMS').write_text(''.join(sha(x.read_bytes())+'  '+str(x.relative_to(out))+'\n'for x in [card/n for n in files]+[dest]))
    (out/'README.md').write_text('''# X-H1 2.15 · R7 experimental 24p control

Local test files only. No verified hardware fix. R4 and R6 locked up during physical recording. Any hardware trial risks a freeze, storage corruption or lost footage. Keep the files off production cards. This pair is not a camera updater. Never use the firmware update menu with it.

Movie Mode offers 4K 2.39:1, 24P, 50Mbps. The output target is 3824 × 1600 at 24/1. The experimental 59.94p selection is absent. The stock 24p DCI timing and error handling remain intact. The exact application produced 96 distinct frames over 4 seconds on a virtual camera. The same R7 application also completed 120 distinct frames over 5 seconds at the slower simulated encoder setting that stopped R6. Its video payload averaged 51.50 Mb/s. Neither result establishes physical reliability.
''')
    print(dest,sha(dest.read_bytes()))
if __name__=='__main__':package(*map(Path,sys.argv[1:]))
