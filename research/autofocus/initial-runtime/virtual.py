"""Use only local files and an ephemeral emulator. The host handles lab module loading."""
from build import *
from fujimod._native.emulator import Board
from PIL import Image
dat,base=map(Path,sys.argv[1:3])
check(digest(dat.read_bytes())==HASH[DAT],"unrecognized source")
lab=Path('image')
manifest=json.loads((lab/'BUILD.JSN').read_text())
check(manifest['stock_sha256']==HASH[DAT] and not manifest['installable'],'target')
def trial(add):
 files={n:base/n for n in ('ffboot.bin','ffsys.bin')}
 if add:files.update({'XH1LAB/'+n:lab/n for n in ['BUILD.JSN','CINE.ARM','EYE.Q16','FACE.Q16']})
 spec=dict(body='xh1',firmware='2.15',firmware_files={'update':str(dat.resolve())},
            settings={'language':'en','setup':'done'},picture='bars',boot='sd-card',
            boot_cache=False,run_to_rec=False,sd_card=dict(present=True,files={n:{'source':str(p.resolve())} for n,p in files.items()}))
 b=Board.open_camera(json.dumps(spec))
 try:
    saved={}
    for n,p in files.items():
        raw=b.card_read('sd',n)
        check(raw==p.read_bytes(),n)
        if n in HASH:check(digest(raw)==HASH[n],n)
        elif p.name!='BUILD.JSN':check(digest(raw)==manifest['files'][p.name]['sha256'],n)
        saved[n]=digest(raw)
        if add and n.startswith('XH1LAB/'):
            Path('readback').mkdir(exist_ok=True)
            (Path('readback')/p.name).write_bytes(raw)
    def run(ms):
        b.run_until(ms*54000,b.boot_quantum)
        check(not json.loads(b.failure()),b.failure())
    for e in json.loads(Path('actions.json').read_text()):
        run(e['at_ms'])
        if 'adc' in e:b.xpp_adc_input('adc',e['adc']['channel'],e['adc']['sample'])
        else:
            b.release_holds()
            b.set_position(e['set']['control'],e['set']['position'])
    run(12000)
    _,seq,w,h,rgb=b.display_frames()[0]
    if add: Image.frombytes('RGBA',(w,h),rgb).save('stock-screen.png')
    selector=json.loads(b.control_state())['positions']['focus_mode_selector']
    check(selector=='C','mode')
    return dict(readback=saved,selector=selector,ticks=b.now,display=digest(rgb))
 finally:b.close()
data=dict(module=trial(True),control=trial(False),host_load=True,guest_execution_proven=False)
data['same_display']=data['module']['display']==data['control']['display']
check(digest(dat.read_bytes())==HASH[DAT],'source changed')
Path('virtual.json').write_text(json.dumps(data,indent=2)+'\n')
print(data['same_display'])
