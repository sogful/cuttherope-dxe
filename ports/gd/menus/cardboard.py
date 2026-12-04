from pathlib import Path
from functools import cache
import json
import numpy as np

from .materialfit import pixels, shape
from .underpaint import underpaint
from ..textures.rectangles import join


@cache
def background(source,geometry,layers,scale):
    with Path(geometry).open() as file:
        pack=json.load(file)["layers"]
    rows=list(underpaint(source,scale,True))
    rows.extend(row for layer in layers for row in sorted(join(pack[str(layer)]),key=lambda r:tuple(r[12:15])))
    factor,sourceimage=pixels(source,1280)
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
    budget=(len(rows)-1)//100*100
    discard={i for _,i in sorted(scores)[:len(rows)-budget]}
    return [row for i,row in enumerate(rows) if i not in discard]
