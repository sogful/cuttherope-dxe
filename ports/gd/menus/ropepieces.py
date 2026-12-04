from . import ropes, roundlayers


speed = 1.4
hold = .05/speed
fade = 1.95/speed
axes = ("x","y")


def draw(builder,slot,palette):
    g,demo = builder.g,builder.demo
    view = demo.viewgroup("rainbow")
    pieces = g.group(f"rope/pieces {slot}")
    invisible = g.tint("000000",0)
    follow = f"cut/follow pieces {slot}"
    g.spawn(f"cut/mark {slot}",follow)
    g.trigger("game/prepare",1616,{51:g.group(follow)})
    for side in ("head","tail"):
        root = g.group(f"rope/{side} root {slot}")
        channels = (("weight","vector",256),("bend","curve",64))
        for _,marker,_ in channels:
            g.rect(0,800,.1,.1,invisible,(g.group(f"rope/{side} {marker} {slot}"),))
        weights = set()
        for sample in range(1,ropes.steps):
            t = sample/ropes.steps
            arch = round(64*4*t*(1-t))
            groups = [view,pieces,root]
            for (key,marker,denom),value in zip(channels,(sample,arch)):
                for part in ropes.digits(value,4):
                    group = g.group(f"rope/{side} {key} {slot}.{part}")
                    groups.append(group)
                    weights.add((group,g.group(f"rope/{side} {marker} {slot}"),part/denom))
            channel = palette[sample-1 if side=="head" else -sample]
            assert len(groups)<=10
            g.object(497,284,206+demo.park["rainbow"],{
                21:channel,22:channel,24:roundlayers.firstrope+2*slot,25:0,57:".".join(map(str,groups)),
                64:1,67:1,96:1,121:1,128:1.76/50,129:1.76/50,134:1,
            })
        for group,reference,weight in sorted(weights):
            g.trigger(follow,1347,{51:group,71:reference,72:weight,73:weight,10:600})
        if side=="tail":
            g.trigger("rope/follow tail",1347,{51:root,71:g.group("rope/tail reference"),72:1,73:1,10:600})


def place(g,init,clear,slot,x,y,length):
    room = int(init.rsplit(" ",1)[1])
    scale = length/ropes.materiallayouts()[room-1][slot]
    g.assign(init,f"cut link size {slot}",round(35*scale*16))
    root = f"rope/head root {slot}"
    g.move(init,root,x,y)
    g.move(clear,root,-x,-y)


#//////////////////////////////////////////////////////////////////////#


def capture(builder,slot,sample,tap,swipe):
    g,calc = builder.g,builder.calc
    at = f"cut at {slot}"
    calc(tap,"cut numerator","dot",factor=64)
    calc(tap,at,"cut numerator",4,"len")
    for dest,a,b in (("cut numerator","toanchor","stroke"),("cut denominator","stroke","rope")):
        calc(swipe,"cut a",a+"x",3,b+"y")
        calc(swipe,"cut b",a+"y",3,b+"x")
        calc(swipe,dest,"cut a",2,"cut b")
    calc(swipe,"cut numerator","cut numerator",factor=64)
    calc(swipe,at,"cut numerator",4,"cut denominator")
    if sample>1:
        for node in (swipe,tap):
            g.trigger(node,1817,{80:g.item(at),77:64*(sample-1)})


def drawbank(builder):
    g,calc = builder.g,builder.calc
    bank = "cut move/coordinates"
    if bank in g.pending:
        return
    for axis in axes:
        g.compare(bank,"game/one",1,f"cut move/read {axis}")
        decode = f"cut move/{axis}"
        calc(bank,"cut bits","cut delta",absolute=True)
        g.compare(bank,"cut bits",0,decode,1)
        calc(decode,"cut bits","cut delta")
        g.trigger(decode,1817,{80:g.item("cut bits"),77:512})
        g.move(decode,"cut move/marker",-512 if axis=="x" else 0,-512 if axis=="y" else 0)
        for bit in range(10):
            calc(decode,"cut half","cut bits",factor=.5,rounding=2)
            calc(decode,"cut even","cut half",factor=2)
            calc(decode,"cut odd","cut bits",2,"cut even")
            move = f"{decode} bit {bit}"
            g.compare(decode,"cut odd",1,move)
            g.move(move,"cut move/marker",2**bit if axis=="x" else 0,2**bit if axis=="y" else 0)
            calc(decode,"cut bits","cut half")


def movevector(builder,node,slot,side,kind):
    g,calc = builder.g,builder.calc
    drawbank(builder)
    marker = f"rope/{side} {kind} {slot}"
    remap = [g.group("cut move/marker"),g.group(marker)]
    for axis in axes:
        read = f"cut move/read {side}{slot} {kind} {axis}"
        remap.extend((g.group(f"cut move/read {axis}"),g.group(read)))
        coordinate = f"cut {side}{slot} {kind} {axis}"
        calc(node,coordinate,"cut "+kind+" "+axis,factor=16,divide=True)
        calc(read,"cut delta",coordinate,2,coordinate+" previous")
        calc(read,coordinate+" previous",coordinate)
    g.trigger(node,1268,{51:g.group("cut move/coordinates"),63:0,442:".".join(map(str,remap))})


def constrain(builder,node,old,new,radius,pinned):
    calc = builder.calc
    for axis in axes:
        calc(node,"cut d"+axis,new[axis],2,old[axis])
        calc(node,"cut square "+axis,"cut d"+axis,3,"cut d"+axis)
        calc(node,"cut abs "+axis,"cut d"+axis,absolute=True)
    calc(node,"cut squared","cut square x",1,"cut square y")
    calc(node,"cut norm","cut abs x",1,"cut abs y")
    builder.g.trigger(node,1817,{80:builder.g.item("cut norm"),77:1})
    for _ in range(2):
        calc(node,"cut quotient","cut squared",4,"cut norm")
        calc(node,"cut norm","cut norm",1,"cut quotient",.5,rounding=3)
    calc(node,"cut error","cut norm",2,radius)
    for axis in axes:
        calc(node,"cut correction","cut d"+axis,3,"cut error")
        calc(node,"cut correction","cut correction",4,"cut norm")
        if not pinned:
            calc(node,"cut share","cut correction",factor=.4)
            calc(node,old[axis],old[axis],1,"cut share")
            calc(node,"cut correction","cut correction",2,"cut share")
        calc(node,new[axis],new[axis],2,"cut correction")


def endpoint(builder,slot,side,advance,initialize,draw):
    g,calc = builder.g,builder.calc
    mark = f"cut {side}{slot} "
    grab = f"grab{slot}"
    pivot = {axis:grab+axis+"fixed" if side=="head" else axis for axis in axes}
    tip = {axis:mark+"tip "+axis for axis in axes}
    joint = {axis:mark+"joint "+axis for axis in axes}
    calc(initialize,mark+"segment",mark+"length",factor=.5)
    calc(initialize,"cut mid fraction","cut fraction",factor=.5)
    if side=="tail":
        g.trigger(initialize,1817,{80:g.item("cut mid fraction"),77:128})
    calc(initialize,"cut remainder","cut full",2,"cut mid fraction")
    calc(initialize,"cut mid bend","cut remainder",3,"cut mid fraction",factor=64,divide=True)
    calc(initialize,"cut mid bend","cut mid bend",3,grab+"drop",factor=16,divide=True)
    for axis in axes:
        calc(initialize,tip[axis],"cut point "+axis)
        calc(initialize,"cut span",axis,2,grab+axis+"fixed")
        calc(initialize,"cut lerp","cut span",3,"cut mid fraction",factor=256,divide=True)
        calc(initialize,joint[axis],grab+axis+"fixed",1,"cut lerp")
        if axis=="y":
            calc(initialize,joint[axis],joint[axis],2,"cut mid bend")
        calc(initialize,"cut velocity",axis,2,"last"+axis)
        calc(initialize,"cut joint speed","cut velocity",3,"cut mid fraction",factor=256,divide=True)
        for point,velocity in ((tip,"cut speed "+axis),(joint,"cut joint speed")):
            position = point[axis]
            prev = position+" previous"
            calc(initialize,prev,position,2,velocity)
            calc(advance,"cut velocity",position,2,prev)
            calc(advance,prev,position)
            calc(advance,position,position,1,"cut velocity")
            if axis=="y":
                calc(advance,position,position,1,"cut gravity")
    for _ in range(3):
        constrain(builder,advance,pivot,joint,mark+"segment",True)
        constrain(builder,advance,joint,tip,mark+"segment",False)
    for axis in axes:
        calc(draw,"cut vector "+axis,tip[axis],2,pivot[axis])
        calc(draw,"cut chord",tip[axis],1,pivot[axis],.5)
        calc(draw,"cut curve "+axis,joint[axis],2,"cut chord",.5)
    for kind in ("vector","curve"):
        movevector(builder,draw,slot,side,kind)


#//////////////////////////////////////////////////////////////////////#


def release(builder,slot,hit):
    g,calc = builder.g,builder.calc
    intact = f"game/rope{slot}"
    pieces = f"rope/pieces {slot}"
    ready,begin = f"cut/separate {slot}",f"cut/mark {slot}"
    check,advance = f"cut/check split {slot}",f"cut/advance {slot}"
    init,draw = f"cut/initialize {slot}",f"cut/draw {slot}"
    pending,life = (f"cut {key} {slot}" for key in ("pending","life"))
    head,tail = (f"rope/{side} root {slot}" for side in ("head","tail"))
    grab = f"grab{slot}"
    fed = f"cut/release candy {slot}"
    g.compare("game/fed commit",grab+"state",1,fed)
    g.compare("game/popped commit",grab+"state",1,fed)
    g.assign(fed,grab+"state",0)
    g.assign(fed,f"cut at {slot}",256)
    g.spawn(fed,begin)
    g.spawn(hit,begin)
    g.toggle("boot/start",pieces,False)
    g.toggle("game/prepare",pieces,False)
    g.assign("game/prepare",f"cut at {slot}",128)
    g.assign("game/prepare",pending,0)
    g.assign("game/prepare",life,0)
    g.trigger(begin,1006,{51:g.group(intact),52:1,7:255,8:255,9:255,46:hold})
    g.assign(begin,pending,1)
    g.spawn(begin,check,hold)
    g.compare(check,pending,1,ready)
    g.assign(ready,pending,0)
    g.toggle(ready,head,True)
    g.toggle(ready,tail,True)
    if slot==0:
        g.assign("game/fed commit","cut candy gone",1)
        g.assign("game/popped commit","cut candy gone",1)
        g.assign("game/prepare","cut candy gone",0)
    hidehead,hidetail = f"cut/short head {slot}",f"cut/short tail {slot}"
    g.toggle(hidehead,head,False)
    g.toggle(hidetail,tail,False)
    g.toggle("game/fed commit",tail,False)
    calc(ready,"cut along",grab+"radius",3,f"cut at {slot}",factor=256,divide=True)
    calc(ready,"cut link","cut along",4,f"cut link size {slot}",rounding=2)
    g.trigger(ready,1817,{80:g.item("cut link"),77:1})
    calc(ready,"cut over","cut link",2,grab+"links")
    last = f"cut/last link {slot}"
    g.compare(ready,"cut over",0,last,1)
    calc(last,"cut link",grab+"links")
    calc(ready,"cut tail links",grab+"links",2,"cut link")
    g.compare(ready,"cut link",2,hidehead,2)
    g.compare(ready,"cut tail links",2,hidetail,2)
    g.compare(ready,"cut candy gone",1,hidetail)
    calc(ready,"cut fraction","cut link",3,f"cut link size {slot}",factor=256)
    calc(ready,"cut fraction","cut fraction",4,grab+"radius")
    lastspan = f"cut/end fraction {slot}"
    g.compare(ready,"cut fraction",256,lastspan,1)
    g.assign(lastspan,"cut fraction",256)
    g.assign(ready,"cut full",256)
    calc(ready,"cut remaining","cut full",2,"cut fraction")
    calc(ready,"cut bend","cut fraction",3,"cut remaining",factor=64,divide=True)
    calc(ready,"cut bend","cut bend",3,grab+"drop",factor=16,divide=True)
    for side,ratio in (("head","cut fraction"),("tail","cut remaining")):
        radius = f"cut {side}{slot} length"
        calc(ready,radius,grab+"radius",3,ratio,factor=256,divide=True)
        g.trigger(ready,1817,{80:g.item(radius),77:1})
    for axis in axes:
        calc(ready,"cut span",axis,2,grab+axis+"fixed")
        calc(ready,"cut lerp","cut span",3,"cut fraction",factor=256,divide=True)
        calc(ready,"cut point "+axis,grab+axis+"fixed",1,"cut lerp")
        calc(ready,"cut velocity",axis,2,"last"+axis)
        calc(ready,"cut speed "+axis,"cut velocity",3,"cut fraction",factor=256,divide=True)
    calc(ready,"cut point y","cut point y",2,"cut bend")
    calc(ready,"cut gravity","game/gravity",factor=1024*speed,divide=True)
    g.compare(ready,pending,0,init)
    g.compare(ready,pending,0,draw)
    g.toggle(ready,intact,False)
    placed = f"cut/placed {slot}"
    reveal = f"cut/reveal {slot}"
    g.trigger(ready,1007,{51:g.group(pieces),35:0,10:0})
    g.toggle(ready,pieces,True)
    g.spawn(ready,placed,.025)
    g.compare(placed,life,0,reveal,1)
    g.trigger(reveal,1007,{51:g.group(pieces),35:1,10:0})
    g.trigger(reveal,1007,{51:g.group(pieces),35:0,10:fade-.025})
    g.assign(ready,life,round(fade*30))
    g.compare("game/while playing",life,0,advance,1)
    g.trigger(advance,1817,{80:g.item(life),77:-1})
    for side in ("head","tail"):
        endpoint(builder,slot,side,advance,init,draw)
    g.compare(advance,pending,0,draw)
    stop = f"cut/finish pieces {slot}"
    g.compare(advance,life,0,stop)
    g.trigger(stop,1616,{51:g.group(f"cut/follow pieces {slot}")})
