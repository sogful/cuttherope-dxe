import gzip
import hashlib
import json
from functools import cache
from pathlib import Path

import numpy as np

from ..textures.rectangles import join
from .materialfit import pixels, shape
from .underpaint import underpaint


def originals(source,geometry,layers,scale):
    with Path(geometry).open() as file:
        pack=json.load(file)["layers"]
    rows=list(underpaint(source,scale,True))
    rows.extend(row for layer in layers for row in sorted(join(pack[str(layer)]),key=lambda r:tuple(r[12:15])))
    return rows


def signature(source,geometry,scale):
    return [hashlib.sha256(path.read_bytes()).hexdigest() for path in (source,geometry)]+[round(scale,8)]


#//////////////////////////////////////////////////////////////////////#


def fitrows(rows,source,width):
    factor,sourceimage=pixels(source,width)
    goal=sourceimage[:,:,:3]
    height,width=goal.shape[:2]
    canvas=np.zeros_like(goal)
    previous=[]
    for row in rows:
        region=shape(row,factor,(width,height))
        if not region:
            previous.append(None)
            continue
        bounds,mask=region
        alpha=mask.astype(np.float32)*(row[11]/65025)
        old=canvas[bounds].copy()
        previous.append((bounds,alpha,old))
        canvas[bounds] += alpha[:,:,None]*(row[8:11]-old)
    residual=goal-canvas
    left=np.ones((height,width),np.float32)
    scores=[]
    for index in range(len(rows)-1,-1,-1):
        row,region=rows[index],previous[index]
        if region is None:
            scores.append((0,index))
            continue
        bounds,alpha,old=region
        visible=left[bounds]*alpha
        left[bounds] *= 1-alpha
        weight=np.square(visible).sum()
        if weight<.002:
            scores.append((0,index))
            continue
        visible=visible[:,:,None]
        rgb=np.array(row[8:11])
        change=np.rint((residual[bounds]*visible).sum((0,1))/weight)
        color=np.clip(rgb+change,0,255).astype(int)
        residual[bounds] -= visible*(color-rgb)
        rows[index]=(*row[:8],*map(int,color),*row[11:])
        loss=visible*(old-color)
        scores.append((float((loss*(loss-2*residual[bounds])).sum()),index))
    return rows,sorted(scores)


def prune(rows,scores,count):
    discarded={i for _,i in scores[:count]}
    return [row for i,row in enumerate(rows) if i not in discarded]


#//////////////////////////////////////////////////////////////////////#


@cache
def background(source,geometry,layers,scale):
    rows=originals(source,geometry,layers,scale)
    path=Path(__file__).with_name("cardboard-shading.json.gz")
    if path.is_file():
        with gzip.open(path,"rt",encoding="utf-8") as file:
            shading=json.load(file)
        if shading["signature"]==signature(source,geometry,scale):
            removed=set(shading["removed"])
            retained=[row for i,row in enumerate(rows) if i not in removed]
            colors=bytes.fromhex(shading["colors"])
            if len(colors)==3*len(retained):
                output=[(*row[:8],*colors[3*i:3*i+3],*row[11:]) for i,row in enumerate(retained)]
                return output+shading["ellipses"]
    budget=(len(rows)-1)//100*100
    fitted,scores=fitrows(rows,source,1280)
    return prune(fitted,scores,len(fitted)-budget)
