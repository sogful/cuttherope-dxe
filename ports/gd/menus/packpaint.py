import cv2
import numpy as np
from PIL import Image

from .materials import geometry
from functools import cache


def interiors(mask):
    inside = cv2.erode(mask.astype("uint8"),np.ones((3,3),"uint8"))
    for y in range(0,len(inside)-2,3):
        span = inside[y:y+3].all(axis=0)
        bounds = np.flatnonzero(np.diff(np.r_[False,span,False]))
        for x,end in zip(bounds[::2],bounds[1::2]):
            if end-x>=3:
                yield 495,(x+end)/2,y+1.5,(end-x)/38.4,3.4/38.4,0


def mascot(tile):
    pixels = np.asarray(tile)
    rgb = pixels[:,:,:3]
    alpha = pixels[:,:,3]
    inside = alpha>90
    dark = (rgb.max(2)<93)&inside
    white = (rgb.min(2)>123)&inside
    contours,_ = cv2.findContours(white.astype("uint8"),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
    whites = np.zeros_like(alpha)
    cv2.drawContours(whites,[c for c in contours if cv2.contourArea(c)>16],-1,1,-1)
    eyes = dark&(whites>0)
    green = (rgb[:,:,1].astype(int)-rgb[:,:,2]>54)&(rgb[:,:,1]>86)&inside
    masks = [(inside,(35,44,31)),(green,(101,151,41)),
             (green&(rgb[:,:,1]>173),(154,206,0)),(whites>0,(255,255,255))]
    art = []
    for rank,(mask,color) in enumerate(masks):
        for row in (*interiors(mask),*geometry(mask,.55)):
            art.append((*row,0,0,*color,255,5,rank,0))
    count,label,stats,centers = cv2.connectedComponentsWithStats(eyes.astype("uint8"))
    for i in range(1,count):
        x,y,w,h,area = stats[i]
        if area>45:
            art.append((497,*centers[i],w/50,h/50,0,0,0,0,0,0,255,5,len(masks),0))
    return art


#//////////////////////////////////////////////////////////////////////#


@cache
def stripart(sheet,index):
    import json
    from shapely import Polygon
    from .trace import objects

    frame = json.loads(sheet.with_suffix(".json").read_bytes())["frames"][index]["frame"]
    x,y,w,h = (frame[k] for k in ("x","y","w","h"))
    with Image.open(sheet) as source:
        image = source.crop((x,y,x+w,y+h)).convert("RGBA")
    pixels = np.asarray(image,dtype=np.float32)
    pixels[:,:,:3] *= pixels[:,:,3:4]/255
    pixels = cv2.GaussianBlur(pixels,(0,0),1.05)
    rows = []
    for left in range(0,w,12):
        right = min(w,left+12)
        mid = (left+right-1)//2
        colors = pixels[:,max(left,mid-1):min(right,mid+2)].mean(1)
        cuts = [0]
        for i in range(1,h):
            if np.max(np.abs(colors[i]-colors[cuts[-1]]))>17:
                cuts.append(i)
        cuts.append(h)
        aligned = []
        for edge in (left,right-1):
            line = pixels[:,edge]
            bounds = [0]
            for n,cut in enumerate(cuts[1:-1],1):
                before,after = colors[cut-1],colors[cut]
                low = max(bounds[-1],cut-4,(cuts[n-1]+cut)//2,1)
                high = min(h-1,cut+4,(cut+cuts[n+1])//2)
                at = np.arange(low,high+1)
                cost = np.abs(line[at-1]-before).sum(1)+np.abs(line[at]-after).sum(1)+np.abs(at-cut)
                bounds.append(int(at[cost.argmin()]))
            aligned.append([*bounds,h])
        for n,(start,end) in enumerate(zip(cuts,cuts[1:])):
            rgb = colors[start:end].mean(0)
            opacity = round(float(rgb[3]))
            if opacity<16:
                continue
            color = tuple(map(int,(rgb[:3]*(255/opacity)).round().clip(0,255)))
            a,b = (column[n] for column in aligned)
            c,d = (column[n+1] for column in aligned)
            top,bottom = max(a,b),min(c,d)
            if bottom>=top:
                if bottom>top:
                    rows.append((495,(left+right)/2,(top+bottom)/2,(right-left+.12)/38.4,
                                 (bottom-top+.15)/38.4,0,0,0,*color,opacity,5,0,0))
                caps = []
                if a!=b:
                    caps.append([(left,a),(right,b),(left if a<b else right,top)])
                if c!=d:
                    caps.append([(left,c),(right,d),(left if c>d else right,bottom)])
            else:
                caps = [[(left,a),(right,b),(right,d),(left,c)]]
            for points in caps:
                poly = Polygon(points)
                if poly.area<.1:
                    continue
                for record in objects(poly,1,0j,0,.003):
                    fields = record.rstrip(";").split(",")
                    data = dict(zip(map(int,fields[::2]),map(float,fields[1::2])))
                    rows.append((693,data[2],-data[3],data[128],data[129],data[6],0,0,*color,opacity,5,0,0))
    return rows


#//////////////////////////////////////////////////////////////////////#


def fabric(source,paints):
    from .paper import segment

    with Image.open(source) as im:
        pixels = np.asarray(im.convert("RGBA"))
    h,w = pixels.shape[:2]
    rgb = pixels[:,:,:3]
    white = (rgb.min(2)>175)&(pixels[:,:,3]>100)
    xs = np.arange(w)
    edges = []
    for low,high in ((0,h//3),(h//3,h)):
        subset = white[low:high]
        ys = np.argmax(subset,axis=0)+low
        runs = np.arange(high-low)[:,None]+ys
        values = white[np.minimum(runs,h-1),xs]
        thickness = np.argmin(values,axis=0)
        valid = subset.any(axis=0)&(thickness>0)&(thickness<25)
        for a in (ys,ys+thickness):
            curve = np.interp(xs,xs[valid],a[valid]).astype("float32")[None,:]
            edges.append(cv2.GaussianBlur(curve,(9,1),1.6)[0])
    kept = []
    for row in paints:
        x = int(np.clip(row[1],0,w-1))
        if min(row[8:11])>133 and any(abs(row[2]-(edges[i][x]+edges[i+1][x])/2)<18 for i in (0,2)):
            continue
        kept.append(row)
    rank = 1+max(r[13] for r in kept)
    for i in (0,2):
        a,b = edges[i:i+2]
        for x in range(0,w-1,8):
            end = min(w-1,x+8)
            at = [x,end]
            mid = (x+end)//2
            y = int(b[mid])
            color = tuple(map(int,np.median(rgb[y+3:y+8,mid],axis=0)))
            kept.extend(segment(x,end,b[at]-.5,b[at]+7,color,255,rank))
            if i:
                y = int(a[mid])
                color = tuple(map(int,np.median(rgb[y-7:y-2,mid],axis=0)))
                kept.extend(segment(x,end,a[at]-6,a[at]+.5,color,255,rank))
            stops = rgb[max(0,int(a[mid])-2):int(b[mid])+2,x:end]
            paper = stops[stops.min(2)>201]
            color = tuple(map(int,np.median(paper,axis=0))) if len(paper) else (248,246,236)
            kept.extend(segment(x,end,a[at],b[at],color,255,rank+1))
    return kept
