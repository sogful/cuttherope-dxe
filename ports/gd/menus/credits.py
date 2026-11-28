import json
import math
from pathlib import Path
import textwrap
import xml.etree.ElementTree as xml

from .menutext import outlineshape, vectorbackend


root = Path(__file__).resolve().parents[3]


#//////////////////////////////////////////////////////////////////////#


def drawcredits(demo):
    scene = "about"
    group = "art/credits scroll"
    mark = demo.g.group(group)
    strings = json.loads((root / "content/locales/en.json").read_bytes())
    desktop = root / "src/CutTheRopeDX.Desktop/CutTheRopeDX.Desktop.csproj"
    version = xml.parse(desktop).findtext(".//VersionPrefix")
    heading, blurb = strings["ABOUT_FANWORK_MAIN"].replace("%versionNo%",version).strip().split("\n\n")
    original, home = strings["ABOUT_FANWORK_PROJECT_NOTE"].strip().split("\n\n")
    logo = Path(__file__).with_name("creditslogo.json")
    demo.catalog["credits logo"] = {"width":146,"height":128,"geometry":str(logo),"layers":[1]}
    demo.sprite(scene,"credits logo",282,297,73,64,(mark,))

    lines = []

    def line(text,y,size=11.5):
        lines.append((text,y,size))

    line(heading,252)
    for i,part in enumerate(textwrap.wrap(blurb,55)):
        line(part,218-i*17)
    line(strings["ABOUT_FANWORK_PROJECT_WEBSITE"],178)
    line(original,140)
    line(home,106)
    line(strings["ABOUT_FANWORK_CTRH_WEBSITE"],84)
    y = 49
    for key in ("ABOUT_FANWORK_LEAD","ABOUT_FANWORK_TEAM","ABOUT_FANWORK_MEMBERS"):
        for part in strings[key].strip().splitlines():
            if part:
                line(part,y)
            y -= 17
        y -= 10

    for key,sprite in (("ABOUT_TEXT","menu_logo#1"),("ABOUT_SPECIAL_THANKS","menu_logo#2")):
        if sprite in demo.catalog:
            demo.sprite(scene,sprite,284.5,y-16,68,32,(mark,))
            y -= 48
        for part in strings[key].strip().splitlines():
            for row in textwrap.wrap(part,51) or [""]:
                if row:
                    line(row,y)
                y -= 15
        y -= 10

    step = 2
    steps = math.ceil((83-y)/step)
    item = demo.g.item("credits scroll")
    swaps = creditglyphs(demo,lines,group,step)
    demo.g.compare("about/tick","scene",6,"about/check scroll")
    for position,moves in swaps.items():
        place = f"about/set letters {position}"
        restore = f"about/restore letters {position}"
        demo.g.compare("about/check scroll","credits scroll",position-1,place)
        demo.g.compare("about/rewind","credits scroll",position-1,restore,1)
        for name,x,y in moves:
            demo.g.move(place,name,x,y)
            demo.g.move(restore,name,-x,-y)
    demo.g.compare("about/check scroll","credits scroll",steps,"about/scroll",2)
    demo.g.move("about/scroll",group,0,step)
    demo.g.trigger("about/scroll",1817,{80:item,77:1})
    demo.g.spawn("about/scroll","about/tick",.31)
    demo.g.trigger("about/rewind",1616,{51:demo.g.group("about/tick")})
    for i in reversed(range(steps.bit_length())):
        offset = 1 << i
        check = f"about/rewind bit {i}"
        restore = f"about/restore offset {offset}"
        demo.g.compare(check,"credits scroll",offset-1,restore,1)
        demo.g.move(restore,group,0,-step*offset)
        demo.g.trigger(restore,1817,{80:item,77:-offset})
        if i:
            demo.g.spawn(check,f"about/rewind bit {i-1}",.04)
    demo.g.spawn("about/rewind",f"about/rewind bit {steps.bit_length()-1}",.04)
    for node,(source,target) in demo.g.routes.items():
        if target == scene:
            demo.g.spawn(node,"about/tick",1.5)
        if source == scene:
            demo.g.spawn(node,"about/rewind")


#//////////////////////////////////////////////////////////////////////#


def creditglyphs(demo,lines,scrollgroup,step):
    _,faces,_,_ = vectorbackend()
    _,font = faces[0]
    ref = outlineshape("Ag",None).bounds
    height = ref[3]-ref[1]
    number = outlineshape("0123456789",None).bounds
    digitheight = number[3]-number[1]
    slots = {}
    swaps = {}
    count = 0
    for text,y,size in lines:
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
                key = char,scale
                copies = slots.setdefault(key,[])
                reuse = next((s for s in copies if s["y"]-center > 344),None)
                if reuse is None:
                    count += 1
                    name = f"art/credit letter {count}"
                    reference = digitheight if char.isdecimal() else height
                    demo.label("about",char,x,center,max(reference,ymax-ymin)*scale,277,False,
                               (scrollgroup,name),color="000000")
                    copies.append({"name":name,"startx":x,"starty":center,"x":x,"y":center})
                else:
                    threshold = math.ceil((377-reuse["y"])/step)
                    dx = round(x-reuse["startx"])-round(reuse["x"]-reuse["startx"])
                    dy = round(center-reuse["starty"])-round(reuse["y"]-reuse["starty"])
                    swaps.setdefault(threshold,[]).append((reuse["name"],dx,dy))
                    reuse.update(x=x,y=center)
            left += advance*scale
    return swaps
