from pathlib import Path
from functools import cache
import argparse
import gzip
import json
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .panelart import textatlas, transform
from .splashfit import refine, perceived, prune


#//////////////////////////////////////////////////////////////////////#

def skeleton(mask):
    image=mask.copy()
    while True:
        removed=0
        for first in (True,False):
            ring=[np.roll(image,(dy,dx),axis=(0,1)) for dy,dx in
                  ((1,0),(1,-1),(0,-1),(-1,-1),(-1,0),(-1,1),(0,1),(1,1))]
            neighbors=np.sum(ring,axis=0)
            changes=np.sum([~ring[i]&ring[(i+1)%8] for i in range(8)],axis=0)
            north,east,south,west=ring[::2]
            if first:
                keep=(north&east&south)|(east&south&west)
            else:
                keep=(north&east&west)|(north&south&west)
            trim=image&(neighbors>=2)&(neighbors<=6)&(changes==1)&~keep
            removed+=np.count_nonzero(trim)
            image[trim]=False
        if not removed:
            return image


def strokes(mask, tolerance, tone):
    pixels = np.pad(mask.astype("uint8"), 2)
    distances = cv2.distanceTransform(pixels, cv2.DIST_L2, 5)
    points = set(map(tuple, np.argwhere(skeleton(pixels > 0))))
    neighbors = {}
    for y,x in points:
        connected = set()
        for dy in (-1,0,1):
            for dx in (-1,0,1):
                if not (dx or dy) or (y+dy,x+dx) not in points:
                    continue
                if dx and dy and ((y+dy,x) in points or (y,x+dx) in points):
                    continue
                connected.add((y+dy,x+dx))
        neighbors[y,x] = connected
    rows = []
    for start in sorted(points,key=lambda p:(len(neighbors[p])==2,p)):
        edges = neighbors[start]
        if not edges:
            continue
        while edges:
            point = min(edges)
            chain = [start,point]
            edges.remove(point)
            neighbors[point].remove(start)
            while len(neighbors[point])==1:
                nxt=neighbors[point].pop()
                neighbors[nxt].remove(point)
                chain.append(nxt)
                point=nxt
            arr=np.array([(x,y) for y,x in chain],np.int32)
            closed = np.array_equal(arr[0],arr[-1])
            approx=cv2.approxPolyDP(arr,tolerance,closed)[:,0]
            if closed:
                approx=np.vstack((approx,approx[:1]))
            if len(approx)<2:
                continue
            for a,b in zip(approx,approx[1:]):
                delta=b-a
                length=float(np.linalg.norm(delta))
                lo,hi=(np.flatnonzero(np.all(arr==v,axis=1))[0] for v in (a,b))
                samples=arr[lo:hi+1] if hi>=lo else np.vstack((arr[lo:],arr[:hi+1]))
                thick=max(1.,2*np.median(distances[samples[:,1],samples[:,0]])-.6)
                if length < thick*.4 and len(chain)<4:
                    continue
                mid=(a+b)/2-1.5
                rows.append([495,*mid,(length+thick*.78)/38.4,thick/38.4,
                             math.degrees(math.atan2(delta[1],delta[0])),tone])
    for region in cv2.connectedComponentsWithStats(pixels)[2][1:]:
        x,y,w,h,area=region
        if w<13 and h<13:
            rows.append([495,x+w/2-2,y+h/2-2,w/38.4,h/38.4,0,tone])
    return rows


def allerstrokes(font,text,tolerance,tone):
    left,top,right,bottom=font.getbbox(text)
    output=[]
    for i,ch in enumerate(text):
        if ch==" ":
            continue
        begin=len(output)
        l,t,r,b=font.getbbox(ch)
        pen=font.getlength(text[:i+1])-font.getlength(ch)
        if ch=="/" and b==t:
            output.append([495,pen+12-left,t-top-15,41/38.4,4/38.4,-64,tone])
            continue
        mask=Image.new("L",(r-l,b-t))
        ImageDraw.Draw(mask).text((-l,-t),ch,font=font,fill=255)
        mask=mask.crop(mask.getbbox())
        w,h=mask.size
        x=pen+l-left
        bearing=font.getmask(ch).getbbox()
        x+=bearing[0]
        y=t-top
        def rect(a,b,c,d,ink=tone):
            output.append([495,x+(a+c)*w/2,y+(b+d)*h/2,(c-a)*w/38.4,(d-b)*h/38.4,0,ink])
        def oval(a,b,c,d,ink=tone):
            output.append([497,x+(a+c)*w/2,y+(b+d)*h/2,(c-a)*w/50,(d-b)*h/50,0,ink])
        def bowl(a,b,c,d):
            oval(a,b,c,d)
            oval(a+3.8/w,b+3.6/h,c-3.8/w,d-3.6/h,"000000")
        if ch in "oc":
            bowl(0,0,1,1)
            if ch=="c":
                rect(.78,.23,1,.77,"000000")
        elif ch=="e":
            bowl(0,0,1,1)
            rect(.73,.52,1,.72,"000000")
            rect(.1,.42,1,.54)
        elif ch in "bdpq":
            if ch in "bd":
                bowl(0,.32,1,1)
            else:
                bowl(0,0,1,.72)
            if ch in "bp":
                rect(0,0,.19,1)
            else:
                rect(.81,0,1,1)
        elif ch in "hn":
            start=.32 if ch=="h" else 0
            oval(.01,start,1,start+.60*(1-start))
            oval(.19,start+3.8/h,.82,start+.60*(1-start)-3.8/h,"000000")
            rect(.19,start+.32*(1-start),.82,start+.65*(1-start),"000000")
            rect(0,0,.18,1)
            rect(.82,start+.29*(1-start),1,1)
        elif ch in "li.":
            if ch=="i":
                oval(0,0,1,.17)
                rect(.1,.30,.9,1)
            elif ch==".":
                oval(0,0,1,1)
            else:
                rect(.02,0,.84,1)
        else:
            output.extend(transform(strokes(np.asarray(mask)>120,tolerance,tone),x,y,1))
        raw=tuple((kind,round(px-x,5),round(py-y,5),w,h,angle,int(c==tone))
                  for kind,px,py,w,h,angle,c in output[begin:])
        fitted=fitletter(raw,mask.tobytes(),mask.size)
        output[begin:]=[[k,x+cx,y+cy,sw,sh,a,tone if val else "000000"]
                        for k,cx,cy,sw,sh,a,val in fitted]
    return output,right-left,bottom-top


@cache
def fitletter(rows,key,size):
    mask=np.frombuffer(key,np.uint8).reshape(size[1],size[0])/255
    original=refine(rows,mask)
    options=[original]
    if len(original)>=3:
        binary=(mask>.45).astype(np.uint8)
        for budget in {max(2,len(original)-2),max(2,len(original)-1)}:
            fitted=glyphfit(binary.tobytes(),size[0],size[1],budget)
            options.append(fitted)
    return prune(min(options,key=lambda shapes:perceived(shapes,mask)+.025*len(shapes)),mask)



@cache
def primitives():
    shapes=[]
    for w in (2,3,4,5,7,9,12,16,20):
        for h in (2,3,4,5,7,9,12,16,20):
            for kind,ang in ((495,0),(497,0),(495,30),(495,-30),(495,49),(495,-49)):
                if ang and (w<h*1.7):
                    continue
                rad=math.radians(ang)
                side=29
                y,x=np.mgrid[:side,:side]-14
                u=(x*math.cos(rad)+y*math.sin(rad))*2/w
                v=(-x*math.sin(rad)+y*math.cos(rad))*2/h
                arr=(np.maximum(abs(u),abs(v))<1.001) if kind==495 else (u*u+v*v<1.001)
                yy,xx=np.where(arr)
                kernel=arr[yy.min():yy.max()+1,xx.min():xx.max()+1].astype("float32")
                shapes.append((kind,w,h,ang,kernel))
    return shapes


@cache
def glyphfit(key,width,height,budget):
    target=np.frombuffer(key,np.uint8).reshape(height,width)
    h=19
    w=max(2,round(width*h/height))
    target=cv2.resize(target.astype("float32"),(w,h),interpolation=cv2.INTER_AREA)
    image=np.zeros_like(target)
    rows=[]
    for i in range(budget):
        best=None
        for val in (1,0):
            if not i and not val:
                continue
            gain=np.ascontiguousarray((image-target)**2-(val-target)**2)
            for kind,sw,sh,ang,kernel in primitives():
                kh,kw=kernel.shape
                if kw>w or kh>h:
                    continue
                _,score,_,(x,y)=cv2.minMaxLoc(cv2.matchTemplate(gain,kernel,cv2.TM_CCORR))
                if best is None or score>best[0]:
                    best=(score,kind,sw,sh,ang,kernel,x,y,val)
        if best is None or best[0]<1.2:
            break
        _,kind,sw,sh,ang,kernel,x,y,val=best
        kh,kw=kernel.shape
        image[y:y+kh,x:x+kw][kernel>0]=val
        unit=38.4 if kind==495 else 50
        rows.append([kind,(x+kw/2)*width/w,(y+kh/2)*height/h,sw*width/w/unit,sh*height/h/unit,ang,val])
    return refine(rows,np.frombuffer(key,np.uint8).reshape(height,width))


def traced(mask,tolerance):
    from .materials import polygons
    from .trace import objects
    rows=[]
    for poly in polygons(mask,tolerance,4):
        for encoded in objects(poly,1,0j,255,2.2):
            fields=encoded.rstrip(";").split(",")
            params=dict(zip(fields[::2],map(float,fields[1::2])))
            rows.append([693,params["2"],-params["3"],params["128"],params["129"],params["6"]])
    return rows


def trueoutline(mask,tone):
    output=[]
    count,labels,stats,_=cv2.connectedComponentsWithStats(mask.astype("uint8"))
    for i in range(1,count):
        x,y,w,h,area=stats[i]
        if area<4:
            continue
        crop=labels[y:y+h,x:x+w]==i
        direct=[[*r,tone] for r in traced(crop,2.25)]
        outer=np.pad(~crop,3,mode="edge")
        reverse=[[495,w/2,h/2,(w-.7)/38.4,(h-.7)/38.4,0,tone],
                 *transform([[*r,"000000"] for r in traced(outer,2.65)],-3,-3,1)]
        output.extend(transform(min((direct,reverse),key=len),x,y,1))
    return output


def boldline(mask,budget,tone):
    result=[]
    count,labels,stats,_=cv2.connectedComponentsWithStats(mask.astype("uint8"))
    for i in range(1,count):
        x,y,w,h,area=stats[i]
        if area<4:
            continue
        arr=(labels[y:y+h,x:x+w]==i).astype("uint8")
        shapes=glyphfit(arr.tobytes(),w,h,budget)
        for kind,px,py,sw,sh,angle,val in shapes:
            result.append([kind,x+px,y+py,sw,sh,angle,tone if val else "000000"])
    return result


def generate(resources,aller,icon,destination):
    font=ImageFont.truetype(str(aller),48)
    rows=[]
    bodyfactor=179/font.getlength("You might have to downgrade the game to use the mod:")
    def line(text,x,y,width,height,tone="ffffff",face="aller",group=None,scale=None):
        if face=="aller":
            shapes,sw,sh=allerstrokes(font,text,3.5,tone)
            scale=bodyfactor
        else:
            atlas=np.asarray(textatlas(resources,face,text))
            arr=(atlas[:,:,3]>120)&(atlas[:,:,:3].mean(axis=2)>90)
            yy,xx=np.where(arr)
            arr=arr[yy.min():yy.max()+1,xx.min():xx.max()+1]
            sh,sw=arr.shape
            if face=="bigFont" and not group:
                shapes=trueoutline(arr,tone)
            else:
                shapes=boldline(arr,8,tone)
            if face=="goldFont":
                bright=atlas[yy.min():yy.max()+1,xx.min():xx.max()+1,1]>202
                shapes.extend(r for r in boldline(arr&bright,2,"ffe881") if r[-1]!="000000")
        factor=scale if scale is not None else min(width/sw,height/sh)
        if group:
            x+=width-sw*factor
        for kind,px,py,w,h,angle,color in shapes:
            # the opaque rectangle spans 40 native units, including its edge pixels
            geometryscale=factor*(38.4/40 if kind==495 else 1)
            vertical=71/sh if group else 1
            row=[kind,x+px*factor,y+py*factor*vertical,w*geometryscale,h*geometryscale*vertical,angle,color]
            rows.append(row+([group] if group else []))
        return sw*factor

    from .splashicon import inputicon
    if icon:
        with Image.open(icon) as source:
            rows.extend(transform(inputicon(source,resources,traced),148.5,107,75/330))
    else:
        previous=json.loads(gzip.decompress(destination.read_bytes()))
        rows.extend(r for r in previous if r[1]<225 and r[2]<190)
        if not rows:
            raise ValueError("missing saved icon")
    if len(rows)>800:
        raise ValueError("Infinite Inputs icon exceeds 800 objects")
    line("This level is best played with",228.5,111.8,136,7.1)
    line("Infinite Inputs",228.5,120,182,15.8,face="bigFont")
    line("by iandyhd3, Alphalaneous",228.5,136.6,129,7.2,"ffcb3e","goldFont")
    line("however vanilla controls are also supported.",228.5,147,174,6.8)
    line("You might have to downgrade the game to use the mod:",228.5,162,179,6.2)
    linkwidth=line("beatacvr.github.io/downgrade",228.5,170,142,6.2,"8ddaff")
    rows.append([495,228.5+linkwidth/2,176.8,linkwidth/40,.38/40,0,"8ddaff"])
    line("AI models",228.5,201,181,14.5,face="bigFont")
    line("were heavily used for a project of such",228.5,218,180,7.5)
    line("complexity to be possible.",228.5,227,179,7.5)
    line("Please do not attempt this!",228.5,240,179,7.5)
    line("The last thing GD needs is a vibeslop epidemic.",228.5,250,181,7)
    for text,right,group in (("click to",530.52,"prefix"),("un",535.08,"un"),("pause",565,"suffix")):
        line(text,right,310.5+(45 if group=="un" else 0),0,0,"fffffe","bigFont",group,scale=.08)
    packed=[[round(float(v),5) if isinstance(v,(float,np.floating)) else v for v in row] for row in rows]
    warning=Path(__file__).with_name("warning-panel.json.gz")
    total=len(packed)+len(json.loads(gzip.decompress(warning.read_bytes())))
    if total>3000:
        raise ValueError(f"splash artwork exceeds the object cap ({total})")
    destination.write_bytes(gzip.compress(json.dumps(packed,separators=(",",":")).encode(),mtime=0))
    print("splash artwork",total)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("resources","aller","icon","destination"):
        parser.add_argument(key,type=Path)
    generate(**vars(parser.parse_args()))
