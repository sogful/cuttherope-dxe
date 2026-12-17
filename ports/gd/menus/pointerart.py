from functools import cache

import cv2
import numpy as np
from PIL import Image

from .materials import geometry


@cache
def pointer(path,diagram):
    with Image.open(path) as source:
        pixels = np.array(source.convert("RGBA"))
    pixels = cv2.resize(pixels,None,fx=3,fy=3)
    red,_,blue,alpha = pixels.transpose(2,0,1).astype(int)
    solid = alpha>=128
    body = solid
    if diagram:
        _,labels,stats,_ = cv2.connectedComponentsWithStats((solid & (blue>=32) & (blue>=red)).astype("uint8"))
        body = labels==1+np.argmax(stats[1:,cv2.CC_STAT_AREA])
    rows = []

    def fill(mask,color,tolerance,opacity=255,offset=0):
        rank = len(rows)
        for kind,x,y,sx,sy,angle in geometry(mask,tolerance*3):
            rows.append((kind,x/3-offset,y/3+offset,sx/3,sy/3,angle,0,0,*color,opacity,5,rank,0))

    if diagram:
        rope = solid & (red>blue+8)
        fill(solid & ~body & (red<230),(4,2,4),1.0)
        for threshold in (60,134,164,180,196):
            cut = rope & (red>=threshold)
            paint = cut & (red<threshold+24)
            if not paint.any():
                continue
            fill(cut,tuple(map(int,np.median(pixels[paint,:3],axis=0))),1.5)
        fill(solid & ~body & (red>=230),(255,255,255),1.03)

    shift = 8 if diagram else 5
    fill(body,(22,0,57),1.2,18,shift+1)
    fill(body,(22,0,57),.92,20,shift-1)
    fill(body,(46,46,46),.60)
    fill(body & (blue>137),(182,211,223),.8)
    fill(body & (red>195),(209,227,234),.8)
    fill(body & (red>232),(251,252,253),.52)
    return rows

