from math import atan2,degrees,hypot
from functools import cache
import cv2
import numpy as np
from PIL import Image
from .materials import geometry


def segment(left,right,ytop,ybottom,color,alpha,order):
    center=(ytop+ybottom)/2
    x1,y1=left,center[0]
    x2,y2=right,center[1]
    angle=atan2(y2-y1,x2-x1)
    height=np.mean(ybottom-ytop)*np.cos(angle)
    if height>.1:
        yield 495,(x1+x2)/2,(y1+y2)/2,(hypot(x2-x1,y2-y1)+.8)/38.4,(height+.25)/38.4,degrees(angle),0,0,*color,alpha,5,order,0


@cache
def paper(source):
    with Image.open(source) as im:
        pixels=np.array(im.convert("RGBA"))
    h,w=pixels.shape[:2]
    rgb,alpha=pixels[:,:,:3],pixels[:,:,3]
    white=(rgb.min(2)>202)&(alpha>200)
    top=np.argmax(white,axis=0).astype(float)
    bottom=h-np.argmax(white[::-1],axis=0).astype(float)
    valid=(top>0)&(bottom>top)&(bottom-top<40)
    axis=np.arange(w)
    top,bottom=[np.interp(axis,axis[valid],v[valid]) for v in (top,bottom)]
    tone=cv2.GaussianBlur(rgb,(0,0),9)
    rows=[]
    for left in range(0,w,12):
        right=min(w,left+12)
        both=[left,min(right,w-1)]
        brow,edge=top[both],bottom[both]-1.9
        for j,(start,end,opacity) in enumerate(((12,23,11),(6,12,24),(2,6,43),(-1,2,88))):
            rows.extend(segment(left,right,edge+start,edge+end,(0,0,0),opacity,j))
        rows.extend(segment(left,right,brow-4,edge+.4,(255,255,255),255,5))
        x=(left+right)//2
        step=int(min(brow))-9
        for j,(y0,y1) in enumerate(((0,step//3),(step//3,2*step//3),(2*step//3,step))):
            color=tuple(map(int,np.median(tone[y0:y1,x],axis=0)))
            rows.append((495,(left+right)/2,(y0+y1)/2,(right-left+.8)/38.4,(y1-y0+.6)/38.4,0,0,0,*color,255,5,6+j,0))
        color=tuple(map(int,np.median(rgb[max(0,step-15):step,x],axis=0)))
        rows.extend(segment(left,right,np.minimum(brow-15,step-1),brow+.5,color,255,9))
    shade=tone[:,:,0].astype(float)-rgb[:,:,0]
    interior=np.indices((h,w))[0]<top[None,:]-4
    for j,cutoff in enumerate((8,15,25)):
        mask=(cv2.GaussianBlur(shade,(0,0),1.4)>cutoff)&interior
        for row in geometry(mask,1.6):
            rows.append((*row,0,0,117,73,36,72,5,11+j,0))
    return sorted(rows,key=lambda row:row[13])
