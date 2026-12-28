from bench import *
def board(src):
 Path('reserve').write_bytes(bytes(16777216))
 b=open_board({'XH1LAB/CINE.ARM':src,'DCIM/TAKE.TMP':'reserve'})
 movie(b)
 b.physical_write(A+0x4000,struct.pack('<I',0xeafffffe))
 return b
