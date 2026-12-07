import math
from functools import cache

import numpy as np
from PIL import Image

from . import presentation, roundlayers
from .chain import dimensions
from .materials import geometry
from .roomfeatures import displace, stepseconds, unit


@cache
def ink(path):
    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGBA"),dtype=np.int16)
    r,g,b,alpha = np.moveaxis(pixels,2,0)
    opaque = alpha>=95
    masks = ((opaque,(0,0,0),1.35),(opaque&(r-g>72),(255,0,0),1),
             (opaque&(np.minimum(np.minimum(r,g),b)>126),(255,255,255),1))
    return [(*row,0,0,*color,255,5,rank,0) for rank,(mask,color,tolerance) in enumerate(masks)
            for row in geometry(mask,tolerance)]


def sprite(builder,index,groups,z):
    key = f"obj_spider#{index}"
    d = builder.demo
    asset = d.catalog[key]
    w,h = asset["width"],asset["height"]
    ox,oy = presentation.frameoffset(builder,"obj_spider",index)
    cx,cy = presentation.center
    return d.sprite("rainbow",key,cx+(ox+w/2)*unit,cy-(oy+h/2)*unit,w*unit,h*unit,
                    tuple(d.g.group(s) for s in (*groups,"viewport/world")),z,geometry=ink(d.data/asset["source"]))


@cache
def banks():
    from .gameplay import readmap
    peers = {}
    for level in range(26,101):
        hooks = (entry for entry,_,_ in readmap(level)[1] if entry.tag=="grab")
        slots = {slot for slot,entry in enumerate(hooks) if entry.get("spider")=="true"}
        for slot in slots:
            peers.setdefault(slot,set()).update(slots-{slot})
    assigned = {}
    for slot in sorted(peers):
        used = {assigned[other] for other in peers[slot] if other in assigned}
        assigned[slot] = next(bank for bank in range(len(peers)) if bank not in used)
    return assigned


def turn(g,node,group,pivot):
    event = "spider/apply rotation"
    shape = g.group("spider/rotation shape")
    center = g.group("spider/rotation center")
    if event not in g.pending:
        for sign in (-1,1):
            for bit in reversed(range(9)):
                degrees = sign*(1<<bit)
                step = f"{event} {degrees}"
                g.compare(event,"spider turn",degrees-sign,step,1 if sign>0 else 2)
                g.trigger(step,1817,{80:g.item("spider turn"),77:-degrees})
                g.trigger(step,1346,{51:shape,71:center,68:degrees,10:0})
    g.trigger(node,1268,{51:g.group(event),442:f"{shape}.{g.group(group)}.{center}.{g.group(pivot)}"})


#//////////////////////////////////////////////////////////////////////#


def shared(builder):
    g = builder.g
    lost = "spider/steal"
    wait = "spider/wait for loss"
    g.assign(lost,"game/active",0)
    g.assign(lost,"game/failed",1)
    g.assign(lost,"cut candy gone",1)
    g.assign(lost,"game/float",0)
    g.toggle(lost,"game/floating bubble",False)
    g.assign(lost,"spider loss ticks",40)
    g.assign("game/prepare","spider loss ticks",0)
    g.compare("animation/in game","spider loss ticks",0,wait,1)
    g.trigger(wait,1817,{80:g.item("spider loss ticks"),77:-1})
    g.compare(wait,"spider loss ticks",0,"game/lost commit")
    options = []
    for speed in (-6,-3,0,3,6):
        node = f"spider/fall spin {speed}"
        options.append(f"{g.group(node)}.1")
        g.assign(node,"spider selected spin",speed)
    g.trigger("spider/choose spin",2068,{152:".".join(options)})
    from .gameplay import slots
    for slot in range(slots["grab"]):
        g.compare(lost,f"grab{slot}state",1,f"cut/release candy {slot}")
    for axis in "xy":
        builder.calc("game/prepare","feature delta","spider candy "+axis,factor=-1)
        displace(g,"game/prepare","game/candy",axis)
        g.assign("game/prepare","spider candy "+axis,0)


def spider(builder,entry,n,x,y,init,clear):
    g,calc = builder.g,builder.calc
    name = f"spider/{n}"
    hook = f"grab{n}"
    bank = banks()[n]
    shape = f"spider/artwork {bank}"
    pivot = shape+" center"
    tick = name+" tick"
    reset = name+" reset"
    body = name+" state"
    age = name+" age"
    duration = name+" duration"
    g.assign(init,duration,math.ceil((dimensions(entry)[0]+1)*4*70/(117*stepseconds)))
    g.assign(init,body,1)
    g.assign(init,age,-44)
    g.move(init,shape,x,y)
    for axis,value in zip("xy",(x,y)):
        g.assign(init,name+" last "+axis,value)
    g.toggle(init,shape,True)
    g.spawn(clear,reset)
    if "spider/steal" not in g.pending:
        shared(builder)
    if not hasattr(builder,"spiderposes"):
        builder.spiderposes = {}
    if bank not in builder.spiderposes:
        builder.spiderposes[bank] = [sprite(builder,i,(shape,),roundlayers.firstrope+13) for i in range(13)]
        markers = (builder.demo.viewgroup("rainbow"),*(g.group(key) for key in (shape,pivot,"viewport/world")))
        cx,cy = presentation.center
        g.rect(cx,cy+builder.demo.park["rainbow"],.1,.1,g.tint("000000",0),markers)
        g.toggle("boot/start",shape,False)
    poses = builder.spiderposes[bank]
    for i,pose in enumerate(poses):
        g.trigger(init,1049,{51:pose,56:int(i==0)})
    if tick in g.pending:
        return
    g.toggle(reset,shape,False)
    g.assign(reset,body,0)
    g.compare("game/contacts",body,1,name+" armed")
    still = name+" at hook"
    g.compare(name+" armed",age,0,still,2)
    for axis in "xy":
        last = name+" last "+axis
        calc(still,"feature delta",hook+axis,2,last)
        calc(still,last,hook+axis)
        displace(g,still,shape,axis)
    g.compare(name+" armed",hook+"state",1,tick)
    g.trigger(tick,1817,{80:g.item(age),77:1})
    def swap(node,item,value,old,new):
        for index,on in ((old,0),(new,1)):
            g.trigger(node,1811,{80:g.item(item),77:value,88:0,51:poses[index],56:on})
    for i,moment in enumerate((3,6,9,13,38,41,44)):
        swap(tick,age,moment-44,i,i+1)
    walk = name+" crawl"
    g.compare(tick,age,-1,walk,1)
    phase = name+" gait"
    g.assign(init,phase,0)
    g.trigger(walk,1817,{80:g.item(phase),77:1})
    for i,moment in enumerate((6,12,19,25)):
        swap(walk,phase,moment,i+7,7+(i+1)%4)
    g.compare(walk,phase,25,name+" loop")
    g.assign(name+" loop",phase,0)
    calc(walk,"spider progress",age,4,duration,factor=256)
    g.assign(walk,"spider one",256)
    calc(walk,"spider reverse","spider one",2,"spider progress")
    calc(walk,"spider arc","spider progress",3,"spider reverse",factor=64,divide=True)
    calc(walk,"spider dip","spider arc",3,hook+"drop",factor=256,divide=True)
    calc(walk,"spider slope","spider reverse",2,"spider progress",factor=4)
    calc(walk,"spider slope","spider slope",3,hook+"drop",factor=256,divide=True)
    for axis in "xy":
        last = name+" last "+axis
        delta = "spider direction "+axis
        calc(walk,delta,"pos"+axis,2,hook+axis)
        calc(walk,"spider offset",delta,3,"spider progress",factor=256,divide=True)
        if axis=="y":
            calc(walk,"spider offset","spider offset",2,"spider dip")
            calc(walk,delta,delta,2,"spider slope")
        calc(walk,"spider offset","spider offset",1,hook+axis)
        calc(walk,"feature delta","spider offset",2,last)
        calc(walk,last,"spider offset")
        displace(g,walk,shape,axis)
        calc(reset,"feature delta",last,factor=-1)
        displace(g,reset,shape,axis)
        g.assign(reset,last,0)
    for axis in "xy":
        calc(walk,"spider abs "+axis,"spider direction "+axis,absolute=True)
    calc(walk,"spider norm","spider abs x",1,"spider abs y")
    g.trigger(walk,1817,{80:g.item("spider norm"),77:1})
    calc(walk,"spider angle","spider abs x",4,"spider norm",factor=90)
    g.compare(walk,"spider direction y",0,name+" upwards",1)
    calc(name+" upwards","spider angle","spider angle",factor=-1)
    g.trigger(name+" upwards",1817,{80:g.item("spider angle"),77:180})
    g.compare(walk,"spider direction x",0,name+" right",1)
    calc(name+" right","spider angle","spider angle",factor=-1)
    angle = name+" heading"
    calc(walk,"spider turn","spider angle",2,angle)
    calc(walk,angle,"spider angle")
    turn(g,walk,shape,pivot)
    def straighten(node):
        calc(node,"spider turn",angle,factor=-1)
        turn(g,node,shape,pivot)
        g.assign(node,angle,0)
    straighten(reset)
    calc(walk,"spider remaining",duration,2,age)
    g.compare(walk,"spider remaining",1,name+" reached",2)
    g.compare(name+" reached","game/active",1,name+" caught")
    for release in (f"cut/release {n}",f"cut/release candy {n}"):
        g.compare(release,body,1,name+" busted")
    fallen = name+" effect ticks"
    for action,state,index,height in (("busted",2,11,50),("caught",3,12,70)):
        event = name+" "+action
        g.assign(event,body,state)
        g.assign(event,fallen,0)
        g.assign(event,name+" lift",round(height*unit))
        if state==2:
            g.compare(event,"game/one",1,"spider/choose spin")
            calc(event,name+" spin speed","spider selected spin")
        else:
            g.assign(event,name+" spin speed",0)
        straighten(event)
        for i,pose in enumerate(poses):
            g.trigger(event,1049,{51:pose,56:int(index==i)})
        for axis in "xy":
            calc(event,name+" origin "+axis,name+" last "+axis)
        if state==3:
            g.trigger(event,1817,{80:g.item(name+" origin y"),77:round(10*unit)})
            g.compare(event,"game/one",1,"spider/steal")
    fall = name+" fall"
    g.compare("animation/in game",body,1,fall,1)
    g.trigger(fall,1817,{80:g.item(fallen),77:1})
    spin = name+" spin"
    g.compare(fall,fallen,21,spin,2)
    calc(spin,"spider turn",name+" spin speed")
    calc(spin,angle,angle,1,name+" spin speed")
    turn(g,spin,shape,pivot)
    g.compare(fall,fallen,7,name+" rise",2)
    g.compare(fall,fallen,6,name+" drop",1)
    calc(name+" rise","spider time",fallen)
    g.trigger(name+" rise",1817,{80:g.item("spider time"),77:-6})
    calc(name+" rise","spider lift","spider time",3,"spider time")
    calc(name+" rise","spider lift","spider lift",3,name+" lift",factor=36,divide=True)
    calc(name+" rise","spider offset",name+" lift",2,"spider lift")
    calc(name+" drop","spider time",fallen)
    g.trigger(name+" drop",1817,{80:g.item("spider time"),77:-6})
    calc(name+" drop","spider time","spider time",3,"spider time")
    calc(name+" drop","spider height",name+" lift")
    g.trigger(name+" drop",1817,{80:g.item("spider height"),77:320})
    calc(name+" drop","spider height","spider height",3,"spider time",factor=400,divide=True)
    calc(name+" drop","spider offset",name+" lift",2,"spider height")
    for axis in "xy":
        dest = "spider world "+axis
        calc(fall,dest,name+" origin "+axis)
        if axis=="y":
            calc(fall,dest,dest,1,"spider offset")
        calc(fall,"feature delta",dest,2,name+" last "+axis)
        calc(fall,name+" last "+axis,dest)
        displace(g,fall,shape,axis)
    carry = name+" carry candy"
    g.compare(fall,body,3,carry)
    for axis in "xy":
        offset = "spider candy "+axis
        calc(carry,"spider desired","spider world "+axis,2,"pos"+axis)
        if axis=="y":
            g.trigger(carry,1817,{80:g.item("spider desired"),77:round(5*unit)})
        calc(carry,"feature delta","spider desired",2,offset)
        calc(carry,offset,"spider desired")
        displace(g,carry,"game/candy",axis)
    g.compare(fall,fallen,26,name+" gone")
    g.compare(name+" gone",body,3,name+" hide candy")
    g.toggle(name+" hide candy","game/candy",False)
    g.toggle(name+" gone",shape,False)
    g.assign(name+" gone",body,0)
