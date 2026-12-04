import argparse
import gzip
import json
from pathlib import Path

import cv2
import numpy as np

from ..menus.cardboard import fitrows, originals, prune, signature
from ..menus.materialfit import pixels, shape


def ellipses(rows,source,count,seed,width):
    scale,src=pixels(source,width)
    goal=src[:,:,:3]
    h,w=goal.shape[:2]
    cv=np.zeros_like(goal)
    for r in rows:
        stamp=shape(r,scale,(w,h))
        if stamp:
            b,m=stamp
            cv[b]+=m[:,:,None].astype(np.float32)*(r[11]/65025)*(r[8:11]-cv[b])
    rng=np.random.default_rng(seed)
    t=2.399963*np.arange(192)
    radius=np.sqrt((np.arange(192)+.5)/192)
    gridx=np.cos(t)*radius
    gridy=np.sin(t)*radius
    def propose(params):
        x,y,ew,eh,ang=params.T
        turn=np.deg2rad(ang)[:,None]
        dx=ew[:,None]*gridx
        dy=eh[:,None]*gridy
        xx=np.rint(x[:,None]+dx*np.cos(turn)-dy*np.sin(turn)).astype(int)
        yy=np.rint(y[:,None]+dx*np.sin(turn)+dy*np.cos(turn)).astype(int)
        inside=(xx>=0)&(xx<w)&(yy>=0)&(yy<h)
        xx=xx.clip(0,w-1); yy=yy.clip(0,h-1)
        old=cv[yy,xx]
        delta=(goal[yy,xx]-old)*inside[:,:,None]
        n=inside.sum(1).clip(1,None)[:,None]
        mean=(old*inside[:,:,None]).sum(1)/n
        deltaavg=delta.sum(1)/n
        centered=old-mean[:,None,:]
        variance=((centered**2)*inside[:,:,None]).sum((1,2))
        cov=(centered*delta).sum((1,2))
        # solve for the lowest opacity that keeps the fitted color in gamut.
        bounds=np.where(deltaavg>0,deltaavg/np.maximum(255-mean,.1),-deltaavg/np.maximum(mean,.1))
        opacity=np.maximum(bounds.max(1),-cov/np.maximum(1,variance)).clip(.025,.8)
        rgb=(mean+deltaavg/opacity[:,None]).round().clip(0,255)
        effect=(rgb[:,None,:]-old)*opacity[:,None,None]*inside[:,:,None]
        gains=(effect*(2*delta-effect)).sum((1,2))*np.pi*ew*eh/len(t)
        return gains,rgb.astype(int),opacity
    def allowed(params):
        params[:,0]=params[:,0].clip(0,w-1)
        params[:,1]=params[:,1].clip(0,h-1)
        params[:,2]=params[:,2].clip(1,w/2)
        params[:,3]=params[:,3].clip(1,h/4)
        return params
    added=[]
    for _ in range(count*2):
        if len(added)==count:
            break
        err=goal-cv
        coarse=cv2.resize(cv2.GaussianBlur(err,(0,0),1.6),(w//4,h//4),interpolation=cv2.INTER_AREA)
        weights=(coarse**2).sum(2).ravel()+.05
        near=rng.choice(len(weights),112,p=weights/weights.sum())
        yy,xx=np.divmod(near,w//4)
        params=allowed(np.column_stack((xx*4+rng.normal(0,3,112),yy*4+rng.normal(0,3,112),
                            np.exp(rng.uniform(1,4.5,112)),np.exp(rng.uniform(.45,3,112)),rng.uniform(-95,95,112))))
        for move in range(3):
            gains,cols,ops=propose(params)
            pick=np.argpartition(gains,-6)[-6:]
            if move==2:break
            winners=params[pick]
            variants=np.repeat(winners,8,axis=0)
            variants[:,:2]+=rng.normal(0,1,(len(variants),2))*np.minimum(variants[:,2:4]*.17,5)
            variants[:,2:4]*=np.exp(rng.normal(0,.28,(len(variants),2)))
            variants[:,4]+=rng.normal(0,8,len(variants))
            params=allowed(np.vstack((winners,variants)))
        best=None
        for index in pick:
            x,y,a,b,ang=params[index]
            ra=np.deg2rad(ang)
            ex=np.hypot(a*np.cos(ra),b*np.sin(ra))
            ey=np.hypot(a*np.sin(ra),b*np.cos(ra))
            f=min(1,(x-.4)/max(ex,.1),(w-x-.4)/max(ex,.1),(y-.4)/max(ey,.1),(h-y-.8)/max(ey,.1))
            a*=f
            b*=f
            if min(a,b)<.7:continue
            row=(497,x/scale,y/scale,2*a/scale/50,2*b/scale/50,ang,0,0,*map(int,cols[index]),int(round(255*ops[index])),5,5+len(added),0)
            region=shape(row,scale,(w,h))
            if region is None:continue
            bounds,mask=region
            effect=mask[:,:,None].astype(np.float32)*(row[11]/65025)*(row[8:11]-cv[bounds])
            g=(effect*(2*err[bounds]-effect)).sum()
            if g>0 and (best is None or g>best[0]):
                best=g,row,bounds,effect
        if best is None:
            continue
        _,r,b,e=best
        cv[b]+=e
        added.append(r)
    return added



#//////////////////////////////////////////////////////////////////////#


def generate(directory,output,count):
    with (directory/"index.json").open() as file:
        frame=next(frame for frame in json.load(file)["frames"] if frame["id"]=="backgrounds/bgr_01_p1#image")
    source=directory/frame["source"]
    geometry=directory/frame["geometry"]
    scale=min(569/frame["width"],320/frame["height"])
    original=originals(source,geometry,tuple(frame["layers"]),scale)
    budget=(len(original)-1)//100*100
    if budget<count+300:
        raise ValueError("the current texture is too small for this shading budget")
    rows,loss=fitrows(original.copy(),source,1280)
    rows=prune(rows,loss,len(rows)-budget+270)
    for checkpoint in sorted({value for value in (320,500,750,1050,count) if value<=count}):
        while len(rows)>budget-checkpoint:
            rows,loss=fitrows(rows,source,900)
            rows=prune(rows,loss,min(80,len(rows)-budget+checkpoint))
        rows,_=fitrows(rows,source,1280)
    shades=ellipses(rows,source,count,117,768)
    if len(rows)+len(shades)!=budget:
        raise ValueError("could not fill the requested shading budget")
    retained=set()
    index=0
    for row in rows:
        while index<len(original):
            candidate=original[index]
            index+=1
            if tuple(row[:8])==tuple(candidate[:8]) and tuple(row[11:])==tuple(candidate[11:]):
                retained.add(index-1)
                break
        else:
            raise ValueError("could not associate a painted shape with its source")
    shading={
        "signature":signature(source,geometry,scale),
        "removed":[i for i in range(len(original)) if i not in retained],
        "colors":bytes(c for row in rows for c in row[8:11]).hex(),
        "ellipses":[[round(v,6) if isinstance(v,float) else v for v in row] for row in shades],
    }
    payload=json.dumps(shading,separators=(",",":")).encode()
    output.write_bytes(gzip.compress(payload,9,mtime=0))


if __name__=="__main__":
    root=Path(__file__).resolve().parents[3]
    parser=argparse.ArgumentParser()
    parser.add_argument("--data",type=Path,default=root/".claude/gd/textures/review/data")
    parser.add_argument("--output",type=Path,default=root/"ports/gd/menus/cardboard-shading.json.gz")
    parser.add_argument("--ellipses",type=int,default=1500)
    args=parser.parse_args()
    generate(args.data,args.output,args.ellipses)

