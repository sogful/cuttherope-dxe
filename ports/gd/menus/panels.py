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
            if part[0]=="prefix":
                x -= 1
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


trajectory = (
    (41.0, 0.0, 0.0, 2.0524, 2.0524),
    (41.0, -8.0, -1.35, 1.8934, 1.8934),
    (11.0, -87.0, -57.72, 1.3113, 1.3113),
    (74.0, -69.0, 220.19, 0.8586, 0.8586),
    (74.0, -69.0, 520.7, 0.7735, 0.7735),
    (68.0, -66.0, 426.13, 0.5932, 0.5932),
    (67.0, -61.0, 536.17, 0.5654, 0.5654),
    (67.0, -61.0, 490.66, 0.4572, 0.4572),
    (64.0, -59.0, 404.47, 0.3496, 0.3496),
    (57.0, -55.0, 484.67, 0.3496, 0.3496),
    (57.0, -50.0, 397.3, 0.3496, 0.2402),
    (55.0, -47.0, 255.07, 0.3412, 0.2344),
    (55.0, -45.0, 222.28, 0.2183, 0.15),
    (55.0, -43.0, 448.32, 0.2183, 0.15),
    (51.0, -39.0, 422.54, 0.2183, 0.15),
    (50.0, -31.0, 345.27, 0.1263, 0.0868),
    (51.0, -26.0, 298.52, 0.1263, 0.0868),
    (51.0, -26.0, 298.52, 0.1263, 0.0344),
)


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
    from .panelart import atlasline, textatlas
    resources = Path(__file__).resolve().parents[1]/"game"/"Resources"
    message = "okay bye"
    glyphs = textatlas(resources,"bigFont",message)
    width = 10*glyphs.width/glyphs.height
    for kind,x,y,sx,sy,angle,tone in atlasline(resources,"bigFont",message,0,0,10):
        if tone!="15100b":
            g.object(kind,cx-width/2+x,cy+5-y,{6:angle,21:g.tint("ffffff"),24:9,25:101,57:backdrop,
                     64:1,67:1,96:1,121:1,128:sx,129:sy,134:1})
    g.rect(cx,cy,width+3,13,g.tint("000000",.5),(backdrop,),z=9,order=102)
    g.toggle(start,"cursor/display",False)
    g.trigger(start,2899,{162:1,163:1,165:1})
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
    g.spawn(start,blank,.86)
    g.toggle(blank,"quit/travel",False)
    g.compare(blank,"music",0,"quit/silent")
    g.compare(blank,"music",1,"quit/audible")
    g.spawn("quit/silent","quit/finish",.5)
    g.spawn("quit/audible","quit/finish",1.49)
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
    for i,(previous,current) in enumerate(zip(trajectory,trajectory[1:])):
        event = f"quit/flight {i}"
        g.spawn(start,event,.01+.05*i)
        x,y,angle,sx,sy = current
        px,py,turn,oldx,oldy = previous
        dx = round((x-trajectory[0][0])*camera_width/100)-round((px-trajectory[0][0])*camera_width/100)
        dy = round(py*camera_height/114)-round(y*camera_height/114)
        if dx or dy:
            g.move(event,"quit/travel",dx,dy,.05)
        for target,gate in transforms:
            fields = {51:target,71:pivot,10:.05}
            if gate is not None:
                fields[57] = f"{g.group(event)}.{gate}"
            if target!=body and (dx or dy):
                movement = {k:v for k,v in fields.items() if k!=71}
                g.trigger(event,901,{**movement,28:dx,29:dy})
            if (sx,sy)!=(oldx,oldy):
                g.trigger(event,2067,{**fields,150:sx/oldx,151:sy/oldy})
            g.trigger(event,1346,{**fields,68:angle-turn})
