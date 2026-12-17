from functools import cache, partial
import json
import math
from pathlib import Path
import textwrap
import xml.etree.ElementTree as xml

from .menutext import outlineshape, vectorbackend
from .gameplay import roundbuilder


root = Path(__file__).resolve().parents[3]


#//////////////////////////////////////////////////////////////////////#


@cache
def smalllogo(path):
    import numpy as np
    from PIL import Image
    from .materials import geometry
    from .underpaint import underpaint

    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGBA"))
    red,green,blue,alpha = pixels.transpose(2,0,1).astype(int)
    y = np.arange(len(alpha))[:,None]
    solid = alpha>=122
    paper = solid & (blue>=160)
    gold = solid & (y>=506) & (red>=171) & (green>=95) & (blue<126)
    rope = solid & ~gold & (red>blue+28)
    rows = []

    def paint(mask,color,tolerance):
        rank = len(rows)
        for kind,x,py,w,h,angle in geometry(mask,tolerance):
            turn = math.radians(angle)
            c,s = math.cos(turn),math.sin(turn)
            rows.append((kind,x-.55*(c+s),py+.55*(c-s),w+.07,h+.07,angle,0,0,*color,255,5,rank,0))

    rows.extend(underpaint(path,.089))
    paint(solid & ~paper & ~gold,(0,0,0),1.85)
    paint(paper,(255,255,255),1.15)
    paint(gold,(221,155,57),1.7)
    paint(rope,(165,108,63),1.9)
    for region,edges in ((paper,(0,46,90,134,178)),(gold,(506,560,*range(572,681,12),710))):
        for top,bottom in zip(edges,edges[1:]):
            band = region & (y>=top) & (y<=bottom)
            color = tuple(map(int,np.median(pixels[band,:3],axis=0)))
            paint(band,color,1.65)
    return rows


@cache
def musiclogo(path):
    import numpy as np
    from PIL import Image
    from .materials import geometry

    with Image.open(path) as image:
        pixels = np.asarray(image.convert("RGBA"))
    visible = pixels[:,:,3]>=96
    light = pixels[:,:,:3].mean(2)
    plaque = visible.copy()
    gap = np.flatnonzero(~visible.any(axis=1))
    middle = len(visible)//2
    split = min(gap,key=lambda row:abs(row-middle))
    plaque[split:] = False
    layers = ((plaque,(255,255,255)),(visible&(light>80)&(light<195),(175,173,173)),
              (visible&(light<112),(36,31,32)))
    rows = []
    for rank,(mask,color) in enumerate(layers):
        rows.extend((*row,0,0,*color,255,5,rank,0) for row in geometry(mask,.62))
    return rows


def drawcredits(demo):
    scene = "about"
    group = "art/credits scroll"
    mark = demo.g.group(group)
    strings = json.loads((root / "content/locales/en.json").read_bytes())
    desktop = root / "src/CutTheRopeDX.Desktop/CutTheRopeDX.Desktop.csproj"
    version = xml.parse(desktop).findtext(".//VersionPrefix")
    heading = "Cut the Rope DX ver. "+version

    lines = []

    def line(text,y,size=11.5):
        lines.append((text,y,size))

    line(heading,252)
    line("A fan-made port of Cut the Rope DX for Geometry Dash.",221)
    line("https://github.com/sogful/cuttherope-dxe",204)
    line("For more fun, visit https://ctrhome.github.io",187)
    line("and https://candies.monster!",170)
    line("Originally developed and published by ZeptoLab.",136)
    line("Cut the Rope DX credits",102)
    line("https://github.com/yell0wsuit/cuttherope-dx/",85)
    y = 51
    line("Project lead: yell0wsuit",y)
    y -= 27
    for key in ("ABOUT_FANWORK_TEAM","ABOUT_FANWORK_MEMBERS"):
        for part in strings[key].strip().splitlines():
            if part:
                line(part,y)
            y -= 17
        y -= 10

    for key,sprite in (("ABOUT_TEXT","menu_logo#1"),("ABOUT_SPECIAL_THANKS","menu_logo#2")):
        if sprite in demo.catalog:
            art = musiclogo(demo.data/demo.catalog[sprite]["source"]) if sprite=="menu_logo#2" else None
            demo.sprite(scene,sprite,284.5,y-16,68,32,(mark,),geometry=art)
            y -= 48
        for part in strings[key].strip().splitlines():
            for row in textwrap.wrap(part,51) or [""]:
                if row:
                    line(row,y)
                y -= 15
        y -= 10

    unlocky = y - 15
    demo.sprite(scene,"menu_buttons#0",284.5,unlocky,111,26,(mark,),z=5)
    from .buttontint import recolor
    linked = recolor(demo,"menu_buttons#0")
    g = demo.g
    g.spawn("about/press unlock",f"button/hold {linked}")
    g.spawn("about/release unlock",f"button/restore {linked}")
    for enabled,caption in enumerate(("Unlock All","Revert")):
        mark = "about/caption "+caption.lower()
        show = "about/show "+caption.lower()
        g.compare("about/refresh unlock","save/all boxes",enabled,show)
        demo.label(scene,caption,284.5,unlocky+1,13,100,False,(group,mark))
        g.toggle(show,"about/caption unlock all",not enabled)
        g.toggle(show,"about/caption revert",bool(enabled))
        change = "about/set unlock "+str(enabled)
        g.compare("about/choose unlock","credits prior unlock",1-enabled,change)
        g.assign(change,"save/all boxes",enabled)
        g.spawn(change,"about/refresh unlock",.01)
        g.spawn(change,"save/request",.03)
    band = 16
    swaps = creditglyphs(demo,lines,group,band)
    creditroll(demo.g).build(group,94-y,band,swaps,unlocky)


#//////////////////////////////////////////////////////////////////////#


def dxpositions(text,y,size):
    _,faces,_,_ = vectorbackend()
    _,font = faces[0]
    ref = outlineshape("Ag",None).bounds
    height = ref[3]-ref[1]
    number = outlineshape("0123456789",None).bounds
    digitheight = number[3]-number[1]
    glyphs = font.glyphIndexesForString(text)
    advances = [p.x() for p in font.advancesForGlyphIndexes(glyphs)]
    width = sum(advances)
    scale = min(size/height,277/width)
    left = 284.5-width*scale/2
    bounds = outlineshape(text,None).bounds
    baseline = y+(bounds[1]+bounds[3])*scale/2
    for char,advance in zip(text,advances,strict=True):
        if not char.isspace():
            xmin,ymin,xmax,ymax = outlineshape(char,None).bounds
            x = left+(xmin+xmax)*scale/2
            center = baseline-(ymin+ymax)*scale/2
            reference = digitheight if char.isdecimal() else height
            yield char,x,center,max(reference,ymax-ymin)*scale
        left += advance*scale


def creditglyphs(demo,lines,scrollgroup,step):
    from .fontatlas import covered, emheight, inkrows, positions

    slots = {}
    swaps = {}
    originals = []
    reused = set()
    render = partial(inkrows,detail=2.7,corner=4) if demo.font6 else None
    for text,y,size in lines:
        if demo.font6:
            if not covered(text):
                demo.label("about",text,284.5,y,size,277,False,(scrollgroup,),color="000000")
                continue
            letters = ((ch,x,cy,scale*emheight) for ch,x,cy,scale in positions(text,284.5,y,size,277))
        else:
            letters = dxpositions(text,y,size)
        for char,x,center,height in letters:
            copies = slots.setdefault((char,height),[])
            reuse = next((s for s in copies if s["y"]-center > 344+step),None)
            if reuse is None:
                name = f"art/credit letter {len(originals)+1}"
                originals.append((name,char,x,center,height))
                copies.append({"name":name,"startx":x,"starty":center,"x":x,"y":center})
            else:
                reused.add(reuse["name"])
                threshold = math.ceil((377-reuse["y"])/step)
                dx = round(x-reuse["startx"])-round(reuse["x"]-reuse["startx"])
                dy = round(center-reuse["starty"])-round(reuse["y"]-reuse["starty"])
                swaps.setdefault(threshold,[]).append((reuse["name"],dx,dy))
                reuse.update(x=x,y=center)
    for name,char,x,center,height in originals:
        groups = (scrollgroup,name) if name in reused else (scrollgroup,)
        demo.label("about",char,x,center,height,277,False,groups,color="000000",render=render)
    return swaps


#//////////////////////////////////////////////////////////////////////#


class creditroll(roundbuilder):
    def __init__(self,graph):
        self.g = graph

    def build(self,group,limit,band,swaps,unlocky):
        from .prototype import camera_bottom, pointeroriginx, pointeroriginy
        g = self.g
        scroll = "credits scroll"
        previous = "credits previous"
        mode = "credits mode"
        grab = "about/grab"
        sample = "about/read pointer"
        advance = "about/advance"
        reset = "about/rewind"
        swap = "about/update letters"
        for node,(source,target) in g.routes.items():
            if target=="about":
                g.spawn(node,"about/refresh unlock")
                g.assign(node,mode,1)
                g.assign(node,"credits limit",limit)
                g.spawn(node,"about/tick",1/30)
            if source=="about":
                g.compare(node,"game/one",1,reset)

        g.compare("input/ready","scene",6,grab)
        self.calc(grab,"credits pickup",scroll,2,"mouse y")
        g.assign(grab,mode,2)
        check = "about/check unlock"
        unlock = "about/press unlock"
        self.calc(grab,"credits click y","mouse y",2,"credits painted")
        g.compare(grab,"mouse y",round(pointeroriginy+camera_bottom+4),check,1)
        g.compare(check,"mouse x",round(pointeroriginx+229),"about/unlock right",1)
        g.compare("about/unlock right","mouse x",round(pointeroriginx+340),"about/unlock lower",2)
        g.compare("about/unlock lower","credits click y",round(pointeroriginy+unlocky-12),"about/unlock upper",1)
        g.compare("about/unlock upper","credits click y",round(pointeroriginy+unlocky+12),unlock,2)
        g.assign(unlock,"credits unlock held",1)
        g.compare("about/release","credits unlock held",1,"about/release unlock")
        g.assign("about/release unlock","credits unlock held",0)
        self.calc("about/release unlock","credits prior unlock","save/all boxes")
        g.spawn("about/release unlock","about/choose unlock",.01)
        g.assign(reset,"credits unlock held",0)
        g.compare("game/release",mode,2,"about/release")
        g.compare("about/release","scene",6,sample)
        g.assign("about/release",mode,0)
        g.compare("about/tick","scene",6,"about/frame")
        g.spawn("about/frame","about/tick",1/30)
        g.compare("about/frame",mode,1,"about/scroll clock")
        g.trigger("about/scroll clock",1817,{80:g.item("credits half step"),77:1})
        g.compare("about/scroll clock","credits half step",2,"about/check end")
        g.assign("about/check end","credits half step",0)
        g.compare("about/frame",mode,2,sample)
        g.compare("about/check end",scroll,limit,advance,2)
        g.trigger(advance,1817,{80:g.item(scroll),77:1})

        self.calc(sample,scroll,"mouse y",1,"credits pickup")
        self.calc(sample,"credits distance",scroll,absolute=True)
        self.calc(sample,scroll,scroll,1,"credits distance",.5)
        self.calc(sample,"credits distance",scroll,2,"credits limit")
        self.calc(sample,"credits distance","credits distance",absolute=True)
        self.calc(sample,scroll,scroll,1,"credits limit")
        self.calc(sample,scroll,scroll,2,"credits distance",.5)
        self.calc(sample,"credits pickup",scroll,2,"mouse y")
        g.trigger(reset,1616,{51:g.group("about/tick")})
        g.assign(reset,mode,0)
        g.assign(reset,scroll,0)
        for node in (advance,sample,reset):
            g.spawn(node,"about/position")
        applied = "credits painted"
        decide = "about/choose move"
        g.compare("about/position","credits moving",0,decide)
        self.calc(decide,"credits change",scroll,2,applied)
        self.calc(decide,"credits distance","credits change",absolute=True)
        for label,sign,test in (("up",1,1),("down",-1,2)):
            gate = "about/move "+label
            g.compare(decide,"credits change",0,gate,test)
            g.assign(gate,"credits moving",1)
            self.calc(gate,previous,applied)
            for bit in reversed(range(limit.bit_length())):
                step = 1<<bit
                move = f"about/shift {sign*step}"
                g.compare(gate,"credits distance",step-1,move,1)
                g.move(move,group,0,sign*step)
                g.trigger(move,1817,{80:g.item("credits distance"),77:-step})
            self.calc(gate,applied,scroll)
            g.spawn(gate,swap)
            g.spawn(gate,"about/finish move",.012)
        g.assign("about/finish move","credits moving",0)
        g.spawn("about/finish move","about/position")

        self.calc(swap,"credits old band",previous,factor=band,rounding=2,divide=True)
        self.calc(swap,"credits band",applied,factor=band,rounding=2,divide=True)
        self.calc(swap,"credits band change","credits band",2,"credits old band")
        for label,sign,comparison in (("forward",1,1),("backward",-1,2)):
            gate = "about/letters "+label
            g.compare(swap,"credits band change",0,gate,comparison)
            for boundary,moves in swaps.items():
                check = f"{gate} {boundary}"
                place = check+" place"
                upper,lower = ("credits band","credits old band") if sign==1 else ("credits old band","credits band")
                g.compare(gate,upper,boundary-1,check,1)
                g.compare(check,lower,boundary,place,2)
                for name,x,y in moves:
                    g.move(place,name,x*sign,y*sign)
