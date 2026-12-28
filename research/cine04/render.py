from monitor import *
from PIL import ImageDraw,ImageFont,ImageFilter
import math,zlib
def font(s):return ImageFont.truetype('/System/Library/Fonts/Menlo.ttc',s)
def image(i,pos):
 im=Image.new('RGB',(3840,2160),'#0a1420')
 d=ImageDraw.Draw(im)
 for x in range(0,3840,80):d.line((x,0,x,2160),fill='#182a3a',width=2)
 for y in range(0,2160,80):d.line((0,y,3840,y),fill='#182a3a',width=2)
 pale='#edf2f4';gold='#ffac60'
 for x,y,txt,c in [(156,396,'X-H1    /    CINE 04',pale),(3684,396,'VIRTUAL    /    FOCUS REPLAY',gold),(156,1674,'3824 × 1600    /    24 FPS',pale),(3684,1674,'FRAME   %03d    /    120'%(i+1),pale)]:
    d.text((x,y),txt,font=font(60),fill=c,anchor='la' if x<2000 else 'ra')
 for cx in (735,3105):
    for r in range(80,406,50):d.ellipse((cx-r,1080-r,cx+r,1080+r),outline='#516777',width=3)
    for k in range(120):
        a=math.pi*k/60
        pt=lambda r:(cx+r*math.cos(a),1080+r*math.sin(a))
        d.line([pt(330 if k%5==0 else 350),pt(366)],fill=pale,width=4)
    a=i*math.pi/60
    d.line([(cx,1080),(cx+310*math.sin(a),1080-310*math.cos(a))],fill=gold,width=10)
    d.ellipse((cx-17,1063,cx+17,1097),fill=gold)
 tile=Image.new('RGB',(880,640),'#174749')
 t=ImageDraw.Draw(tile)
 for k in range(144):
    a=math.pi*k/72
    t.pieslice((144,24,736,616),a*180/math.pi,a*180/math.pi+1.25,fill='#c4f1e5')
 for x in range(16,130,6):
    for y in range(16,624,6):
        if (x//6+y//6)%2:
            for xx in (x,x+734):t.rectangle((xx,y,xx+5,y+5),fill='#92dbd7')
 t.ellipse((410,290,470,350),fill='#174749')
 im.paste(tile.filter(ImageFilter.GaussianBlur(abs(pos-(2900 if i<60 else 1100))/62)),(1480,760))
 d.line((1480,1510,2360,1510),fill='#678593',width=5)
 x=1480+880*pos//4000
 d.rectangle((x-9,1486,x+9,1534),fill=gold)
 y,u,v=im.convert('YCbCr').split()
 return y.tobytes()+Image.merge('LA',(u.resize((1920,1080)),v.resize((1920,1080)))).tobytes()
b=open_board({'XH1LAB/CINE.ARM':'CINE.ARM'})
log=dict(boot=run(b,True),frames=[])
movie(b)
with open('frames.z','wb') as f:
 for row in json.load(open('../v3/take.json'))['frames']:
    i=row['i']
    raw=image(i,row['position'])
    b.physical_write(A+0x400000,raw)
    b.physical_write(M,struct.pack('<I',1))
    r=run(b)
    data=b.physical_read(A+0x1200000,9177600)
    expected=b''.join(raw[y*3840+8:y*3840+3832] for y in [*range(280,1880),*range(2300,3100)])
    check(words(b)[1]==1 and data==expected,'ARM crop mismatch')
    comp=zlib.compress(data,1)
    f.write(struct.pack('<I',len(comp))+comp)
    log['frames'].append([i,row['position'],r['hits'],sha(data)])
    if i%10==0:print(i,f.tell(),flush=True)
b.close()
Path('crop.json').write_text(json.dumps(log,indent=1))
