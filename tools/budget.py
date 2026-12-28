#!/usr/bin/env python3
"""Compute output envelopes, optionally checking the underlying X-H1 2.15 tables."""
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
import argparse
import json
import struct

# MaxMBPS and MaxFS for H.264 levels 5.1 and 5.2, Table A-1.
LEVELS = {51:(983040,36864),52:(2073600,36864)}
CAP = 8192 * 2160
STOCK = "fb00fe1ad3b76ed228fe949d2cf4479a9b6307ca7cbfd8829c6179cb28f063c0"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def reference(path):
    b = Path(path).read_bytes()
    require(sha256(b).hexdigest() == STOCK, "expected the original X-H1 2.15 application")
    rows = [struct.unpack_from("<7I", b, 0x1bc5048 + k*28) for k in range(12)]
    expected = {base+n*CAP for base in (0x10000000, 0x18000000) for n in range(6)}
    require({r[1] for r in rows} == expected, "unexpected frame buffer banks")
    require(all(r[0]==0 and r[2:]==(CAP,8192,8192,2160,0) for r in rows), "buffer layout")
    stream = 0x1cf385c
    levels = Counter(struct.unpack_from("<I", b, stream+i*56+8)[0] for i in range(117))
    require(b[stream+117*56]==255 and max(levels)==51, "unexpected recording profile table")
    still = struct.unpack_from("<16H", b, 0x1bd7990)
    require(still[-4:]==(6000,4000,3,2), "unexpected still field")
    windows=[]
    for i in range(34,40):
        offset = struct.unpack_from("<I", b, 0x1c2e608+28*i)[0]
        p = struct.unpack_from("<16I", b, 0x1cf9690+4*offset)
        regs = dict(zip(p[::2], p[1::2]))
        require(regs[0]==8 and regs[1]==33, "unexpected sensor sampling mode")
        windows.append(dict(row=i,first=regs[10]+256*regs[11],active=regs[12]+256*regs[13]))
    return dict(stock_sha256=STOCK, profile_counts={str(k):v for k,v in sorted(levels.items())},
                buffers=len(rows), bytes_per_buffer=CAP, still_field=list(still[-4:-2]),
                examined_full_resolution_movie_windows=windows)


def budget(w,h,fps):
    fps = Fraction(fps)
    blocks = ((w+15)//16)*((h+15)//16)
    mbps = blocks*fps
    raw = w*h*2
    meets = {str(level):bool(mbps<=rate and blocks<=size) for level,(rate,size) in LEVELS.items()}
    return dict(width=w,height=h,fps=str(fps),aspect=round(w/h,6),
                megapixels_per_second=round(float(w*h*fps/1_000_000),4),
                macroblocks_per_frame=blocks,macroblocks_per_second=round(float(mbps),3),
                fits_avc_size_and_rate=meets, packed_bytes=raw, spare_bytes=CAP-raw,
                pitch_64_bytes=((w*2+63)//64)*64, fits_current_model_geometry=(
                    16<=w<=4096 and 16<=h<=2160 and w%16==h%16==0))


def report():
    presets=[(4096,2160,24),(3840,2160,"30000/1001"),(3824,1600,"60000/1001"),
             (3824,1600,24),(3136,1312,"60000/1001"),(3840,2560,24),
             (3744,2496,24),(3600,2400,24),(3216,2144,24)]
    return [budget(*r) for r in presets]


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--stock",type=Path,help="Optional local stock ffboot.bin to read")
    a=p.parse_args()
    result={"output":report()}
    if a.stock:
        result["application"]=reference(a.stock)
    print(json.dumps(result,sort_keys=True,indent=2))
