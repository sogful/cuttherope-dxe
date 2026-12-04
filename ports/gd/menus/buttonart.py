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
        start,end=int(np.ceil(lo)),int(np.floor(hi))
        if start>=end:
            continue
        line=image[y,start:end+1,:3]
        # keep the beveled rim out of the face samples at the two tips.
        pad=min(5,(end-start)//4)
        if pad:
            line=line.copy()
            line[:pad]=line[pad]
            line[-pad:]=line[-pad-1]
        profile=cv2.GaussianBlur(line[None,:,:],(0,0),2.2)[0]
        cuts=[0]
        for k in range(1,len(profile)):
            if np.max(abs(profile[k]-profile[cuts[-1]]))>6 and k-cuts[-1]>=4:
                cuts.append(k)
        cuts.append(len(profile))
        paints=[]
        for k,(i,j) in enumerate(zip(cuts,cuts[1:])):
            color=tuple(map(int,np.median(profile[i:j],axis=0)))
            paint=(0,0,*color,255,5,rank,0)
            l=lo if k==0 else start+i
            r=hi if k==len(cuts)-2 else start+j
            yield (495,(l+r)/2,(b+t+1)/2,(r-l+.3)/38.4,(b-t+.45)/38.4,0,*paint)
            paints.append(paint)
        for edge,corner,other in ((p,q,lo),(s,r,hi)):
            paint=paints[0] if other==lo else paints[-1]
            width=abs(edge-corner)
            if width<.1:
                continue
            # right angle lies on the lower edge if the upper side is narrower.
            rightangle=(other,(b+.5 if abs(edge-other)<.001 else t+.5))
            cx=(edge+corner)/2
            cy=(t+b+1)/2
            yield (693,cx,cy,(width+.7)/30,(b-t+.8)/30,0,int(rightangle[0]<cx),int(rightangle[1]<cy),*paint[2:])


def shine(rim,image):
    paths,_=cv2.findContours(rim.astype("uint8"),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE)
    path=max(paths,key=cv2.contourArea)[:,0,:].astype(float)
    path=np.vstack((path,path[0]))
    distance=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
    samples=np.arange(0,distance[-1],1.5)
    curve=np.stack([np.interp(samples,distance,col) for col in path.T],axis=1)
    def smooth(values,sigma):
        support=round(3*sigma)
        padded=np.pad(values,((support,support),(0,0)),mode="wrap")
        return cv2.GaussianBlur(padded,(1,2*support+1),sigma)[support:-support]
    curve=smooth(curve,2)
    tangent=np.roll(curve,-1,axis=0)-np.roll(curve,1,axis=0)
    tangent/=np.linalg.norm(tangent,axis=1)[:,None].clip(.001)
    normal=np.column_stack((-tangent[:,1],tangent[:,0]))
    if ((curve.mean(0)-curve)*normal).sum()<0:
        normal*=-1
    offset=np.arange(-3,15,.5)
    probes=curve[:,None,:]+normal[:,None,:]*offset[None,:,None]
    x,y=np.rint(probes).astype(int).transpose(2,0,1)
    colors=image[y.clip(0,image.shape[0]-1),x.clip(0,image.shape[1]-1),:3]
    power=colors[:,:,1]+.40*colors[:,:,2]+.16*colors[:,:,0]
    base=np.minimum(power[:,:3].mean(1),power[:,-3:].mean(1))
    weight=(power-base[:,None]).clip(0)
    peak=weight.max(1)
    weights=(weight-peak[:,None]*.43).clip(0)
    center=(weights*offset).sum(1)/weights.sum(1).clip(.01)
    curve+=normal*smooth(center[:,None],1.5)
    color=smooth(np.sum(colors*weights[:,:,None],axis=1)/weights.sum(1)[:,None].clip(.01),2.1)
    thickness=smooth((weight>peak[:,None]*.56).sum(1)[:,None]*.5,2.3)[:,0].clip(1.3,9)
    curve=np.vstack((curve,curve[0]))
    i=0
    while i<len(curve)-1:
        j=i+1
        while j+1<len(curve) and j-i<37:
            chord=curve[j+1]-curve[i]
            length=np.linalg.norm(chord)
            if length<.1:break
            diff=curve[i:j+2]-curve[i]
            deviation=abs(diff[:,0]*chord[1]-diff[:,1]*chord[0])/length
            if deviation.max()>.55 or abs(color[(j+1)%len(color)]-color[i]).max()>18 or abs(thickness[(j+1)%len(color)]-thickness[i])>1.6:break
            j+=1
        vector=curve[j]-curve[i]
        mid=(curve[i]+curve[j])/2
        width=thickness[i:j].mean()*.72
        rgb=np.rint(color[i:j].mean(0)).astype(int)
        yield (495,*mid,(np.linalg.norm(vector)+.45)/38.4,width/38.4,np.degrees(np.arctan2(vector[1],vector[0])),0,0,*rgb,255,5,19,0)
        i=j


#//////////////////////////////////////////////////////////////////////#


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
    for i,(mask,nextmask) in enumerate(((outer,face),(face,rim))):
        ring=mask&~nextmask
        core=ring&(alpha>180)
        color=tuple(map(int,np.median(rgb[core],axis=0)))
        rows.extend(capsule(mask,color,255,10+i))
    rows.extend(shine(rim,rgb))
    ys=np.arange(h)[:,None]
    thresholds=(153,229) if gold else (125,219)
    zones=((axis<w*.33)&(ys<h*.50))|((axis>w*.67)&(ys>h*.48))
    for i,threshold in enumerate(thresholds):
        mask=(blue>threshold)&(green>165)&(alpha>195)&zones
        following=thresholds[i+1] if i+1<len(thresholds) else 256
        samples=rgb[mask&(blue<following)]
        if len(samples):
            color=tuple(map(int,np.median(samples,axis=0)))
            for record in geometry(mask,.72):
                rows.append((*record,0,0,*color,255,5,25+i,0))
    for spacing in range(3,13):
        facebands=list(band(center,rgb,14,spacing))
        if len(rows)+len(facebands)<=498:
            break
    rows.extend(facebands)
    rows.sort(key=lambda row:row[13])
    inverse=cv2.invertAffineTransform(warp)
    result=[]
    for obj,x,y,sx,sy,rotation,*rest in rows:
        x,y=inverse @ [x,y,1]
        result.append((obj,x,y,sx,sy,rotation+angle,*rest))
    return result

