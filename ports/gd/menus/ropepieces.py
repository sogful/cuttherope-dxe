from . import ropes, roundlayers


cuts = (32,96,160,224)
hold = .05
fade = 1.95


def draw(builder,slot,palette):
    g,demo = builder.g,builder.demo
    view = demo.viewgroup("rainbow")
    pieces = g.group(f"rope/pieces {slot}")
    free = g.group(f"rope/free endpoint {slot}")
    plumb = g.group(f"rope/plumb endpoint {slot}")
    invisible = g.tint("000000",0)
    for marker in (free,plumb):
        g.rect(0,800,.1,.1,invisible,(marker,))

    clock = "rope/follow tail"
    longest = max(hooks[slot] for hooks in ropes.materiallayouts() if slot<len(hooks))
    spacing = 1 if longest*2/3*1.3>220 else 2
    weights = set()
    for sample in range(1,ropes.steps,spacing):
        t = sample/ropes.steps
        arch = round(ropes.steps*4*t*(1-t))
        section = sum(sample>boundary for boundary in cuts)
        parts = list(ropes.digits(sample,16))
        weights.update(parts)
        shared = [view,pieces,
                  *(g.group(f"rope/free {slot}.{part}") for part in parts),
                  *(g.group(f"rope/pin {slot}.{part}") for part in ropes.digits(ropes.steps-sample,16)),
                  *(g.group(f"rope/sag {slot}.{part}") for part in ropes.digits(arch,16))]
        for side in ("head","tail"):
            groups = [*shared,g.group(f"rope/{side} {slot}.{section}")]
            if side=="tail":
                groups.append(g.group("rope/candy displacement"))
            assert len(groups)<=10
            channel = palette[sample-1]
            g.object(497,284,206+demo.park["rainbow"],{
                21:channel,22:channel,24:roundlayers.firstrope+2*slot,25:0,57:".".join(map(str,groups)),
                64:1,67:1,96:1,121:1,128:1.76/50,129:1.76/50,134:1,
            })

    def follow(target,reference,weight):
        g.trigger(clock,1347,{51:g.group(target),71:reference,72:weight,73:weight,10:600})

    for part in sorted(weights):
        follow(f"rope/free {slot}.{part}",free,part/ropes.steps)
    for section in range(len(cuts)+1):
        follow(f"rope/tail {slot}.{section}",free,-1)
    if slot==0:
        follow("rope/candy displacement",g.group("rope/tail reference"),1)


#//////////////////////////////////////////////////////////////////////#


def place(g,init,clear,slot,x,y,length):
    target = f"rope/plumb endpoint {slot}"
    drop = round(length*.83)
    g.move(init,target,x,y-drop)
    g.move(clear,target,-x,drop-y)


def release(builder,slot,hit):
    g = builder.g
    intact = f"game/rope{slot}"
    pieces = f"rope/pieces {slot}"
    ready = f"cut/separate {slot}"
    begin = f"cut/mark {slot}"
    section = f"cut section {slot}"
    fed = f"cut/release candy {slot}"
    free = g.group(f"rope/free endpoint {slot}")
    g.compare("game/fed commit",f"grab{slot}state",1,fed)
    g.assign(fed,f"grab{slot}state",0)
    g.assign(fed,section,len(cuts)+1)
    g.spawn(fed,begin)
    g.spawn(hit,begin)
    g.toggle("boot/start",pieces,False)
    g.toggle("game/prepare",pieces,False)
    g.assign("game/prepare",section,0)
    g.trigger("game/prepare",1616,{51:g.group(ready)})
    g.trigger(begin,1006,{51:g.group(intact),52:1,7:255,8:255,9:255,46:hold})
    pending = f"cut pending {slot}"
    check = f"cut/check split {slot}"
    g.assign(begin,pending,1)
    g.assign("game/prepare",pending,0)
    g.spawn(begin,check,hold)
    g.compare(check,pending,1,ready)
    g.assign(ready,pending,0)
    for boundary in range(1,len(cuts)+2):
        split = f"cut/open {slot}.{boundary}"
        g.compare(ready,section,boundary,split)
        for band in range(len(cuts)+1):
            g.toggle(split,f"rope/head {slot}.{band}",band<boundary)
            g.toggle(split,f"rope/tail {slot}.{band}",band>=boundary)
    for band in range(len(cuts)+1):
        g.toggle("game/fed commit",f"rope/tail {slot}.{band}",False)
    if slot==0:
        g.assign("game/fed commit","cut candy gone",1)
        g.assign("game/prepare","cut candy gone",0)
    eaten = f"cut/no tail {slot}"
    g.compare(ready,"cut candy gone",1,eaten)
    for band in range(len(cuts)+1):
        g.toggle(eaten,f"rope/tail {slot}.{band}",False)
    g.trigger(ready,901,{51:free,71:g.group("rope/tail reference"),100:1,10:0})
    g.toggle(ready,intact,False)
    g.toggle(ready,pieces,True)
    g.trigger(ready,1007,{51:g.group(pieces),35:1,10:0})
    g.trigger(ready,1007,{51:g.group(pieces),35:0,10:fade})
    g.trigger(ready,901,{51:free,71:g.group(f"rope/plumb endpoint {slot}"),100:1,10:.56,30:2})
