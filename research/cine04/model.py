from cpu import *
def create():
 d=json.load(open('xh1-215.json'))
 nodes=d['devices']['nodes']
 for n in nodes:
    if n['name']=='block37':n['model']=dict(kind='h264',base=0xfff5c000,irq=110,run_ticks=800000)
 d['devices']['nodes']=[nodes[48]];return Board(json.dumps(d['execution']),json.dumps(d['devices']),'{}',{'flash':bytes(64*1024*1024)}, {},engine='unicorn')
if __name__=='__main__':
 b=create()
 print(b.device_states('xpp-h264')[:120])
 b.close()
