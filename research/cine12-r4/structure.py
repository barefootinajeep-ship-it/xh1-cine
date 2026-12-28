"""Reconfirm which parts of the matching application changed using local files."""
from pathlib import Path
import json,sys
from check_card import require,verify_folder,BUILD,digest
from build import CODE,DATA,menu,locators
ROOT=Path(__file__).resolve().parents[1]

def inspect(pair,stock):
    verify_folder(pair)
    h,b=menu.pair(stock)
    im=(pair/'ffboot.bin').read_bytes()
    require((pair/'ffsys.bin').read_bytes()==h,'header changed')
    # Known text, labels and table locations for this image only.
    ranges=[(0x613b00,0x614000),(0xf746cc,0xf746d4),(0x10ec800,0x10ed000),
            (0x26581d0,0x265ab80),(0x26793d0,0x26795fc),(0x29f9550,0x2a00394),
            (CODE,0x1b22000),(DATA,0x30dc000)]
    newcode_end=CODE+1764
    require(b[CODE:0x1b22000]==bytes(0x1b22000-CODE) and
            im[newcode_end:0x1b22000]==b[newcode_end:0x1b22000],'invalid text length')
    points=locators()[0]
    for name,(a,orig) in points.items():
        require(b[a:a+len(orig)]==orig,'incorrect original instruction for '+name)
        require(im[a+4:a+len(orig)]==orig[4:],'unexpected second instruction')
        branch=int.from_bytes(im[a:a+4],'little')
        displacement=branch&0xffffff
        if displacement&(1<<23):displacement-=1<<24
        dst=a+8+displacement*4
        require(branch>>24==(0xeb if orig[3]==0xeb else 0xea) and CODE<=dst<newcode_end,
                'movie control outside the selected code section')
        ranges.append((a,a+4))
    start=0
    n=0
    for a,z in sorted(ranges):
        require(start<=a<z<=len(b) and im[start:a]==b[start:a],'change outside movie code, labels or tables')
        n+=sum(x!=y for x,y in zip(im[a:z],b[a:z]))
        start=z
    require(im[start:]==b[start:] and n==3940,'unexpected changed-byte count')
    require(b[0x1d02b40:0x1d03000]==im[0x1d02b40:0x1d03000],'old data address still in use')
    require(b[0x1cf385c:0x1cf385c+118*56]==im[0x1cf385c:0x1cf385c+118*56],
            'standard timing row or end marker changed')
    return dict(sha256=BUILD,header_unchanged=True,changed_bytes=n,original_timing_unchanged=True,
                original_application=digest(b),movie_instructions_checked=len(points),
                new_text_start=hex(CODE),new_text_end_exclusive=hex(newcode_end),
                section_end_exclusive='0x1b22000',unmodified_after_text_bytes=0x1b22000-newcode_end,
                original_data_area_unchanged=True)

if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Pass the path to the original 2.15 application pair')
    result=inspect(ROOT/'SD-card',Path(sys.argv[1]))
    saved=ROOT/'verification/structure.json'
    if saved.exists():require(result==json.loads(saved.read_bytes()),'structure report mismatch')
    print(json.dumps(result,indent=2))
