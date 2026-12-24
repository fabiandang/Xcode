"""Bloom + filmic grade. usage: python grade.py IN.exr OUT.png [exposure]"""
import bpy, sys, numpy as np
from scipy.ndimage import gaussian_filter as gf
from PIL import Image
im=bpy.data.images.load(sys.argv[1]); w,h=im.size; a=np.empty(w*h*4,np.float32); im.pixels.foreach_get(a); a=a.reshape(h,w,4)[::-1,:,:3]
a=a*(float(sys.argv[3]) if len(sys.argv)>3 else 1.)
hi=np.clip(a-.8,0,8); bl=sum(k*np.dstack([gf(hi[...,c],w*s) for c in range(3)]) for s,k in((.002,.12),(.008,.14),(.03,.22)))
a=a+bl
y,x=np.mgrid[0:h,0:w]; r=np.hypot((x/w-.5),(y/h-.5)); a*=(1-.75*np.clip(r-.32,0,1)**1.3*2)[...,None]
a=a+np.array([.004,.003,.010])
a=np.clip((a*(2.51*a+.03))/(a*(2.43*a+.59)+.14),0,1)          # ACES fit
g=np.where(a<=.0031308,a*12.92,1.055*a**(1/2.4)-.055); l=g.mean(2,keepdims=True); g=np.clip(l+(g-l)*1.1,0,1)
Image.fromarray((g*255+.5).astype('uint8')).save(sys.argv[2],optimize=True)
