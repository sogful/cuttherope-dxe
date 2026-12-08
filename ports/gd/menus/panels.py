from functools import cache
import gzip
import json
from pathlib import Path

from .fontatlas import covered
from .menutext import nativefontrows, outlineshape
from .trace import objects
from .splash import hsv


@cache
def artwork(name):
    return json.loads(gzip.decompress(Path(__file__).with_name(name+"-panel.json.gz").read_bytes()))


def draw(g,name,left,top,groups,order,z=11):
    if name=="inputs":
        from .panelart import transform
        rows = artwork("disclosure")+transform(artwork("warning"),148.5,193,.75)
    else:
        rows = artwork(name)
    for i,(kind,x,y,sx,sy,angle,color,*part) in enumerate(rows):
        if name=="inputs" and not part:
            x += 5.15
            y -= 25.06
        fields = {6:angle,21:255,41:1,43:hsv(*bytes.fromhex(color)),24:z,25:order+i,64:1,67:1,96:1,
                  121:1,128:sx,129:sy,134:1}
        membership = groups
        if part:
            membership = (*groups,g.group("art/custom prompt "+part[0]))
            if color=="fffffe":
                fields[21] = g.tint(color)
                fields.pop(41)
                fields.pop(43)
        if membership:
            fields[57] = ".".join(map(str,membership))
        g.object(kind,left+x,top-y,fields)


def letters(words,x,ys,code,color):
    native = []
    curves = []
    for text,y in zip(words,ys):
        if covered(text):
            native.extend(nativefontrows(text,x,y,16,color,145,code))
        else:
            shape = outlineshape(text,code)
            l,t,r,b = shape.bounds
            scale = min(14/(b-t),145/(r-l))
            curves.append((shape,scale,complex(x-(l+r)*scale/2,y+(t+b)*scale/2)))
    tolerance = .28
    while True:
        rows = native.copy()
        for shape,scale,origin in curves:
            for obj in objects(shape.simplify(tolerance/scale),scale,origin,color,.3):
                p = obj.rstrip(";").split(",")
                rows.append({int(k):float(v) if "." in v else int(v) for k,v in zip(p[::2],p[1::2])})
        if len(rows)+len(artwork("quit"))<1498:
            return rows
        tolerance *= 1.25


def fling(demo):
    from .prototype import originx,originy,camera_bottom,camera_height,camera_width

    g = demo.g
    cx,cy = originx+camera_width/2,originy+camera_bottom+camera_height/2
    park = 3200
    start = "quit/throw menu"
    blank = "quit/empty screen"
    body = g.group("quit/printed home")
    pivot = g.group("quit/paper center")
    travel = g.group("quit/travel")
    backdrop = g.group("quit/black backdrop")
    g.rect(cx,cy,camera_width*4,camera_height*4,g.tint("000000"),(backdrop,),z=9,order=100)
    g.toggle("boot/start","quit/black backdrop",False)
    g.toggle(start,"quit/black backdrop",True)
    for layer in ("home","backdrop","ribbons","shadow","logo"):
        g.toggle(start,"art/"+layer,False)
    g.toggle(start,"cursor/mouse artwork",False)
    g.object(2016,cx,cy+park,{57:f"{pivot}.{travel}",155:1})
    draw(g,"quit",originx,cy+park+camera_height/2,(body,travel),110,z=9)
    g.spawn("quit/end level",demo.route("quit","home"))
    g.spawn("quit/end level",start,.346)
    g.assign(start,"menu transition",1)
    g.assign(start,"scene",0)
    g.move(start,"quit/travel",0,-park)
    airborne = "quit/lift paper"
    recede = "quit/turn away"
    g.spawn(start,airborne,.015)
    g.spawn(airborne,recede,.25)
    g.spawn(recede,blank,.39)
    g.move(airborne,"quit/travel",-16,48,.25)
    g.move(recede,"quit/travel",128,163,.39)
    g.toggle(blank,"quit/travel",False)
    g.spawn(blank,"quit/finish",.5)
    g.trigger("quit/finish",3600,{71:g.group("camera/frame center"),460:1,461:1,487:1})
    transforms = [(body,None)]
    white = g.tint("ffffff")
    ylabels = [cy+park+camera_height/2-v for v in (200,240,280)]
    for i,code in enumerate(demo.locales):
        name = "quit/printed "+code
        group = g.group(name)
        g.toggle("boot/start",name,False)
        show = name+" show"
        g.compare(start,"language",i,show)
        g.toggle(show,name,True)
        g.move(show,name,0,-park)
        g.toggle(blank,name,False)
        words = [demo.translations[code][key] for key in ("play","settings","exit")]
        for row in letters(words,cx,ylabels,code,white):
            g.objects.append({**row,24:11,25:190+row.get(25,0),57:group,121:1,134:1})
        transforms.append((group,g.group("captions/enabled "+code) if len(demo.locales)>1 else None))
    for target,gate in transforms:
        for event,degrees,sx,sy,dt in ((airborne,-12,.9,.66,.25),(recede,53,.14,.052,.39)):
            fields = {51:target,71:pivot,10:dt}
            if gate is not None:
                fields[57] = f"{g.group(event)}.{gate}"
            if target!=body:
                dx,dy = (-16,48) if event==airborne else (128,163)
                movement = {k:v for k,v in fields.items() if k!=71}
                g.trigger(event,901,{**movement,28:dx,29:dy})
            g.trigger(event,2067,{**fields,150:sx,151:sy})
            g.trigger(event,1346,{**fields,68:degrees})
