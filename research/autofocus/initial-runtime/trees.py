"""Portable detector models + v7 contrast search. No camera data is required."""
from pathlib import Path
import hashlib,struct,subprocess,sys,tempfile,base64,json,os
root=Path(__file__).resolve().parent
def digest(b):return hashlib.sha256(b).hexdigest()
def models():
    buffers=[]
    for file,trees,nodes,record,want in [('facefinder',468,63,128,'d8014993e7298c7b1865d1f8b855d6dbf4ec5c808bf879e2091ab6837abf90cd'),
        ('puploc',100,1023,3071,'aa01adf34e5af6ed333be75e934275fc39fba2b63790cb340353b2d459c96ccc')]:
        data=(root/'models'/file).read_bytes()
        if digest(data)!=want:raise ValueError('wrong model '+file)
        b=bytearray(data[16:])
        for i in range(trees):
            start=4*(i*record+nodes)
            fmt='<'+str(record-nodes)
            pred=struct.unpack_from(fmt+'f',b,start)
            struct.pack_into(fmt+'i',b,start,*(round(p*65536) for p in pred))
        buffers.append(bytes(b))
    return buffers
