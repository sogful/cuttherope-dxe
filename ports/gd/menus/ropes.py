import math
from bisect import bisect_right
from functools import cache


steps = 256


def digits(value, radix):
    mask = radix-1
    shift = 1
    while value:
        part = (value & mask)*shift
        if part:
            yield part
        value //= radix
        shift *= radix


def amounts(radix):
    return sorted({part for value in range(1,steps+1) for part in digits(value,radix)})


def contribution(value, part):
    return value*part/steps


@cache
def materiallayouts():
    from .gameplay import readmap
    layouts = []
    for level in range(1,101):
        hooks = []
        for entry,_,_ in readmap(level)[1]:
            if entry.tag=="grab":
                radius = float(entry.get("radius",-1))
                length = float(entry.get("length")) if radius<0 else radius+14
                hooks.append(length+35)
        layouts.append(hooks)
    return layouts


def fibers(length, strained=False):
    links = math.ceil(length/35)
    ratio = links*35/length
    starts,colors = [],[]
    for band in range(math.ceil(4*links/3)):
        t = 3*band/(4*links)
        starts.append(ratio*t+(1-ratio)*t**links)
        phase = 3*band/(4*links-1)
        base,shade = ((121,78,47),.4) if band%2 else ((172,112,70),.45)
        dark = [v*shade for v in base]
        if strained:
            dark[0] *= 2.5
        colors.append(tuple(round(a+(b-a)*phase) for a,b in zip(dark,base)))
    return [colors[bisect_right(starts,t/steps)-1] for t in range(1,steps)]


def braidcolors(palettes,frequencies,count=64):
    import numpy as np

    colors = np.asarray(palettes,np.int16).transpose(1,0,2)
    if len(np.unique(colors.reshape(len(colors),-1),axis=0))<=count:
        return colors.tolist()
    weighted = colors.reshape(len(colors),-1)*np.sqrt(np.repeat(frequencies,3))
    sums = np.vstack((np.zeros(weighted.shape[1]),weighted.cumsum(axis=0)))
    squares = np.r_[0,np.square(weighted).sum(axis=1).cumsum()]
    n = len(colors)
    cost = np.full((n+1,n+1),np.inf)
    for end in range(1,n+1):
        total = sums[end]-sums[:end]
        cost[:end,end] = squares[end]-squares[:end]-np.einsum("ij,ij->i",total,total)/np.arange(end,0,-1)
    previous = cost[0].copy()
    parents = np.zeros((count+1,n+1),int)
    for groups in range(2,count+1):
        choices = previous[:,None]+cost
        parents[groups] = np.argmin(choices,axis=0)
        previous = choices[parents[groups],np.arange(n+1)]
    end = n
    for groups in range(count,0,-1):
        start = parents[groups,end]
        band = colors[start:end]
        colors[start:end] = np.partition(band,(len(band)-1)//2,axis=0)[(len(band)-1)//2]
        end = start
    return colors.tolist()


def material(g,slot):
    lengths = {i:hooks[slot] for i,hooks in enumerate(materiallayouts(),1) if slot<len(hooks)}
    sizes = sorted(set(lengths.values()))
    palettes = [(size,red) for size in sizes for red in (False,True)]
    change = {size:f"rope/material {slot}.{size:g}" for size in sizes}
    name = f"grab{slot}"
    gates = [f"rope/material gate {slot}.{i}" for i in range(2)]
    for level,size in lengths.items():
        load = f"level data/load {level}"
        g.assign(load,name+"material",sizes.index(size))
        g.spawn(load,f"rope/material switch {slot}.0")
    for red in (0,1):
        event = f"rope/material switch {slot}.{red}"
        g.assign(event,name+"strained",red)
        g.toggle(event,gates[red],True)
        g.toggle(event,gates[1-red],False)
        for size in sizes:
            g.compare(event,name+"material",sizes.index(size),change[size])
    channels = {}
    samples = []
    weights = [sum(length==size for length in lengths.values()) for size,_ in palettes]
    source = [fibers(size,red) for size,red in palettes]
    for sample in braidcolors(source,weights):
        colors = tuple(map(tuple,sample))
        if colors not in channels:
            if len(set(colors))==1:
                channel = g.tint(bytes(colors[0]).hex())
            else:
                channel = g.colorchannel(("rope",slot,colors),(*colors[0],1))
                for (size,strained),(red,green,blue) in zip(palettes,colors):
                    event = change[size]
                    groups = f"{g.group(event)}.{g.group(gates[int(strained)])}"
                    g.trigger(event,899,{23:channel,7:red,8:green,9:blue,10:0,35:1,57:groups})
            channels[colors] = channel
        samples.append(channels[colors])
    return samples


def strand(builder, slot):
    from . import ropepieces, roundlayers

    demo,g = builder.demo,builder.g
    scene = "rainbow"
    palette = material(g,slot)
    for sample,channel in enumerate(palette,1):
        t = sample/steps
        arch = round(steps*4*t*(1-t))
        keys = [
            f"game/rope{slot}",
            *(f"rope/candy {part}" for part in digits(sample,4)),
            *(f"rope/pin {slot}.{part}" for part in digits(steps-sample,16)),
            *(f"rope/sag {slot}.{part}" for part in digits(arch,16)),
        ]
        groups = (demo.viewgroup(scene),*(g.group(key) for key in keys))
        assert len(groups)<=10
        diameter = 1.76/50
        g.object(497,284,206+demo.park[scene],{21:channel,22:channel,24:roundlayers.firstrope+2*slot,25:0,57:".".join(map(str,groups)),
                 64:1,67:1,96:1,121:1,128:diameter,129:diameter,134:1})
    ropepieces.draw(builder,slot,palette)


def place(g, init, clear, slot, x, y, length):
    from . import ropepieces
    ropepieces.place(g,init,clear,slot,x,y,length)
    parts = [p for p in amounts(16) if p!=steps]
    remap = {}
    if slot:
        pairs = (g.group(f"rope/pin {n}.{p}") for p in parts for n in (0,slot))
        remap[442] = ".".join(map(str,pairs))
    for axis,value in (("x",x),("y",y)):
        remaining = abs(value)
        bit = 1 if value>=0 else -1
        while remaining:
            if remaining%2:
                digit = 1 if remaining==1 or remaining%4==1 else -1
                for node,delta in ((init,bit*digit),(clear,-bit*digit)):
                    move = f"rope/place pin {axis} {delta}"
                    if move not in g.pending:
                        for part in parts:
                            distance = contribution(delta,part)
                            g.move(move,f"rope/pin 0.{part}",distance if axis=="x" else 0,
                                   distance if axis=="y" else 0)
                    g.trigger(node,1268,{51:g.group(move),63:0,**remap})
                remaining -= digit
            remaining //= 2
            bit *= 2


def followcandy(builder, dest):
    g = builder.g
    reference = g.group("rope/tail reference")
    g.rect(0,800,.1,.1,g.tint("000000",0),(reference,g.group(dest)))
    event = "rope/follow tail"
    g.spawn("boot/start",event)
    for part in amounts(4):
        if part==steps:
            continue
        g.trigger(event,1347,{51:g.group(f"rope/candy {part}"),71:reference,
                              72:part/steps,73:part/steps,10:600})
    g.spawn(event,event,600)


#//////////////////////////////////////////////////////////////////////#


def bow(builder, slot, solve):
    g = builder.g
    name = f"grab{slot}"
    builder.calc(solve,"rope strain","excess",2,name+"strain threshold")
    for red,threshold,mode in ((1,0,1),(0,1,2)):
        check = f"rope/check strain {slot}.{red}"
        g.compare(solve,"rope strain",threshold,check,mode)
        g.compare(check,name+"strained",1-red,f"rope/material switch {slot}.{red}")
    builder.calc(solve,"rope slack",name+"radius",2,"length",factor=1/16)
    builder.calc(solve,"bow change","rope slack",absolute=True)
    builder.calc(solve,"rope slack","rope slack",1,"bow change",.5)
    builder.calc(solve,"rope bucket","rope slack",factor=.19)
    cap = f"rope/limit bow {slot}"
    g.compare(solve,"rope bucket",10,cap,1)
    g.assign(cap,"rope bucket",10)
    builder.calc(solve,"bow change","rope bucket",2,name+"bow",absolute=True)
    update = f"rope/update bow {slot}"
    g.compare(solve,"bow change",0,update,1)
    for bucket in range(1,11):
        for item,sign in ((name+"bow",1),("rope bucket",-1)):
            mode = "lift" if sign==1 else "lower"
            event = f"rope/{mode} {slot}.{bucket}"
            g.compare(update,item,bucket,event)
            for part in amounts(16):
                amount = contribution(bucket*4,part)
                if amount:
                    g.move(event,f"rope/sag {slot}.{part}",0,sign*amount)
    builder.calc(update,name+"bow","rope bucket")
    builder.calc(update,name+"drop","rope bucket",factor=4)


#//////////////////////////////////////////////////////////////////////#


def cutting(builder, slot):
    g = builder.g
    name = f"grab{slot}"
    event,hit = f"cut/test {slot}",f"cut/release {slot}"
    check = f"game/sample hook {slot}"
    g.compare("cut/sample drag","cut accepted",0,check)
    g.compare(check,name+"state",1,event)
    g.compare("game/tap",name+"state",1,event)
    g.assign(hit,name+"state",0)
    g.assign(hit,"cut accepted",1)
    from . import ropepieces
    ropepieces.release(builder,slot,hit)
    g.assign(event,"cut found",0)
    for axis in ("x","y"):
        builder.calc(event,"rope span"+axis,"pos"+axis,2,name+axis)
        builder.calc(event,"strand start"+axis,name+axis)
    for sample in range(1,5):
        drag,tap,found = (f"cut/{kind} {slot}.{sample}" for kind in ("swipe","tap","hit"))
        intersections(builder,drag,tap,found,slot)
        t = sample/4
        for axis in ("x","y"):
            builder.calc(event,"project","rope span"+axis,factor=t)
            builder.calc(event,"strand end"+axis,name+axis,1,"project")
        if sample!=4:
            builder.calc(event,"dip",name+"drop",factor=4*t*(1-t))
            builder.calc(event,"strand endy","strand endy",2,"dip")
        g.assign(event,"cut sample",sample)
        g.assign(event,"cut sample offset",64*(sample-1))
        g.compare(event,"cut mode",0,drag)
        g.compare(event,"cut mode",1,tap)
        for axis in ("x","y"):
            builder.calc(event,"strand start"+axis,"strand end"+axis)
    g.compare(event,"cut found",1,hit)


def intersections(builder,drag,tap,found,slot):
    calc,g = builder.calc,builder.g
    for axis in ("x","y"):
        calc(drag,"stroke"+axis,"pointer"+axis,2,"previous"+axis)
        calc(drag,"rope"+axis,"strand end"+axis,2,"strand start"+axis)
        calc(drag,"toanchor"+axis,"strand start"+axis,2,"previous"+axis)
        calc(drag,"tocandy"+axis,"strand end"+axis,2,"previous"+axis)
        calc(drag,"tostart"+axis,"previous"+axis,2,"strand start"+axis)
        calc(drag,"toend"+axis,"pointer"+axis,2,"strand start"+axis)

    def cross(out,a,b):
        calc(drag,"cross left",a+"x",3,b+"y")
        calc(drag,"cross right",a+"y",3,b+"x")
        calc(drag,out,"cross left",2,"cross right")

    def sign(out):
        calc(drag,"abs",out,absolute=True)
        calc(drag,"denom","abs",1,"game/one")
        calc(drag,out,out,4,"denom")

    for out,edge,first,second in (("hit stroke","stroke","toanchor","tocandy"),("hit rope","rope","tostart","toend")):
        cross("side a",edge,first)
        sign("side a")
        cross("side b",edge,second)
        sign("side b")
        calc(drag,"same","side a",1,"side b",.5,True,2)
        calc(drag,out,"game/one",2,"same")
    cross("crossing","stroke","rope")
    sign("crossing")
    calc(drag,"moving","crossing",absolute=True)
    calc(drag,"hit","hit rope",3,"hit stroke")
    calc(drag,"hit","hit",3,"moving")
    g.compare(drag,"hit",1,found)
    for axis in ("x","y"):
        calc(tap,"ra"+axis,"strand end"+axis,2,"strand start"+axis)
        calc(tap,"pa"+axis,"pointer"+axis,2,"strand start"+axis)
        calc(tap,"dot"+axis,"pa"+axis,3,"ra"+axis)
        calc(tap,"len"+axis,"ra"+axis,3,"ra"+axis)
    calc(tap,"dot","dotx",1,"doty")
    calc(tap,"len","lenx",1,"leny")
    zero = tap+" point"
    g.compare(tap,"len",0,zero)
    g.assign(zero,"len",1)
    start,end = tap+" start",tap+" end"
    g.compare(tap,"dot",0,start,2)
    g.assign(start,"dot",0)
    calc(tap,"overflow","dot",2,"len")
    g.compare(tap,"overflow",0,end,1)
    calc(end,"dot","len")
    for axis in ("x","y"):
        calc(tap,"nearest","ra"+axis,3,"dot")
        calc(tap,"nearest","nearest",4,"len")
        calc(tap,"gap","pa"+axis,2,"nearest")
        calc(tap,"gap"+axis,"gap",3,"gap")
    calc(tap,"cut distance","gapx",1,"gapy")
    calc(tap,"nearer","cut distance",2,"cut best")
    best = tap+" closest"
    g.compare(tap,"nearer",0,best,2)
    calc(best,"cut best","cut distance")
    g.assign(best,"cut slot",slot)
    calc(best,f"cut section {slot}","cut sample")
    first = found+" first"
    g.compare(found,"cut found",0,first)
    calc(first,f"cut section {slot}","cut sample")
    g.assign(found,"cut found",1)
    from . import ropepieces
    ropepieces.capture(builder,slot,best,first)
