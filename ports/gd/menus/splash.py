from collections import defaultdict
import colorsys
from functools import cache
import json
from pathlib import Path

from ..textures.rectangles import join
from ..textures.review.splashdata import splashgallery


@cache
def hsv(red,green,blue):
    hue,sat,value = colorsys.rgb_to_hsv(red/255,green/255,blue/255)
    return f"{hue*360:.4f}a{sat:.5f}a{value:.5f}a0a0"


def disclaimer(g,center,bottom,height,group):
    from .menutext import outlineshape,vectorbackend
    from .prototype import root

    lines = json.loads((root/"content/locales/en.json").read_bytes())["STARTUP_LEGAL_DISCLAIMER"].splitlines()
    _,faces,_,objects = vectorbackend()
    font = faces[0][1]
    unit = .65*height/1440
    scale = 72*unit/(font.ascent()+font.descent())
    lineheight = 77*unit
    baseline = bottom+height*34/540+(len(lines)-1)*lineheight
    color = g.tint("3c3c3c")
    for line in lines:
        shape = outlineshape(line,"en")
        left,_,right,_ = shape.bounds
        origin = complex(center-(left+right)*scale/2,baseline)
        for part in objects(shape.simplify(.17/scale),scale,origin,color,.1/scale):
            pairs = part.rstrip(";").split(",")
            row = {int(k):float(v) if "." in v else int(v) for k,v in zip(pairs[::2],pairs[1::2])}
            g.objects.append({**row,20:1,24:11,25:3500,57:group,64:1,67:1,96:1,121:1,134:1})
        baseline -= lineheight


def opening(demo):
    from .prototype import camera_bottom,camera_height,camera_width,originx,originy,states

    private = Path(__file__).resolve().parents[3]/".claude/gd/textures/review"
    data,index = splashgallery(private)
    g = demo.g
    frames = [f for f in index["frames"] if f["name"]=="ZeptoLab logo"]
    allart,art,legal = (g.group("art/intro "+s) for s in ("screen","logo","disclaimer"))
    top = originy+camera_bottom+camera_height
    factor = camera_height/540
    g.rect(originx+camera_width/2,top-camera_height/2,camera_width+4,camera_height+4,
           g.tint("ffffff"),(allart,),11,3000)
    stations = {}
    def rows(frame):
        key = frame["geometry"]
        if key not in stations:
            stations[key] = {layer:join(parts) for layer,parts in json.loads((data/key).read_bytes())["layers"].items()}
        for layer in frame["layers"]:
            yield from stations[key][str(layer)]

    def draw(row,left,y,groups,order):
        kind,cx,cy,sx,sy,angle,flipx,flipy,r,green,b,alpha,_,rank = row
        flags = {k:v for k,v in ((4,flipx),(5,flipy),(6,angle)) if v}
        g.object(kind,originx+(left+cx)*factor,top-(y+cy)*factor,{
            **flags,20:1,21:alpha,24:11,25:order+rank,41:1,43:hsv(r,green,b),
            57:".".join(map(str,groups)),64:1,67:1,96:1,121:1,128:sx*factor,129:sy*factor,134:1})

    memberships = defaultdict(list)
    for i,frame in enumerate(frames):
        repetitions = defaultdict(int)
        for row in rows(frame):
            shape = tuple(row[:14])
            key = (*frame["crop"],shape,repetitions[shape])
            repetitions[shape] += 1
            memberships[key].append(i)
    shelves = []
    sets = defaultdict(list)
    totals = defaultdict(int)
    def shelve(part,mask):
        if totals[mask]%128==0:
            slot = len(shelves)
            name = f"art/intro shelf {slot+1}"
            dx = 18500+650*(slot%37)
            dy = 27500+850*(slot//37)
            shelves.append((name,dx,dy))
            sets[mask].append(shelves[-1])
        name,dx,dy = sets[mask][-1]
        totals[mask] += 1
        part[2] += dx
        part[3] += dy
        part[57] = f"{part[57]}.{g.group(name)}"

    for (left,y,row,_),seen in memberships.items():
        draw(row,left,y,(art,),3002)
        shelve(g.objects[-1],tuple(seen))
    start = len(g.objects)
    disclaimer(g,originx+camera_width/2,originy+camera_bottom,camera_height,legal)
    for part in g.objects[start:]:
        shelve(part,tuple(range(len(frames))))

    def movebanks(node,previous,current):
        for mask,banks in sets.items():
            if (previous in mask)==(current in mask):
                continue
            direction = -1 if current in mask else 1
            for name,dx,dy in banks:
                g.move(node,name,direction*dx,direction*dy)

    g.assign("boot/start","scene",0)
    g.assign("boot/start","intro playing",1)
    g.assign("boot/start","intro pose",0)
    for i,frame in enumerate(frames):
        event = f"intro/pose {i+1}"
        tick = f"intro/tick {i+1}"
        g.spawn("boot/start",tick,frame["tick"]/60+.02)
        g.compare(tick,"intro playing",1,event)
        g.assign(event,"intro pose",i+1)
        movebanks(event,i-1,i)
        clear = f"intro/park pose {i+1}"
        g.compare("intro/show home","intro pose",i+1,clear)
        movebanks(clear,i,-1)
    end = frames[-1]["tick"]/60+frames[-1]["duration"]
    def alpha(event,group,value,duration):
        g.trigger(event,1007,{51:group,35:value,10:duration})
    for key,group,duration in (("bottle",art,.31),("caption",legal,.25)):
        event = "intro/fade "+key
        tick = "intro/check "+key
        g.spawn("boot/start",tick,end-duration)
        g.compare(tick,"intro playing",1,event)
        alpha(event,group,0,duration)
    g.spawn("boot/start","intro/finish",end)
    g.compare("input/click","intro playing",1,"intro/leave")
    g.compare("intro/finish","intro playing",1,"intro/leave")
    g.assign("intro/leave","intro playing",0)
    fade = g.group("art/intro curtain")
    g.rect(originx+camera_width/2,top-camera_height/2,camera_width+4,camera_height+4,
           g.tint("000000"),(fade,),11,6500)
    alpha("boot/start",fade,0,0)
    alpha("intro/leave",fade,1,.2)
    g.spawn("intro/leave","intro/show home",.2)
    g.toggle("intro/show home","art/intro screen",False)
    g.move("intro/show home","art/intro screen",0,12800)
    alpha("intro/show home",fade,0,.2)
    g.spawn("intro/show home","intro/ready",.2)
    g.move("intro/ready","art/intro curtain",0,12800)
    g.assign("intro/ready","scene",states["home"])
