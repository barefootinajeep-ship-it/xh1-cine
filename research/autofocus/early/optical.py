"""Discrete blur for virtual X-H1 focus charts."""
import math
import numpy as np

def blur(rgb,diameter):
    """Two separable boxes with replicated edges, mirroring the XPP library's blur_rgb."""
    if diameter<1:return rgb
    radius=max(int(diameter>=2),math.floor((diameter/2-1)/2+.5))
    if not radius:return rgb
    size=2*radius+1
    for _ in range(2):
        for axis in (1,0):
            a=rgb.swapaxes(0,axis)
            a=np.pad(a,((radius,radius),(0,0),(0,0)),mode='edge')
            p=np.zeros((len(a)+1,*a.shape[1:]),dtype=np.int32)
            np.cumsum(a,axis=0,dtype=np.int32,out=p[1:])
            rgb=((p[size:]-p[:-size]+radius)//size).astype('uint8').swapaxes(0,axis)
    return rgb
