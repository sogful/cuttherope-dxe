import math
from functools import cache

import numpy as np
from PIL import Image


#//////////////////////////////////////////////////////////////////////#


def limits(line,cut):
    center = len(line)//2
    low = np.flatnonzero(line[:center]>=cut)
    high = np.flatnonzero(line[center:]>=cut)
    return int(low[-1]+1),int(center+high[0])


@cache
def outershade(source):
    with Image.open(source) as src:
        sample = src.convert("RGBA").getpixel((src.width//5,src.height//2))
    return bytes(sample[:3]).hex(),sample[3]


def curtain(demo,x,y,size):
    g = demo.g
    frame = demo.catalog["menu_bgr_shadow#0"]
    with Image.open(demo.data/frame["source"]) as src:
        pixels = np.asarray(src.convert("RGBA"))
    h,w = pixels.shape[:2]
    alpha = pixels[:,:,3]
    tone,opacity = outershade(demo.data/frame["source"])
    layer = demo.viewgroup("shadow")
    parts = g.group("art/rotating shadow")
    pivot = g.group("art/shadow pivot")
    hidden = g.tint("000000",0)
    y += demo.park["shadow"]
    g.rect(x,y,.1,.1,hidden,(layer,pivot))
    rings = []
    for stop in (1,12,35,63,opacity-1,opacity):
        if stop==opacity:
            left,top,right,bottom = 0,0,w,h
        else:
            left,right = limits(alpha[h//2],stop)
            top,bottom = limits(alpha[:,w//2],stop)
        points = []
        for i,(u,v) in enumerate(((left,top),(right,top),(right,bottom),(left,bottom))):
            group = g.group(f"shadow/corner {stop}.{i}")
            dx = (u-w//2)*size/math.sqrt(2)
            dy = (h//2-v)*size/math.sqrt(2)
            g.rect(x+dx+dy,y+dy-dx,.1,.1,hidden,(layer,parts,group))
            points.append(group)
        channel = g.tint(tone,(0 if stop==1 else stop)/255)
        if rings:
            inner,shade = rings[-1]
            for i in range(4):
                j = (i+1)%4
                g.trigger("shadow/show",2903,{203:inner[i],204:points[i],205:inner[j],206:points[j],
                          21:shade,22:channel,207:1,174:0,202:5,209:4*len(rings)+i})
        rings.append((points,channel))
    g.spawn("boot/start","shadow/show",.025)
    g.trigger("shadow/turn",1346,{51:parts,71:pivot,69:1,10:75})
    g.spawn("boot/start","shadow/turn",.04)
    g.spawn("shadow/turn","shadow/turn",75)
