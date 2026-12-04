import cv2
import numpy as np
from PIL import Image

from .materials import geometry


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
    masks = [(inside,(35,44,31)),(green,(154,206,0)),(whites>0,(255,255,255))]
    art = []
    for rank,(mask,color) in enumerate(masks):
        for row in (*interiors(mask),*geometry(mask,.55)):
            art.append((*row,0,0,*color,255,5,rank,0))
    count,label,stats,centers = cv2.connectedComponentsWithStats(eyes.astype("uint8"))
    for i in range(1,count):
        x,y,w,h,area = stats[i]
        if area>45:
            art.append((497,*centers[i],w/50,h/50,0,0,0,0,0,0,255,5,3,0))
    return art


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
