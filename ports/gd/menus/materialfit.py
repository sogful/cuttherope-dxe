from math import cos, radians, sin

import cv2
import numpy as np
from PIL import Image


def shape(row, factor, dims):
    kind,x,y,sx,sy,angle,fx,fy = row[:8]
    basis = {495:38.4,497:50,693:30,3959:30}.get(kind,30)
    a,b = sx*basis/2,sy*basis/2
    turn = radians(angle)
    c,s = cos(turn),sin(turn)
    if kind==497:
        outline = cv2.ellipse2Poly((0,0),(1000,1000),0,0,360,8)/1000
    elif kind==693:
        outline = np.array(((1,1),(-1,1),(1,-1)))
    else:
        outline = np.array(((-1,-1),(1,-1),(1,1),(-1,1)))
    px = outline[:,0]*a*(-1 if fx else 1)
    py = outline[:,1]*b*(-1 if fy else 1)
    points = np.stack(((x+px*c-py*s)*factor,(y+px*s+py*c)*factor),axis=1)
    left,top = np.maximum(np.floor(points.min(0)).astype(int),0)
    right,bottom = np.minimum(np.ceil(points.max(0)).astype(int)+1,dims)
    if left>=right or top>=bottom:
        return
    mask = np.zeros((bottom-top,right-left),np.uint8)
    points = np.rint((points-(left+.5,top+.5))*16).astype(np.int32)
    cv2.fillConvexPoly(mask,points,255,lineType=cv2.LINE_AA,shift=4)
    return (slice(top,bottom),slice(left,right)),mask


def pixels(source,width):
    with Image.open(source) as image:
        scale = width/image.width
        image = image.convert("RGBA").resize((width,round(image.height*scale)),Image.Resampling.LANCZOS)
        raw = np.array(image,np.float32)
        raw[:,:,:3] *= raw[:,:,3:4]/255
        return scale,raw
