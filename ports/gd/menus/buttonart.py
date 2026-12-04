from functools import cache
import math
import cv2
import numpy as np
from PIL import Image

from .materials import geometry


def hull(mask):
    points=cv2.findNonZero(mask.astype("uint8"))
    canvas=np.zeros_like(mask,np.uint8)
    if points is not None:
        cv2.fillConvexPoly(canvas,cv2.convexHull(points),1)
    return canvas.astype(bool)


def capsule(mask,color,opacity,rank):
    yy,xx=np.nonzero(mask)
    left,right=xx.min(),xx.max()+1
    mid=(left+right)//2
    y=np.where(mask[:,mid])[0]
    top,bottom=y.min(),y.max()+1
    height=bottom-top
    y=round(top+height*.13)
    near=np.where(mask[y])[0]
    spread=1-math.sqrt(1-(1-2*.13)**2)
    a=np.clip((near.min()-left)/spread,height*.22,height*.74)
    b=np.clip((right-1-near.max())/spread,height*.22,height*.74)
    cx,cy=(left+a+right-b)/2,(top+bottom)/2
    paint=(0,0,*map(int,color),opacity,5,rank,0)
    yield (495,cx,cy,(right-b-left-a)/38.4,height/38.4,0,*paint)
    for x,radius in ((left+a,a),(right-b,b)):
        yield (497,x,cy,2*radius/50,height/50,0,*paint)


def band(mask,image,rank,step):
    ys=np.flatnonzero(mask.any(1))
    top,bottom=ys.min(),ys.max()
    left=cv2.GaussianBlur(mask.argmax(1)[top:bottom+1].astype(float),(1,5),.8).ravel()
    right=cv2.GaussianBlur((mask.shape[1]-mask[:,::-1].argmax(1))[top:bottom+1].astype(float),(1,5),.8).ravel()
    for t in range(top,bottom,step):
        b=min(t+step,bottom)
        y=(b+t)//2
        p,q=left[[t-top,b-top]]
        s,r=right[[t-top,b-top]]
        lo,hi=max(p,q),min(s,r)
        if hi<lo:
            continue
        shoulder=(hi-lo)*.25
        sample=image[y,int(lo+shoulder):int(hi-shoulder)+1,:3]
        color=tuple(map(int,np.median(sample,axis=0)))
        paint=(0,0,*color,255,5,rank,0)
        yield (495,(lo+hi)/2,(b+t+1)/2,(hi-lo+.7)/38.4,(b-t+.8)/38.4,0,*paint)
        for edge,corner,other in ((p,q,lo),(s,r,hi)):
            width=abs(edge-corner)
            if width<.1:
                continue
            # right angle lies on the lower edge if the upper side is narrower.
            rightangle=(other,(b+.5 if abs(edge-other)<.001 else t+.5))
            cx=(edge+corner)/2
            cy=(t+b+1)/2
            yield (693,cx,cy,(width+.7)/30,(b-t+.8)/30,0,int(rightangle[0]<cx),int(rightangle[1]<cy),*paint[2:])


@cache
def button(source):
    with Image.open(source) as file:
        raw=np.array(file.convert("RGBA"))
    h,w=raw.shape[:2]
    axis=np.arange(w)
    solid=raw[:,:,3]>170
    middle=axis[(axis>w*.25)&(axis<w*.75)]
    slope=np.polyfit(middle,solid.argmax(axis=0)[middle],1)[0]
    angle=math.degrees(math.atan(slope))
    warp=cv2.getRotationMatrix2D((w/2,h/2),angle,1)
    image=cv2.warpAffine(raw,warp,(w,h))
    red,green,blue,alpha=image.transpose(2,0,1)
    gold=green[h//2,w//2]>100
    rgb=image[:,:,:3].astype(float)
    rgb=rgb*alpha[:,:,None]/255+(1-alpha[:,:,None]/255)*155
    rows=[]
    for i,(cut,opacity) in enumerate(((8,8),(19,12),(36,15),(72,30),(138,72))):
        rows.extend(capsule(hull(alpha>cut),(47,24,21),opacity,i))
    outer=hull(alpha>170)
    face=hull((red>(225 if gold else 160))&(alpha>160))
    rim=hull((blue>(94 if gold else 60))&(green>(214 if gold else 120))&(red>227)&(alpha>165))
    kernel=cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(11,9))
    center=cv2.erode(rim.astype("uint8"),kernel).astype(bool)
    for i,(mask,nextmask) in enumerate(((outer,face),(face,rim),(rim,center))):
        ring=mask&~nextmask
        base=None
        for j,portion in enumerate((np.ones((h,1),bool),np.arange(h)[:,None]>h*.54)):
            selected=ring&portion&(alpha>180)
            if not np.any(selected):
                continue
            color=tuple(map(int,np.median(rgb[selected],axis=0)))
            if base is not None and max(abs(a-b) for a,b in zip(base,color))<16:
                continue
            base=color
            for record in geometry(mask&portion,.85 if not j else 2.6):
                rows.append((*record,0,0,*color,255,5,10+i,0))
    rows.extend(band(center,rgb,14,4))
    midline=np.median(rgb[:,w*3//8:w*5//8,1],axis=1)
    residual=cv2.GaussianBlur(rgb[:,:,1]-midline[:,None],(0,0),3)
    yy,xx=np.indices(center.shape)
    for side in (axis<w*.38,axis>w*.62):
        light=np.where(center&side[None,:],np.clip(residual-4,0,85),0)
        total=light.sum()
        if total<1:
            continue
        x,y=(light*xx).sum()/total,(light*yy).sum()/total
        coords=np.stack((xx-x,yy-y))
        cov=(coords.reshape(2,-1)*light.ravel())@coords.reshape(2,-1).T/total
        values,directions=np.linalg.eigh(cov)
        ew,eh=4*np.sqrt(values)
        tilt=math.degrees(math.atan2(directions[1,0],directions[0,0]))
        limit=1.35
        for i,fraction in enumerate((1,.90,.80,.70,.60,.50,.40)):
            size=limit*fraction
            ellipse=np.zeros(center.shape,np.uint8)
            while size>.1:
                ellipse.fill(0)
                cv2.ellipse(ellipse,(round(x),round(y)),(max(1,round(ew*size/2)),max(1,round(eh*size/2))),tilt,0,360,1,-1)
                if np.count_nonzero(ellipse&~center)<.006*ellipse.sum():
                    break
                size*=.94
            if i==0:
                limit=size
            color=(255,226,109) if gold else (255,110,74)
            rows.append((497,x,y,ew*size/50,eh*size/50,tilt,0,0,*color,16,5,16+i,0))
    ys=np.arange(h)[:,None]
    thresholds=(143,166,190,212,233) if gold else (115,138,163,194,222,238)
    zones=((axis<w*.28)&(ys<h*.46))|((axis>w*.72)&(ys>h*.51))
    for i,threshold in enumerate(thresholds):
        mask=(blue>threshold)&(green>170)&(alpha>195)&zones
        following=thresholds[i+1] if i+1<len(thresholds) else 256
        samples=rgb[mask&(blue<following)]
        if len(samples):
            color=tuple(map(int,np.median(samples,axis=0)))
            for record in geometry(mask,1.05):
                rows.append((*record,0,0,*color,255,5,25+i,0))
    inverse=cv2.invertAffineTransform(warp)
    result=[]
    for obj,x,y,sx,sy,rotation,*rest in rows:
        x,y=inverse @ [x,y,1]
        result.append((obj,x,y,sx,sy,rotation+angle,*rest))
    return result

