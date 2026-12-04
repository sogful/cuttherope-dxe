import argparse
import gzip
import json
from pathlib import Path
import re
import heapq
import math

import cv2
import numpy as np
from PIL import Image

from .materials import geometry
from .trace import objects, outline, outlinefont
from .menutext import vectorbackend


def color(rgb):
    return bytes(np.clip(np.rint(rgb),0,255).astype("uint8")).hex()


def paint(rows,mask,tone,tolerance):
    for kind,x,y,sx,sy,a in geometry(mask,tolerance):
        rows.append([kind,x,y,sx,sy,a,tone])


def transform(rows,x,y,factor):
    return [[k,x+cx*factor,y+cy*factor,sx*factor,sy*factor,a,tone] for k,cx,cy,sx,sy,a,tone in rows]


def backdrop(rgb,limit):
    height,width = rgb.shape[:2]
    sums,squares = cv2.integral2(rgb,sdepth=cv2.CV_64F)
    def stats(x,y,r,b):
        n = (r-x)*(b-y)
        total = sums[b,r]+sums[y,x]-sums[y,r]-sums[b,x]
        squared = squares[b,r]+squares[y,x]-squares[y,r]-squares[b,x]
        n = np.asarray(n)[...,None]
        return (squared-total**2/n).sum(axis=-1),total/n
    def candidate(x,y,r,b):
        choices = []
        for axis,lo,hi in ((0,x,r),(1,y,b)):
            cuts = np.arange(lo+1,hi)
            if not len(cuts):
                continue
            if axis:
                costs = stats(x,y,r,cuts)[0]+stats(x,cuts,r,b)[0]
            else:
                costs = stats(x,y,cuts,b)[0]+stats(cuts,y,r,b)[0]
            best = costs.argmin()
            choices.append((costs[best],axis,int(cuts[best])))
        cost,tone = stats(x,y,r,b)
        split,axis,cut = min(choices,default=(cost,0,0))
        return split-cost,(x,y,r,b),axis,cut,color(tone)
    nodes = [candidate(0,0,width,height)]
    while len(nodes)<limit:
        score,(x,y,r,b),axis,cut,tone = heapq.heappop(nodes)
        if axis:
            sub = ((x,y,r,cut),(x,cut,r,b))
        else:
            sub = ((x,y,cut,b),(cut,y,r,b))
        for part in sub:
            heapq.heappush(nodes,candidate(*part))
    return [[495,(x+r)/2,(y+b)/2,(r-x+.16)/38.4,(b-y+.16)/38.4,0,tone]
            for _,(x,y,r,b),_,_,tone in nodes]


def printscreen(image):
    rgb = np.array(image)
    r,g,b = rgb.astype(float).transpose(2,0,1)
    blank = rgb.copy()
    for y in range(7,177):
        blank[y,189:373] = np.linspace(rgb[y,188],rgb[y,373],184)
    for top in (182,223,263):
        for y in range(top,top+37):
            blank[y,203:366] = np.linspace(rgb[y,202],rgb[y,366],163)
    rows = backdrop(blank,286)
    crop = np.zeros(r.shape,bool)
    crop[7:177,189:373] = True
    light = np.min(rgb,axis=2)
    shadow = np.max(rgb,axis=2)<95
    gold = (r>115)&(g>75)&(r>g*1.05)&(r>b*1.65)
    circle = np.zeros(r.shape,"uint8")
    cv2.circle(circle,(315,151),22,1,-1)
    blue = np.zeros(r.shape,bool)
    blue[130:172,226:302]=True
    layers = [(crop&shadow,"15100c"),(crop&(light>185),"f5f6f6"),
              (crop&blue&gold,"ffd556"),(crop&blue&gold&(g<196),"cc9032"),
              (circle.astype(bool),"b92f17"),(circle.astype(bool)&(g>100),"ffb43e"),
              (circle.astype(bool)&(g>161),"ffe098")]
    for y in (199,240,280):
        area = np.zeros(r.shape,bool)
        area[y-18:y+19,203:366] = True
        for mask,tone in ((r>1.22*g,"64190f"),((r>156)&(r>1.45*g),"d93419"),
                          ((r>225)&(g>75)&(r>1.35*g),"ff7440"),((r>235)&(g>148),"ffd08b")):
            layers.append((area&mask,tone))
    tolerance = .55
    while True:
        detail = []
        for mask,tone in layers:
            paint(detail,mask,tone,tolerance)
        if len(rows)+len(detail)<1120:
            return rows+detail
        tolerance *= 1.12


def modlogo(image):
    rgb = np.array(image).astype(float)
    r,g,b = rgb.transpose(2,0,1)
    rows = []
    for mask,tone in ((b>r+15,"09205c"),(b>r+59,"143d91"),(b>r+100,"255bac"),
                      ((r>126)&(g>126)&(b>126),"ffffff")):
        paint(rows,mask,tone,.48)
    return rows


def textatlas(resources,font,text):
    lines = (resources/(font+"-uhd.fnt")).read_text(encoding="utf-8-sig").splitlines()
    chars = {}
    kern = {}
    for line in lines:
        fields = {k:int(v) for k,v in re.findall(r"(\w+)=(-?\d+)",line)}
        if line.startswith("char id="):
            chars[fields["id"]] = fields
        if line.startswith("kerning first="):
            kern[fields["first"],fields["second"]] = fields["amount"]
    with Image.open(resources/(font+"-uhd.png")) as atlas:
        surface = Image.new("RGBA",(sum(chars[ord(c)]["xadvance"] for c in text)+256,256))
        pen,last = 64,0
        for c in map(ord,text):
            f = chars[c]
            pen += kern.get((last,c),0)
            x,y = f["x"],f["y"]
            surface.alpha_composite(atlas.crop((x,y,x+f["width"],y+f["height"])).convert("RGBA"),
                                    (pen+f["xoffset"],48+f["yoffset"]))
            pen += f["xadvance"]
            last = c
    return surface.crop(surface.getbbox())


def atlasline(resources,font,text,x,y,height):
    rgba = np.asarray(textatlas(resources,font,text))
    rgb = rgba[:,:,:3]
    lit = rgb.mean(2)
    visible = rgba[:,:,3]>110
    bands = [115] if font=="bigFont" else [60,118,166]
    rows = []
    paint(rows,visible,"15100b",1.7)
    for i,cut in enumerate(bands):
        mask = visible&(lit>=cut)
        sample = mask&(lit<(bands[i+1] if i+1<len(bands) else 256))
        if sample.any():
            paint(rows,mask,color(np.median(rgb[sample],axis=0)),1.7)
    return transform(rows,x,y,height/rgba.shape[0])


def allerline(font,text,x,y,height,tone):
    shape = outline(font,text,0)
    left,top,right,bottom = shape.bounds
    factor = height/(bottom-top)
    rows = []
    for s in objects(shape.simplify(.23/factor),factor,complex(x-left*factor,-y+top*factor),255,.19):
        values=s.rstrip(";").split(",")
        p=dict(zip(values[::2],values[1::2]))
        rows.append([693,float(p["2"]),-float(p["3"]),float(p["128"]),float(p["129"]),float(p["6"]),tone])
    return rows


def slashstrokes(font,text,x,y,height,tone):
    line = outline(font,text,0).bounds
    scale = height/(line[3]-line[1])
    from PySide6.QtGui import QFontMetricsF
    metrics = QFontMetricsF(outlinefont(font,0))
    advance = metrics.horizontalAdvance("/")
    bottom = metrics.descent()*.13
    top = -metrics.capHeight()
    dx,dy = advance*.72*scale,(top-bottom)*scale
    for i,ch in enumerate(text):
        if ch=="/":
            pen = metrics.horizontalAdvance(text[:i])
            cx = x+(pen+advance/2-line[0])*scale
            cy = y+((top+bottom)/2-line[1])*scale
            yield [495,cx,cy,math.hypot(dx,dy)/38.4,1.1/38.4,math.degrees(math.atan2(dy,dx)),tone]


def build(home,icon,aller,resources):
    vectorbackend()
    with Image.open(home) as source:
        img = source.convert("RGB").resize((569,320),Image.Resampling.LANCZOS)
    img.paste(img.crop((478,0,511,34)),(536,0))
    for y in (200,240,280):
        strip = img.crop((247,y-13,248,y+13)).resize((62,26))
        img.paste(strip,(253,y-13))
    background = printscreen(img)
    labels = []
    with Image.open(icon) as source:
        logo=Image.new("RGB",source.size)
        rgba=source.convert("RGBA")
        logo.paste(rgba,mask=rgba.getchannel("A"))
        logo=logo.resize((156,156),Image.Resampling.LANCZOS)
    labels.extend(transform(modlogo(logo),28,99,120/156))
    labels.extend(atlasline(resources,"bigFont","Infinite Inputs",166,98,27))
    labels.extend(atlasline(resources,"goldFont","by iandyhd3, Alphalaneous",166,133,12))
    for text,y,height,tone in (
            ("This level is meant to be played with",75,11,"ffffff"),
            ("You might have to downgrade the game to use the mod:",161,8,"ffffff"),
            ("https://beatacvr.github.io/downgrade/",177,8,"8ddaff"),
            ("You can try using vanilla controls anyway,",204,11,"ffffff"),
            ("however it might not be a pleasant experience.",224,11,"ffffff")):
        line = allerline(aller,text,166,y,height,tone)
        labels.extend(line)
        if tone=="8ddaff":
            slashes = list(slashstrokes(aller,text,166,y,height,tone))
            labels.extend(slashes)
            width = outline(aller,text,0).bounds
            length = (width[2]-width[0])*height/(width[3]-width[1])
            for _,cx,_,sx,sy,angle,_ in slashes:
                rad = math.radians(angle)
                length = max(length,cx-166+19.2*(abs(sx*math.cos(rad))+abs(sy*math.sin(rad))))
            labels.append([495,166+length/2,y+height+1.5,length/38.4,.8/38.4,0,tone])
    labels = transform(labels,50,5,1)
    for name,rows in (("quit",background),("inputs",labels)):
        compact = [[round(v,5) if isinstance(v,float) else v for v in row] for row in rows]
        path=Path(__file__).with_name(name+"-panel.json.gz")
        path.write_bytes(gzip.compress(json.dumps(compact,separators=(",",":")).encode(),mtime=0))
        print(name,len(rows),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    for key in ("home","icon","aller","resources"):
        parser.add_argument(key,type=Path)
    build(**vars(parser.parse_args()))
