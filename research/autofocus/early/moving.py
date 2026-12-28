"""Synthetic moving charts. Only this generator and the evaluator see object depths."""
import numpy as np
from PIL import Image
from optical import blur
import io

def texture(color):
    y,x=np.indices((128,144))
    values=((x//4+y//7)%2)*76+((x//11)%2)*28+((y//16)%2)*18
    base=np.array([18,87,84] if color==0 else [104,55,13])
    tile=values[:,:,None]+base
    tile[:6]=tile[-6:]=tile[:,:6]=tile[:,-6:]=base+70
    return tile.astype('uint8')
PATCH=[texture(i) for i in (0,1)]
def scene(position,objects,light=1.0,noise=0,seed=0):
    rgb=np.full((480,720,3),68,dtype='uint8')
    for x,y,color,depth in objects:
        if not 72<=x<=648 or not 101<=y<=453:raise ValueError('out of view')
        # Movie scanout places the top of the 720x480 BMP 37 pixels down.
        top=y-37-64
        rgb[top:top+128,x-72:x+72]=blur(PATCH[color],.06*720*abs(position-depth)/1000)
    if light!=1 or noise:
        rgb=np.clip(rgb.astype('float32')*light+np.random.default_rng(seed).normal(
            0,noise,rgb.shape),0,255).astype('uint8')
    buf=io.BytesIO()
    Image.fromarray(rgb).save(buf,format='BMP')
    return buf.getvalue()
