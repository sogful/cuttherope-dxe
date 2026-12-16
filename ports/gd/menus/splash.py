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


def reviewed(data,index,selection=None):
    import zipfile
    from ..textures.review import splashdata

    frames = [frame for frame in index["frames"] if frame["name"]=="ZeptoLab logo"]
    if not frames:
        return []
    file = data.parent/"issues.json"
    tags = json.loads(file.read_bytes()) if file.exists() else {}
    if not selection and not tags and all(f["geometry"]=="stations/0.json" for f in frames):
        return []
    with zipfile.ZipFile(Path(splashdata.__file__).with_name("zeptolab.zip")) as archive:
        originals = json.loads(archive.read("data/stations/0.json"))["layers"]
    stations = {}
    result = []
    for i,frame in enumerate(frames):
        if selection and selection[0]==frame["id"]:
            layers = selection[1]
            changed = True
        else:
            name = frame["geometry"]
            if name not in stations:
                stations[name] = json.loads((data/name).read_bytes())["layers"]
            layers = stations[name]
            changed = "Perfect" in tags.get(frame["id"],{}).get("tags",())
        ids = [str(k) for k in frame["layers"]]
        if changed or any(layers[k]!=originals.get(k) for k in ids):
            end = frames[i+1]["tick"]/60 if i+1<len(frames) else None
            result.append((frame["tick"]/60,end,frame["crop"],[r for k in ids for r in join(layers[k])]))
    return result


def sequence(g,data,index,cx,top,width,height,selection=None,halfrate=False,variantfilter=None):
    from .prototype import root
    from .splashtimeline import movingparts

    counts = defaultdict(int)
    banks = {}
    def shelve(row,event,part=None):
        key = (event,part) if part else (event,counts[event]//128)
        if key not in banks:
            slot = len(banks)
            name = f"art/intro shelf {slot+1}"
            dx = 18500+650*(slot%37)
            dy = 27500+850*(slot//37)
            banks[key] = g.group(name),dx,dy
            g.move(event,name,-dx,-dy)
            g.move("save/rewind intro",name,dx,dy)
        bank,dx,dy = banks[key]
        if not part:
            counts[event] += 1
        row[2] += dx
        row[3] += dy
        row[57] = f"{row[57]}.{bank}"

    end = movingparts(g,root,cx,top,height,shelve,variantfilter)
    ink = g.group("art/intro ink")
    factor = height/540
    frames = reviewed(data,index,selection)
    if halfrate:
        reduced = []
        i = 0
        while i<len(frames):
            start,stop,crop,rows = frames[i]
            if i+1<len(frames) and stop is not None and abs(stop-frames[i+1][0])<.0001:
                stop = frames[i+1][1]
                i += 1
            reduced.append((start,stop,crop,rows))
            i += 1
        frames = reduced
    for i,(start,stop,(left,upper),rows) in enumerate(frames):
        if variantfilter:
            rows, = variantfilter(f"intro review {i+1}",[rows],factor)
        event = f"intro/review {i+1}"
        group = f"art/intro review {i+1}"
        part = g.group(group)
        g.spawn("intro/start",event+" clock",start+.025)
        g.spawn(event+" clock",event)
        g.trigger(event,1007,{51:g.group("art/intro native"),35:0,10:0})
        for row in rows:
            kind,x,y,sx,sy,angle,fx,fy,r,green,b,alpha,_,rank,_ = row
            flags = {k:v for k,v in ((4,fx),(5,fy),(6,angle)) if v}
            g.object(kind,cx-width/2+(left+x)*factor,top-(upper+y)*factor,{
                **flags,20:1,21:alpha,24:11,25:3420+min(rank,70),41:1,43:hsv(r,green,b),
                57:f"{ink}.{part}",64:1,67:1,96:1,121:1,128:sx*factor,129:sy*factor,134:1})
            shelve(g.objects[-1],event)
        if stop is not None:
            hide = event+" return"
            g.spawn("intro/start",hide+" clock",stop+.025)
            g.spawn(hide+" clock",hide)
            g.toggle(hide,group,False)
            g.move(hide,group,0,5000)
            g.toggle("save/resume",group,True)
            g.move("save/rewind intro",group,0,-5000)
            if all(abs(stop-nextstart)>.0001 for nextstart,*_ in frames):
                g.trigger(hide,1007,{51:g.group("art/intro native"),35:1,10:0})
    return end,shelve


def opening(demo,gallery=None,selection=None):
    from .prototype import camera_bottom,camera_height,camera_width,originx,originy,states

    private = Path(__file__).resolve().parents[3]/".claude/gd/textures/review"
    data,index = gallery or splashgallery(private)
    g = demo.g
    cx = originx+camera_width/2
    top = originy+camera_bottom+camera_height
    cy = top-camera_height/2
    white = g.tint("ffffff")
    paper = g.group("art/intro screen")
    wipe = g.group("art/intro white fade")
    black = g.group("art/intro curtain")

    def alpha(node,group,value,time=0):
        g.trigger(node,1007,{51:group,35:value,10:time})

    def card(group,color,order):
        g.rect(cx,cy,camera_width+36,camera_height+36,color,(group,),11,order)

    card(paper,white,3000)
    card(wipe,white,6200)
    card(black,g.tint("000000"),6500)
    g.spawn("boot/start","intro/start")
    g.spawn("save/resume","save/rewind intro",.01)
    g.spawn("save/resume","intro/start",.85)
    g.move("save/resume","art/intro curtain",0,-12800)
    alpha("save/resume",black,1)
    alpha("save/resume",wipe,0)
    alpha("save/resume",g.group("art/intro native"),1)
    alpha("intro/start",wipe,0)
    alpha("intro/start",black,1)
    g.spawn("intro/start","intro/opening frame",.025)
    g.compare("intro/opening frame","intro playing",1,"intro/fade from black")
    alpha("intro/fade from black",black,0,.35)
    g.assign("intro/start","scene",0)
    g.assign("intro/start","intro playing",1)
    end,shelve = sequence(g,data,index,cx,top,camera_width,camera_height,selection,
                          getattr(demo,"halfrate",False),getattr(demo,"variantfilter",None))
    start = len(g.objects)
    disclaimer(g,cx,top-camera_height,camera_height,g.group("art/intro ink"))
    for row in g.objects[start:]:
        shelve(row,"intro/key 0")

    g.spawn("intro/start","intro/last hold",.025+end-.75)
    g.compare("intro/last hold","intro playing",1,"intro/clear to white")
    alpha("intro/clear to white",wipe,1,.75)
    g.spawn("intro/start","intro/finish",.025+end)
    g.compare("input/click","intro playing",1,"intro/leave")
    g.compare("intro/finish","intro playing",1,"intro/leave")
    g.assign("intro/leave","intro playing",0)
    alpha("intro/leave",black,1,.2)
    if gallery is None:
        customscreen(g,cx,cy,camera_width,camera_height,black)
    else:
        g.spawn("intro/leave","intro/show home",.2)
    for name in ("art/intro ink","art/intro screen","art/intro white fade"):
        g.toggle("save/resume",name,True)
        g.move("save/rewind intro",name,0,-12800)
        g.toggle("intro/show home",name,False)
        g.move("intro/show home",name,0,12800)
    alpha("intro/show home",black,0,.2)
    g.spawn("intro/show home","intro/ready",.2)
    g.move("intro/ready","art/intro curtain",0,12800)
    g.assign("intro/ready","scene",states["home"])


#//////////////////////////////////////////////////////////////////////#


def customscreen(g,cx,cy,width,height,curtain):
    from .panels import draw
    y = 1800
    distance = y-cy
    anchor = g.group("camera/custom screen")
    guide = "intro/custom screen guide"
    group = (g.group(guide),)
    white = g.tint("ffffff")
    g.object(2016,cx,y,{57:anchor,155:1,371:1,506:1})
    g.rect(cx,y,width+4,height+4,g.tint("000000"),z=-5,order=-32000)
    draw(g,"inputs",cx-width/2,y+height/2,(),5000,z=9)
    g.rect(cx+width/2-46,y-height/2+7,92,14,g.tint("000000",.5),z=9,order=8500)
    for side in (-1,1):
        g.rect(cx,y+side*(height+2)/2,width+4,2,white,group)
        g.rect(cx+side*(width+2)/2,y,2,height,white,group)
    g.text("Custom intro",cx,y+height/2+18,.6,white,group)
    g.toggle("boot/start",guide,False)
    enter = "intro/pan to custom screen"
    leave = "intro/pan to home"
    g.spawn("intro/leave",enter,.2)
    for node,target,dy in ((enter,anchor,distance),(leave,g.group("camera/frame center"),-distance)):
        g.trigger(node,1914,{71:target,155:1,212:1,10:.25})
        g.move(node,"camera/matte",0,dy,.25)
        g.move(node,"art/intro curtain",0,dy,.25)
    g.spawn(enter,"intro/reveal custom screen",.25)
    g.trigger("intro/reveal custom screen",1007,{51:curtain,35:0,10:.2})
    clock = g.item("custom splash clock")
    state = "custom splash state"
    dispatch = "intro/custom splash click"
    pause = "intro/pause custom screen"
    resume = "intro/resume custom screen"
    reveal = "intro/reveal custom screen"
    close = "intro/close custom screen"
    touch = g.group("intro/custom touch area")
    g.object(1816,cx,y,{57:touch,80:4600,128:width/30,129:height/30,155:1})
    quiet = g.group("cursor/touch leave cell")
    mobile = g.group("intro/custom touch down")
    g.text(f"inf_inp:3 4600 {quiet} {quiet} {mobile} {quiet} 1 1",-2100,350,.1)
    g.compare("intro/custom touch down","cursor/mobile",1,dispatch)
    g.spawn("input/click",dispatch)
    g.toggle("boot/start","intro/custom touch area",False)
    g.toggle("boot/start",dispatch,False)
    g.assign("boot/start",state,0)
    g.toggle(reveal,"intro/custom touch area",True)
    g.toggle(reveal,dispatch,True)
    g.assign(reveal,state,1)
    g.edge(reveal,close,3614,{80:clock,467:0,470:1,473:4,474:1,469:1},"timer")
    check = "intro/check splash click"
    snapshot = "custom splash click state"
    g.trigger(dispatch,3619,{80:g.item(state),476:1,51:g.item(snapshot),478:1,479:1,482:3})
    g.spawn(dispatch,check,.01)
    g.toggle(reveal,check,True)
    for current,node in ((1,pause),(2,resume)):
        g.compare(check,snapshot,current,node)
    channel = g.tint("fffffe")
    for node,paused in ((pause,True),(resume,False)):
        sign = 1 if paused else -1
        g.toggle(node,dispatch,False)
        g.spawn(node,"intro/arm splash input",.06)
        g.assign(node,state,2 if paused else 1)
        g.trigger(node,3617,{80:clock,472:1 if paused else 0})
        g.trigger(node,899,{23:channel,7:110 if paused else 255,8:255,9:75 if paused else 254,35:1,10:0})
        g.move(node,"art/custom prompt prefix",-sign*13,0,.12)
        g.move(node,"art/custom prompt un",0,sign*45,.12)
        g.trigger(node,2919,{176:1,10:0})
        g.spawn(node,"intro/clear grayscale",.01)
    g.trigger("intro/clear grayscale",2919,{176:0,10:.5})
    g.compare("intro/arm splash input",state,0,"intro/enable splash input",1)
    g.toggle("intro/enable splash input",dispatch,True)
    g.toggle(close,check,False)
    g.toggle(close,dispatch,False)
    g.assign(close,state,0)
    g.toggle(close,"intro/custom touch area",False)
    g.trigger("intro/close custom screen",1007,{51:curtain,35:1,10:.2})
    g.spawn("intro/close custom screen",leave,.2)
    g.spawn(leave,"intro/show home",.25)


#//////////////////////////////////////////////////////////////////////#


def exportopening(path,title,gallery,selection=None):
    from types import SimpleNamespace
    from .graph import export,graph
    from .prototype import camera_bottom,camera_height,camera_width,originx,originy

    g = graph()
    hidden = g.tint("000000",0)
    for x,y in ((-34,105),(34,105),(0,137)):
        g.object(1,x,y,{21:hidden,22:hidden,121:1,134:1})
    anchor = g.group("camera/center")
    g.object(2016,originx+camera_width/2,originy+camera_bottom+camera_height/2,{57:anchor,155:1})
    g.object(1268,0,420,{51:g.group("boot/start"),63:.01})
    g.trigger("boot/start",2899,{161:1,162:1,165:1,195:1,532:1})
    g.trigger("boot/start",3605,{417:1,432:0})
    g.trigger("boot/start",1914,{71:anchor,155:1,212:1,10:0})
    opening(SimpleNamespace(g=g),gallery,selection)
    g.labels(lambda event:event.split("/")[0])
    export(path,title,g.objects,g.colors)
    return g


if __name__=="__main__":
    import argparse
    import sys

    parser = argparse.ArgumentParser()
    parser.add_argument("data",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    index,selection = json.load(sys.stdin)
    exportopening(args.output,"zeptolab-logo",(args.data,index),selection)
