import heapq
from functools import cache

import cv2
import numpy as np
from PIL import Image

from .materials import geometry


def coverage(layers,field,color,bands):
    previous=0
    for threshold,alpha in bands:
        opacity=round(255*(alpha-previous)/(255-previous))
        layers.append((field>=threshold,color,opacity))
        previous=alpha


def disks(mask,limit):
    h,w=mask.shape
    half=cv2.resize(mask.astype("float32"),((w+1)//2,(h+1)//2),interpolation=cv2.INTER_AREA)
    target=half>.46
    sy,sx=h/half.shape[0],w/half.shape[1]
    ys,xs=np.indices(half.shape)
    candidates=[]
    for aspect in (.58,1,1.65):
        scaled=cv2.resize(target.astype("uint8"),(max(1,round(w/2/aspect)),target.shape[0]),
                          interpolation=cv2.INTER_NEAREST)
        radius=cv2.distanceTransform(np.pad(scaled,1),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)[1:-1,1:-1]
        top=cv2.dilate(radius,np.ones((3,3),np.uint8))
        cy,cx=np.nonzero((radius>=top-.8)&(radius>1.3))
        for y,x in zip(cy,cx):
            if x%2 or y%2:
                if radius[y,x]<top[y,x]-.02:
                    continue
            r=radius[y,x]-.2
            px=(x+.5)*half.shape[1]/scaled.shape[1]-.5
            rx=r*half.shape[1]/scaled.shape[1]
            x1,x2=max(0,int(px-rx)),min(half.shape[1],int(px+rx+2))
            y1,y2=max(0,int(y-r)),min(half.shape[0],int(y+r+2))
            stamp=((xs[y1:y2,x1:x2]-px)/rx)**2+((ys[y1:y2,x1:x2]-y)/r)**2<=1
            iy,ix=np.nonzero(stamp)
            indices=(iy+y1)*half.shape[1]+ix+x1
            if len(indices):
                candidates.append((indices,(497,(px+.5)*sx,(y+.5)*sy,rx*sx/25,r*sy/25,0)))
    missed=target.flatten().astype(np.int16)
    missed[~target.ravel()]=-2
    queue=[(-len(ix),i) for i,(ix,_) in enumerate(candidates)]
    heapq.heapify(queue)
    placed=[]
    while queue and len(placed)<limit:
        pred,i=heapq.heappop(queue)
        if pred>=-1:
            break
        indices,shape=candidates[i]
        cost=-int(missed[indices].sum())
        if cost>pred:
            heapq.heappush(queue,(cost,i))
            continue
        placed.append(shape)
        missed[indices]=np.minimum(missed[indices],0)
    return placed


def pump(path):
    with Image.open(path) as image:
        rgba=np.array(image.convert("RGBA"),dtype=np.float32)
    r,g,b,alpha=np.moveaxis(rgba,2,0)
    layers=[]
    outer=alpha>200
    tone=np.minimum(np.minimum(r,g),b)*alpha/255
    shadow=cv2.GaussianBlur((alpha-tone)*255/np.maximum(1,255-tone),(0,0),1.35)
    coverage(layers,shadow,(0,0,0),((5,11),(22,36),(51,76)))
    white=np.where(alpha<248,tone,0)
    coverage(layers,cv2.GaussianBlur(white,(0,0),.85),(229,234,240),((8,23),(40,66),(98,132),(174,210)))
    output=[]
    for order,(mask,color,opacity) in enumerate(layers):
        output.extend((*row,0,0,*color,opacity,5,order,0) for row in geometry(mask,2.17 if order>=3 else 2.85))
    layers=((outer,(45,60,79),82),
            (outer&(b>137),(101,149,255),75),
            (outer&(b>126)&(b<230),(74,114,207),95),
            (outer&(r>140)&(b>202),(171,213,255),26),
            (outer&(r>191)&(b>225),(215,231,255),16))
    for order,(mask,color,limit) in enumerate(layers,5):
        shapes=geometry(mask,1.1) if order>=8 else disks(mask,limit)
        output.extend((*row,0,0,*color,255,5,order,0) for row in shapes)
    return output


def halos(target,visible,color,rank,limit):
    h,w=target.shape
    size=(round(w/2),round(h/2))
    desired=cv2.resize(target.astype("float32"),size,interpolation=cv2.INTER_AREA)
    weights=cv2.resize(visible.astype("float32"),size,interpolation=cv2.INTER_AREA)
    current=np.zeros_like(desired)
    out=[]
    brushes=[]
    for radius in (5,9,15,24,36,54):
        for stretch in (1,1.65):
            rx,ry=round(radius*stretch/2),max(1,round(radius/2))
            y,x=np.mgrid[-ry:ry+1,-rx:rx+1]
            kernel=np.maximum(0,1-np.sqrt((x/(rx+.5))**2+(y/(ry+.5))**2))**1.46
            brushes.append((kernel.astype("float32"),rx,ry))
    for _ in range(limit):
        residual=(desired-current)*(1-current)*weights
        gain=(1-current)**2*weights
        best=None
        for kernel,rx,ry in brushes:
            dot=cv2.filter2D(residual,-1,kernel,borderType=cv2.BORDER_CONSTANT)
            denom=cv2.filter2D(gain,-1,kernel**2,borderType=cv2.BORDER_CONSTANT)
            opacity=np.clip(dot/np.maximum(.0001,denom),0,1)
            score=opacity*(2*dot-opacity*denom)
            _,value,_,(x,y)=cv2.minMaxLoc(score)
            if best is None or value>best[0]:
                best=value,kernel,rx,ry,x,y,float(opacity[y,x])
        value,kernel,rx,ry,x,y,opacity=best
        if value<.19:
            break
        x1,y1=max(0,x-rx),max(0,y-ry)
        x2,y2=min(size[0],x+rx+1),min(size[1],y+ry+1)
        region=current[y1:y2,x1:x2]
        region+=(1-region)*opacity*kernel[y1-y+ry:y2-y+ry,x1-x+rx:x2-x+rx]
        out.append((1888,(x+.5)*w/size[0],(y+.5)*h/size[1],
                    (2*rx+1)*w/size[0]/60,(2*ry+1)*h/size[1]/60,0,0,0,*color,round(255*opacity),5,rank,0))
    return out


def electrode(path):
    with Image.open(path) as image:
        rgba=np.array(image.convert("RGBA"),dtype=np.float32)
    r,g,b,alpha=np.moveaxis(rgba,2,0)
    bulb=np.minimum(np.arange(r.shape[1]),np.arange(r.shape[1])[::-1])[None,:]<85
    opaque=alpha>163
    chroma=g-r
    metal=bulb&opaque&(chroma<38)
    masks=((metal,(52,52,61),36),(metal&(g>78),(106,112,131),40),
           (metal&(g>128),(149,155,176),42),(metal&(g>187),(194,208,230),30))
    out=[]
    for rank,(mask,color,limit) in enumerate(masks):
        out.extend((*row,0,0,*color,255,5,rank,0) for row in disks(mask,limit))
    bright=(r>215)&(g>234)&(alpha>138)
    lum=np.minimum(1,np.maximum(0,(g-r)/126))
    glow=np.where(bulb&(alpha>235),lum,alpha/255)
    glow=np.where((g-r>15)|bright,glow,0)
    glow=cv2.GaussianBlur(glow,(0,0),1.5)
    for row in halos(glow,~bright,(108,249,255),4,44):
        out.append((*row[:3],row[3]*.74,row[4]*.74,*row[5:11],min(255,round(row[11]*1.08)),*row[12:]))
    for mask,color,rank in ((glow>.9,(154,250,255),5),(bright,(253,255,255),6)):
        smooth=cv2.GaussianBlur(mask.astype("float32"),(0,0),.85)>.46
        out.extend((*row,0,0,*color,255,5,rank,0) for row in geometry(smooth,1.15))
    return out


@cache
def fitted(path,atlas):
    return pump(path) if atlas=="obj_pump" else electrode(path)
