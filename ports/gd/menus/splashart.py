from pathlib import Path
from functools import cache
import argparse
import gzip
import json
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from skimage.morphology import skeletonize

from .panelart import geometry, textatlas, transform


#//////////////////////////////////////////////////////////////////////#

def strokes(mask, tolerance, tone):
    pixels = np.pad(mask.astype("uint8"), 2)
    distances = cv2.distanceTransform(pixels, cv2.DIST_L2, 5)
    points = set(map(tuple, np.argwhere(skeletonize(pixels > 0))))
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
        l,t,r,b=font.getbbox(ch)
        pen=font.getlength(text[:i+1])-font.getlength(ch)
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
    return output,right-left,bottom-top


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
        if best is None or best[0]<1.4:
            break
        _,kind,sw,sh,ang,kernel,x,y,val=best
        kh,kw=kernel.shape
        image[y:y+kh,x:x+kw][kernel>0]=val
        unit=38.4 if kind==495 else 50
        rows.append([kind,(x+kw/2)*width/w,(y+kh/2)*height/h,sw*width/w/unit,sh*height/h/unit,ang,val])
    return rows


def boldline(mask,budget,tone):
    result=[]
    count,labels,stats,_=cv2.connectedComponentsWithStats(mask.astype("uint8"))
    for i in range(1,count):
        x,y,w,h,area=stats[i]
        if area<4:
            continue
        arr=(labels[y:y+h,x:x+w]==i).astype("uint8")
        for kind,px,py,sw,sh,angle,val in glyphfit(arr.tobytes(),w,h,budget):
            result.append([kind,x+px,y+py,sw,sh,angle,tone if val else "000000"])
    return result


def inputicon(source):
    rgba=source.convert("RGBA").resize((330,330),Image.Resampling.LANCZOS)
    rgb=np.asarray(rgba)[:,:,:3].astype(float)
    rows=[]
    def rect(x,y,w,h,tone):
        rows.append([495,x+w/2,y+h/2,w/38.4,h/38.4,0,tone])
    def oval(x,y,w,h,tone):
        rows.append([497,x+w/2,y+h/2,w/50,h/50,0,tone])
    def rounded(x,y,w,h,r,tone):
        rect(x+r,y,w-2*r,h,tone)
        rect(x,y+r,w,h-2*r,tone)
        for dx in (0,w-2*r):
            for dy in (0,h-2*r):
                oval(x+dx,y+dy,2*r,2*r,tone)
    for inset,rad,tone in ((0,62,"ffffff"),(16,47,"000000"),(32,34,"122f75"),(45,21,"2054a6")):
        rounded(inset,inset,330-inset*2,330-inset*2,rad,tone)
    for i in range(11):
        tone=bytes([35-i*2,80-i*4,160-i*7]).hex()
        rect(46,65+i*18,238,18.2,tone)
    mask=(rgb.min(2)>145)&(np.asarray(rgba)[:,:,3]>127)
    for x,y,w,h in ((44,50,260,33),(58,166,110,109),(182,167,98,115),(129,119,45,76),(257,119,52,84)):
        region=mask[y:y+h,x:x+w]
        if y==50:
            rounded(x+1,y+1,w-2,h-1,10,"08090d")
            for kind,px,py,sw,sh,ang,c in boldline(region,12,"ffffff"):
                rows.append([kind,x+px,y+py,sw,sh,ang,c])
            continue
        if y==166:
            rounded(x,y,w,h,5,"ffffff")
            rounded(x+4,y+4,w-8,h-8,2,"000000")
            region=region.copy()
            region[:21]=False
            region[80:]=False
            region[:,:20]=False
            region[:,w-18:]=False
        elif y==167:
            full=region.copy()
            contours,_=cv2.findContours(full.astype("uint8"),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
            full=full.astype("uint8")
            cv2.drawContours(full,contours,-1,1,-1)
            rows.extend(transform([[*r,"000000"] for r in geometry(full,.8)],x,y,1))
        rows.extend(transform([[*r,"ffffff"] for r in geometry(region,.9)],x,y,1))
    for x in (63,206):
        oval(x,82,71,71,"000000")
        oval(x+4,86,63,63,"ffffff")
    return rows


def generate(resources,aller,icon,destination):
    font=ImageFont.truetype(str(aller),48)
    rows=[]
    def line(text,x,y,width,height,tone="ffffff",face="aller",group=None):
        if face=="aller":
            l,t,r,b=font.getbbox(text)
            mask=Image.new("L",(r-l,b-t))
            ImageDraw.Draw(mask).text((-l,-t),text,font=font,fill=255)
            arr=np.asarray(mask)>120
        else:
            atlas=np.asarray(textatlas(resources,face,text))
            arr=(atlas[:,:,3]>120)&(atlas[:,:,:3].mean(axis=2)>90)
        yy,xx=np.where(arr)
        arr=arr[yy.min():yy.max()+1,xx.min():xx.max()+1]
        if face=="aller":
            shapes,sw,sh=allerstrokes(font,text,2.8,tone)
        else:
            shapes=boldline(arr,14 if face=="goldFont" else 19,tone)
            if face=="goldFont":
                bright=atlas[yy.min():yy.max()+1,xx.min():xx.max()+1,1]>202
                shapes.extend(r for r in boldline(arr&bright,3,"ffe881") if r[-1]!="000000")
        sx=width/(sw if face=="aller" else arr.shape[1])
        sy=height/(sh if face=="aller" else arr.shape[0])
        for kind,px,py,w,h,angle,color in shapes:
            if kind==495:
                rad=math.radians(angle)
                ax,ay=math.cos(rad)*sx,math.sin(rad)*sy
                angle=math.degrees(math.atan2(ay,ax))
                scale=math.hypot(ax,ay)
                w,h=w*scale,h*sx*sy/scale
            else:
                w,h=w*sx,h*sy
            row=[kind,x+px*sx,y+py*sy,w,h,angle,color]
            rows.append(row+([group] if group else []))

    with Image.open(icon) as source:
        rows.extend(transform(inputicon(source),148.5,107,75/330))
    print("input icon",len(rows))
    line("This level is meant to be played with",228.5,111.8,136,7.1)
    line("Infinite Inputs",228.5,120,182,15.8,face="bigFont")
    line("by iandyhd3, Alphalaneous",228.5,136.6,129,7.2,"ffcb3e","goldFont")
    line("You might have to downgrade the game to use the mod:",228.5,155.2,151,5.3)
    line("https://beatacvr.github.io/downgrade/",228.5,161,96,4.8,"8ddaff")
    rows.append([495,276.5,166,96/38.4,.38/38.4,0,"8ddaff"])
    line("You can try using vanilla controls anyway,",228.5,167.2,111,5.2)
    line("however it might not be a pleasant experience.",228.5,173,126,5.2)
    print("first note",len(rows))
    line("Artificial Intelligence",228.5,202,181,12.8,face="bigFont")
    for i,(text,w) in enumerate((
        ("was heavily used for a level like this to be possible.",144),
        ("Due to the sheer amount of resources needed compared",164),
        ("to a usual game port, I highly discourage attempting",150),
        ("something like this.",56))):
        line(text,228.5,220+i*6.6,w,5.2)
    line("AI being used in the creation of levels en masse would",228.5,250,151,4.7)
    line("harm the artistic integrity of this game.",228.5,256.3,105,4.7)
    for text,x,w,group in (("click to",478,40,"prefix"),("un",507,11,"un"),("pause",520,36,"suffix")):
        line(text,x,298+(45 if group=="un" else 0),w,8,"fffffe","bigFont",group)
    packed=[[round(float(v),5) if isinstance(v,(float,np.floating)) else v for v in row] for row in rows]
    destination.write_bytes(gzip.compress(json.dumps(packed,separators=(",",":")).encode(),mtime=0))
    print("total excluding warning icon",len(packed))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("resources","aller","icon","destination"):
        parser.add_argument(key,type=Path)
    generate(**vars(parser.parse_args()))
