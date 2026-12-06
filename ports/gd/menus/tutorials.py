import collections
import json
from pathlib import Path
import xml.etree.ElementTree as xml

from . import roundlayers
from .menutext import font_samples, outlineshape


root = Path(__file__).resolve().parents[3]
center = (284,206)


def splitcaption(text, width, size, language, font6=False):
    from .fontatlas import covered, emheight, layout

    sample = outlineshape(font_samples.get(language,"Ag"),language).bounds
    unit = size/(sample[3]-sample[1])
    words = text.replace("*","").split()
    ideographs = language in ("ja","zh","zh_tw") and len(words)==1
    pieces = list(words[0]) if ideographs else words
    glue = "" if ideographs else " "
    lines = []
    current = ""
    for piece in pieces:
        candidate = glue.join((current,piece)) if current else piece
        if font6 and covered(candidate):
            bounds = layout(candidate)[1]
            span = (bounds[2]-bounds[0])*size/emheight
        else:
            bounds = outlineshape(candidate,language).bounds
            span = (bounds[2]-bounds[0])*unit
        if current and span>width:
            lines.append(current)
            current = piece
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


#//////////////////////////////////////////////////////////////////////#


def placeletters(demo,line,x,y,size,width,marks,slots,letters,load,unload):
    from .fontatlas import emheight, positions

    g = demo.g
    for char,px,py,factor in positions(line,x,y,size,width):
        height = max(.25,round(factor*emheight*4)/4)
        letter = (tuple(marks[1:]),char,height)
        slot = (*letter,letters[letter])
        letters[letter] += 1
        if slot not in slots:
            name = f"tutorial/shared ink {len(slots)+1}"
            slots[slot] = name,px,py
            ink = (demo.viewgroup("rainbow"),*(g.group(mark) for mark in (*marks[1:],name)))
            groups = ".".join(map(str,ink))
            for row in demo.inkrows(char,px,py,height,g.tint("000000")):
                g.objects.append({**row,57:groups,24:roundlayers.tutorialtext,121:1,134:1})
            g.toggle("boot/start",name,False)
        name,ox,oy = slots[slot]
        dx,dy = round(px-ox),round(py-oy)
        g.toggle(load,name,True)
        g.toggle(unload,name,False)
        if dx or dy:
            g.move(load,name,dx,dy)
            g.move(unload,name,-dx,-dy)


def buildtutorials(builder):
    from .fontatlas import covered
    from .gameplay import mapdoc

    demo,g = builder.demo,builder.g
    locales = {code:json.loads((root/f"content/locales/{code}.json").read_bytes()).get("TUTORIAL_TEXTS",{})
               for code in demo.locales}
    slots = {}
    for index in range(1,101):
        doc = mapdoc(index)
        bylocale = collections.defaultdict(list)
        for node in doc.findall("./layer/*"):
            if node.tag.startswith("tutorial"):
                bylocale[node.get("locale","en").lower().replace("-","_")].append(node)
        if not bylocale["en"]:
            continue
        size = doc.find("./layer/map")
        width,height = (int(size.get(axis)) for axis in ("width","height"))
        scale = min(320/height,569/width)
        group = f"tutorial/level {index}"
        init,clear = f"level data/load {index}",f"level data/clear {index}"
        g.toggle("boot/start",group,False)
        g.toggle(init,group,True)
        g.toggle(clear,group,False)
        positions = {}
        for code in demo.locales:
            ordinal = collections.Counter()
            letters = collections.Counter()
            load,unload = f"tutorial/show {index} {code}",f"tutorial/hide {index} {code}"
            fallback = "zh" if code=="zh_tw" else "en"
            nodes = bylocale.get(code) or bylocale.get(fallback) or bylocale["en"]
            for node in nodes:
                x = center[0]+(float(node.get("x"))-width/2)*scale
                y = center[1]+(height/2-float(node.get("y")))*scale
                marks = [group]
                if node.get("showOn")=="bubbled":
                    marks.append("tutorial/bubble tip")
                else:
                    marks.append("tutorial/initial")
                if node.tag=="tutorialText":
                    key = node.get("text")
                    text = locales[code].get(key) or locales["en"][key]
                    span = min(float(node.get("width"))*scale,569-x)
                    fontsize = 12*scale/(2/3)
                    lines = splitcaption(text,span,fontsize,code,demo.font6)
                    groups = (demo.viewgroup("rainbow"),g.group("locale/"+code),*(g.group(mark) for mark in marks))
                    hidden = demo.langpark[code] if code!="en" else 0
                    for number,line in enumerate(lines):
                        cy = y-(number+.5)*fontsize*1.43-fontsize*.4+demo.park["rainbow"]+hidden
                        if demo.font6 and len(demo.locales)>1 and covered(line):
                            placeletters(demo,line,x+span/2,cy-hidden,fontsize,span,marks,
                                         slots,letters,load,unload)
                            continue
                        for row in demo.inkrows(line,x+span/2,cy,fontsize,g.tint("000000"),span,code):
                            g.objects.append({**row,57:".".join(map(str,groups)),24:roundlayers.tutorialtext,121:1,134:1})
                    continue
                frame = int(node.tag[8:])-1
                if frame==9:
                    marks.append("tutorial/gesture")
                rank = ordinal[frame]
                ordinal[frame] += 1
                angle = 10 if node.get("special")=="2" else float(node.get("angle",0))
                key = frame,rank,angle
                name = f"tutorial/level {index} sign {frame} {rank} {angle:g}"
                if key not in positions:
                    sprite = f"tutorial_signs#{frame}"
                    art = demo.catalog[sprite]
                    factor = scale/3
                    builder.sprite(sprite,x,y,art["width"]*factor,art["height"]*factor,(*marks,name),roundlayers.tutorialsign,angle)
                    positions[key] = x,y
                    g.toggle("boot/start",name,False)
                dx,dy = (round(a-b) for a,b in zip((x,y),positions[key],strict=True))
                g.toggle(load,name,True)
                g.toggle(unload,name,False)
                if dx or dy:
                    g.move(load,name,dx,dy)
                    g.move(unload,name,-dx,-dy)
            if ordinal or letters:
                codeindex = demo.locales.index(code)
                g.compare(init,"language",codeindex,load)
                g.compare(clear,"tutorial/language",codeindex,unload)
        builder.calc(init,"tutorial/language","language")
        clock = group+" clock"
        g.assign(init,"tutorial/time",0)
        g.compare("game/visual contacts","game/layout",index,clock)
        g.compare("game/outcome motion","game/layout",index,clock)
        g.trigger(clock,1817,{80:g.item("tutorial/time"),77:1})
        initial = g.group("tutorial/initial")
        g.trigger(init,1007,{51:initial,35:0,10:0})
        fadein,fadeout = group+" fade in",group+" fade out"
        g.compare(clock,"tutorial/time",1,fadein)
        g.trigger(fadein,1007,{51:initial,35:1,10:1})
        g.compare(clock,"tutorial/time",330 if index==1 else 180,fadeout)
        g.trigger(fadeout,1007,{51:initial,35:0,10:.5})

    tip = "tutorial/bubble tip"
    g.assign("level data/load 5","tutorial/bubble shown",0)
    g.trigger("level data/load 5",1007,{51:g.group(tip),35:0,10:0})
    g.toggle("level data/load 5",tip,False)
    g.trigger("game/pop bubble",1007,{51:g.group(tip),35:0,10:.5})
    g.compare("tutorial/level 5 clock","game/float",1,"tutorial/check area")
    area = (133,0,186,133)
    mapwidth,mapheight = 320,480
    scale = 2/3
    left,top,w,h = area
    bounds = (("posx",(left-mapwidth/2)*scale,1),("posx",(left+w-mapwidth/2)*scale,2),
              ("posy",(mapheight/2-top-h)*scale,1),("posy",(mapheight/2-top)*scale,2))
    previous = "tutorial/check area"
    for i,(item,value,mode) in enumerate(bounds):
        node = f"tutorial/area edge {i}"
        g.compare(previous,item,round(value),node,mode)
        previous = node
    reveal = "tutorial/reveal bubble tip"
    g.compare(previous,"tutorial/bubble shown",0,reveal)
    g.assign(reveal,"tutorial/bubble shown",1)
    g.toggle(reveal,tip,True)
    g.trigger(reveal,1007,{51:g.group(tip),35:1,10:1})
    drawgesture(builder)


#//////////////////////////////////////////////////////////////////////#


def drawgesture(builder):
    from .presentation import unit

    g = builder.g
    group = "tutorial/gesture"
    clock = "tutorial/level 1 clock"
    init,clear = "level data/load 1","level data/clear 1"
    g.assign(init,"tutorial/gesture x",0)
    g.trigger(init,1007,{51:g.group(group),35:0,10:0})
    values = set()
    for repeat in range(2):
        offset = repeat*93
        for tick,opacity,duration in ((1,1,.5),(78,0,.5)):
            node = f"tutorial/hand fade {offset+tick}"
            g.compare(clock,"tutorial/time",offset+tick,node)
            g.trigger(node,1007,{51:g.group(group),35:opacity,10:duration})
        last = 0
        for tick in range(1,31):
            distance = 230*(tick/15)**2 if tick<=15 else 440-210*((30-tick)/15)**2
            value = round(distance*unit)
            if value==last:
                continue
            node = f"tutorial/hand move {offset+45+tick}"
            g.compare(clock,"tutorial/time",offset+45+tick,node)
            g.move(node,group,value-last,0)
            g.assign(node,"tutorial/gesture x",value)
            values.add(value)
            last = value
        node = f"tutorial/hand reset {repeat}"
        g.compare(clock,"tutorial/time",offset+93,node)
        g.move(node,group,-last,0)
        g.assign(node,"tutorial/gesture x",0)
    for value in sorted(values):
        node = f"tutorial/rewind hand {value}"
        g.compare(clear,"tutorial/gesture x",value,node)
        g.move(node,group,-value,0)

