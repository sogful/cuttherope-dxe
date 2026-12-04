import math
from collections import Counter

from . import presentation, ropes, roundcontacts, roundlayers


scale = 2/3
unit = scale/3
parking = 1536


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


def pump(builder,entry,x,y,n,init,clear):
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
    for axis,v in zip("xy",direction(angle)):
        g.assign(init,slot+" direction "+axis,v)
    tick,press,hit=(f"cushion/{n} "+s for s in ("tick","test","press"))
    g.assign(init,slot+" age",6)
    for i in range(4):
        g.toggle(init,slot+f" frame {i}",i==0)
    channel(g,"expansion/press",slot,init,clear,press)
    if press in g.pending:
        return
    within(builder,press,"pointer",slot,round(87.5*unit),hit)
    g.assign(hit,"pointer consumed",1)
    g.assign(hit,"rope settling",0)
    g.assign(hit,slot+" age",0)
    for i in range(4):
        g.toggle(hit,slot+f" frame {i}",i==1)
    g.compare("game/contacts",slot+" present",1,tick+" available")
    g.compare(tick+" available",slot+" age",6,tick,2)
    g.trigger(tick,1817,{80:g.item(slot+" age"),77:1})
    for age,old,new in ((2,1,2),(3,2,3),(5,3,0)):
        event=tick+f" {age}"
        g.compare(tick,slot+" age",age,event)
        g.toggle(event,slot+f" frame {old}",False)
        g.toggle(event,slot+f" frame {new}",True)
    for axis in "xy":
        builder.calc(hit,"feature "+axis,"pos"+axis,2,slot+axis)
    for perpendicular,label in ((False,"depth"),(True,"width")):
        dot(builder,hit,label,"feature x","feature y",slot+" direction x",slot+" direction y",perpendicular)
    builder.calc(hit,"width","width",absolute=True)
    length=round(624*unit)
    g.compare(hit,"depth",-1,hit+" front",1)
    g.compare(hit+" front","depth",length+1,hit+" range",2)
    blow=hit+" blow"
    g.compare(hit+" range","width",round(175*unit)+1,blow,2)
    g.assign(blow,"jet length",length)
    builder.calc(blow,"jet force","jet length",2,"depth",factor=2*.016*2*16)
    for axis in "xy":
        builder.calc(blow,"jet component","jet force",3,slot+" direction "+axis,factor=1024,divide=True)
        builder.calc(blow,"last"+axis,"last"+axis,2,"jet component")


#//////////////////////////////////////////////////////////////////////#


def rail(builder,entry,x,y,n,rank,init,clear):
    g=builder.g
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
    count=max(1,math.ceil(extent/tile))
    pieces=[(6,0,-extent/2),(7,0,extent/2)]
    pieces.extend((8,i,extent*((i+.5)/count-.5)) for i in range(count))
    for frame,i,pos in pieces:
        piece=f"{track} {frame}.{i}"
        if piece not in g.groups:
            presentation.quad(builder,"obj_hook",frame,(track,piece),roundlayers.support,
                              scale=unit,angle=0 if sign==1 else 90,restore=False)
            g.toggle("boot/start",piece,False)
        dx,dy=(pos,0) if sign==1 else (0,-pos)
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
    for tag,value in (("min",min(start,end)),("max",max(start,end)),("origin",x if axis=="x" else y)):
        g.assign(init,name+" "+tag,value)
    g.assign(clear,name+" displacement",0)
    g.spawn(clear,name+" apply")
    if test in g.pending:
        return
    within(builder,test,"pointer",slot,round(65*unit),press)
    for node,held in ((press,True),(name+" release",False)):
        g.toggle(node,name+" rest",not held)
        g.toggle(node,name+" held",held)
        g.assign(node,name+" dragging",int(held))
    g.compare("game/release",name+" dragging",1,name+" release")
    g.assign("game/initialize",name+" dragging",0)
    g.assign(press,"pointer consumed",1)
    g.assign(press,"game/drag",0)
    g.assign(press,"rope settling",0)
    g.compare("game/contacts",name+" dragging",1,drag)
    builder.calc(drag,"rail position","mouse "+axis,2,"game/mouse origin "+axis)
    if axis=="y":
        builder.calc(drag,"rail position","rail position",2,"viewport/offset")
    for tag,mode in (("min",2),("max",1)):
        builder.calc(drag,"rail bound","rail position",2,name+" "+tag)
        g.compare(drag,"rail bound",0,drag+" "+tag,mode)
        builder.calc(drag+" "+tag,"rail position",name+" "+tag)
    builder.calc(drag,slot+axis,"rail position")
    builder.calc(drag,slot+axis+"fixed","rail position",factor=16)
    builder.calc(drag,name+" displacement","rail position",2,name+" origin")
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
    ticks=max(count,round(360/abs(speed)*30))
    cycle=f"movement/{index} turn {slot}"
    turn=math.copysign(360/count,speed)
    g.assign(init,cycle,0)
    for node in ("game/contacts","game/outcome motion"):
        g.compare(node,"game/layout",index,cycle)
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
    g=builder.g
    slot=f"hat{n}"
    other=f"hat{mate}"
    angle=int(entry.get("angle"))+90
    band=int(entry.get("group"))
    group=f"hats/art {band} {rank}"
    ink=group+" ink"
    if group not in g.groups:
        presentation.quad(builder,"obj_hat",band,(group,ink),roundlayers.support,scale=unit*.7,restore=False)
        g.toggle("boot/start",group,False)
        g.move("boot/start",group,parking,0)
    layout(g,init,clear,group,slot,x,y)
    rotate(builder,init,group,angle)
    dx,dy=8*math.sin(math.radians(angle)),-8*math.cos(math.radians(angle))
    g.move(init,ink,dx,dy)
    def update(node,a):
        dx,dy=direction(a-90)
        g.assign(node,slot+" normal x",dx)
        g.assign(node,slot+" normal y",dy)
    pose(builder,index,entry,group,slot,x,y,angle,init,clear,update)
    g.move(clear,ink,-dx,-dy)
    rotate(builder,clear,group,-angle)
    builder.path(index,slot,group,entry,x,y,scale,init,clear)
    g.assign(init,"hats/cooldown",0)
    test=f"hats/check {n}"
    channel(g,"hats/ready",slot,init,clear,test)
    hit=test+" enter "+str(mate)
    g.assign(init,slot+" pair",mate)
    if hit not in g.groups:
        g.compare(test+" inside",slot+" pair",mate,hit)
        g.assign(hit,"hats/cooldown",24)
        for axis in "xy":
            v="hat velocity "+axis
            builder.calc(hit,"hat square "+axis,v,3,v)
            builder.calc(hit,"hat abs "+axis,v,absolute=True)
        builder.calc(hit,"hat norm squared","hat square x",1,"hat square y")
        builder.calc(hit,"hat speed","hat abs x",1,"hat abs y")
        g.compare(hit,"hat speed",0,hit+" stationary")
        g.assign(hit+" stationary","hat speed",1)
        for _ in range(4):
            builder.calc(hit,"hat quotient","hat norm squared",4,"hat speed")
            builder.calc(hit,"hat speed","hat speed",1,"hat quotient",.5)
        builder.calc(hit,"hat speed","hat speed",factor=1.26)
        for axis in "xy":
            builder.calc(hit,axis,other+axis,factor=16)
            builder.calc(hit,"exit offset",other+" normal "+axis,factor=16*16*unit/1024)
            builder.calc(hit,axis,axis,1,"exit offset")
            builder.calc(hit,"exit velocity","hat speed",3,other+" normal "+axis,factor=1024,divide=True)
            builder.calc(hit,"last"+axis,axis,2,"exit velocity")
        g.assign(hit,"rope settling",0)
        g.assign(hit,"game/float",0)
        builder.calc(hit,"game/acceleration","game/gravity")
        g.toggle(hit,"game/floating bubble",False)
        for k in range(7):
            g.compare(hit,f"grab{k}state",1,f"cut/release {k}")
    if test in g.pending:
        return
    for axis in "xy":
        builder.calc(test,"hat velocity "+axis,axis,2,"last"+axis)
        builder.calc(test,"feature "+axis,"pos"+axis,2,slot+axis)
    dx,dy=slot+" normal x",slot+" normal y"
    dot(builder,test,"hat inward","hat velocity x","hat velocity y",dx,dy)
    eligible=test+" facing"
    g.compare(test,"hat inward",1,eligible,2)
    for perpendicular,label in ((False,"depth"),(True,"width")):
        dot(builder,eligible,label,"feature x","feature y",dx,dy,perpendicular)
        builder.calc(eligible,label,label,absolute=True)
    g.compare(eligible,"depth",round(16*scale)+1,test+" close",2)
    g.compare(test+" close","width",round(38*scale)+1,test+" inside",2)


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
    on=round(float(entry.get("onTime"))*30)
    off=round(float(entry.get("offTime"))*30)
    g.assign(init,slot+" on",max(1,on))
    g.assign(init,slot+" off",max(1,off))
    g.assign(init,slot+" clock",max(1,off+round(float(entry.get("initialDelay"))*30)))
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
    g.assign(init,name+" age",-22)
    length=float(entry.get("length","0"))
    if float(entry.get("radius",-1))>=0:
        length=float(entry.get("radius"))+14
    g.assign(init,name+" duration",max(1,round((length+35)*3/117*30)))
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
    from .gameplay import readmap
    g=builder.g
    for node in ("game/contacts","game/outcome motion"):
        g.compare(node,"game/layout",25,"expansion/motion",1)
    g.compare("game/contacts","hats/cooldown",0,"hats/cool",1)
    g.trigger("hats/cool",1817,{80:g.item("hats/cooldown"),77:-1})
    g.compare("game/contacts","hats/cooldown",0,"hats/ready")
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
            counts=Counter()
            hats=[e for e,_,_ in parts if e.tag=="sock"]
            for entry,x,y in parts:
                kind=entry.tag
                n=counts[kind]
                counts[kind]+=1
                if kind=="pump":
                    pump(builder,entry,x,y,n,init,clear)
                if kind=="grab" and float(entry.get("moveLength",-1))>0:
                    rail(builder,entry,x,y,n,counts["track"],init,clear)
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
                    g.assign(init,slot+" expires",round(float(entry.get("timeout"))*30))
                    g.assign(clear,slot+" expires",0)
    for n in range(3):
        slot=f"star{n}"
        tick=f"star/expire {n}"
        g.compare("game/contacts",slot+" expires",0,tick,1)
        g.trigger(tick,1817,{80:g.item(slot+" expires"),77:-1})
        g.compare(tick,slot+" expires",0,tick+" hide")
        g.assign(tick+" hide",slot+"active",0)
        g.toggle(tick+" hide","game/"+slot,False)
