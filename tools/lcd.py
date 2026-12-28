"""Losslessly serialize the virtual LCD. No overlays, resizing or interpolation."""
from binascii import crc32
from struct import pack
import zlib

W,H=720,480
MAGIC=b"\x89PNG\r\n\x1a\n"

def chunk(kind,data):
    return pack(">I",len(data))+kind+data+pack(">I",crc32(kind+data)&0xffffffff)

def pack_panel(pixels):
    if len(pixels)!=W*H*4:
        raise ValueError("Unexpected RGBA dimensions")
    raw=b"".join(b"\0"+pixels[y*4*W:(y+1)*4*W] for y in range(H))
    return (MAGIC+chunk(b"IHDR",pack(">2I5B",W,H,8,6,0,0,0))+
            chunk(b"IDAT",zlib.compress(raw,9))+chunk(b"IEND",b""))

def unpack_panel(png):
    if not png.startswith(MAGIC):
        raise ValueError("Invalid LCD PNG")
    pos=len(MAGIC)
    blocks=[]
    while pos<len(png):
        size=int.from_bytes(png[pos:pos+4],"big")
        kind,data=png[pos+4:pos+8],png[pos+8:pos+8+size]
        if png[pos:pos+size+12]!=chunk(kind,data):
            raise ValueError("Invalid PNG checksum")
        blocks.append((kind,data))
        pos+=size+12
    if [k for k,_ in blocks]!=[b'IHDR',b'IDAT',b'IEND'] or blocks[0][1]!=pack(">2I5B",W,H,8,6,0,0,0):
        raise ValueError("Unexpected LCD PNG encoding")
    raw=zlib.decompress(blocks[1][1])
    n=4*W+1
    if len(raw)!=n*H or any(raw[::n]):
        raise ValueError("Unexpected filter or size")
    return b"".join(raw[y*n+1:(y+1)*n] for y in range(H))
