import json
import math
from functools import cache

import numpy as np
from PIL import Image

from . import presentation, roundlayers


phases=(0,2,5,9,14,20,26,32,38)


@cache
def motes():
    folder=presentation.images
    frames=json.loads((folder/"obj_pump.json").read_bytes())["frames"]
    shapes=[]
    with Image.open(folder/"obj_pump.png") as image:
        for frame in frames[6:9]:
            x,y,w,h=(frame["frame"][k] for k in ("x","y","w","h"))
            alpha=np.array(image.crop((x,y,x+w,y+h)).convert("RGBA"))[:,:,3]
            layers=[]
            previous=0
            for threshold in (28,100,185):
                coverage=(threshold-previous)/(255-previous)
                yy,xx=np.nonzero(alpha>=threshold)
                if len(xx)>2:
                    points=np.stack((xx+.5,yy+.5))
                    spread,axes=np.linalg.eigh(np.cov(points,bias=True))
                    sx,sy=4*np.sqrt(spread)/50
                    angle=math.degrees(math.atan2(axes[1,0],axes[0,0]))
                    layers.append((497,xx.mean()+.5-w/2,h/2-yy.mean()-.5,sx,sy,angle,coverage))
                previous=threshold
            shapes.append(layers)
    return shapes


#//////////////////////////////////////////////////////////////////////#


def build(builder,n,fire,tick):
    g=builder.g
    group=f"pump/art {n}"
    slot=f"pump{n}"
    members=[builder.demo.viewgroup("rainbow"),g.group(group),g.group("viewport/world")]
    unit=presentation.unit
    cx,cy=presentation.center
    cy+=builder.demo.park["rainbow"]
    for i,start in enumerate(phases[:-1]):
        phase=f"pump/dust {n}.{i}"
        groups=".".join(map(str,(*members,g.group(phase))))
        g.toggle("game/initialize",phase,False)
        g.toggle(fire,phase,i==0)
        if start:
            g.compare(tick,slot+" age",start,phase)
        g.trigger(tick,1811,{80:g.item(slot+" age"),77:phases[i+1],88:0,51:g.group(phase),56:0})
        for j,(angle,size) in enumerate(((-8,1.7),(3,2.1),(-2,1.1),(9,1.4),(-5,2.3))):
            time=(start+.5)*.016-j*.01
            if time<0:
                continue
            distance=544*(1-.9**(60*time))/(1-.9**36)
            turn=math.radians(angle)
            x=cx+unit*distance*math.sin(turn)
            y=cy+unit*(80+distance*math.cos(turn))
            for kind,dx,dy,sx,sy,rotation,coverage in motes()[j%3]:
                opacity=.6*max(0,1-time/.6)*coverage
                g.object(kind,x+dx*unit*size,y+dy*unit*size,{
                    6:rotation,21:g.tint("ffffff",round(opacity,3)),24:roundlayers.electrode,
                    25:0,57:groups,64:1,67:1,96:1,121:1,128:sx*unit*size,129:sy*unit*size,134:1})
