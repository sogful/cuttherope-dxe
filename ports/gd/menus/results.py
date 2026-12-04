import json
import math
import random
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from shapely import Polygon

from .trace import objects
from .gameplay import roundbuilder


root = Path(__file__).resolve().parents[3]
entry = "rainbow/open results"
tick = "results/tick"
panel = "art/results"
scene = "results"


@lru_cache(maxsize=27)
def ribbonlayers(path):
    with Image.open(path) as image:
        rgba = np.asarray(image.convert("RGBA"),dtype=np.float32)
    rgb,alpha = rgba[:,:,:3],rgba[:,:,3]
    axis = np.argmax(np.ptp(rgb[alpha>245],axis=0))
    component = rgb[:,:,axis]
    solid = alpha>215
    low,high = np.quantile(component[solid],[.04,.98])
    bands = min(3,max(1,round((high-low)/36)))
    bounds = np.linspace(low,high,bands+1)
    layers = []

    def layer(field,cut,color,opacity):
        padded = np.pad(field,1,constant_values=cut-1 if cut<=0 else 0)
        enlarged = cv2.resize(padded,None,fx=4,fy=4,interpolation=cv2.INTER_LINEAR)
        contours,_ = cv2.findContours((enlarged>=cut).astype("uint8"),cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_SIMPLE)
        for contour in contours:
            hull = cv2.convexHull(contour)
            area = cv2.contourArea(hull)
            corners = cv2.approxPolyDP(hull,2.9,True).reshape(-1,2)
            if len(corners)>4:
                quad = cv2.approxPolyN(hull.astype("float32"),4).reshape(-1,2)
                if cv2.contourArea(quad)<area*1.065:
                    corners = quad
            if len(corners)>=3 and cv2.contourArea(corners)>24:
                rect = cv2.boxPoints(cv2.minAreaRect(corners))
                if cv2.contourArea(rect)<cv2.contourArea(corners)*1.035:
                    corners = rect
                points = (corners+.5)/4-1
                layers.append((Polygon(points),color,opacity))

    layer(alpha,51,"000000",.4)
    for i in range(bands):
        inside = solid if i==0 else solid&(component>=bounds[i])
        samples = rgb[inside&((component<bounds[i+1]) if i+1<bands else True)]
        if not len(samples):
            continue
        swatch = bytes(np.median(samples,axis=0).round().astype("uint8")).hex()
        field = alpha if i==0 else np.minimum(alpha-178,component-bounds[i])
        layer(field,178 if i==0 else 0,swatch,1)
    return layers


@lru_cache(maxsize=27)
def ribbonmesh(path):
    mesh = []
    for depth,(shape,color,opacity) in enumerate(ribbonlayers(path)):
        corners = [complex(x,-y) for x,y in list(shape.exterior.coords)[:-1]]
        if len(corners)==4:
            a,b,c,d = corners
            across,up = b-a,d-a
            if abs(a+c-b-d)<.001 and abs((across.conjugate()*up).real)<.001:
                angle = -math.degrees(math.atan2(across.imag,across.real))
                mesh.append((495,(a+c)/2,angle,abs(across)/38.4,abs(up)/38.4,color,opacity,depth))
                continue
        for data in objects(shape,1,0j,1):
            values = data.rstrip(";").split(",")
            props = dict(zip(values[::2],values[1::2],strict=True))
            mesh.append((693,complex(float(props["2"]),float(props["3"])),float(props["6"]),
                         float(props["128"]),float(props["129"]),color,opacity,depth))
    return mesh


#//////////////////////////////////////////////////////////////////////#


class resultpanel(roundbuilder):
    def __init__(self,demo):
        self.demo = demo
        self.g = demo.g

    def alpha(self,node,group,opacity,seconds=0):
        self.g.trigger(node,1007,{51:self.g.group(group),35:opacity,10:seconds})

    def add(self,node,item,amount=1):
        self.g.trigger(node,1817,{80:self.g.item(item),77:amount})

    def at(self,frame):
        name = f"results/frame {frame}"
        if name not in self.g.pending:
            self.g.compare(tick,"results/frame",frame,name)
        return name

    def labels(self):
        demo,g = self.demo,self.g
        keys = {"result stars":"STAR_BONUS","result time":"TIME"}
        keys.update({f"result title {n}":f"LEVEL_CLEARED{n+1}" for n in range(4)})
        for code in demo.locales:
            strings = json.loads((root/f"content/locales/{code}.json").read_bytes())
            for key,original in keys.items():
                demo.translations[code][key] = strings[original]
        for n in range(4):
            group = f"results/title {n}"
            demo.label(scene,f"result title {n}",282,297,16.2,210,extra=(group,))
            g.toggle(entry,group,False)
            g.compare(entry,"stars",n,f"results/reveal title {n}")
            g.toggle(f"results/reveal title {n}",group,True)
        demo.label(scene,"result stars",249,217,11.5,88,extra=("results/star bonus",),color="000000")
        demo.label(scene,"result time",249,217,11.5,88,extra=("results/time bonus",),color="000000")
        demo.label(scene,"finalscore",282,217,11.5,182,extra=("results/final caption",),color="000000")

    def digits(self,name,x,y,size,count,group,minimum=1):
        demo,g = self.demo,self.g
        value = "results/"+name
        paint = value+" paint"
        proportional = name=="score"
        radii = [round(size*.29)]*10
        if proportional:
            if demo.font6:
                from .fontatlas import nativeadvance
                advances = [nativeadvance(c)*size/28 for c in "0123456789"]
            else:
                from .menutext import outlineshape,vectorbackend
                digits = "0123456789"
                _,top,_,bottom = outlineshape(digits,None).bounds
                face = vectorbackend()[1][0][1]
                advances = [p.x()*size/(bottom-top) for p in face.advancesForGlyphIndexes(face.glyphIndexesForString(digits))]
            radii = [max(1,round(width/2)) for width in advances]
        for i in range(count):
            slot = f"{value} place {i}"
            groups = [group]
            for j in range(count):
                if j!=i:
                    groups.append(f"{value} {'left' if i>j else 'right'} of {j}")
            g.spawn(paint,slot)
            self.calc(slot,slot+" high",value,factor=10**i,divide=True,rounding=2)
            self.calc(slot,slot+" carry",slot+" high",factor=10,divide=True,rounding=2)
            self.calc(slot,slot+" base",slot+" carry",factor=10)
            self.calc(slot,slot+" digit",slot+" high",2,slot+" base")
            self.add(slot,slot+" digit")
            if i>=minimum:
                g.compare(slot,slot+" high",0,slot+" blank")
                g.assign(slot+" blank",slot+" digit",0)
            self.calc(slot,slot+" change",slot+" digit",2,slot+" previous",absolute=True)
            update = slot+" update"
            g.compare(slot,slot+" change",0,update,1)
            g.assign(update,slot+" radius",0)
            for digit in range(10):
                glyph = f"{slot} glyph {digit}"
                demo.label(scene,str(digit),x,y,size,size if proportional else 2*radii[digit],False,
                           (*groups,glyph),color="000000")
                g.toggle("boot/start",glyph,False)
                g.trigger(update,1811,{80:g.item(slot+" previous"),77:digit+1,88:0,51:g.group(glyph),56:0})
                g.compare(update,slot+" digit",digit+1,glyph)
            for radius in sorted(set(radii)):
                width = f"{slot} radius {radius}"
                if len(set(radii))==1:
                    g.compare(update,slot+" digit",0,width,1)
                else:
                    for digit,r in enumerate(radii,1):
                        if r==radius:
                            g.compare(update,slot+" digit",digit,width)
                g.assign(width,slot+" radius",radius)
            self.calc(update,slot+" offset",slot+" radius",2,slot+" old radius")
            widths = {0,*radii}
            for delta in sorted({a-b for a in widths for b in widths if a!=b}):
                shift = f"{slot} shift {delta}"
                g.compare(update,slot+" offset",delta,shift)
                if i+1<count:
                    g.move(shift,f"{value} left of {i}",-delta,0)
                if i:
                    g.move(shift,f"{value} right of {i}",delta,0)
            self.calc(update,slot+" old radius",slot+" radius")
            self.calc(update,slot+" previous",slot+" digit")

    def scores(self):
        g = self.g
        self.digits("score",282,193,17.6,4,"results/score value")
        self.digits("unpaid",325,217,11.5,4,"results/star bonus")
        self.digits("minutes",316,217,11.5,2,"results/time bonus")
        self.demo.label(scene,":",322,217,11.5,4,False,("results/time bonus",),color="000000")
        self.digits("seconds",331,217,11.5,2,"results/time bonus",2)
        g.assign("game/initialize","results/played",0)
        self.add("game/contacts","results/played")
        self.calc(entry,"results/bonus","stars",factor=1000)
        self.calc(entry,"results/elapsed points","results/played",factor=100/30,rounding=2)
        g.assign(entry,"results/maximum",3000)
        self.calc(entry,"results/time points","results/maximum",2,"results/elapsed points")
        g.compare(entry,"results/time points",0,"results/reset time reward",2)
        g.assign("results/reset time reward","results/time points",0)
        self.calc(entry,"results/final","results/bonus",1,"results/time points")
        self.calc(entry,"results/unpaid","results/bonus")
        g.assign(entry,"results/score",0)
        g.spawn(entry,"results/unpaid paint")
        g.spawn(entry,"results/score paint")
        for start,end,source,stage in ((32,63,"bonus","stars"),(76,108,"time points","time")):
            check = f"results/check {stage} tally"
            update = f"results/{stage} tally"
            g.compare(tick,"results/frame",start-1,check,1)
            g.compare(check,"results/frame",end+1,update,2)
            g.assign(update,"results/start frame",start)
            self.calc(update,"results/progress","results/frame",2,"results/start frame")
            self.calc(update,"results/score","results/"+source,3,"results/progress",factor=1/(end-start),rounding=2)
            if stage=="stars":
                self.calc(update,"results/unpaid","results/bonus",2,"results/score")
                g.spawn(update,"results/unpaid paint")
            else:
                self.calc(update,"results/score","results/score",1,"results/bonus")
                g.assign(update,"results/span",end-start)
                self.calc(update,"results/remaining","results/span",2,"results/progress")
                self.calc(update,"results/display seconds","results/played",3,"results/remaining",factor=1/(30*(end-start)))
                g.spawn(update,"results/paint time")
            g.spawn(update,"results/score paint")
        self.calc(self.at(109),"results/score","results/final")
        g.spawn(self.at(110),"results/score paint")
        self.calc(self.at(69),"results/display seconds","results/played",factor=1/30)
        g.spawn(self.at(69),"results/paint time")
        self.calc("results/paint time","results/minutes","results/display seconds",factor=1/60,rounding=2)
        self.calc("results/paint time","results/minute seconds","results/minutes",factor=60)
        self.calc("results/paint time","results/seconds","results/display seconds",2,"results/minute seconds")
        g.spawn("results/paint time","results/minutes paint")
        g.spawn("results/paint time","results/seconds paint")
        for element,start,end in (("score value",25,None),("star bonus",25,63),("time bonus",69,108),("final caption",114,None)):
            group = "results/"+element
            self.alpha(entry,group,0)
            self.alpha(self.at(start),group,1,13/60)
            if end is not None:
                self.alpha(self.at(end),group,0,13/60)

    def stamp(self):
        demo,g = self.demo,self.g
        group = "results/record stamp"
        simple = demo.catalog["menu_results#17"]
        demo.sprite(scene,"menu_results#17",360,207,simple["width"]*2/9,simple["height"]*2/9,(g.group(group),),5)
        pivot = g.group("results/stamp pivot")
        g.rect(360,207+demo.park[scene],.1,.1,g.tint("000000",0),(demo.viewgroup(scene),pivot),5)
        g.toggle(entry,group,False)
        g.assign(entry,"results/record",0)
        for i in range(1,26):
            node = f"results/record {i}"
            g.compare(entry,"level",i,node)
            for track,current in (("score","results/final"),("stars","stars")):
                best = f"results/best {track} {i}"
                new = f"{node} new {track}"
                self.calc(node,"results/improvement",current,2,best)
                g.compare(node,"results/improvement",0,new,1)
                g.compare(new,best,0,"results/improved",1)
                self.calc(new,best,current)
                g.assign("reset/confirm",best,0)
        g.assign("results/improved","results/record",1)
        g.compare(self.at(121),"results/record",1,"results/stamp")
        g.toggle("results/stamp",group,True)
        self.alpha(entry,group,0)
        self.alpha("results/stamp",group,1,.5)
        g.trigger("results/stamp",2067,{51:g.group(group),71:pivot,150:3,151:3,10:0})
        g.trigger("results/stamp",2067,{51:g.group(group),71:pivot,150:3,151:3,153:1,154:1,10:.5,30:2})

    def confetti(self):
        g = self.g
        rng = random.Random(371)
        g.compare(self.at(16),"stars",3,"results/burst")
        g.assign("results/burst","results/confetti active",1)
        g.assign("results/burst","results/confetti airborne",1)
        g.assign("results/burst","results/flip",0)
        g.compare(tick,"results/confetti airborne",1,"results/flight")
        self.add("results/flight","results/flip",2)
        g.compare("results/flight","results/flip",26,"results/flip loop",1)
        self.add("results/flip loop","results/flip",-27)
        reduced = getattr(self.demo,"halfrate",False)
        phases = (0,2) if reduced else range(3)
        for i,flip in enumerate(phases):
            faces = f"results/confetti face {flip}"
            select = f"results/confetti turn {flip}"
            for sub in range(2):
                g.compare("results/flight","results/flip",flip*9+sub,select)
            previous = f"results/confetti face {phases[i-1]}"
            if reduced:
                from . import frameblend
                frameblend.reset(g,"boot/start",g.group(faces),flip==0)
                frameblend.reset(g,"results/burst",g.group(faces),flip==0)
                frameblend.blend(g,select,g.group(previous),g.group(faces),.1)
                for sub in (6,7):
                    frameblend.retire(g,"results/flight","results/flip",flip*9+sub,g.group(previous))
            else:
                g.toggle("boot/start",faces,flip==0)
                g.toggle("results/burst",faces,flip==0)
                g.toggle(select,previous,False)
                g.toggle(select,faces,True)

        self.calc("results/flight","results/flight interval","results/frame",factor=16,rounding=2,divide=True)
        intervals = set()
        def flightat(frame):
            node = f"results/flight frame {frame}"
            if node not in g.pending:
                bucket = frame//16
                interval = f"results/flight interval {bucket}"
                if bucket not in intervals:
                    g.compare("results/flight","results/flight interval",bucket,interval)
                    intervals.add(bucket)
                g.compare(interval,"results/frame",frame,node)
            return node

        classes = 8
        flights = []
        for i in range(classes):
            name = f"results/confetti flight {i}"
            total = round(30*(2+3*i/(classes-1)))
            distance = round(rng.uniform(100,267))
            flights.append((name,total,distance))
            g.toggle("boot/start",name,False)
            g.toggle("results/burst",name,True)
            self.alpha("results/burst",name,1)
            self.alpha(flightat(17),name,0,total/30)
            previous = 0
            for elapsed in range(1,total+1):
                pos = int(elapsed*distance/total+.5)
                if previous!=pos:
                    node = flightat(16+elapsed)
                    g.move(node,name,0,previous-pos)
                previous = pos
            g.toggle(flightat(16+total),name,False)
        g.assign(flightat(16+max(total for _,total,_ in flights)),"results/confetti airborne",0)
        for i in range(70):
            name,_,_ = flights[i%classes]
            variant = rng.randrange(3)*9
            first = rng.randrange(9)
            rate = rng.uniform(.82,1.03)*2/9
            x,y = rng.uniform(-22,569),366-rng.uniform(-26,67)
            angle = rng.randrange(360)
            rotation = complex(math.cos(math.radians(angle)),-math.sin(math.radians(angle)))
            linked = g.group(f"object/results/confetti {i}")
            for flip in phases:
                frame = variant+(flip*3+first)%9
                asset = self.demo.catalog[f"confetti_particles#{frame}"]
                center = complex(asset["width"],-asset["height"])/2
                groups = ".".join(map(str,(self.demo.viewgroup(scene),g.group(name),g.group(f"results/confetti face {flip}"))))
                mesh = ribbonmesh(self.demo.data/asset["source"])
                if getattr(self.demo,"variantfilter",None):
                    paints = [(kind,p.real,-p.imag,w,h,a,0,0,*bytes.fromhex(color),alpha*255,5,depth,index)
                              for index,(kind,p,a,w,h,color,alpha,depth) in enumerate(mesh)]
                    kept, = self.demo.variantfilter(asset["id"],[paints],rate,angle)
                    mesh = [mesh[r[14]] for r in kept]
                for kind,position,turn,width,height,color,opacity,depth in mesh:
                    point = (position-center)*rate*rotation
                    tint = g.tint(color,opacity)
                    g.object(kind,x+point.real,y+point.imag+self.demo.park[scene],{
                        6:(angle+turn)%360,21:tint,22:tint,24:7,25:130+depth,
                        57:groups,64:1,67:1,96:1,108:linked,121:1,128:width*rate,129:height*rate,134:1,
                    })

        for node,(source,_) in self.g.routes.items():
            if source==scene:
                g.compare(node,"results/confetti active",1,"results/rewind confetti")
        rewind = "results/rewind confetti"
        g.assign(rewind,"results/confetti active",0)
        g.assign(rewind,"results/confetti airborne",0)
        for i,(name,total,distance) in enumerate(flights):
            g.toggle(rewind,name,False)
            self.calc(rewind,"results/drop frames","results/frame")
            g.assign(rewind,"results/start frame",16)
            self.calc(rewind,"results/drop frames","results/drop frames",2,"results/start frame")
            high = f"results/confetti clamp {i}"
            g.compare(rewind,"results/drop frames",total,high,1)
            g.assign(high,"results/drop frames",total)
            self.calc(rewind,"results/drop position","results/drop frames",factor=distance/total)
            for bit in range(9):
                self.calc(rewind,"results/half drop","results/drop position",factor=.5,rounding=2)
                self.calc(rewind,"results/full drop","results/half drop",factor=2)
                self.calc(rewind,"results/drop bit","results/drop position",2,"results/full drop")
                move = f"results/rewind confetti {i} bit {bit}"
                g.compare(rewind,"results/drop bit",1,move)
                g.move(move,name,0,1<<bit)
                self.calc(rewind,"results/drop position","results/half drop")

    def build(self):
        g = self.g
        self.labels()
        self.scores()
        self.stamp()
        self.confetti()
        g.assign(entry,"results/frame",0)
        g.assign(entry,"results/unlocked",0)
        self.alpha("boot/start",panel,0)
        self.alpha(entry,panel,0)
        self.alpha(entry+" park round",panel,1,.2)
        g.assign(self.at(16),"results/unlocked",1)
        g.compare("game/clock","scene",10,tick)
        records = g.pending[tick]
        records.insert(0,(1817,{80:g.item("results/frame"),77:1}))
        for action in ("restart","next","menu"):
            destination = {"restart":"results/open loading","next":"results/next","menu":"results/open levels"}[action]
            g.compare("results/press "+action,"results/unlocked",1,destination)
        for node,(source,target) in g.routes.items():
            if source==scene:
                self.alpha(node,panel,0,.08 if target=="loading" else .5)


