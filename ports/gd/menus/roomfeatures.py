import math
from collections import Counter

from . import presentation, ropes, roundcontacts, roundlayers


scale = 2/3
unit = scale/3
parking = 1536
stepseconds = .016


def direction(angle):
    return tuple(round(v*1024) for v in (math.cos(math.radians(angle)),-math.sin(math.radians(angle))))


def dot(builder,node,out,x,y,dx,dy,perpendicular=False):
    builder.calc(node,"projection x",x,3,dy if perpendicular else dx)
    builder.calc(node,"projection y",y,3,dx if perpendicular else dy)
    builder.calc(node,out,"projection y",2 if perpendicular else 1,"projection x",factor=1024,divide=True)


def within(builder,node,first,second,radius,hit):
    g=builder.g
    for axis in "xy":
        builder.calc(node,"feature "+axis,first+axis,2,second+axis,absolute=True)
    g.compare(node,"feature x",radius+1,hit+" column",2)
    g.compare(hit+" column","feature y",radius+1,hit,2)


def draw(builder,atlas,frame,name,extra=(),angle=0,z=None):
    if atlas=="obj_pump" or atlas=="obj_electrodes" and frame>0:
        from .featureart import fitted
        demo,g=builder.demo,builder.g
        key=f"{atlas}#{frame}"
        asset=demo.catalog[key]
        groups=tuple(g.group(k) for k in (name,*extra,"viewport/world"))
        return demo.sprite("rainbow",key,*presentation.center,asset["width"]*unit,asset["height"]*unit,groups,
                           z=roundlayers.support if z is None else z,rotation=angle,
                           geometry=fitted(demo.data/asset["source"],atlas))
    return presentation.quad(builder,atlas,frame,(name,*extra),roundlayers.support if z is None else z,
                             angle=angle,restore=False)


def pivot(builder,group):
    g=builder.g
    name=group+" pivot"
    if name not in g.groups:
        members=[builder.demo.viewgroup("rainbow"),*(g.group(k) for k in (group,name,"viewport/world"))]
        g.rect(284,206+builder.demo.park["rainbow"],.1,.1,g.tint("000000",0),members)
    return g.group(name)


def rotate(builder,event,group,angle):
    if angle%360:
        g=builder.g
        g.trigger(event,1346,{51:g.group(group),71:pivot(builder,group),68:angle,10:0})


def layout(g,init,clear,group,slot,x,y):
    g.move(init,group,x-parking,y)
    g.move(clear,group,parking-x,-y)
    g.toggle(init,group,True)
    g.toggle(clear,group,False)
    for axis,v in zip("xy",(x,y)):
        g.assign(init,slot+axis,v)


def channel(g,tick,slot,init,clear,action):
    flag=slot+" present"
    g.assign(init,flag,1)
    g.assign(clear,flag,0)
    if action not in g.pending:
        g.compare(tick,flag,1,action)


def pump(builder,entry,x,y,n,init,clear,width):
    g=builder.g
    slot=f"pump{n}"
    angle=int(entry.get("angle"))
    group=f"pump/art {n}"
    if group not in g.groups:
        for i in range(4):
            draw(builder,"obj_pump",i,group,(slot+f" frame {i}",))
        g.toggle("boot/start",group,False)
        g.move("boot/start",group,parking,0)
    layout(g,init,clear,group,slot,x,y)
    rotate(builder,init,group,angle+90)
    rotate(builder,clear,group,-angle-90)
    from .chain import display, equations, f32
    setup=equations(g,init)
    theta=f32(math.radians(angle+90))
    for axis,component,origin in (("x",math.sin(theta),1280+3*(float(entry.get("x"))-width/2)),
                                  ("y",math.cos(theta),-3*float(entry.get("y")))):
        g.assign(init,slot+" direction "+axis,round(component*1024))
        setup.const(slot+" jet direction "+axis,f32(component))
        setup.const(slot+" jet origin "+axis,origin)
    tick,press,hit=(f"cushion/{n} "+s for s in ("tick","test","press"))
    g.assign(clear,slot+" delay",0)
    g.assign(init,slot+" age",12)
    g.assign(init,slot+" delay",0)
    g.assign(init,slot+" tracking",0)
    for i in range(4):
        g.toggle(init,slot+f" frame {i}",i==0)
    channel(g,"expansion/press",slot,init,clear,press)
    if press in g.pending:
        return
    for axis,shift in (("x",7.5),("y",-7.5)):
        builder.calc(press,"feature "+axis,"pointer"+axis,2,slot+axis,factor=16)
        builder.calc(press,"feature "+axis,"feature "+axis,1,"sample residual "+axis)
        builder.calc(press,"feature "+axis,"feature "+axis,2,slot+axis+" residual")
        g.trigger(press,1817,{80:g.item("feature "+axis),77:-round(shift*unit*16)})
        builder.calc(press,"feature "+axis,"feature "+axis,absolute=True)
    g.compare(press,"feature x",round(87.5*unit*16)+1,hit+" tapped x",2)
    g.compare(hit+" tapped x","feature y",round(87.5*unit*16)+1,hit,2)
    g.assign(hit,"pointer consumed",1)
    g.assign(hit,"rope settling",0)
    g.assign(hit,slot+" delay",4)
    g.assign(hit,slot+" tracking",1)
    for axis in "xy":
        builder.calc(hit,slot+" last "+axis,"mouse "+axis,factor=16)
        builder.calc(hit,slot+" last "+axis,slot+" last "+axis,1,"sample residual "+axis)
    g.assign("game/release",slot+" tracking",0)
    delay=hit+" countdown"
    g.compare("game/contacts",slot+" delay",0,delay,1)
    g.compare(delay,slot+" tracking",1,hit+" check drag")
    for axis in "xy":
        builder.calc(hit+" check drag","jet sample "+axis,"mouse "+axis,factor=16)
        builder.calc(hit+" check drag","jet sample "+axis,"jet sample "+axis,1,"cursor/residual "+axis)
        builder.calc(hit+" check drag","jet drag "+axis,"jet sample "+axis,2,slot+" last "+axis)
        builder.calc(hit+" check drag",slot+" last "+axis,"jet sample "+axis)
        builder.calc(hit+" check drag","jet drag "+axis,"jet drag "+axis,3,"jet drag "+axis)
    builder.calc(hit+" check drag","jet drag squared","jet drag x",1,"jet drag y")
    g.compare(hit+" check drag","jet drag squared",int((10*unit*16)**2),hit+" cancel",1)
    g.assign(hit+" cancel",slot+" delay",0)
    g.compare(delay,slot+" delay",0,delay+" tick",1)
    g.trigger(delay+" tick",1817,{80:g.item(slot+" delay"),77:-1})
    fire=hit+" fire"
    g.compare(delay+" tick",slot+" delay",0,fire)
    g.assign(fire,slot+" age",0)
    for i in range(4):
        g.toggle(fire,slot+f" frame {i}",i==1)
    g.compare("game/contacts",slot+" present",1,tick+" available")
    g.compare(tick+" available",slot+" age",12,tick,2)
    g.trigger(tick,1817,{80:g.item(slot+" age"),77:1})
    for age,old,new in ((4,1,2),(6,2,3),(10,3,0)):
        event=tick+f" {age}"
        g.compare(tick,slot+" age",age,event)
        g.toggle(event,slot+f" frame {old}",False)
        g.toggle(event,slot+f" frame {new}",True)
    for axis in "xy":
        builder.calc(fire,"jet origin",slot+axis,factor=16)
        builder.calc(fire,"jet origin","jet origin",1,slot+axis+" residual")
        builder.calc(fire,"feature "+axis,axis,2,"jet origin")
    for perpendicular,label in ((False,"depth"),(True,"width")):
        dot(builder,fire,label,"feature x","feature y",slot+" direction x",slot+" direction y",perpendicular)
    builder.calc(fire,"width","width",absolute=True)
    builder.calc(fire,"jet gap x","feature x")
    g.trigger(fire,1817,{80:g.item("jet gap x"),77:round(2*unit*16)})
    builder.calc(fire,"jet gap x","jet gap x",absolute=True)
    builder.calc(fire,"jet gap y","feature y",absolute=True)
    g.compare(fire,"jet gap x",round((624+56)*unit*16)+1,hit+" field x",2)
    g.compare(hit+" field x","jet gap y",round((624+52)*unit*16)+1,hit+" field",2)
    g.compare(hit+" field","depth",0,hit+" front",1)
    g.compare(hit+" front","depth",round((624+87.5)*unit*16),hit+" range",2)
    blow=hit+" blow"
    g.compare(hit+" range","width",round(175*unit*16),blow,2)
    jet=equations(g,blow)
    v=jet.value
    for axis in "xy":
        v("jet offset","world candy "+axis,slot+" jet origin "+axis,2)
        v("jet projection "+axis,"jet offset",slot+" jet direction "+axis,3)
    v("jet depth","jet projection x","jet projection y")
    jet.const("jet length",624)
    v("jet force","jet length","jet depth",2,factor=2*stepseconds)
    for axis in "xy":
        v("jet component","jet force",slot+" jet direction "+axis,3)
        v("world candy "+axis,"jet component",mode=1)
        display(v,axis,"world candy "+axis,"chain candy "+axis)
        v(axis,"chain candy "+axis,target=1)
        v("chain published "+axis,axis,source=1,target=1)


#//////////////////////////////////////////////////////////////////////#


def rail(builder,entry,x,y,n,rank,init,clear,width,height):
    g=builder.g
    if rank==0:
        g.compare(init,"rail/desktop",1,"rail/enable press strips")
        g.toggle(clear,"rail/press strips",False)
    axis="y" if entry.get("moveVertical")=="true" else "x"
    sign=1 if axis=="x" else -1
    extent=round(float(entry.get("moveLength"))*scale)
    offset=round(float(entry.get("moveOffset",0))*scale)
    start=(x if axis=="x" else y)-sign*offset
    end=start+sign*extent
    mid=(start+end)/2
    slot=f"grab{n}"
    g.assign(init,slot+" rail",1)
    g.assign(clear,slot+" rail",0)
    name=f"rail/{n} {axis}"
    track=f"rail/track {rank} {axis}"
    if track not in g.groups:
        g.toggle("boot/start",track,False)
        g.move("boot/start",track,parking,0)
    tile=builder.demo.catalog["obj_hook#8"]["width"]*unit
    for frame,pos in ((6,-extent/2),(7,extent/2),(8,0)):
        piece=f"{track} {frame}"
        if piece not in g.groups:
            presentation.quad(builder,"obj_hook",frame,(track,piece),roundlayers.support,
                              scale=unit,angle=0 if sign==1 else 90,restore=False)
            g.toggle("boot/start",piece,False)
        dx,dy=(pos,0) if sign==1 else (0,-pos)
        if frame==8:
            factor=extent/tile
            for node,amount in ((init,factor),(clear,1/factor)):
                sx,sy=(amount,1) if sign==1 else (1,amount)
                g.trigger(node,2067,{51:g.group(piece),71:pivot(builder,track),150:sx,151:sy,10:0})
        else:
            g.move(init,piece,dx,dy)
            g.move(clear,piece,-dx,-dy)
        g.toggle(init,piece,True)
        g.toggle(clear,piece,False)
    tx,ty=(mid,y) if axis=="x" else (x,mid)
    layout(g,init,clear,track,"rail location",tx,ty)
    for frame,suffix in ((10,"rest"),(9,"held")):
        art=name+" "+suffix
        if art not in g.groups:
            draw(builder,"obj_hook",frame,art,("game/"+slot,),angle=0 if sign==1 else 90,z=roundlayers.hookback+2)
            g.toggle("boot/start",art,False)
        g.toggle(init,art,suffix=="rest")
        g.toggle(clear,art,False)
    test,press,drag=(name+" "+s for s in ("test","press","drag"))
    channel(g,"expansion/press",name,init,clear,test)
    pin = (float(entry.get("x"))-width/2 if axis=="x" else height/2-float(entry.get("y")))*scale
    low = pin-sign*float(entry.get("moveOffset",0))*scale
    high = low+sign*float(entry.get("moveLength"))*scale
    g.assign(init,name+" min",round(min(low,high)*16))
    g.assign(init,name+" max",round(max(low,high)*16))
    g.assign(init,name+" origin",x if axis=="x" else y)
    g.assign(clear,name+" displacement",0)
    g.spawn(clear,name+" apply")
    if test in g.pending:
        return
    for coordinate in "xy":
        delta="rail hit "+coordinate
        builder.calc(test,delta,"pointer"+coordinate,factor=16)
        builder.calc(test,delta,delta,1,"sample residual "+coordinate)
        builder.calc(test,delta,delta,2,slot+coordinate+"fixed",factor=1 if coordinate=="x" else -1)
    radius=math.ceil(65*unit*16)
    g.compare(test,"rail hit x",-radius,press+" left",1)
    g.compare(press+" left","rail hit x",radius,press+" right",2)
    g.compare(press+" right","rail hit y",-radius,press+" top",1)
    g.compare(press+" top","rail hit y",radius,press,2)
    for node,held in ((press,True),(name+" release",False)):
        g.toggle(node,name+" rest",not held)
        g.toggle(node,name+" held",held)
        g.assign(node,name+" dragging",int(held))
    g.compare("game/release",name+" dragging",1,name+" release")
    g.assign("game/initialize",name+" dragging",0)
    g.assign(press,"pointer consumed",1)
    g.assign(press,"game/drag",0)
    g.assign(press,"rope settling",0)
    sample=drag+" sample"
    g.compare("game/before physics",name+" dragging",1,sample)
    for coordinate in "xy":
        for event,residual in ((press,"sample residual "),(sample,"cursor/residual ")):
            builder.calc(event,"rail mouse "+coordinate,"mouse "+coordinate,factor=16)
            builder.calc(event,"rail mouse "+coordinate,"rail mouse "+coordinate,1,residual+coordinate)
        builder.calc(press,name+" pointer "+coordinate,"rail mouse "+coordinate)
        builder.calc(sample,"rail moved "+coordinate,"rail mouse "+coordinate,2,name+" pointer "+coordinate,absolute=True)
        builder.calc(sample,name+" pointer "+coordinate,"rail mouse "+coordinate)
    builder.calc(sample,"rail moved","rail moved x",1,"rail moved y")
    g.compare(press,"rail/press edge",2,drag)
    g.compare(sample,"rail moved",0,drag,1)
    builder.calc(drag,"rail position","mouse "+axis,2,"game/mouse origin "+axis)
    if axis=="y":
        builder.calc(drag,"rail position","rail position",2,"viewport/offset")
    builder.calc(drag,"rail position","rail position",factor=16)
    builder.calc(drag,"rail position","rail position",1,"cursor/residual "+axis)
    for tag,mode in (("min",2),("max",1)):
        builder.calc(drag,"rail bound","rail position",2,name+" "+tag)
        g.compare(drag,"rail bound",0,drag+" "+tag,mode)
        builder.calc(drag+" "+tag,"rail position",name+" "+tag)
    from .chain import equations, world
    v=equations(g,drag).value
    v("rail world position","rail position","chain unit",4,source=1)
    v("rail world position","chain origin "+axis,mode=1)
    v(world(n,0)+axis,"rail world position")
    builder.calc(drag,f"chain pin {n} {axis}","rail position")
    builder.calc(drag,slot+axis+"fixed","rail position")
    builder.calc(drag,slot+axis,"rail position",factor=16,divide=True)
    builder.calc(drag,name+" displacement",slot+axis,2,name+" origin")
    g.assign(drag,slot+"taut ticks",0)
    g.spawn(drag,name+" apply")
    previous=name+" previous"
    apply=name+" apply"
    builder.calc(apply,"rail change",name+" displacement",2,previous)
    builder.calc(apply,previous,name+" displacement")
    motion="rail/slide "+axis
    remap=[]
    templates=("game/grab{}","rope/head root {}",*(f"rope/pin {{}}.{part}" for part in ropes.amounts(16) if part!=ropes.steps))
    if n:
        for template in templates:
            remap.extend((g.group(template.format(0)),g.group(template.format(n))))
    fields={51:g.group(motion),63:0}
    if remap:
        fields[442]=".".join(map(str,remap))
    g.trigger(apply,1268,fields)
    if motion in g.pending:
        return
    for polarity in (1,-1):
        for bit in reversed(range(10)):
            amount=polarity*(1<<bit)
            change=motion+f" {amount}"
            g.compare(motion,"rail change",amount-polarity,change,1 if polarity==1 else 2)
            g.trigger(change,1817,{80:g.item("rail change"),77:-amount})
            dx,dy=(amount,0) if axis=="x" else (0,amount)
            g.move(change,"game/grab0",dx,dy)
            g.move(change,"rope/head root 0",dx,dy)
            for part in ropes.amounts(16):
                if part!=ropes.steps:
                    g.move(change,f"rope/pin 0.{part}",ropes.contribution(dx,part),ropes.contribution(dy,part))


#//////////////////////////////////////////////////////////////////////#


def pose(builder,index,entry,group,slot,x,y,angle,init,clear,update):
    g=builder.g
    update(init,angle)
    speed=float(entry.get("rotateSpeed",0))
    if not speed:
        return
    center=pivot(builder,group)
    count=36
    ticks=max(count,round(360/abs(speed)/stepseconds))
    cycle=f"movement/{index} turn {slot}"
    turn=math.copysign(360/count,speed)
    g.assign(init,cycle,0)
    g.compare("features/move","game/layout",index,cycle)
    g.trigger(cycle,1817,{80:g.item(cycle),77:1})
    g.assign(init,cycle+" pose",0)
    for i in range(1,count+1):
        step=cycle+f" {i}"
        g.compare(cycle,cycle,round(i*ticks/count),step)
        g.assign(step,cycle+" pose",i%count)
        g.trigger(step,1346,{51:g.group(group),71:center,68:turn,10:0})
        update(step,angle+turn*i)
    g.assign(step,cycle,0)
    for bit in reversed(range(count.bit_length())):
        undo=cycle+f" undo {bit}"
        amount=1<<bit
        g.compare(clear,cycle+" pose",amount-1,undo,1)
        g.trigger(undo,1817,{80:g.item(cycle+" pose"),77:-amount})
        g.trigger(undo,1346,{51:g.group(group),71:center,68:-turn*amount,10:0})


def hat(builder,index,entry,x,y,n,mate,rank,init,clear):
    from .chain import capacities, display, equations, f32
    from .gameplay import mapdoc
    g=builder.g
    slot=f"hat{n}"
    other=f"hat{mate}"
    angle=int(entry.get("angle"))+90
    band=int(entry.get("group"))
    group=f"hats/art {band} {rank}"
    ink=group+" ink"
    if group not in g.groups:
        presentation.quad(builder,"obj_hat",band,(group,ink),roundlayers.support,scale=unit*.7,restore=False)
        hatsize=unit*.7
        ref=presentation.atlas("obj_hat")[band]
        base=builder.demo.catalog[f"obj_hat#{band}"]
        for frame in (2,3,4):
            mark=group+f" flash {frame}"
            offset=presentation.atlas("obj_hat")[frame]
            art=builder.demo.catalog[f"obj_hat#{frame}"]
            dx=(offset[0]-ref[0]+(art["width"]-base["width"])/2)*hatsize
            dy=(161-offset[1]+ref[1]+(base["height"]-art["height"])/2)*hatsize
            presentation.quad(builder,"obj_hat",frame,(group,ink,mark),roundlayers.pickupeffect,
                              x=presentation.center[0]+dx,y=presentation.center[1]+dy,scale=hatsize,restore=False)
            g.toggle("boot/start",mark,False)
        g.toggle("boot/start",group,False)
        g.move("boot/start",group,parking,0)
    layout(g,init,clear,group,slot,x,y)
    rotate(builder,init,group,angle)
    dx,dy=8*math.sin(math.radians(angle)),-8*math.cos(math.radians(angle))
    g.move(init,ink,dx,dy)
    size=mapdoc(index).find("./layer/map")
    setup=equations(g,init)
    for axis,anchor,origin in (("x",x,1280+3*(float(entry.get("x"))-int(size.get("width"))/2)),
                               ("y",y,-3*float(entry.get("y")))):
        g.assign(init,slot+" anchor "+axis,anchor)
        setup.const(slot+" origin "+axis,origin)
    def update(node,a):
        theta=f32(f32(a*f32(math.pi))/180)
        sample=int(f32(f32(theta*1024)/f32(math.tau)))%1024
        theta=f32(f32(sample*2*f32(math.pi))/1024)
        normal=(f32(math.sin(theta)),f32(math.cos(theta)))
        for axis,component in zip("xy",normal):
            equations(g,node).const(slot+" exit "+axis,component)
        dx,dy=(round(component*1024) for component in normal)
        g.assign(node,slot+" normal x",dx)
        g.assign(node,slot+" normal y",dy)
        normal=(dx/1024,dy/1024)
        tangent=(-normal[1],normal[0])
        fixed=unit*16
        for axis,t,v in zip("xy",tangent,normal):
            g.assign(node,slot+" bound "+axis,round((20+70*abs(t))*fixed))
            for edge,depth in enumerate((0,15)):
                g.assign(node,slot+f" line {edge} "+axis,round((20*t-depth*v)*fixed))
        g.assign(node,slot+" normal bound",round(20*sum(map(abs,normal))*fixed))
    pose(builder,index,entry,group,slot,x,y,angle,init,clear,update)
    g.move(clear,ink,-dx,-dy)
    rotate(builder,clear,group,-angle)
    builder.path(index,slot,group,entry,x,y,scale,init,clear)
    artid=band*2+rank
    test=f"hats/check {n}"
    read=test+" mouth"
    g.assign(init,slot+" look",artid)
    g.assign(init,slot+" cooldown",0)
    g.assign(init,slot+" phase",0)
    for frame in (2,3,4):
        g.toggle(clear,group+f" flash {frame}",False)
    for stage in (0,2,3,4):
        event=group+f" show {stage}"
        if event not in g.pending:
            for frame in (2,3,4):
                g.toggle(event,group+f" flash {frame}",frame==stage)
        route=slot+f" show {stage}"
        if not any(fields.get(51)==g.group(event) for _,fields in g.pending.get(route,())):
            g.compare(route,slot+" look",artid,event)
    channel(g,"hats/ready",slot,init,clear,test)
    hit=test+" enter "+str(mate)
    g.assign(init,slot+" pair",mate)
    if hit not in g.groups:
        g.compare(test+" inside",slot+" pair",mate,hit)
        g.assign(hit,"hats/transit",7)
        g.assign(hit,"hats/destination",mate)
        g.assign(hit,other+" cooldown",50)
        g.spawn(hit,slot+" flash")
        g.toggle(hit,"game/candy",False)
        v=equations(g,hit).value
        for axis in "xy":
            v("hat incident","chain candy step "+axis,"hat inverse step",3)
            v("hat square "+axis,"hat incident","hat incident",3)
            v("hat abs "+axis,"hat incident",absolute=True)
        v("hat norm squared","hat square x","hat square y")
        v("hat speed","hat abs x","hat abs y")
        for _ in range(4):
            v("hat quotient","hat norm squared","hat speed",4)
            v("hat speed","hat speed","hat quotient",factor=.5)
        v("hat exit speed","hat speed",factor=.9)
        v("hat exit speed","hat exit speed",factor=1.4)
        g.assign(hit,"rope settling",0)
        g.toggle(hit,"game/floating bubble",False)
        for k,capacity in enumerate(capacities()):
            release=f"hats/release {k}"
            g.compare(hit,f"grab{k}state",1,release)
            if release not in g.pending:
                g.assign(release,f"cut link {k}",capacity+1)
                g.compare(release,"game/one",1,f"cut/release {k}")
    if test in g.pending:
        return
    exit=f"hats/exit {n}"
    g.compare("hats/emerge","hats/destination",n,exit)
    v=equations(g,exit).value
    for axis in "xy":
        pos="world candy "+axis
        prev="world candy last"+axis
        v("hat movement",slot+axis,slot+" anchor "+axis,2,source=1,other=1,factor=4.5)
        v(pos,slot+" origin "+axis,"hat movement")
        v("hat offset",slot+" exit "+axis,factor=16)
        v(pos,"hat offset",mode=1)
        v("hat exit component","hat exit speed",slot+" exit "+axis,3)
        v("hat exit component","hat exit component",factor=60,divide=True)
        v(prev,pos,"hat exit component",2)
        for key,value in ((axis,pos),("last"+axis,prev)):
            display(v,axis,value,"chain candy "+key)
            v(key,"chain candy "+key,target=1)
            v("chain published "+key,key,source=1,target=1)
    g.compare(exit,"game/float",1,"hats/restore bubble")
    if "hats/restore bubble" not in g.pending:
        g.toggle("hats/restore bubble","game/floating bubble",True)
    g.spawn(exit,slot+" flash")
    g.toggle(exit,"game/candy",True)
    #//////////////////////////////////////////////////////////////////////#
    clock=slot+" clock"
    g.compare("hats/tick",slot+" present",1,clock)
    g.compare(clock,slot+" cooldown",0,slot+" cool",1)
    g.trigger(slot+" cool",1817,{80:g.item(slot+" cooldown"),77:-1})
    g.assign(slot+" flash",slot+" phase",1)
    g.spawn(slot+" flash",slot+" show 2")
    g.compare(clock,slot+" phase",0,slot+" animation",1)
    g.trigger(slot+" animation",1817,{80:g.item(slot+" phase"),77:1})
    for phase,frame in ((3,3),(4,4),(7,0)):
        g.compare(slot+" animation",slot+" phase",phase,slot+f" show {frame}")
    g.assign(slot+" show 0",slot+" phase",0)
    g.compare(test,slot+" cooldown",0,test+" available")
    g.compare(test+" available","hats/transit",0,read)
    for axis in "xy":
        builder.calc(read,"hat velocity "+axis,axis,2,"last"+axis)
        builder.calc(read,"feature origin",slot+axis,factor=16)
        builder.calc(read,"feature origin","feature origin",1,slot+axis+" residual")
        builder.calc(read,"feature "+axis,axis,2,"feature origin")
    dx,dy=slot+" normal x",slot+" normal y"
    dot(builder,read,"hat inward","hat velocity x","hat velocity y",dx,dy)
    eligible=test+" facing"
    g.compare(read,"hat inward",1,eligible,2)
    dot(builder,eligible,"hat depth","feature x","feature y",dx,dy)
    for edge,depth in enumerate((0,15)):
        line=test+f" line {edge}"
        builder.calc(eligible,"hat line distance","hat depth")
        if depth:
            g.trigger(eligible,1817,{80:g.item("hat line distance"),77:round(depth*16*unit)})
        builder.calc(eligible,"hat line distance","hat line distance",absolute=True)
        builder.calc(eligible,"hat gap","hat line distance",2,slot+" normal bound")
        g.compare(eligible,"hat gap",1,line,2)
        for axis in "xy":
            builder.calc(line,"hat gap "+axis,"feature "+axis,2,slot+f" line {edge} "+axis,absolute=True)
            builder.calc(line,"hat gap "+axis,"hat gap "+axis,2,slot+" bound "+axis)
        g.compare(line,"hat gap x",1,line+" column",2)
        g.compare(line+" column","hat gap y",1,test+" crossing",2)
    g.compare(test+" crossing","hats/transit",0,test+" inside")


def electro(builder,index,entry,x,y,n,init,clear):
    g=builder.g
    slot=f"electrode{n}"
    angle=int(entry.get("angle",0))
    group=f"electro/art {n}"
    if group not in g.groups:
        for frame in range(5):
            draw(builder,"obj_electrodes",frame,group,(slot+f" frame {frame}",))
        g.toggle("boot/start",group,False)
        g.move("boot/start",group,parking,0)
    layout(g,init,clear,group,slot,x,y)
    rotate(builder,init,group,angle)
    rotate(builder,clear,group,-angle)
    on=math.ceil(float(entry.get("onTime"))/stepseconds)
    off=math.ceil(float(entry.get("offTime"))/stepseconds)
    g.assign(init,slot+" on",max(1,on))
    g.assign(init,slot+" off",max(1,off))
    g.assign(init,slot+" clock",max(1,off+math.ceil(float(entry.get("initialDelay"))/stepseconds)))
    roundcontacts.spikegeometry(g,init,slot,5,angle,scale,16)
    builder.path(index,slot,group,entry,x,y,scale,init,clear)
    g.assign(init,slot+"active",0)
    g.assign(clear,slot+"active",0)
    for frame in range(5):
        g.toggle(init,slot+f" frame {frame}",frame==0)
    tick=f"electro/tick {n}"
    channel(g,"expansion/motion",slot,init,clear,tick)
    if tick in g.pending:
        return
    roundcontacts.spikes(builder,slot,16)
    g.trigger(tick,1817,{80:g.item(slot+" clock"),77:-1})
    g.compare(tick,slot+" clock",0,tick+" switch")
    builder.calc(tick+" switch","electro was on",slot+"active")
    for state in (0,1):
        node=tick+f" state {state}"
        g.compare(tick+" switch","electro was on",1-state,node)
        g.assign(node,slot+"active",state)
        builder.calc(node,slot+" clock",slot+(" on" if state else " off"))
        for frame in range(5):
            g.toggle(node,slot+f" frame {frame}",frame==state)
        g.assign(node,slot+" phase",0)
    animate=tick+" animate"
    g.compare(tick,slot+"active",1,animate)
    g.trigger(animate,1817,{80:g.item(slot+" phase"),77:1})
    for frame in range(1,5):
        jump=animate+f" {frame}"
        g.compare(animate,slot+" phase",frame*2,jump)
        g.toggle(jump,slot+f" frame {frame}",False)
        g.toggle(jump,slot+f" frame {frame%4+1}",True)
    g.assign(jump,slot+" phase",0)


def displace(g,node,group,axis):
    event="features/displace "+axis
    destination=g.group("features/move target")
    if event not in g.pending:
        for sign in (-1,1):
            for bit in reversed(range(11)):
                amount=sign*(1<<bit)
                step=event+f" {amount}"
                g.compare(event,"feature delta",amount-sign,step,1 if sign>0 else 2)
                g.trigger(step,1817,{80:g.item("feature delta"),77:-amount})
                g.trigger(step,901,{51:destination,28:amount if axis=="x" else 0,
                                    29:amount if axis=="y" else 0,10:0})
    g.trigger(node,1268,{51:g.group(event),63:0,442:f"{destination}.{g.group(group)}"})


def spider(builder,entry,n,init,clear):
    g=builder.g
    root=f"grab{n}"
    name=f"spider/{n}"
    tick=name+" tick"
    group=name+" artwork"
    if group not in g.groups:
        for i in (0,1):
            draw(builder,"obj_spider",(0,7)[i],group,("game/"+root,name+f" pose {i}"),z=roundlayers.firstrope+2*n+1)
        g.toggle("boot/start",group,False)
    g.toggle(init,group,True)
    g.toggle(clear,group,False)
    g.toggle(init,name+" pose 0",True)
    g.toggle(init,name+" pose 1",False)
    g.assign(init,name+" age",-44)
    from .chain import dimensions
    segments=(dimensions(entry)[0]+1)*4
    g.assign(init,name+" duration",math.ceil(segments*70/117/stepseconds))
    g.assign(init,name+" attached",1)
    g.assign(clear,name+" attached",0)
    reset=name+" rewind"
    g.spawn(clear,reset)
    if tick in g.pending:
        return
    g.compare("game/contacts",name+" attached",1,name+" armed")
    g.compare(name+" armed",root+"state",1,tick)
    g.trigger(tick,1817,{80:g.item(name+" age"),77:1})
    g.compare(tick,name+" age",0,name+" wake")
    g.toggle(name+" wake",name+" pose 0",False)
    g.toggle(name+" wake",name+" pose 1",True)
    walk=name+" walk"
    g.compare(tick,name+" age",-1,walk,1)
    builder.calc(walk,"spider remaining",name+" duration",2,name+" age")
    g.compare(walk,"spider remaining",1,"game/lost",2)
    for axis in "xy":
        last=name+" last "+axis
        builder.calc(walk,"spider span","pos"+axis,2,root+axis)
        builder.calc(walk,"spider span","spider span",3,name+" age")
        builder.calc(walk,"spider offset","spider span",4,name+" duration")
        builder.calc(walk,"feature delta","spider offset",2,last)
        builder.calc(walk,last,"spider offset")
        displace(g,walk,group,axis)
        builder.calc(reset,"feature delta",last,factor=-1)
        displace(g,reset,group,axis)
        g.assign(reset,last,0)
    cut=f"cut/release {n}"
    g.assign(cut,name+" attached",0)
    g.toggle(cut,group,False)


#//////////////////////////////////////////////////////////////////////#


def features(builder):
    from . import railedge, startimer
    from .chain import equations, f32
    from .gameplay import mapdoc, readmap
    g=builder.g
    railedge.build(g)
    g.spawn("game/before physics","features/move")
    for _ in range(2):
        g.spawn("game/outcome motion","features/move")
    g.compare("features/move","game/layout",25,"expansion/motion",1)
    g.assign("game/prepare","hats/transit",0)
    g.spawn("game/contacts","hats/ready")
    g.compare("game/before physics","hats/transit",0,"hats/count transit",1)
    g.trigger("hats/count transit",1817,{80:g.item("hats/transit"),77:-1})
    g.compare("hats/count transit","hats/transit",0,"chain/ropes",1)
    g.compare("hats/count transit","hats/transit",0,"hats/emerge")
    g.spawn("game/step","hats/tick")
    for box in range(2,5):
        room=f"expansion/box {box}"
        g.toggle("boot/start",room,False)
        g.move("boot/start",room,1536,0)
        presentation.backdrop(builder,box)
        presentation.quad(builder,"char_supports",box-1,("game/target",room),roundlayers.support)
        for index in range(25*box-24,25*box+1):
            init,clear=f"level data/load {index}",f"level data/clear {index}"
            g.move(init,room,-1536,0)
            g.move(clear,room,1536,0)
            g.toggle(init,room,True)
            g.toggle(clear,room,False)
            g.toggle(init,"expansion/cardboard",False)
            g.toggle(clear,"expansion/cardboard",True)
            _,parts=readmap(index)
            design=mapdoc(index).find("./layer/gameDesign")
            speed=float(design.get("ropePhysicsSpeed","1"))
            equations(g,init).const("hat inverse step",f32(1/f32(f32(.016)*f32(f32(1.4)*speed))))
            counts=Counter()
            hats=[e for e,_,_ in parts if e.tag=="sock"]
            for entry,x,y in parts:
                kind=entry.tag
                n=counts[kind]
                counts[kind]+=1
                if kind in ("sock","pump","electro"):
                    size=mapdoc(index).find("./layer/map")
                    slot={"sock":"hat","pump":"pump","electro":"electrode"}[kind]+str(n)
                    roundcontacts.subpixel(g,init,slot,entry,int(size.get("width")),int(size.get("height")),scale,16)
                if kind=="pump":
                    pump(builder,entry,x,y,n,init,clear,int(size.get("width")))
                if kind=="grab" and float(entry.get("moveLength",-1))>0:
                    size=mapdoc(index).find("./layer/map")
                    rail(builder,entry,x,y,n,counts["track"],init,clear,int(size.get("width")),int(size.get("height")))
                    counts["track"]+=1
                if kind=="grab" and entry.get("spider")=="true":
                    spider(builder,entry,n,init,clear)
                if kind=="sock":
                    mate,=(i for i,e in enumerate(hats) if i!=n and e.get("group")==entry.get("group"))
                    band=("hat",int(entry.get("group")))
                    hat(builder,index,entry,x,y,n,mate,counts[band],init,clear)
                    counts[band]+=1
                if kind=="electro":
                    electro(builder,index,entry,x,y,n,init,clear)
                if kind=="star" and float(entry.get("timeout",-1))>0:
                    slot=f"star{n}"
                    duration=math.ceil(float(entry.get("timeout"))/stepseconds)
                    g.assign(init,slot+" expires",duration)
                    startimer.load(g,n,init,clear,duration)
                    g.assign(clear,slot+" expires",0)
    for n in range(3):
        slot=f"star{n}"
        tick=f"star/expire {n}"
        g.compare("game/before physics",slot+" expires",0,tick,1)
        g.trigger(tick,1817,{80:g.item(slot+" expires"),77:-1})
        startimer.countdown(builder,n,tick)
        g.compare(tick,slot+" expires",0,tick+" hide")
        g.assign(tick+" hide",slot+"active",0)
        g.toggle(tick+" hide","game/"+slot,False)
