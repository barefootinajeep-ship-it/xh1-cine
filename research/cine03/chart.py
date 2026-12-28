from PIL import Image,ImageDraw,ImageFont,ImageFilter
import math
def font(n):return ImageFont.truetype('/System/Library/Fonts/Menlo.ttc',n)
def sensor(i,pos):
 im=Image.new('RGB',(960,540),'#101622')
 d=ImageDraw.Draw(im)
 for x in range(0,960,32):d.line((x,0,x,540),fill='#202939')
 for y in range(0,540,32):d.line((0,y,960,y),fill='#202939')
 pale='#e1e5ec';gold='#ffad61'
 d.text((36,98),'X-H1   /   CINE   03',font=font(17),fill=pale)
 d.text((921,98),'VIRTUAL   •   AF-C',font=font(17),anchor='ra',fill=gold)
 d.text((36,425),'2.39 : 1     24 FPS',font=font(15),fill=pale)
 d.text((921,425),'FRAME  %03d'%(i+1),font=font(15),fill=pale,anchor='ra')
 for cx in [188,772]:
    for r in range(22,101,15):d.ellipse((cx-r,270-r,cx+r,270+r),outline='#535c69')
    for k in range(24):
        angle=math.pi*k/12
        point=lambda r:(cx+r*math.cos(angle),270+r*math.sin(angle))
        d.line([point(82),point(91)],fill=pale)
    angle=i*math.pi/60
    d.line([(cx,270),(cx+75*math.sin(angle),270-75*math.cos(angle))],fill=gold,width=3)
    d.ellipse((cx-5,265,cx+5,275),fill=gold)
 tile=Image.new('RGB',(192,144),(18,87,84))
 t=ImageDraw.Draw(tile)
 for x in range(6,186,5):
    for y in range(6,138,6):
        c=100*((x//5+y//6)%2)+24*((x//13)%2)
        t.rectangle((x,y,x+4,y+5),fill=(18+c,87+c,84+c))
 plane=2900 if i<60 else 1100
 im.paste(tile.filter(ImageFilter.GaussianBlur(abs(pos-plane)/240)),(384,198))
 for x,s in [(371,1),(589,-1)]:
    for y,q in [(185,1),(355,-1)]:d.line([(x+18*s,y),(x,y),(x,y+18*q)],fill=pale,width=2)
 d.line((317,414,643,414),fill='#677180',width=2)
 x=317+326*pos//4000
 d.rectangle((x-3,408,x+3,420),fill=gold)
 return im
