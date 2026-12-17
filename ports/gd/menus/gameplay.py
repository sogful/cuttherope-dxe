import math
from functools import cache
from pathlib import Path
import xml.etree.ElementTree as xml
from . import chain, presentation, ropes, roundcontacts, roundlayers, trails

root = Path(__file__).resolve().parents[3]
scene = "rainbow"
center = (284, 206)
precision = 16
segments = 8
unloadticks = 4
slots = {"grab": 7, "star": 3, "bubble": 28}
axes = ("x", "y")


def mapfile(index):
    box, number = divmod(index-1,25)
    return root / f"content/maps/{box+1}_{number+1}.xml"


@cache
def mapdoc(index):
    doc = xml.parse(mapfile(index))
    design = doc.find("./layer/gameDesign")
    for axis in axes:
        offset = float(design.get("mapOffset"+axis.upper(),0))/3
        if offset:
            for entry in doc.find("./layer[@name='Objects']"):
                if axis in entry.attrib:
                    entry.set(axis,str(float(entry.get(axis))+offset))
    return doc


@cache
def readmap(index):
    doc = mapdoc(index)
    size = doc.find("./layer/map")
    width, height = (int(size.get(key)) for key in ("width", "height"))
    scale = min(320 / min(height,480),569 / width)
    parts = []
    for entry in doc.find("./layer[@name='Objects']"):
        if entry.tag.startswith("tutorial"):
            continue
        x = round((float(entry.get("x")) - width / 2) * scale)
        y = round((height / 2 - float(entry.get("y"))) * scale)
        parts.append((entry, x, y))
    return scale, parts


#//////////////////////////////////////////////////////////////////////#


class roundbuilder:
    def __init__(self, demo):
        self.demo = demo
        self.g = demo.g
        self.tick = "game/integrate"
        self.g.assign("boot/start","game/one",1)
        self.g.assign("boot/start","game/bias",512)

    def calc(self,node,dest,a,op=1,b=None,factor=1,absolute=False,rounding=1,divide=False):
        self.g.trigger(node,3619,{
            80:self.g.item(a),476:1,95:self.g.item(b) if b else 0,477:int(b is not None),
            51:self.g.item(dest),478:1,480:0,481:op,482:4 if divide else 3,479:factor,578:int(absolute),485:rounding,
        })

    def sprite(self,key,x,y,w,h,groups=(),z=3,rotation=0):
        return self.demo.sprite(scene,key,x,y,w,h,tuple(self.g.group(group) for group in groups),z=z,rotation=rotation)

    def art(self):
        presentation.build(self,slots,segments,readmap)

    def map(self,index):
        g = self.g
        scale, parts = readmap(index)
        init,clear = f"level data/load {index}",f"level data/clear {index}"
        g.compare("game/initialize","level",index,init)
        g.compare("game/prepare","game/layout",index,clear)
        g.assign(init,"game/layout",index)
        g.assign(init,"cut next order",slots["grab"])
        settings = mapdoc(index).find("./layer")
        dimensions = settings.find("map")
        design = settings.find("gameDesign")
        speed = 1.4*float(design.get("ropePhysicsSpeed","1"))
        force = float(design.get("globalGravityY","784"))
        width,height = (int(dimensions.get(k)) for k in ("width","height"))
        roundcontacts.bounds(g,init,scale,precision,width,height)
        chain.budget(g,init,index)
        chain.level(self,init,clear,parts,width,height,scale,speed,force)
        chain.equations(g,init).const("cut source unit",3/(scale*precision))
        g.assign(init,"cut reach",round((60*scale/3)**2))
        counts = dict.fromkeys(slots,0)
        spikes = 0
        for entry,x,y in parts:
            kind = entry.tag
            if kind=="candy":
                dx,dy = float(entry.get("x"))-width/2,height/2-float(entry.get("y"))
                for axis,value in zip(axes,(dx,dy)):
                    fixed = round(value*scale*precision)
                    g.assign(init,axis,fixed)
                    g.assign(init,"last"+axis,fixed)
                continue
            if kind.startswith("spike"):
                slot = f"spike{spikes}"
                spikes += 1
                roundcontacts.subpixel(g,init,slot,entry,width,height,scale,precision)
                size = int(kind[-1])
                angle = int(entry.get("angle",0)) if entry.get("angle")!="-" else 0
                rotating = bool(float(entry.get("rotateSpeed",0)))
                variant = kind,angle%360,rotating
                rank = counts.get(variant,0)
                counts[variant] = rank+1
                group = f"game/spikes {size} {angle%360} {rank}"
                if rotating:
                    group += " rotating"
                if group not in g.groups:
                    marks = (group,group+" ink") if rotating else (group,)
                    presentation.quad(self,"obj_spikes",7+size,marks,roundlayers.spike,
                                      scale=scale/3,angle=angle)
                    g.toggle("boot/start",group,False)
                    g.move("boot/start",group,1536,0)
                g.move(init,group,x-1536,y)
                g.move(clear,group,1536-x,-y)
                g.toggle(init,group,True)
                g.toggle(clear,group,False)
                g.assign(init,slot+"active",1)
                g.assign(clear,slot+"active",0)
                for axis,value in zip(axes,(x,y)):
                    g.assign(init,slot+axis,value)
                if rotating:
                    from .roomfeatures import pose
                    pose(self,index,entry,group,slot,x,y,angle,init,clear,
                         lambda node,a:roundcontacts.spikegeometry(g,node,slot,size,a,scale,precision))
                else:
                    roundcontacts.spikegeometry(g,init,slot,size,angle,scale,precision)
                self.path(index,slot,group,entry,x,y,scale,init,clear)
                continue
            if kind in ("pump","sock","electro"):
                continue
            slot = kind
            if kind in slots:
                slot += str(counts[kind])
                counts[kind] += 1
            if kind=="target":
                roundcontacts.mouthbounds(g,init,entry,width,height,scale,precision)
            if kind in ("target","bubble","star"):
                roundcontacts.subpixel(g,init,slot,entry,width,height,scale,precision)
            group = "game/"+slot
            g.move(init,group,x,y)
            if not entry.get("path"):
                g.move(clear,group,-x,-y)
            g.toggle(init,group,True)
            g.toggle(clear,group,False)
            for axis,value in zip(axes,(x,y)):
                g.assign(init,slot+axis,value)
            if kind=="grab":
                n = counts[kind]-1
                attach = float(entry.get("radius",-1))
                length = float(entry.get("length")) if attach<0 else attach+14
                g.assign(init,slot+"state",1 if attach<0 else 2)
                g.assign(init,slot+" order",n)
                g.assign(clear,slot+"state",0)
                g.assign(init,slot+"radius",max(precision,round((length+35)*scale*precision)))
                links = chain.dimensions(entry)[0]+1
                g.assign(init,slot+"links",links)
                g.assign(init,slot+"capture",max(1,round(((max(attach,0)+14)*scale*precision)**2)))
                g.toggle(init,f"game/rope{n}",attach<0)
                g.toggle(clear,f"game/rope{n}",False)
                for axis,value in zip(axes,(float(entry.get("x"))-width/2,height/2-float(entry.get("y")))):
                    g.assign(init,slot+axis+"fixed",round(value*scale*precision))
                ropes.place(g,init,clear,n,x,y,(length+35)*scale)
            elif kind in ("bubble","star"):
                g.assign(init,slot+"active",1)
                g.assign(clear,slot+"active",0)
                self.path(index,slot,group,entry,x,y,scale,init,clear)
        for kind,maximum in slots.items():
            for n in range(counts[kind],maximum):
                g.toggle(init,f"game/{kind}{n}",False)
                if kind=="grab":
                    g.toggle(init,f"game/rope{n}",False)
        from . import livedata
        livedata.load(self,index,init,clear,width,height,scale)
        g.spawn(init,"game/ready",.025)

    def tutorial(self):
        from .tutorials import buildtutorials
        buildtutorials(self)

    def path(self,index,slot,group,entry,x,y,scale,init,clear):
        path = entry.get("path")
        if not path or path.rstrip(",")=="0,0":
            return
        speed = float(entry.get("moveSpeed"))*1.1
        if path.startswith("R"):
            radius = float(path[2:])
            frames = max(4,round(2*math.pi*radius/speed/.016))
            turn = math.tau/frames*(1 if path.startswith("RC") else -1)
            points = [(round(radius*scale*math.cos(i*turn)),-round(radius*scale*math.sin(i*turn))) for i in range(frames)]
        else:
            dx,dy = (float(number) for number in path.rstrip(",").split(","))
            distance = math.hypot(dx,dy)
            frames = max(1,round(distance / speed / .016))
            points = [(round(dx*scale*i/frames),-round(dy*scale*i/frames)) for i in range(frames+1)]
            points += points[-2:0:-1]
        prefix = f"movement/{index} {slot}"
        g = self.g
        g.assign(init,prefix,0)
        moving = [any(p[n] for p in points) for n in range(2)]
        for axis,offset,used in zip(axes,points[0],moving):
            if used:
                g.assign(init,prefix+" offset "+axis,offset)
        if any(points[0]):
            g.move(init,group,*points[0])
            for axis,offset in zip(axes,points[0]):
                if offset:
                    g.trigger(init,1817,{80:g.item(slot+axis),77:offset})
        g.compare("features/move","game/layout",index,prefix)
        g.trigger(prefix,1817,{80:g.item(prefix),77:1})
        movements = {}
        for i,point in enumerate(points):
            previous = points[i-1]
            dx,dy = point[0]-previous[0],point[1]-previous[1]
            if dx or dy:
                if (dx,dy) not in movements:
                    moved = f"{prefix} move {dx} {dy}"
                    movements[dx,dy] = moved
                    g.move(moved,group,dx,dy)
                    for axis,amount in zip(axes,(dx,dy)):
                        if amount:
                            g.trigger(moved,1817,{80:g.item(slot+axis),77:amount})
                            g.trigger(moved,1817,{80:g.item(prefix+" offset "+axis),77:amount})
                g.compare(prefix,prefix,len(points) if i==0 else i,movements[dx,dy])
        for axis,n,origin in (("x",0,x),("y",1,y)):
            if slot.startswith(("bubble","star")) and origin:
                g.move(clear,group,-origin if n==0 else 0,-origin if n==1 else 0)
            offsets = [p[n] for p in points]
            if not any(offsets):
                continue
            remainder = f"{prefix} rewind {axis}"
            self.calc(clear,remainder,prefix+" offset "+axis)
            for sign in (-1,1):
                limit = max(sign*v for v in offsets)
                for bit in reversed(range(max(0,limit).bit_length())):
                    amount = sign*(1<<bit)
                    move = f"{remainder} {amount}"
                    g.compare(clear,remainder,amount-sign,move,1 if sign>0 else 2)
                    g.trigger(move,1817,{80:g.item(remainder),77:-amount})
                    g.move(move,group,-amount if n==0 else 0,-amount if n==1 else 0)
        reset = prefix+" loop"
        g.compare(prefix,prefix,len(points),reset)
        g.assign(reset,prefix,0)

    def position(self,node,dest,axis,source,weight):
        last = dest+axis
        divisor = round(1/weight)
        if weight<1 and math.isclose(divisor*weight,1):
            self.calc(node,"draw pixel",source,factor=divisor,divide=True)
        else:
            self.calc(node,"draw pixel",source,factor=weight)
        self.calc(node,"draw change","draw pixel",2,last)
        self.calc(node,last,"draw pixel")
        self.calc(node,"draw bits","draw change",absolute=True)
        row = f"draw {axis}/{dest}"
        self.g.compare(node,"draw bits",0,row,1)
        if row in self.g.pending:
            return
        for bit in range(10):
            self.calc(row,"half","draw bits",factor=.5,rounding=2)
            self.calc(row,"even","half",factor=2)
            self.calc(row,"bit","draw bits",2,"even")
            branch = f"{row} bit {bit}"
            self.g.compare(row,"bit",1,branch)
            for sign,test in ((1,1),(-1,2)):
                end = branch+f" {sign}"
                self.g.compare(branch,"draw change",0,end,test)
                amount = sign*(1<<bit)
                self.g.move(end,dest,amount if axis=="x" else 0,amount if axis=="y" else 0)
            self.calc(row,"draw bits","half")

    def physics(self):
        g = self.g
        node = self.tick
        chain.build(self)
        ropes.followcandy(self,f"game/draw{segments}")
        for axis in axes:
            for draw in ("game/ready",node):
                self.position(draw,f"game/draw{segments}",axis,axis,1/precision)
                self.calc(draw,"pos"+axis,axis,factor=precision,divide=True)
        g.spawn(node,"game/contacts")
        chain.bubble(self)
        for axis in axes:
            self.calc("game/contacts","outside "+axis,axis,absolute=True)
            self.calc("game/contacts","outside "+axis,"outside "+axis,2,"kill "+axis)
            g.compare("game/contacts","outside "+axis,0,"game/lost",1)
        for kind,trigger,delay in (("lost","rainbow/restart",1),("popped","rainbow/restart",1.3),
                                   ("fed",self.demo.route(scene,"results"),125/60)):
            event = "game/"+kind
            g.compare(event,"game/active",1,event+" commit")
            g.assign(event+" commit","game/active",0)
            g.spawn(event+" commit",trigger,delay)
        for event in ("game/lost commit","game/popped commit"):
            g.assign(event,"game/failed",1)
        g.assign("game/prepare","game/failed",0)
        g.compare("game/while playing","game/failed",1,"game/outcome motion")
        g.toggle("game/popped commit","game/candy",False)
        g.toggle("game/popped commit","game/floating bubble",False)
        g.toggle("game/fed commit","game/candy",False)
        g.toggle("game/fed commit","game/floating bubble",False)
        g.assign("game/prepare","game/active",0)
        g.spawn("loading/open rainbow","game/prepare")
        g.spawn("game/prepare","game/initialize",.035)
        g.assign("game/initialize","stars",0)
        g.assign("game/initialize","game/float",0)
        g.assign("game/initialize","game/mouth",0)
        g.toggle("game/initialize","game/candy",True)
        g.toggle("game/initialize","game/floating bubble",False)
        for n in range(3):
            g.toggle("game/initialize",f"game/hudstar{n}",False)
        self.calc("game/ready","game/acceleration","game/gravity")
        g.assign("game/ready","game/active",1)
        g.assign("game/ready","game/drag",0)
        g.spawn("boot/start","game/clock",.15)
        g.spawn("game/clock","game/clock",.0333)
        g.compare("game/clock","animation/winning",1,"game/outcome motion")
        g.compare("game/clock","scene",8,"game/while playing")
        g.spawn("boot/start","game/physics clock",.15)
        g.spawn("game/physics clock","game/physics clock",1/60)
        g.compare("game/physics clock","scene",8,"game/physics playing")
        g.assign("game/initialize","game/frame",0)
        g.compare("game/physics playing","game/active",1,"game/frame start")
        self.calc("game/frame start","game/panning","viewport/intro running")
        g.compare("game/frame start","game/panning",1,"viewport/intro tick")
        g.compare("game/frame start","game/panning",0,"game/step")
        g.trigger("game/frame start",1817,{80:g.item("game/frame"),77:1})
        g.compare("game/while playing","game/active",1,"game/visual contacts")
        g.compare("game/step","game/one",1,"game/before physics")
        g.compare("game/step","hats/transit",0,node)

    def distance(self,node,slot):
        prefix = slot+" contact "
        for axis in axes:
            self.calc(node,prefix+axis,"pos"+axis,2,slot+axis)
            self.calc(node,prefix+"sq"+axis,prefix+axis,3,prefix+axis)
        self.calc(node,prefix+"squared",prefix+"sqx",1,prefix+"sqy")
        return prefix+"squared"

    def contacts(self):
        g = self.g
        g.assign("game/contacts","bubble taken this step",0)
        g.assign("game/contacts","star taken this step",0)
        for kind in ("star","bubble","grab"):
            for n in range(slots[kind]):
                slot = kind+str(n)
                event,hit = f"contact/{slot}",f"contact/take {slot}"
                state = slot+("state" if kind=="grab" else "active")
                if kind!="grab":
                    g.compare("game/contacts",state,1,event)
                if kind=="grab":
                    eq = chain.equations(g,event)
                    for axis in axes:
                        eq.value("grab gap","chain candy "+axis,slot+axis+"fixed",2,other=1)
                        eq.value("grab square "+axis,"grab gap","grab gap",3)
                    eq.value("grab distance","grab square x","grab square y")
                    eq.value("reach","grab distance",slot+"capture",2,other=1,target=1)
                    g.compare(event,"reach",1,hit,2)
                    g.assign(hit,state,1)
                    g.toggle(hit,f"game/rope{n}",True)
                elif kind=="star":
                    roundcontacts.relative(self,event,slot,precision)
                    roundcontacts.rectangle(self,event,"star",event+" near")
                    g.compare(event+" near","star taken this step",0,hit)
                    g.assign(hit,"star taken this step",1)
                    g.assign(hit,state,0)
                    g.toggle(hit,"game/"+slot,False)
                    g.trigger(hit,1817,{80:g.item("stars"),77:1})
                    g.spawn(hit,"game/paint stars",.01)
                else:
                    roundcontacts.bubble(self,event,slot,event+" near")
                    g.compare(event+" near","bubble taken this step",0,hit)
                    g.assign(hit,"bubble taken this step",1)
                    g.assign(hit,state,0)
                    g.assign(hit,"game/float",1)
                    self.calc(hit,"game/acceleration","game/buoyancy")
                    g.toggle(hit,f"animation/bubble {n}",False)
                    g.toggle(hit,"game/floating bubble",True)
        for n in range(3):
            g.compare("game/paint stars","stars",n,f"game/show star {n}",1)
            g.toggle(f"game/show star {n}",f"game/hudstar{n}",True)
        mouth = "contact/target"
        g.compare("game/contacts","game/active",1,mouth)
        distance = self.distance(mouth,"target")
        self.calc(mouth,"mouth distance",distance,2,"mouth reach squared")
        g.compare(mouth,"game/mouth",1,"game/hold mouth")
        g.trigger("game/hold mouth",1817,{80:g.item("mouth hold ticks"),77:1})
        g.compare("game/hold mouth","mouth hold ticks",30,"game/check mouth")
        g.assign("game/check mouth","mouth hold ticks",0)
        g.compare("game/check mouth","mouth distance",0,"game/close mouth",1)
        g.compare(mouth,"mouth distance",0,"game/open mouth",2)
        g.assign("game/open mouth now","mouth hold ticks",0)
        for pose,opened in (("open",1),("close",0)):
            change = "game/"+pose+" mouth"
            g.compare(change,"game/mouth",1-opened,change+" now")
            g.assign(change+" now","game/mouth",opened)
        roundcontacts.feed(self,mouth)
        for n in range(12):
            roundcontacts.spikes(self,f"spike{n}",precision)

    def input(self):
        g = self.g
        from .prototype import pointeroriginx, pointeroriginy
        for axis,value in zip(axes,(center[0]+pointeroriginx,center[1]+pointeroriginy)):
            g.assign("boot/start","game/mouse origin "+axis,round(value))
        release = g.group("cursor/mouse release")
        g.text(f"inf_inp:1 leftMouse 0 {release}",700,1495)
        g.compare("input/click","scene",8,"game/press gate")
        g.compare("game/press gate","game/active",1,"game/allow pointer")
        g.compare("game/allow pointer","viewport/input",1,"game/queue press")
        g.assign("game/queue press","game/press pending",1)
        g.compare("game/queue press","cursor/source",0,"cursor/read physical pointer")
        for axis in axes:
            self.calc("game/queue press","press world "+axis,"mouse "+axis,2,"game/mouse origin "+axis)
            if axis=="y":
                self.calc("game/queue press","press world y","press world y",2,"viewport/last offset")
            self.calc("game/queue press","press fixed "+axis,"press world "+axis,factor=precision)
            self.calc("game/queue press","press fixed "+axis,"press fixed "+axis,1,"cursor/residual "+axis)
        g.assign("game/initialize","game/press pending",0)
        g.compare("game/release","game/press pending",1,"game/queue short tap")
        g.assign("game/queue short tap","game/press pending",2)
        g.compare("game/before physics","game/press pending",1,"game/press")
        g.compare("game/before physics","game/press pending",2,"game/short tap")
        g.compare("game/short tap","game/one",1,"game/press")
        g.compare("game/short tap","game/one",1,"game/release")
        g.assign("game/press","game/press pending",0)
        g.compare("game/release","game/drag",1,"game/store release")
        for axis in axes:
            self.calc("game/store release","release "+axis,"mouse "+axis)
            self.calc("game/store release","release residual "+axis,"cursor/residual "+axis)
        g.assign("game/store release","game/drag",2)
        g.compare("game/before physics","game/drag",1,"game/sample live")
        g.compare("game/before physics","game/drag",2,"game/sample release")
        for node in ("game/sample live","game/sample release","game/press"):
            for axis in axes:
                source = "release " if node=="game/sample release" else "mouse "
                residual = "release residual " if node=="game/sample release" else "cursor/residual "
                self.calc(node,"sample residual "+axis,residual+axis)
                self.calc(node,"sample screen "+axis,source+axis,2,"game/mouse origin "+axis)
                self.calc(node,"pointer"+axis,"sample screen "+axis)
            self.calc(node,"pointery","pointery",2,"viewport/last offset")
        g.assign("game/sample release","game/drag",0)
        for node in ("game/sample live","game/sample release"):
            g.compare(node,"game/one",1,"game/sample")
        for axis in axes:
            self.calc("game/press","previous screen "+axis,"sample screen "+axis)
            self.calc("game/press","previous residual "+axis,"sample residual "+axis)
            self.calc("game/sample","previous"+axis,"previous screen "+axis)
        self.calc("game/sample","previousy","previousy",2,"viewport/last offset")
        g.assign("game/press","slice armed",0)
        g.assign("game/press","pointer consumed",0)
        g.assign("game/press","game/drag",1)
        g.assign("game/press","trail armed",1)
        g.compare("game/press","game/float",1,"game/test pop")
        for axis in axes:
            self.calc("game/test pop","pointer fixed "+axis,"pointer"+axis,factor=precision)
            self.calc("game/test pop","contact "+axis,"pointer fixed "+axis,2,axis)
        roundcontacts.rectangle(self,"game/test pop","pop","game/pop bubble")
        g.toggle("game/pop bubble","game/floating bubble",False)
        g.assign("game/pop bubble","pointer consumed",1)
        g.assign("game/pop bubble","game/drag",0)
        g.assign("game/pop bubble","game/float",0)
        g.compare("game/press","pointer consumed",0,"game/press objects")
        g.compare("game/press objects","game/layout",25,"expansion/press",1)
        self.calc("game/pop bubble","game/acceleration","game/gravity")
        g.assign("cut/test segment","cut slot",-1)
        g.assign("cut/test segment","cut best order",2*slots["grab"]+1)
        self.calc("game/tap","cut best","cut reach",factor=precision*precision)
        g.assign("game/tap","cut slot",-1)
        self.calc("game/sample","slice phase","slice armed")
        g.compare("game/sample","game/one",1,"cut/check drag")
        for axis in axes:
            self.calc("cut/check drag","slice delta "+axis,"sample screen "+axis,2,"previous screen "+axis,factor=precision)
            self.calc("cut/check drag","slice delta "+axis,"slice delta "+axis,1,"sample residual "+axis)
            self.calc("cut/check drag","slice delta "+axis,"slice delta "+axis,2,"previous residual "+axis)
            self.calc("cut/check drag","slice squared "+axis,"slice delta "+axis,3,"slice delta "+axis)
        self.calc("cut/check drag","slice squared","slice squared x",1,"slice squared y")
        g.compare("cut/check drag","slice phase",0,"cut/first movement")
        g.compare("cut/check drag","slice phase",1,"cut/continued movement")
        threshold = math.ceil((5*presentation.unit*precision)**2)
        g.compare("cut/first movement","slice squared",threshold-1,"cut/sample drag",1)
        g.compare("cut/continued movement","slice squared",0,"cut/sample drag",1)
        g.assign("cut/sample drag","slice armed",1)
        ropes.swipehistory(self)
        for n in range(slots["grab"]):
            ropes.cutting(self,n)
        for n in range(slots["grab"]):
            for node in ("game/tap","cut/test segment"):
                g.compare(node,"cut slot",n,f"cut/release {n}")
        trails.buildtrail(self)
        for axis in axes:
            self.calc("cut/sample drag","previous screen "+axis,"sample screen "+axis)
            self.calc("cut/sample drag","previous residual "+axis,"sample residual "+axis)
        g.compare("game/press","cut option",1,"game/tap enabled")
        g.compare("game/tap enabled","pointer consumed",0,"game/tap")


#//////////////////////////////////////////////////////////////////////#


def drawgameplay(demo):
    builder = roundbuilder(demo)
    builder.art()
    for index in range(1,101):
        builder.map(index)
    builder.physics()
    builder.contacts()
    builder.input()
    from . import roomfeatures
    roomfeatures.features(builder)
    builder.tutorial()
    from . import viewport
    viewport.build(builder)
    return builder
