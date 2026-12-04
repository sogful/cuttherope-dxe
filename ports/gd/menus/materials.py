from functools import cache

import cv2
import numpy as np
from PIL import Image
from shapely import Polygon, make_valid

from .trace import objects


def polygons(mask,tolerance,minimum):
    paths,tree=cv2.findContours(mask.astype("uint8"),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    if tree is None:
        return
    def ring(path):
        return cv2.approxPolyDP(path,tolerance,True)[:,0,:].astype(float)+.5
    for i,path in enumerate(paths):
        if tree[0,i,3]>=0 or cv2.contourArea(path)<minimum:
            continue
        shell=ring(path)
        holes=[]
        child=tree[0,i,2]
        while child>=0:
            points=ring(paths[child])
            if len(points)>=3 and cv2.contourArea(paths[child])>=minimum:
                holes.append(points)
            child=tree[0,child,0]
        if len(shell)>=3:
            yield make_valid(Polygon(shell,holes))


def geometry(mask,tolerance):
    rows=[]
    for polygon in polygons(mask,tolerance,max(5,tolerance**2)):
        for record in objects(polygon,1,0j,255,.18):
            fields=record.rstrip(";").split(",")
            row=dict(zip(map(int,fields[::2]),map(float,fields[1::2])))
            rows.append((693,row[2],-row[3],row[128],row[129],row[6]))
    return rows


@cache
def carton(path):
    with Image.open(path) as source:
        pixels=np.array(source.convert("RGBA"))
    alpha=pixels[:,:,3]
    rgb=pixels[:,:,:3]
    blurred=cv2.GaussianBlur(rgb,(0,0),2.6)
    light=.35*blurred[:,:,0]+.55*blurred[:,:,1]+.10*blurred[:,:,2]
    masks=[(alpha>=cut,opacity) for cut,opacity in ((25,50),(105,150),(210,255))]
    for threshold in (52,72,94,111,124,133,140,146,152,158,164,170,177,185,195):
        masks.append(((alpha>=175)&(light>=threshold),255))
    groups=np.full(alpha.shape,-1,np.int16)
    for i,(mask,_) in enumerate(masks):
        groups[mask]=i
    paints=[]
    for i,(mask,opacity) in enumerate(masks):
        visible=rgb[groups==i]
        if len(visible):
            paints.append((mask,tuple(map(int,visible.mean(axis=0).round())),opacity))
    detail=rgb[:,:,0].astype(float)
    difference=cv2.GaussianBlur(detail,(0,0),5)-cv2.GaussianBlur(detail,(0,0),.7)
    mask=(difference>13)&(alpha>200)
    details=[]
    for i,threshold in enumerate((18,38)):
        dark=mask&(difference>threshold)
        color=tuple(map(int,np.median(rgb[dark],axis=0)))
        details.extend((*row,0,0,*color,255,5,30+i,0) for row in geometry(dark,1.4))
    tolerance=.8
    while True:
        output=[]
        for rank,(mask,color,opacity) in enumerate(paints):
            output.extend((*row,0,0,*color,opacity,5,rank,0) for row in geometry(mask,tolerance))
        if len(output)+len(details)<2000:
            return output+details
        tolerance*=1.1
