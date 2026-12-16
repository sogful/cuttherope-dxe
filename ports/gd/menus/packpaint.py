import cv2
import numpy as np
from PIL import Image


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
