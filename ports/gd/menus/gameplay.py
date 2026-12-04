import math
from functools import cache
from pathlib import Path
import xml.etree.ElementTree as xml
from . import presentation, ropes, roundcontacts, roundlayers, settling, trails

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
    return xml.parse(mapfile(index))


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
        settings = mapdoc(index).find("./layer")
        dimensions = settings.find("map")
        design = settings.find("gameDesign")
        speed = 1.4*float(design.get("ropePhysicsSpeed","1"))
        force = float(design.get("globalGravityY","784"))
        gravity = force*(.016*speed)**2
        damping = 1-1/(14*speed)
        fixed = scale*precision*1024/3
        g.assign(init,"game/gravity",round(-4*gravity*fixed))
        g.assign(init,"game/buoyancy",round((.016*40-gravity*damping)*(1+damping)**2*fixed))
        g.assign(init,"gravity fraction",round(gravity*fixed))
        width,height = (int(dimensions.get(k)) for k in ("width","height"))
        roundcontacts.bounds(g,init,scale,precision,width,height)
        if index<=25:
            settling.level(g,index,init,parts,width,height,scale,precision,force,speed)
        else:
            g.assign(init,"rope settling",0)
            g.assign(init,"rope settling released",0)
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
                size = int(kind[-1])
                from .roomfeatures import rotate
                rank = counts.get(kind,0)
                counts[kind] = rank+1
                angle = int(entry.get("angle",0)) if entry.get("angle")!="-" else 0
                group = f"game/spikes {size} {rank}"
                if group not in g.groups:
                    presentation.quad(self,"obj_spikes",7+size,(group,),roundlayers.spike,
                                      scale=scale/3)
                    g.toggle("boot/start",group,False)
                    g.move("boot/start",group,1536,0)
                g.move(init,group,x-1536,y)
                g.move(clear,group,1536-x,-y)
                g.toggle(init,group,True)
                g.toggle(clear,group,False)
                rotate(self,init,group,angle)
                rotate(self,clear,group,-angle)
                g.assign(init,slot+"active",1)
                g.assign(clear,slot+"active",0)
                for axis,value in zip(axes,(x,y)):
                    g.assign(init,slot+axis,value)
                if entry.get("rotateSpeed"):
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
                g.assign(clear,slot+"state",0)
                g.assign(init,slot+"radius",max(precision,round((length+35)*scale*precision)))
                links = math.ceil(length*3/settling.restlength)+1
                spring,damping = settling.axialresponse(links)
                g.assign(init,slot+"links",links)
                g.assign(init,slot+"strain threshold",round((links+1)*7/6*scale*precision))
                g.assign(init,slot+"spring",round(spring*1024))
                g.assign(init,slot+"rate",round((damping-spring)*1024))
                g.assign(init,slot+"capture",max(1,round(((max(attach,0)+14)*scale)**2)))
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
            frames = max(4,round(2*math.pi*radius/speed*30))
            turn = math.tau/frames*(1 if path.startswith("RC") else -1)
            points = [(round(radius*scale*math.cos(i*turn)),-round(radius*scale*math.sin(i*turn))) for i in range(frames)]
        else:
            dx,dy = (float(number) for number in path.rstrip(",").split(","))
            distance = math.hypot(dx,dy)
            frames = max(1,round(distance / speed * 30))
            points = [(round(dx*scale*i/frames),-round(dy*scale*i/frames)) for i in range(frames+1)]
            points += points[-2:0:-1]
        prefix = f"movement/{index} {slot}"
        g = self.g
        g.assign(init,prefix,0)
        if any(points[0]):
            g.move(init,group,*points[0])
            for axis,offset in zip(axes,points[0]):
                if offset:
                    g.trigger(init,1817,{80:g.item(slot+axis),77:offset})
        g.compare("game/contacts","game/layout",index,prefix)
        g.compare("game/outcome motion","game/layout",index,prefix)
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
                g.compare(prefix,prefix,len(points) if i==0 else i,movements[dx,dy])
        for axis,n,origin in (("x",0,x),("y",1,y)):
            home = 0 if slot.startswith(("bubble","star")) else origin
            offsets = [origin+p[n]-home for p in points]
            if not any(offsets):
                continue
            remainder = f"{prefix} rewind {axis}"
            g.assign(clear,remainder,home)
            self.calc(clear,remainder,slot+axis,2,remainder)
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

    def drawaxis(self,dest,axis,weight):
        self.position(self.tick,dest,axis,axis,weight/precision)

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
        for axis in axes:
            self.calc(node,"velocity",axis,2,"last"+axis)
            self.g.compare(node,"game/float",1,"game/damp "+axis)
            damp = "game/damp "+axis
            carry = "float remainder "+axis
            self.calc(damp,"float scaled","velocity",factor=1024*(1-1/(14*1.4))**2)
            self.calc(damp,"float scaled","float scaled",1,carry)
            self.calc(damp,"velocity","float scaled",factor=1024,divide=True)
            self.calc(damp,"float whole","velocity",factor=1024)
            self.calc(damp,carry,"float scaled",2,"float whole")
            for reset in ("game/initialize","game/pop bubble"):
                g.assign(reset,carry,0)
            self.calc(node,"last"+axis,axis)
            self.calc(node,axis,axis,1,"velocity")
        self.calc(node,"gravity fraction","gravity fraction",1,"game/acceleration")
        self.calc(node,"gravity step","gravity fraction",factor=1024,divide=True)
        self.calc(node,"y","y",1,"gravity step")
        self.calc(node,"gravity whole","gravity step",factor=1024)
        self.calc(node,"gravity fraction","gravity fraction",2,"gravity whole")
        recoil = "rope solve/recoil"
        decay = "rope solve/recoil decay"
        g.assign("game/initialize","rope recoil ticks",0)
        g.assign(recoil,"rope recoil ticks",8)
        g.compare(node,"rope recoil ticks",0,decay,1)
        g.trigger(decay,1817,{80:g.item("rope recoil ticks"),77:-1})
        for n in range(slots["grab"]):
            slot = f"grab{n}"
            self.g.compare(node,slot+"state",1,f"rope solve/{n}")
            solve = f"rope solve/{n}"
            release = f"rope solve/release {n}"
            g.assign("game/initialize",slot+"releasing",0)
            g.assign("game/initialize",slot+"taut ticks",0)
            g.assign(f"cut/release {n}",slot+"releasing",1)
            g.compare(f"cut/release {n}",slot+"strained",1,recoil)
            g.compare(node,slot+"releasing",1,release)
            g.spawn(release,solve)
            g.compare(release,slot+"strained",1,f"rope/material switch {n}.0")
            g.assign(release,slot+"releasing",0)
            for axis in axes:
                self.calc(solve,"d"+axis,axis,2,slot+axis+"fixed")
                self.calc(solve,"s"+axis,"d"+axis,3,"d"+axis)
            self.calc(solve,"squared","sx",1,"sy")
            self.calc(solve,"length",slot+"radius")
            for _ in range(4):
                self.calc(solve,"ratio","squared",4,"length")
                self.calc(solve,"length","length",1,"ratio",.5)
            self.calc(solve,"excess","length",2,slot+"radius")
            ropes.bow(self,n,solve)
            for axis in axes:
                self.calc(solve,"velocity",axis,2,"last"+axis)
                self.calc(solve,"radial "+axis,"d"+axis,3,"velocity")
            self.calc(solve,"radial speed","radial x",1,"radial y")
            self.calc(solve,"radial speed","radial speed",4,"length")
            self.calc(solve,"spring force","excess",3,slot+"spring")
            self.calc(solve,"rope damping","radial speed",3,slot+"rate")
            self.calc(solve,"tension","spring force",1,"rope damping",factor=1024,divide=True)
            taut,slack,fold = (f"rope solve/{phase} {n}" for phase in ("taut","slack","fold"))
            g.compare(solve,"excess",0,taut,1)
            g.assign(taut,slot+"taut ticks",unloadticks)
            g.compare(solve,"excess",1,slack,2)
            g.compare(slack,slot+"taut ticks",0,fold,1)
            g.trigger(fold,1817,{80:g.item(slot+"taut ticks"),77:-1})
            self.calc(solve,"magnitude","tension",absolute=True)
            self.calc(solve,"excess","tension",1,"magnitude",.5)
            inward,unload = f"rope solve/inward {n}",f"rope solve/unload {n}"
            g.compare(solve,"radial speed",0,inward,2)
            g.compare(inward,slot+"taut ticks",0,unload,1)
            self.calc(unload,"excess","tension",3,slot+"taut ticks",factor=1/unloadticks)
            coupled = f"rope solve/recoil share {n}"
            g.compare(unload,"rope recoil ticks",0,coupled,1)
            self.calc(coupled,"excess","excess",4,slot+"links")
            slider = f"rope solve/slider {n}"
            g.compare(unload,slot+" rail",1,slider)
            g.compare(slider,"excess",0,slider+" slack",2)
            g.assign(slider+" slack","excess",0)
            for axis in axes:
                self.calc(solve,"fix numerator","d"+axis,3,"excess")
                self.calc(solve,"fix","fix numerator",4,"length")
                floating = f"rope solve/bubble {n} {axis}"
                carry = slot+" constraint remainder "+axis
                g.compare(solve,"game/float",1,floating)
                if axis=="x":
                    dry = f"rope solve/fine lateral {n}"
                    g.compare(solve,"game/float",0,dry)
                    self.calc(dry,"lateral correction","fix",absolute=True)
                    g.compare(dry,"lateral correction",2,floating,2)
                self.calc(floating,"fix fraction","fix numerator",4,"length",factor=256)
                self.calc(floating,"fix fraction","fix fraction",1,carry)
                self.calc(floating,"fix","fix fraction",factor=256,divide=True)
                self.calc(floating,"fix whole","fix",factor=256)
                self.calc(floating,carry,"fix fraction",2,"fix whole")
                for reset in ("game/initialize","game/pop bubble",f"cut/release {n}",f"contact/take grab{n}"):
                    g.assign(reset,carry,0)
                self.calc(solve,axis,axis,2,"fix")
        g.compare(node,"rope settling",1,"rope opening/advance")
        g.trigger("rope opening/advance",1817,{80:g.item("rope settling tick"),77:1})
        g.spawn("rope opening/advance","rope opening/step")
        g.compare("rope opening/advance","rope settling released",1,"rope opening/detach")
        g.assign("rope opening/detach","rope settling",0)
        for n in range(slots["grab"]):
            g.assign(f"cut/release {n}","rope settling released",1)
            g.assign(f"contact/take grab{n}","rope settling",0)
        for n in range(slots["bubble"]):
            g.assign(f"contact/take bubble{n}","rope settling",0)
        g.compare(node,"sling/state",0,"sling/advance",2)
        ropes.followcandy(self,f"game/draw{segments}")
        for axis in axes:
            self.drawaxis(f"game/draw{segments}",axis,1)
            self.calc(node,"pos"+axis,axis,factor=precision,divide=True)
        g.spawn(node,"game/contacts")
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
        g.compare("game/while playing","game/active",1,"game/step")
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
        for kind in ("star","bubble","grab"):
            for n in range(slots[kind]):
                slot = kind+str(n)
                event,hit = f"contact/{slot}",f"contact/take {slot}"
                state = slot+("state" if kind=="grab" else "active")
                g.compare("game/contacts",state,2 if kind=="grab" else 1,event)
                if kind=="grab":
                    distance = self.distance(event,slot)
                    self.calc(event,"reach",distance,2,slot+"capture")
                    g.compare(event,"reach",1,hit,2)
                    g.assign(hit,state,1)
                    g.toggle(hit,f"game/rope{n}",True)
                elif kind=="star":
                    roundcontacts.relative(self,event,slot,precision)
                    roundcontacts.rectangle(self,event,"star",hit)
                    g.assign(hit,state,0)
                    g.toggle(hit,"game/"+slot,False)
                    g.trigger(hit,1817,{80:g.item("stars"),77:1})
                    g.spawn(hit,"game/paint stars",.01)
                else:
                    roundcontacts.relative(self,event,slot,precision)
                    roundcontacts.rectangle(self,event,"bubble",event+" near")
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
        roundcontacts.relative(self,mouth,"target",precision)
        roundcontacts.rectangle(self,mouth,"mouth","game/fed")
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
        g.compare("game/allow pointer","viewport/input",1,"game/press")
        g.compare("game/release","game/drag",1,"game/store release")
        for axis in axes:
            self.calc("game/store release","release "+axis,"mouse "+axis)
        g.assign("game/store release","game/drag",2)
        g.compare("game/contacts","game/drag",1,"game/sample live")
        g.compare("game/contacts","game/drag",2,"game/sample release")
        for node in ("game/sample live","game/sample release","game/press"):
            for axis in axes:
                source = "release " if node=="game/sample release" else "mouse "
                self.calc(node,"pointer"+axis,source+axis,2,"game/mouse origin "+axis)
            self.calc(node,"pointery","pointery",2,"viewport/offset")
        g.assign("game/sample release","game/drag",0)
        for node in ("game/sample live","game/sample release"):
            g.spawn(node,"game/sample")
        for axis in axes:
            self.calc("game/press","previous"+axis,"pointer"+axis)
        g.assign("game/press","slice armed",0)
        g.assign("game/press","pointer consumed",0)
        g.assign("game/press","game/drag",1)
        g.assign("game/press","trail armed",1)
        g.compare("game/press","game/layout",25,"expansion/press",1)
        g.compare("game/press","game/float",1,"game/test pop")
        for axis in axes:
            self.calc("game/test pop","pointer fixed "+axis,"pointer"+axis,factor=precision)
            self.calc("game/test pop","contact "+axis,"pointer fixed "+axis,2,axis)
        roundcontacts.rectangle(self,"game/test pop","pop","game/pop bubble")
        g.toggle("game/pop bubble","game/floating bubble",False)
        g.assign("game/pop bubble","pointer consumed",1)
        g.assign("game/pop bubble","game/float",0)
        self.calc("game/pop bubble","game/acceleration","game/gravity")
        g.assign("game/sample","cut mode",0)
        g.assign("game/tap","cut mode",1)
        g.assign("game/sample","cut accepted",0)
        self.calc("game/tap","cut best","cut reach")
        g.assign("game/tap","cut slot",-1)
        self.calc("game/sample","slice phase","slice armed")
        g.compare("game/sample","slice phase",0,"cut/check drag")
        g.compare("game/sample","slice phase",1,"cut/sample drag")
        for axis in axes:
            self.calc("cut/check drag","slice delta "+axis,"pointer"+axis,2,"previous"+axis)
            self.calc("cut/check drag","slice squared "+axis,"slice delta "+axis,3,"slice delta "+axis)
        self.calc("cut/check drag","slice squared","slice squared x",1,"slice squared y")
        g.compare("cut/check drag","cursor/source",0,"cut/check mouse distance")
        g.compare("cut/check mouse distance","cursor/pixel drag",-1,"cut/use pixel distance",1)
        self.calc("cut/use pixel distance","slice squared","cursor/pixel drag")
        g.compare("cut/check drag","slice squared",24,"cut/sample drag",1)
        g.assign("cut/sample drag","slice armed",1)
        for n in range(slots["grab"]):
            ropes.cutting(self,n)
        for n in range(slots["grab"]):
            g.compare("game/tap","cut slot",n,f"cut/release {n}")
        trails.buildtrail(self)
        for axis in axes:
            self.calc("cut/sample drag","previous"+axis,"pointer"+axis)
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
