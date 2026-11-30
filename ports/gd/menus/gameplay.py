import math
from pathlib import Path
import xml.etree.ElementTree as xml
from . import ropes, trails

root = Path(__file__).resolve().parents[3]
scene = "rainbow"
center = (284, 206)
precision = 16
segments = 8
slots = {"grab": 7, "star": 3, "bubble": 3}
axes = ("x", "y")


def readmap(index):
    doc = xml.parse(root / f"content/maps/1_{index}.xml")
    size = doc.find("./layer/map")
    width, height = (int(size.get(key)) for key in ("width", "height"))
    scale = min(320 / height, 569 / width)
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
        self.demo.sprite(scene,key,x,y,w,h,tuple(self.g.group(group) for group in groups),z=z,rotation=rotation)

    def art(self):
        self.sprite("backgrounds/bgr_01_p1#image",284.5,206,569,320,z=-3)
        self.sprite("char_supports#0",center[0],center[1]-24,65,67,("game/target",),1)
        for frame,pose in ((8,"idle"),(32,"open"),(28,"bite")):
            key = f"char_animations#{frame}"
            art = self.demo.catalog[key]
            self.sprite(key,*center,art["width"]*.222,art["height"]*.222,("game/target","game/pose "+pose),3)
        for n in range(slots["star"]):
            group = f"game/star{n}"
            self.sprite("obj_star_idle#0",*center,51,49,(group,),1)
            self.sprite(f"obj_star_idle#{(7,15,13)[n]}",*center,18,18,(group,),3)
            self.sprite("hud_ui#1",10+n*19,356,18,18,z=4)
            self.sprite("menu_results#13",10+n*19,356,17,17,(f"game/hudstar{n}",),5)
        mass = f"game/draw{segments}"
        self.sprite("candies/obj_candy_01_new#0",*center,29,30,(mass,"game/candy"),4)
        self.sprite("candies/obj_candy_01_new#1",*center,18,18,(mass,"game/candy"),5)
        self.sprite("obj_bubble#0",*center,37,37,(mass,"game/floating bubble"),5)
        for n in range(slots["bubble"]):
            self.sprite("obj_bubble#0",*center,32,32,(f"game/bubble{n}",),3)
        for n in range(slots["grab"]):
            group = f"game/grab{n}"
            self.sprite("obj_hook#0",*center,27,28,(group,),2)
            self.sprite("obj_hook#1",*center,8,8,(group,),3)
            ropes.strand(self,n)
        self.sprite("hud_ui#12",540,354,47,22,z=5)
        self.demo.button(scene,"pause",539,353,51,26,"game/pause request",caption=False)
        self.g.compare("game/pause request","game/active",1,self.demo.route(scene,"pause"))
        self.sprite("hud_ui#0",505,354,21,22,z=5)
        self.demo.button(scene,"restart",505,353,25,26,"game/restart request",caption=False)
        self.g.compare("game/restart request","game/active",1,"rainbow/restart")

    def map(self,index):
        g = self.g
        scale, parts = readmap(index)
        init,clear = f"level data/load {index}",f"level data/clear {index}"
        g.compare("game/initialize","level",index,init)
        g.compare("game/prepare","game/layout",index,clear)
        g.assign(init,"game/layout",index)
        g.assign(init,"game/gravity",-max(1,round(6*scale/(2/3))))
        g.assign(init,"game/buoyancy",max(1,round(4*scale/(2/3))))
        counts = dict.fromkeys(slots,0)
        spikes = 0
        for entry,x,y in parts:
            kind = entry.tag
            if kind=="candy":
                for axis,value in zip(axes,(x,y)):
                    g.assign(init,axis,value*precision)
                    g.assign(init,"last"+axis,value*precision)
                continue
            if kind.startswith("spike"):
                slot = f"spike{spikes}"
                spikes += 1
                size = int(kind[-1])
                half = (11+size*12)*scale/(2/3)
                angle = int(entry.get("angle",0))
                group = f"game/level {index} {slot}"
                self.sprite(f"obj_spikes#{7+size}",center[0]+x,center[1]+y,2*half,21*scale/(2/3),
                            (group,),3,angle)
                g.toggle("boot/start",group,False)
                g.toggle(init,group,True)
                g.toggle(clear,group,False)
                g.assign(init,slot+"active",1)
                g.assign(clear,slot+"active",0)
                for axis,value,dirvalue in zip(axes,(x,y),(math.cos(math.radians(angle)),-math.sin(math.radians(angle)))):
                    g.assign(init,slot+axis,value)
                    g.assign(init,slot+axis+"dir",round(100*dirvalue))
                g.assign(init,slot+"half",round(half))
                self.path(index,slot,group,entry,x,y,scale,init,clear)
                continue
            slot = kind
            if kind in slots:
                slot += str(counts[kind])
                counts[kind] += 1
            group = "game/"+slot
            g.move(init,group,x,y)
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
                g.assign(init,slot+"capture",max(1,round((max(attach,0)*scale)**2)))
                g.toggle(init,f"game/rope{n}",attach<0)
                g.toggle(clear,f"game/rope{n}",False)
                for axis,value in zip(axes,(x,y)):
                    g.assign(init,slot+axis+"fixed",value*precision)
                ropes.place(g,init,clear,n,x,y)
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
        if not path:
            return
        dx,dy = (float(number) for number in path.rstrip(",").split(","))
        distance = math.hypot(dx,dy)
        frames = max(1,round(distance / (float(entry.get("moveSpeed"))*1.1) * 30))
        points = [(round(dx*scale*i/frames),-round(dy*scale*i/frames)) for i in range(frames+1)]
        points += points[-2:0:-1]
        prefix = f"movement/{index} {slot}"
        g = self.g
        g.assign(init,prefix,0)
        g.compare("game/contacts","game/layout",index,prefix)
        g.trigger(prefix,1817,{80:g.item(prefix),77:1})
        for i,point in enumerate(points):
            previous = points[i-1]
            if point==previous:
                continue
            node = f"{prefix} frame {i}"
            g.compare(prefix,prefix,len(points) if i==0 else i,node)
            g.move(node,group,point[0]-previous[0],point[1]-previous[1])
            g.assign(node,slot+"x",x+point[0])
            g.assign(node,slot+"y",y+point[1])
        reset = prefix+" loop"
        g.compare(prefix,prefix,len(points),reset)
        g.assign(reset,prefix,0)
        for axis in axes:
            origin = x if axis=="x" else y
            g.assign(clear,"path origin",origin)
            self.calc(clear,"path bits","path origin",2,slot+axis)
            self.calc(clear,"path bits","path bits",1,"game/bias")
            g.move(clear,group,-512 if axis=="x" else 0,-512 if axis=="y" else 0)
            for bit in range(10):
                self.calc(clear,"half","path bits",factor=.5,rounding=2)
                self.calc(clear,"even","half",factor=2)
                self.calc(clear,"bit","path bits",2,"even")
                node = f"{prefix} rewind {axis}{bit}"
                g.compare(clear,"bit",1,node)
                g.move(node,group,1<<bit if axis=="x" else 0,1<<bit if axis=="y" else 0)
                self.calc(clear,"path bits","half")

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
            self.calc("game/damp "+axis,"velocity","velocity",factor=13/14)
            self.calc(node,"last"+axis,axis)
            self.calc(node,axis,axis,1,"velocity")
        self.calc(node,"y","y",1,"game/acceleration")
        for n in range(slots["grab"]):
            slot = f"grab{n}"
            self.g.compare(node,slot+"state",1,f"rope solve/{n}")
            solve = f"rope solve/{n}"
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
            self.calc(solve,"magnitude","excess",absolute=True)
            self.calc(solve,"excess","excess",1,"magnitude",.5)
            for axis in axes:
                self.calc(solve,"fix","d"+axis,3,"excess")
                self.calc(solve,"fix","fix",4,"length")
                self.calc(solve,axis,axis,2,"fix")
        for axis in axes:
            self.drawaxis(f"game/draw{segments}",axis,1)
            ropes.projectcandy(self,axis,precision)
            self.calc(node,"pos"+axis,axis,factor=precision,divide=True)
        g.spawn(node,"game/contacts")
        for name,op,limit in [("posx",1,318),("posx",2,-318),("posy",1,200),("posy",2,-192)]:
            g.compare("game/contacts",name,limit,"game/lost",op)
        for kind,trigger,delay in (("lost","rainbow/restart",1),("popped","rainbow/restart",1.3),
                                   ("fed",self.demo.route(scene,"results"),125/60)):
            event = "game/"+kind
            g.compare(event,"game/active",1,event+" commit")
            g.assign(event+" commit","game/active",0)
            g.spawn(event+" commit",trigger,delay)
        g.toggle("game/popped commit","game/candy",False)
        g.toggle("game/popped commit","game/floating bubble",False)
        g.toggle("game/fed commit","game/candy",False)
        g.toggle("game/fed commit","game/floating bubble",False)
        g.toggle("game/fed commit","game/pose idle",False)
        g.toggle("game/fed commit","game/pose open",False)
        g.toggle("game/fed commit","game/pose bite",True)
        g.assign("game/prepare","game/active",0)
        g.spawn("loading/open rainbow","game/prepare")
        g.spawn("game/prepare","game/initialize",.035)
        g.assign("game/initialize","stars",0)
        g.assign("game/initialize","game/float",0)
        g.assign("game/initialize","game/mouth",0)
        g.toggle("game/initialize","game/pose idle",True)
        g.toggle("game/initialize","game/pose open",False)
        g.toggle("game/initialize","game/pose bite",False)
        g.toggle("game/initialize","game/candy",True)
        g.toggle("game/initialize","game/floating bubble",False)
        for n in range(3):
            g.toggle("game/initialize",f"game/hudstar{n}",False)
        self.calc("game/ready","game/acceleration","game/gravity")
        g.assign("game/ready","game/active",1)
        g.assign("game/ready","game/drag",0)
        g.spawn("boot/start","game/clock",.15)
        g.spawn("game/clock","game/clock",.0333)
        g.compare("game/clock","scene",8,"game/while playing")
        g.compare("game/while playing","game/active",1,node)

    def distance(self,node,slot):
        prefix = slot+" contact "
        for axis in axes:
            self.calc(node,prefix+axis,"pos"+axis,2,slot+axis)
            self.calc(node,prefix+"sq"+axis,prefix+axis,3,prefix+axis)
        self.calc(node,prefix+"squared",prefix+"sqx",1,prefix+"sqy")
        return prefix+"squared"

    def contacts(self):
        g = self.g
        for kind in ("star","bubble","grab"):
            for n in range(slots[kind]):
                slot = kind+str(n)
                event,hit = f"contact/{slot}",f"contact/take {slot}"
                state = slot+("state" if kind=="grab" else "active")
                g.compare("game/contacts",state,2 if kind=="grab" else 1,event)
                distance = self.distance(event,slot)
                if kind=="grab":
                    self.calc(event,"reach",distance,2,slot+"capture")
                    g.compare(event,"reach",1,hit,2)
                    g.assign(hit,state,1)
                    g.toggle(hit,f"game/rope{n}",True)
                elif kind=="star":
                    g.compare(event,distance,15*15,hit,2)
                    g.assign(hit,state,0)
                    g.toggle(hit,"game/"+slot,False)
                    g.trigger(hit,1817,{80:g.item("stars"),77:1})
                    g.spawn(hit,"game/paint stars",.01)
                else:
                    g.compare(event,distance,18*18,event+" near",2)
                    g.compare(event+" near","game/float",0,hit)
                    g.assign(hit,state,0)
                    g.assign(hit,"game/float",1)
                    self.calc(hit,"game/acceleration","game/buoyancy")
                    g.toggle(hit,"game/"+slot,False)
                    g.toggle(hit,"game/floating bubble",True)
        for n in range(3):
            g.compare("game/paint stars","stars",n,f"game/show star {n}",1)
            g.toggle(f"game/show star {n}",f"game/hudstar{n}",True)
        mouth = "contact/target"
        g.compare("game/contacts","game/active",1,mouth)
        distance = self.distance(mouth,"target")
        g.compare(mouth,distance,44*44,"game/open mouth",2)
        g.compare(mouth,distance,48*48,"game/close mouth",1)
        for pose,opened in (("open",1),("close",0)):
            change = "game/"+pose+" mouth"
            g.compare(change,"game/mouth",1-opened,change+" now")
            g.assign(change+" now","game/mouth",opened)
            g.toggle(change+" now","game/pose open",bool(opened))
            g.toggle(change+" now","game/pose idle",not opened)
        g.compare(mouth,distance,17*17,"game/fed",2)
        for n in range(2):
            slot = f"spike{n}"
            event = "contact/"+slot
            g.compare("game/contacts",slot+"active",1,event)
            for axis in axes:
                self.calc(event,"d"+axis,"pos"+axis,2,slot+axis)
            for out,a,b in (("wide","x","y"),("thin","y","x")):
                self.calc(event,"pr1","d"+a,3,slot+"xdir")
                self.calc(event,"pr2","d"+b,3,slot+"ydir")
                self.calc(event,out,"pr1",1 if out=="wide" else 2,"pr2",.01,True)
            self.calc(event,"wide","wide",2,slot+"half")
            g.compare(event,"wide",7,event+" strip",2)
            g.compare(event+" strip","thin",11,"game/popped",2)

    def input(self):
        g = self.g
        from .prototype import pointeroriginx, pointeroriginy
        for axis,value in zip(axes,(center[0]+pointeroriginx,center[1]+pointeroriginy)):
            g.assign("boot/start","game/mouse origin "+axis,round(value))
        release = g.group("game/release")
        g.text(f"inf_inp:1 leftMouse 0 {release}",700,1495)
        g.compare("input/ready","scene",8,"game/press gate")
        g.compare("game/press gate","game/active",1,"game/press")
        g.compare("game/release","game/drag",1,"game/sample")
        g.assign("game/release","game/drag",0)
        g.compare("game/contacts","game/drag",1,"game/sample")
        for node in ("game/sample","game/press"):
            for axis in axes:
                self.calc(node,"pointer"+axis,"mouse "+axis,2,"game/mouse origin "+axis)
        for axis in axes:
            self.calc("game/press","previous"+axis,"pointer"+axis)
        g.assign("game/press","game/drag",1)
        g.assign("game/press","trail armed",1)
        g.compare("game/press","game/float",1,"game/test pop")
        for axis in axes:
            self.calc("game/test pop","d"+axis,"pointer"+axis,2,"pos"+axis)
            self.calc("game/test pop","s"+axis,"d"+axis,3,"d"+axis)
        self.calc("game/test pop","pop distance","sx",1,"sy")
        g.compare("game/test pop","pop distance",22*22,"game/pop bubble",2)
        g.toggle("game/pop bubble","game/floating bubble",False)
        g.assign("game/pop bubble","game/float",0)
        self.calc("game/pop bubble","game/acceleration","game/gravity")
        g.assign("game/sample","cut mode",0)
        g.assign("game/tap","cut mode",1)
        for n in range(slots["grab"]):
            ropes.cutting(self,n)
        trails.buildtrail(self)
        for axis in axes:
            self.calc("game/sample","previous"+axis,"pointer"+axis)
        g.compare("game/press","cut option",1,"game/tap")


#//////////////////////////////////////////////////////////////////////#


def drawgameplay(demo):
    builder = roundbuilder(demo)
    builder.art()
    for index in range(1,26):
        builder.map(index)
    builder.physics()
    builder.contacts()
    builder.input()
    builder.tutorial()
