from functools import cache

import cv2
import numpy as np
from PIL import Image

from .materials import geometry


@cache
def lighting(source,chair):
    with Image.open(source) as image:
        rgba=np.asarray(image.convert("RGBA"))
    alpha=cv2.GaussianBlur(rgba[:,:,3].astype("float32"),(0,0),1.3)
    y,x=np.indices(alpha.shape)
    rows=[]
    if chair:
        rgb=rgba[:,:,:3].astype(float)
        previous=0
        for rank,level in enumerate((5,14,25,36,50,63,76,88,98)):
            edge=(abs(alpha-level)<2)&(y<270)
            yy,xx=np.where(edge)
            if len(xx)<12:
                continue
            (cx,cy),(width,height),angle=cv2.fitEllipse(np.column_stack((xx,yy)).astype("float32"))
            target=np.median(rgb[edge],axis=0)
            opacity=round((level-previous)*255/(255-previous))
            rows.append((497,cx+.5,cy+.5,width/50,height/50,angle,0,0,
                         *map(int,target),opacity,5,rank-30,0))
            previous=level
    previous=0
    for rank,level in enumerate((6,15,27,41,55,72,93)):
        mask=alpha>=level
        if chair:
            mask &= (y>275)&((rgba[:,:,0]<60)|(rgba[:,:,3]>165))
        opacity=round((level-previous)*255/(255-previous))
        for row in geometry(mask,2.5):
            rows.append((*row,0,0,15,12,15,opacity,5,rank-15,0))
        previous=level
    return rows


#//////////////////////////////////////////////////////////////////////#


def replace(source,paints,chair):
    body=[row for layer in paints for row in layer if row[11]>=200]
    return [lighting(source,chair),body]
