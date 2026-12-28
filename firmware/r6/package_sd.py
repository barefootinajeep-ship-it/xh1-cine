"""Prepare and verify a local X-H1 BODY 2.15 movie application test pair. No card access."""
import argparse
from pathlib import Path
import json
from hashlib import sha256
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from application import apply, get_image, ORIGINAL
from mode_data import need
import sensor
HEADER='d9fc088f618e529dc8a69417762a9a35b6df3f3d844ef26e3ee01a10287eb693'
CANDIDATE='3b5f1e5cf896012232b351e205841108afc39e90659fe833388b0d55703aec63'
OVERLAY='19998d56acb974fa8e48b07f12a1ace1aee5d74279b305747e17ef24c92ab540'
ARCHIVE='XH1-2.15-R6-239-5994p-SD-test.zip'
def sha(d):return sha256(d).hexdigest()
def put(p,d):
    if not p.exists():
        with p.open('xb')as f:f.write(d)
    need(p.is_file() and not p.is_symlink() and p.read_bytes()==d,'unexpected existing contents '+p.name)
def run(base,overlay,root):
    for p in (base,overlay,root):
        need('/Volumes' not in str(p.resolve()), 'local project only')
    sys=(base/'ffsys.bin').read_bytes()
    need(len(sys)==2048 and sha(sys)==HEADER,'stock startup file')
    old=get_image(base/'ffboot.bin')
    need(len(old)==51232768,'reference application length')
    delta=overlay.read_bytes()
    need(sha(delta)==OVERLAY,'release delta')
    fields=json.loads(delta)
    need(all(0x40000<=a<len(old) and len(x)==len(y) for a,x,y in fields),'delta bounds')
    app=bytes(apply(old,fields))
    need(len(app)==len(old) and app[:0x40000]==old[:0x40000] and sha(app)==CANDIDATE,'release identity')
    need(app[0x18d92f0:0x18d92f4]==old[0x18d92f0:0x18d92f4] and app[0x10ecf40:0x10ed000]==bytes(192),'diagnostic residue')
    need(app[sensor.PRESSURE+4:sensor.PRESSURE+24]==old[sensor.PRESSURE+4:sensor.PRESSURE+24],
         'original loss limit')
    need(app[sensor.STOP:sensor.STOP+248]==old[sensor.STOP:sensor.STOP+248],'native stop logic')
    files={'ffsys.bin':sys,'ffboot.bin':app}
    root.mkdir(parents=True,exist_ok=True)
    target=root/'SD-card'
    target.mkdir(exist_ok=True)
    need(not root.is_symlink() and not target.is_symlink(),'output path')
    for n,d in files.items():put(target/n,d)
    need(set(f.name for f in target.iterdir() if not f.name.startswith('.'))==set(files),'unexpected file')
    z=root/ARCHIVE
    if not z.exists():
        with ZipFile(z,'x',compression=ZIP_DEFLATED,compresslevel=6)as archive:
            for name,d in files.items():
                spec=ZipInfo(name,(2026,12,28,0,0,0))
                spec.create_system=3
                spec.external_attr=0o100644<<16
                archive.writestr(spec,d,compress_type=ZIP_DEFLATED,compresslevel=6)
    with ZipFile(z) as archive:
        need(archive.namelist()==list(files) and archive.testzip() is None,'archive')
        for n,d in files.items():need(archive.read(n)==d,'archive readback')
    manifest=dict(body='Fujifilm X-H1',body_firmware='2.15',revision='Cine R6 hardware test',
                  physical_boot_verified=False,physical_recording_verified=False,physical_card_written=False,
                  updater=False,default_enabled=False,stock_header=True,stock_application=ORIGINAL,
                  modified_bytes=sum(i!=j for i,j in zip(old,app)),
                  target=dict(width=3824,height=1600,rate='60000/1001',bitrate_target_mbps=50,
                              aspect='2.39:1',container='MOV',codec='H.264'),
                  files={n:dict(sha256=sha(d),bytes=len(d))for n,d in files.items()},
                  zip=z.name,zip_sha256=sha(z.read_bytes()),zip_bytes=z.stat().st_size,
                  source_delta=OVERLAY)
    put(root/'manifest.json',(json.dumps(manifest,sort_keys=True,indent=2)+'\n').encode())
    put(root/'SHA256SUMS',(''.join(sha(p.read_bytes())+'  '+str(p.relative_to(root))+'\n'for p in [target/n for n in files]+[z,root/'manifest.json'])).encode())
    print(z.resolve(),manifest['zip_sha256'],manifest['zip_bytes'],manifest['modified_bytes'])
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base',type=Path)
    parser.add_argument('overlay',type=Path)
    parser.add_argument('root',type=Path)
    a=parser.parse_args()
    run(a.base,a.overlay,a.root)
