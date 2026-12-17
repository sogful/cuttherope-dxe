from functools import cache

import numpy as np
from PIL import Image


@cache
def track(path):
    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGBA"),dtype=float)
    height,width = pixels.shape[:2]
    profile = np.median(pixels,axis=1)
    alpha = profile[:,3:4]/255
    black = profile[:,:3]*alpha
    composite = np.hstack((black,black+255*(1-alpha)))
    result = []
    start = 0
    while start<height:
        end = start+1
        while end<height and np.ptp(composite[start:end+1],axis=0).max()<=3:
            end += 1
        r,g,b,a = np.rint(profile[start:end].mean(axis=0)).astype(int)
        if a:
            result.append((495,width/2,(start+end)/2,width/38.4,(end-start)/38.4,0,0,0,
                           int(r),int(g),int(b),int(a),5,0,0))
        start = end
    return result

#//////////////////////////////////////////////////////////////////////#


@cache
def fitting(path,frame):
    import cv2
    from .materials import geometry

    with Image.open(path) as image:
        pixels = np.array(image.convert("RGBA"))
    scale = 3
    red,_,blue,alpha = cv2.resize(pixels,None,fx=scale,fy=scale).transpose(2,0,1).astype(int)
    rows = []

    def fill(mask,color,tolerance,opacity=255):
        rank = len(rows)
        for kind,x,y,sx,sy,angle in geometry(mask,tolerance*scale):
            bleed = .8/30 if opacity==255 else 0
            rows.append((kind,x/scale,y/scale,sx/scale+bleed,sy/scale+bleed,angle,0,0,*color,opacity,5,rank,0))

    solid = alpha>=128
    if frame!=9:
        fill(alpha>=10,(0,0,0),2,15)
        fill(alpha>=24,(0,0,0),1.8,16)
    if frame in (6,7):
        fill(solid,(51,65,73),.65)
        inner = solid & (blue>143)
        slot = solid & (blue<=143)
        _,labels = cv2.connectedComponents(slot.astype("uint8"))
        groove = labels==labels[len(alpha)//2,-1 if frame==6 else 0]
        fill(inner | groove,(112,171,211),.65)
        fill(groove,(31,54,72),.65)
        fill(groove & (blue>=93),(48,86,116),.65)
    else:
        if frame==9:
            fill(solid,(255,255,255),.6)
        fill(solid if frame==10 else solid & (red<175),(31,48,56),.52)
        if frame==10:
            fill(solid & (red>=175),(255,255,255),.52)
        cyan = solid & (red<175) & (blue>=143)
        _,labels,stats,centers = cv2.connectedComponentsWithStats(cyan.astype("uint8"))
        hub = labels[alpha.shape[0]//2,alpha.shape[1]//2]
        fill(cyan & (labels!=hub),(126,194,228),.54)
        x,y = (centers[hub]+.5)/scale
        w,h = stats[hub,2:4]/scale
        rows.append((497,x,y,w/50,h/50,0,0,0,145,223,255,255,5,len(rows),0))
    return rows
