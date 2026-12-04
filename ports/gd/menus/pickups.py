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
    previous = None
    reduced = getattr(builder.demo, "halfrate", False)
    for index,frame in frameblend.sampled(builder,frames):
        linked = (starframe(builder,atlas,frame,position) if kind=="star" else
                  quad(builder,atlas,frame,(position,),roundlayers.pickupeffect))
        if reduced:
            for reset in ("boot/start","game/initialize",start):
                frameblend.reset(g,reset,linked,False)
            if previous is None:
                frameblend.reset(g,reveal,linked,True)
            else:
                change = name+f" blend {index}"
                g.compare(step,name,index-1,change)
                frameblend.blend(g,change,previous,linked,.05)
                frameblend.retire(g,step,name,index,previous)
            previous = linked
            continue
        for reset in ("boot/start","game/initialize"):
            g.trigger(reset,1049,{51:linked,56:0})
        g.trigger(start,1049,{51:linked,56:0})
        if index==0:
            g.trigger(reveal,1049,{51:linked,56:1})
        if index:
            count = {80:g.item(name),77:index,88:0}
            g.trigger(step,1811,{**count,51:previous,56:0})
            g.trigger(step,1811,{**count,51:linked,56:1})
        previous = linked
    end = name+" end"
    g.compare(step,name,len(frames),end)
    if reduced:
        frameblend.reset(g,end,previous,False)
    else:
        g.trigger(end,1049,{51:previous,56:0})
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
