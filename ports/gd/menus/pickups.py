from functools import cache

import numpy as np
from PIL import Image

from . import frameblend, roundlayers
from .presentation import center, frameoffset, quad, unit


@cache
def starglints(path):
    from .materials import geometry

    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGBA"))
    alpha = pixels[:,:,3]
    limits = (10,42,90,154,214,247,256)
    bands = []
    previous = np.zeros(3)
    coverage = 0
    for low,high in zip(limits,limits[1:]):
        band = (alpha>=low)&(alpha<high)
        if not band.any():
            continue
        fraction = float(alpha[band].mean())/255
        opacity = (fraction-coverage)/(1-coverage)
        premul = pixels[band,:3].mean(axis=0)*fraction
        rgb = np.clip((premul-previous*(1-opacity))/opacity,0,255).round().astype(int)
        bands.append((alpha>=low,tuple(map(int,rgb)),round(opacity*255)))
        coverage,previous = fraction,premul
    tolerance = 2.2
    while True:
        rows = [(*row,0,0,*rgb,opacity,5,rank,0)
                for rank,(mask,rgb,opacity) in enumerate(bands)
                for row in geometry(mask,tolerance)]
        if len(rows)<=180:
            return rows
        tolerance *= 1.18


def starframe(builder,atlas,frame,position):
    d,g = builder.demo,builder.g
    key = f"{atlas}#{frame}"
    asset = d.catalog[key]
    w,h = asset["width"],asset["height"]
    ox,oy = frameoffset(builder,atlas,frame)
    x,y = center[0]+(ox+w/2)*unit,center[1]-(oy+h/2)*unit
    return d.sprite("rainbow",key,x,y,w*unit,h*unit,(g.group(position),g.group("viewport/world")),
                    roundlayers.pickupeffect,geometry=starglints(d.data/asset["source"]))


#//////////////////////////////////////////////////////////////////////#

def burst(builder,kind,slot,atlas,frames,reference,start):
    g = builder.g
    name = f"pickups/{kind} {slot}"
    position = name+" position"
    marker = g.group(name+" marker")
    g.rect(0,800,.1,.1,g.tint("000000",0),(marker,))
    g.trigger("pickups/follow",1347,{51:g.group(position),71:marker,72:1,73:1,10:600})
    g.trigger(start,901,{51:marker,71:reference,100:1,10:0})
    reveal = name+" reveal"
    g.assign(start,name,-2)
    g.spawn(start,name+" placed",.025)
    g.compare(name+" placed",name,-2,reveal)
    g.assign(reveal,name,0)
    g.assign("game/prepare",name,-1)
    g.assign("game/initialize",name,-1)
    step = name+" step"
    g.compare("animation/in game",name,-1,step,1)
    g.trigger(step,1817,{80:g.item(name),77:1})
    def draw(frame):
        if kind=="star":
            return starframe(builder,atlas,frame,position)
        return quad(builder,atlas,frame,(position,),roundlayers.pickupeffect)

    samples = frameblend.sampled(builder,frames)
    if getattr(builder.demo,"halfrate",False):
        images = frameblend.layers(g,name,[frame for _,frame in samples],draw)
    else:
        images = {frame:frozenset((draw(frame),)) for _,frame in samples}
    groups = frozenset().union(*images.values())
    for event in ("boot/start","game/initialize",start):
        frameblend.select(g,event,groups,frozenset())
    previous = frozenset()
    for index,frame in samples:
        current = images[frame]
        if index:
            for on,changed in ((0,previous-current),(1,current-previous)):
                for group in sorted(changed):
                    g.trigger(step,1811,{80:g.item(name),77:index,88:0,51:group,56:on})
        else:
            frameblend.switch(g,reveal,previous,current)
        previous = current
    end = name+" end"
    g.compare(step,name,len(frames),end)
    frameblend.switch(g,end,previous,frozenset())
    g.assign(end,name,-1)


#//////////////////////////////////////////////////////////////////////#


def build(builder,slots):
    g = builder.g
    g.spawn("boot/start","pickups/follow")
    g.spawn("pickups/follow","pickups/follow",600)
    for slot in range(slots["star"]):
        reference = g.group(f"pickups/star {slot} origin")
        g.rect(0,800,.1,.1,g.tint("000000",0),(reference,g.group(f"game/star{slot}")))
        burst(builder,"star",slot,"obj_star_disappear",range(13),reference,f"contact/take star{slot}")
    for event in ("game/fed commit","game/popped commit"):
        g.compare(event,"game/float",1,"pickups/pop")
    g.spawn("game/pop bubble","pickups/pop")
    for slot in range(slots["bubble"]):
        start = f"pickups/pop {slot}"
        g.assign(f"contact/take bubble{slot}","pickups/carried",slot)
        g.compare("pickups/pop","pickups/carried",slot,start)
        burst(builder,"bubble",slot,"obj_bubble",range(18,30),g.group("rope/tail reference"),start)
