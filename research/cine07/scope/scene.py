import numpy as np
from PIL import Image,ImageDraw
rng=np.random.default_rng(239)
W,H=3824,1600
x=np.arange(W); y=np.arange(H)[:,None]
def gradient(stops):
 return np.stack([np.interp(y,[s[0] for s in stops],[s[1][i] for s in stops]) for i in range(3)],axis=2)
sky=gradient([(0,[28,49,86]),(345,[100,105,150]),(720,[242,148,120]),(988,[255,199,118]),(990,[235,147,108]),(1300,[106,92,128]),(1600,[34,57,94])])
d=np.hypot((x-2600)*.74,y-663)
rgb=sky+np.exp(-d[:,:,None]/420)*np.array([85,48,4])
rgb[(x-2600)**2+(y-663)**2<192**2]=[255,238,185]
for i in range(95):
 cy=rng.integers(160,760); cx=rng.integers(W); w=rng.integers(90,880)
 rgb[cy:cy+rng.integers(1,6),cx:cx+w]+=[16,8,4]
for i,c in enumerate([[176,111,127],[125,90,120],[75,68,103],[42,51,80],[22,35,58]]):
 ridge=np.interp(x,[0,750,1240,1980,2690,3270,W],[335,605,450,720,840,565,310])+i*84
 for scale in (400,150,50,10,3):
  k=np.arange(0,W+scale,scale)
  ridge+=np.interp(x,k,rng.normal(0,scale**.72,len(k)))
 if i>=3:ridge-=rng.exponential(5,W)
 rgb[(y>=ridge)&(y<990)]=c
for j in range(990,H):
 f=(j-990)/610
 wid=12+int(f*80)
 shift=np.repeat(rng.integers(-80,80,W//wid+1),wid)[:W]
 back=rgb[989-int((j-990)*.76),np.clip(x+shift,0,W-1)]
 rgb[j]=rgb[j]*.49+back*.51+rng.normal(0,3)
for i in range(8200):
 cy=rng.integers(990,H);cx=rng.integers(W);w=rng.integers(2,58)
 rgb[cy:cy+2,cx:cx+w]+=rng.uniform(-19,19)
 if abs(cx-2600)<rng.normal(124,80):rgb[cy:cy+2,cx:cx+w]+=[92,63,22]
rgb+=rng.normal(0,1.7,(H,W,1))
im=Image.fromarray(np.clip(rgb,0,255).astype('uint8'))
draw=ImageDraw.Draw(im)
for i in range(19):
 a=int(rng.normal(1440,200));b=int(358+abs(a-1510)*.32+rng.normal(0,30));n=int(rng.integers(7,25))
 draw.line([(a-n,b-4),(a-n//2,b-5),(a,b+2),(a+n//2,b-6),(a+n,b-7)],fill='#202743',width=3)
im.resize((956,400)).save('scene.jpg',quality=93)
p=np.asarray(im.convert('YCbCr')).astype('float32')
l=np.full((2160,4096),128,'uint8');c=np.empty((1080,2048,2),'uint8');c[:]=[54,222]
l[280:1880,136:3960]=np.rint(16+219*p[:,:,0]/255)
c[140:940,68:1980]=np.rint(16+224*p[:,:,1:].reshape(800,2,1912,2,2).mean(axis=(1,3))/255)
open('reserve','wb').write((l.tobytes()+c.tobytes()).ljust(16777216,b'\0'))
