from functools import cache

import cv2
import numpy as np
from PIL import Image
from shapely import Polygon, make_valid, union_all

from ..allium.trace import objects


def region(field,threshold):
    smooth = cv2.resize(np.pad(field,1),None,fx=4,fy=4,interpolation=cv2.INTER_LINEAR)
    paths,tree = cv2.findContours((smooth>=threshold).astype("uint8"),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    polygons = []
    for i,path in enumerate(paths):
        if tree[0,i,3]>=0 or cv2.contourArea(path)<4:
            continue
        rings = []
        child = tree[0,i,2]
        while child>=0:
            if len(paths[child])>=3:
                rings.append((paths[child][:,0]+.5)/4-1)
            child = tree[0,child,0]
        polygons.append(make_valid(Polygon((path[:,0]+.5)/4-1,rings)).simplify(.7))
    return union_all(polygons)


#//////////////////////////////////////////////////////////////////////#


@cache
def iconmesh(path):
    with Image.open(path) as image:
        pixels = np.array(image.convert("RGBA"))
    alpha = pixels[:,:,3]
    covered = region(alpha,42)
    solid = covered.intersection(region(alpha,159))
    bright = np.minimum(pixels[:,:,0],alpha)
    white = solid.intersection(region(bright,146))
    rows = []
    for shape,shade,opacity in ((covered-solid,0,80),(solid-white,0,234),(white,255,255)):
        for item in objects(shape,1,0j,opacity):
            parts = item.rstrip(";").split(",")
            data = {int(k):float(v) for k,v in zip(parts[::2],parts[1::2])}
            rows.append((693,data[2],-data[3],data[128],data[129],data[6],0,0,
                         shade,shade,shade,opacity,5,0,0))
    return rows
