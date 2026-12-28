from bench import *
def board(src):
 check(Path('reserve').stat().st_size==16777216,'raw DCI fixture')
 b=open_board({'XH1LAB/CINE.ARM':src,'DCIM/TAKE.TMP':'reserve'})
 movie(b)
 b.physical_write(A+0x4000,struct.pack('<I',0xeafffffe))
 return b
if __name__=='__main__':
 b=board('../v4/CINE.ARM')
 b.physical_write(A,build('write','job'))
 try:print('result',call(b,A,limit=20000000),b.card_read('sd','DCIM/TAKE.TMP')[:16])
 finally:
    print(b.failure(),b.physical_read(A+0x5000,16),json.loads(b.device_states('xpp-sd'))[0]['host']['registers'][:32])
    b.close()
