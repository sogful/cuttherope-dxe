import math
from bisect import bisect_right
from functools import cache


steps = 256
rest = 105
redstart = rest+7
shades = (0,redstart+1,136)


def strainbias(passes):
    gravity = 784*(.016*1.4)**2
    mass,weight = (10,.95) if passes==2 else (50,.5)
    excess = gravity*(mass/(weight*passes)-50/(.5*30))
    return round((redstart+excess)**2-redstart**2)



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


def fibers(length, segment=0):
    links = math.ceil(length/35)
    ratio = links*35/length
    starts,colors = [],[]
    for band in range(math.ceil(4*links/3)):
        t = 3*band/(4*links)
        starts.append(ratio*t+(1-ratio)*t**links)
        phase = 3*band/(4*links-1)
        base,shade = ((121,78,47),.4) if band%2 else ((172,112,70),.45)
        dark = [v*shade for v in base]
        if segment>redstart:
            dark[0] *= 2*segment/rest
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
    palettes = [(size,red) for size in sizes for red in range(len(shades))]
    change = {size:f"rope/material {slot}.{size:g}" for size in sizes}
    name = f"grab{slot}"
    gates = [f"rope/material gate {i}" for i in range(len(shades))]
    for level,size in lengths.items():
        load = f"level data/load {level}"
        g.assign(load,name+"material",sizes.index(size))
        g.spawn(load,f"rope/material switch {slot}.0")
    for red in range(len(shades)):
        event = f"rope/material switch {slot}.{red}"
        g.assign(event,name+"strained",red)
        for i,gate in enumerate(gates):
            g.toggle(event,gate,i==red)
        for size in sizes:
            g.compare(event,name+"material",sizes.index(size),change[size])
    channels = {}
    samples = []
    weights = [sum(length==size for length in lengths.values()) for size,_ in palettes]
    source = [fibers(size,shades[red]) for size,red in palettes]
    for sample in braidcolors(source,weights):
        colors = tuple(map(tuple,sample))
        if colors not in channels:
            if len(set(colors))==1:
                channel = g.tint(bytes(colors[0]).hex())
            else:
                channel = g.colorchannel(("rope",slot,colors),(*colors[0],1))
                for (size,strained),(red,green,blue) in zip(palettes,colors):
                    event = change[size]
                    groups = f"{g.group(event)}.{g.group(gates[strained])}"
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
        if slot>=3 and sample%2==0:
            continue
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
    builder.calc(solve,"rope extension","rope strain squared",2,"rope strain bias")
    g.assign(solve,"rope shade",0)
    for red,threshold in enumerate((redstart,(shades[1]+shades[2])//2),1):
        select = f"rope/shade {red}"
        if slot==0:
            g.assign(select,"rope shade",red)
        g.compare(solve,"rope extension",threshold**2,select,1)
    builder.calc(solve,"rope shade change","rope shade",2,name+"strained",absolute=True)
    check = f"rope/check strain {slot}"
    g.compare(solve,"rope shade change",0,check,1)
    for red in range(len(shades)):
        g.compare(check,"rope shade",red,f"rope/material switch {slot}.{red}")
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


def swipehistory(builder):
    from . import chain
    g,calc=builder.g,builder.calc
    node="cut/sample drag"
    edges=("previous","pointer")
    for age in reversed(range(1,7)):
        for field in ("frame",*(edge+axis for edge in edges for axis in "xy")):
            calc(node,f"swipe {age} {field}",f"swipe {age-1} {field}")
    calc(node,"swipe 0 frame","game/frame")
    g.trigger(node,1817,{80:g.item("swipe 0 frame"),77:7})
    for edge in edges:
        residual="previous residual " if edge=="previous" else "sample residual "
        for axis in "xy":
            key=f"swipe 0 {edge}{axis}"
            calc(node,key,edge+axis,factor=16)
            calc(node,key,key,1,residual+axis)
            chain.equations(g,node).value(key,key,"cut source unit",3,source=1,target=1,factor=8)
    for age in reversed(range(7)):
        visit=f"cut/read swipe {age}"
        expiry=f"swipe {age} frame"
        g.assign("game/initialize",expiry,0)
        calc(node,"swipe remaining",expiry,2,"game/frame")
        g.compare(node,"swipe remaining",0,visit,1)
        for edge in edges:
            for axis in "xy":
                calc(visit,"cut "+edge+axis,f"swipe {age} {edge}{axis}")
        g.repeat(visit,"cut/test segment",age+1)
    for axis in "xy":
        calc("cut/test segment","stroke"+axis,"cut pointer"+axis,2,"cut previous"+axis)


def cutting(builder,slot):
    from . import chain,ropepieces
    g,calc = builder.g,builder.calc
    name = f"grab{slot}"
    release = f"cut/release {slot}"
    check = f"cut/check {slot}"
    swipe,tap = (f"cut/{kind} {slot}" for kind in ("swipe","tap"))
    g.compare("cut/test segment",name+"state",1,check)
    calc(check,"cut priority",name+" order",2,"cut best order")
    g.compare(check,"cut priority",0,swipe,2)
    g.compare("game/tap",name+"state",1,tap)
    g.assign(release,name+"state",0)
    make = f"contact/take grab{slot}"
    calc(make,name+" order","cut next order")
    g.trigger(make,1817,{80:g.item("cut next order"),77:1})
    ropepieces.release(builder,slot,release)
    for node in (swipe,tap):
        g.assign(node,"cut found",0)
        g.assign(node,"cut link start",0)
        for axis in "xy":
            calc(node,"strand start"+axis,name+axis+"fixed")
            if node==swipe:
                units = chain.equations(g,node)
                units.value("cut anchor",chain.world(slot,0)+axis,"chain origin "+axis,2)
                units.value("strand start"+axis,"cut anchor",factor=8,target=1)
            else:
                calc(node,"cut pointer"+axis,"pointer"+axis,factor=16)
                calc(node,"cut pointer"+axis,"cut pointer"+axis,1,"sample residual "+axis)
    for j in range(1,chain.capacities()[slot]+2):
        tail = j>chain.capacities()[slot]
        chosen = f"cut/found {slot}.{j}"
        for node in (swipe,tap):
            start = len(g.pending[node])
            for axis in "xy":
                if not tail:
                    chain.display(chain.equations(g,node).value,axis,chain.world(slot,j)+axis,chain.link(slot,j)+axis)
                if node==swipe:
                    pos = "chain candy "+axis if tail else chain.link(slot,j)+axis
                    chain.equations(g,node).value("strand end"+axis,pos,"cut source unit",3,factor=8,target=1)
                elif tail:
                    calc(node,"strand end"+axis,axis)
                else:
                    g.trigger(node,3619,{80:g.item(chain.link(slot,j)+axis),476:2,
                              51:g.item("strand end"+axis),478:1,479:1,482:3,485:1})
                calc(node,"rope"+axis,"strand end"+axis,2,"strand start"+axis)
            if tail:
                calc(node,"cut link length",name+"radius",2,"cut link start")
            else:
                calc(node,"cut link length",f"cut link size {slot}")
            if node==swipe:
                swipetest(builder,node,chosen)
            else:
                taptest(builder,node,chosen)
            for axis in "xy":
                calc(node,"strand start"+axis,"strand end"+axis)
            calc(node,"cut link start","cut link start",1,"cut link length")
            if not tail:
                groups = f"{g.group(node)}.{g.group(chain.member(slot,j))}"
                for _,fields in g.pending[node][start:]:
                    fields[57] = groups
        g.assign(chosen,"cut found",1)
        g.assign(chosen,f"cut link {slot}",j)
        g.assign(chosen,"cut slot",slot)
        calc(chosen,"cut best","cut distance")
        calc(chosen,"cut best order",name+" order")
        at = f"cut at {slot}"
        calc(chosen,at,"cut fraction",3,"cut link length",factor=256,divide=True)
        calc(chosen,at,at,1,"cut link start")
        calc(chosen,at,at,4,name+"radius",factor=256)


def swipetest(builder,node,chosen):
    g,calc = builder.g,builder.calc
    for axis in "xy":
        calc(node,"toanchor"+axis,"strand start"+axis,2,"cut previous"+axis)
        calc(node,"tocandy"+axis,"strand end"+axis,2,"cut pointer"+axis)
        calc(node,"cut span"+axis,"toanchor"+axis,1,"tocandy"+axis)

    def cross(out,a,b):
        calc(node,"cross left",a+"x",3,b+"y")
        calc(node,"cross right",a+"y",3,b+"x")
        calc(node,out,"cross left",2,"cross right")

    cross("crossing","stroke","rope")
    calc(node,"cross magnitude","crossing",absolute=True)
    calc(node,"cut miss","cut found")
    for edge in ("stroke","rope"):
        cross("side",edge,"cut span")
        calc(node,"side","side",absolute=True)
        calc(node,"side","side",2,"cross magnitude")
        calc(node,"side absolute","side",absolute=True)
        calc(node,"excess side","side",1,"side absolute")
        calc(node,"cut miss","cut miss",1,"excess side")
    cross("cut numerator","toanchor","stroke")
    denominator(builder,node,"crossing","cross magnitude")
    calc(node,"cut fraction","cut numerator",4,"cut divisor",factor=256)
    g.compare(node,"cut miss",0,chosen)
    taptest(builder,node,chosen,radius=4*8)


def taptest(builder,node,chosen,radius=None):
    g,calc = builder.g,builder.calc
    for axis in "xy":
        calc(node,"pa"+axis,"cut pointer"+axis,2,"strand start"+axis)
        calc(node,"dot"+axis,"pa"+axis,3,"rope"+axis)
        calc(node,"len"+axis,"rope"+axis,3,"rope"+axis)
    calc(node,"dot","dotx",1,"doty")
    calc(node,"len","lenx",1,"leny")
    calc(node,"absolute","dot",absolute=True)
    calc(node,"dot","dot",1,"absolute",factor=.5)
    calc(node,"gap","len",2,"dot")
    calc(node,"absolute","gap",absolute=True)
    calc(node,"gap","gap",1,"absolute",factor=.5)
    calc(node,"dot","len",2,"gap")
    denominator(builder,node,"len","len")
    calc(node,"cut fraction","dot",4,"cut divisor",factor=256)
    for axis in "xy":
        calc(node,"nearest","rope"+axis,3,"cut fraction",factor=256,divide=True)
        calc(node,"gap","pa"+axis,2,"nearest")
        calc(node,"gap"+axis,"gap",3,"gap")
    calc(node,"cut distance","gapx",1,"gapy")
    if radius is None:
        calc(node,"nearer","cut distance",2,"cut best")
        g.compare(node,"nearer",0,chosen,2)
    else:
        limit=radius*radius+1
        calc(node,"braid penalty","cut found",factor=limit)
        calc(node,"braid distance","cut distance",1,"braid penalty")
        g.compare(node,"braid distance",limit,chosen,2)


def denominator(builder,node,value,magnitude):
    calc = builder.calc
    calc(node,"cut zero","game/one",2,magnitude)
    calc(node,"cut absolute","cut zero",absolute=True)
    calc(node,"cut zero","cut zero",1,"cut absolute",factor=.5)
    calc(node,"cut divisor",value,1,"cut zero")
