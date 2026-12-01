from functools import cache

import cv2
import numpy as np
from PIL import Image
from shapely import Polygon

from ..allium.trace import objects


#//////////////////////////////////////////////////////////////////////#


@cache
def material(source):
    with Image.open(source) as file:
        image = np.asarray(file.convert("RGB").resize((90,100),Image.Resampling.BOX))
    smooth = cv2.GaussianBlur(image,(7,7),1.5)
    light = smooth[:,:,0].astype(float)+smooth[:,:,1]
    bands = np.linspace(light.min(),light.max()+1,9)
    faces = []
    for n,lower in enumerate(bands[:-1]):
        mask = light>=lower
        color = bytes(np.median(smooth[mask&(light<bands[n+1])],axis=0).astype("uint8")).hex()
        if n==0:
            faces.append((color,None))
            continue
        outlines,parents = cv2.findContours(mask.astype("uint8"),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
        points = [cv2.approxPolyDP(c,1.25,True).reshape(-1,2) for c in outlines]
        for i,poly in enumerate(points):
            if parents[0,i,3]!=-1 or len(poly)<3:
                continue
            holes = [p for j,p in enumerate(points) if parents[0,j,3]==i and len(p)>=3]
            geometry = Polygon(poly,holes).buffer(0)
            if geometry.area>8:
                faces.append((color,geometry))
    return faces


def moving(demo,source,side,x,y,width,height):
    g = demo.g
    groups = (demo.viewgroup("covers"),g.group("art/cover "+side),g.group("art/moving flaps"))
    for depth,(color,shape) in enumerate(material(source)):
        channel = g.tint(color)
        if shape is None:
            g.rect(x,y,width,height,channel,groups,-3,-50)
            continue
        direction = 1 if side=="left" else -1
        for data in objects(shape,1,0j,channel,.3):
            values = data.strip(";").split(",")
            p = dict(zip(values[::2],values[1::2],strict=True))
            px = x+direction*(float(p["2"])-44.5)*width/89
            py = y+direction*(float(p["3"])+49.5)*height/99
            scale = height/99
            g.object(693,px,py,{6:(float(p["6"])+(180 if direction<0 else 0))%360,21:channel,
                     24:-3,25:-49+depth,57:".".join(map(str,groups)),64:1,67:1,96:1,121:1,
                     128:float(p["128"])*scale,129:float(p["129"])*scale,134:1})
