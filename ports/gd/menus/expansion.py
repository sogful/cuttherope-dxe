import json
import math
from pathlib import Path
import subprocess
import sys

from . import presentation, ropes, roundlayers


rooms = range(26,29)


def loadart(demo):
    directory = demo.data.parent / "expansion" / "data"
    if not (directory / "index.json").is_file():
        from .prototype import defaultdata
        directory = defaultdata.parent / "expansion/data"
    if not (directory / "index.json").is_file():
        reviewer = Path(__file__).resolve().parents[1] / "textures/review"
        prepare = "from pathlib import Path; import sys, export; from expansion import expansiongallery; expansiongallery(Path(sys.argv[1]))"
        subprocess.run([sys.executable,"-c",prepare,str(directory.parents[1])],cwd=reviewer,check=True)
    frames = json.loads((directory / "index.json").read_bytes())["frames"]
    for frame in frames:
        if frame["id"] not in demo.catalog:
            frame = dict(frame)
            for field in ("source","geometry"):
                frame[field] = str(directory.resolve() / frame[field])
            demo.catalog[frame["id"]] = frame


def previews(demo):
    for index,x in zip(rooms,(180,285,390)):
        box = index-24
        action = f"box/preview {box}"
        key = f"menu_pack_selection#{box-1}"
        demo.sprite("box",key,x,99,51,55,z=5)
        demo.label("box",f"{box}-1",x,68,9,48,False)
        demo.button("box",str(box),x,94,66,73,action,caption=False)
        demo.g.assign(action,"level",index)
        demo.g.spawn(action,demo.route("box","loading"))


def window(g,node,item,low,high,hit):
    middle = hit+" lower"
    g.compare(node,item,low-1,middle,1)
    g.compare(middle,item,high+1,hit,2)


def offset(builder,node,dest,item,value):
    builder.g.assign(node,dest,value)
    builder.calc(node,dest,item,2,dest)


def hitbox(builder,node,hit,point,x,y,rx,ry):
    offset(builder,node,hit+" dx",point+"x",x)
    offset(builder,node,hit+" dy",point+"y",y)
    window(builder.g,node,hit+" dx",-rx,rx,hit+" column")
    window(builder.g,hit+" column",hit+" dy",-ry,ry,hit)


#//////////////////////////////////////////////////////////////////////#


def pump(builder,n,entry,x,y,scale,room):
    g,calc = builder.g,builder.calc
    angle = int(entry.get("angle"))
    cosine,sine = round(math.cos(math.radians(angle))),-round(math.sin(math.radians(angle)))
    assert abs(cosine)+abs(sine)==1
    along,cross = ("x","y") if cosine else ("y","x")
    sign = cosine or sine
    prefix = f"cushion/{n}"
    press = prefix+" press"
    hitbox(builder,"expansion/press 26",press,"pointer",x,y,round(87.5*scale/3),round(87.5*scale/3))
    g.assign(press,"pointer consumed",1)
    g.assign(press,"rope settling",0)
    for i in (0,1,2,3):
        frame = prefix+f" frame {i}"
        presentation.quad(builder,"obj_pump",i,(room,frame),roundlayers.spike,
                          284+x,206+y,scale/3,angle+90)
        g.toggle("level data/load 26",frame,i==0)
    g.assign(press,prefix+" age",0)
    for i in range(4):
        g.toggle(press,prefix+f" frame {i}",i==1)
    tick = prefix+" tick"
    g.assign("level data/load 26",prefix+" age",6)
    g.compare("expansion/tick 26",prefix+" age",6,tick,2)
    g.trigger(tick,1817,{80:g.item(prefix+" age"),77:1})
    for age,old,new in ((2,1,2),(3,2,3),(5,3,0)):
        event = prefix+f" animate {age}"
        g.compare(tick,prefix+" age",age,event)
        g.toggle(event,prefix+f" frame {old}",False)
        g.toggle(event,prefix+f" frame {new}",True)
    axis = x if cosine else y
    other = y if cosine else x
    length = round(624*scale/3)
    offset(builder,press,prefix+" depth","pos"+along,axis)
    calc(press,prefix+" depth",prefix+" depth",factor=sign)
    offset(builder,press,prefix+" side","pos"+cross,other)
    window(g,press,prefix+" depth",0,length,prefix+" front")
    half = round(175*scale/3)
    window(g,prefix+" front",prefix+" side",-half,half,prefix+" blow")
    blow = prefix+" blow"
    g.assign(blow,prefix+" length",length)
    calc(blow,prefix+" force",prefix+" length",2,prefix+" depth",factor=2*.016*2*16*sign)
    calc(blow,"last"+along,"last"+along,2,prefix+" force")


def rail(builder,entry,x,y,scale,room):
    g,calc = builder.g,builder.calc
    extent = round(float(entry.get("moveLength"))*scale)
    left = x-round(float(entry.get("moveOffset"))*scale)
    right = left+extent
    assert entry.get("moveVertical")=="false"
    for i,px in ((6,left),(7,right)):
        presentation.quad(builder,"obj_hook",i,(room,),roundlayers.hookback-1,
                          284+px,206+y,scale/3,restore=False)
    frame = builder.demo.catalog["obj_hook#8"]
    tile = frame["width"]*scale/3
    count = max(1,math.ceil((extent-tile)/tile))
    for i in range(count):
        px = left+(i+1)*extent/(count+1)
        presentation.quad(builder,"obj_hook",8,(room,),roundlayers.hookback-1,
                          284+px,206+y,scale/3,restore=False)
    for frame,state in ((10,"rest"),(9,"pressed")):
        group = "rail/"+state
        presentation.quad(builder,"obj_hook",frame,(room,"game/grab0",group),roundlayers.hookback+2,scale=scale/3)
        for event,pressed in (("level data/load 27",False),("game/release",False),("rail/press",True)):
            g.toggle(event,group,pressed==(state=="pressed"))
    press = "rail/press"
    calc("expansion/press 27","rail/dx","pointerx",2,"grab0x")
    offset(builder,"expansion/press 27","rail/dy","pointery",y)
    radius = round(65*scale/3)
    window(g,"expansion/press 27","rail/dx",-radius,radius,"rail/column")
    window(g,"rail/column","rail/dy",-radius,radius,press)
    g.assign(press,"rail/held",1)
    g.assign(press,"pointer consumed",1)
    g.assign(press,"game/drag",0)
    g.assign(press,"rope settling",0)
    for event in ("game/release","game/initialize"):
        g.assign(event,"rail/held",0)
    g.compare("expansion/tick 27","rail/held",1,"rail/drag")
    calc("rail/drag","rail/position","mouse x",2,"game/mouse origin x")
    g.compare("rail/drag","rail/position",left,"rail/min",2)
    g.compare("rail/drag","rail/position",right,"rail/max",1)
    g.assign("rail/min","rail/position",left)
    g.assign("rail/max","rail/position",right)
    calc("rail/drag","grab0x","rail/position")
    calc("rail/drag","grab0xfixed","grab0x",factor=16)
    offset(builder,"rail/drag","rail/offset","grab0x",x)
    reset = "level data/clear 27"
    g.assign(reset,"rail/offset",0)
    mover = "rail/hook displacement"
    builder.position("rail/apply",mover,"x","rail/offset",1)
    g.spawn(reset,"rail/apply")
    g.spawn("rail/drag","rail/apply")
    for node,events in list(g.pending.items()):
        if not node.startswith(f"draw x/{mover} bit "):
            continue
        for kind,fields in events.copy():
            if kind==901 and fields[51]==g.group(mover):
                amount = fields[28]
                g.move(node,"game/grab0",amount,0)
                g.move(node,"rope/head root 0",amount,0)
                for part in ropes.amounts(16):
                    if part!=ropes.steps:
                        g.move(node,f"rope/pin 0.{part}",ropes.contribution(amount,part),0)


def hats(builder,entries,scale,room):
    g,calc = builder.g,builder.calc
    g.assign("level data/load 28","hats/cooldown",0)
    g.compare("expansion/tick 28","hats/cooldown",0,"hats/cool",1)
    g.trigger("hats/cool",1817,{80:g.item("hats/cooldown"),77:-1})
    for i,(entry,x,y) in enumerate(entries):
        other,ox,oy = entries[1-i]
        angle = int(entry.get("angle"))+90
        outangle = int(other.get("angle"))+90
        assert angle in (0,180) and outangle==180-angle and entry.get("group")==other.get("group")
        sign = 1 if angle==0 else -1
        prefix = f"hats/{i}"
        presentation.quad(builder,"obj_hat",int(entry.get("group")),(room,),roundlayers.spike,
                          284+x,206+y-8*sign,scale*.7/3,angle,restore=False)
        g.compare("expansion/tick 28","hats/cooldown",0,prefix+" ready")
        calc(prefix+" ready",prefix+" incoming","lasty",2,"y",factor=sign)
        g.compare(prefix+" ready",prefix+" incoming",0,prefix+" moving",1)
        hitbox(builder,prefix+" moving",prefix+" enter","pos",x,y,round(38*scale),round(16*scale))
        event = prefix+" enter"
        g.assign(event,"hats/cooldown",24)
        calc(event,"hats/speed","lasty",2,"y",factor=1.26*sign)
        g.assign(event,"x",ox*16)
        g.assign(event,"lastx",ox*16)
        g.assign(event,"y",round((oy-16*scale/3*sign)*16))
        calc(event,"lasty","y",1 if sign==1 else 2,"hats/speed")
        g.assign(event,"rope settling",0)
        g.assign(event,"game/float",0)
        calc(event,"game/acceleration","game/gravity")
        g.toggle(event,"game/floating bubble",False)
        g.compare(event,"grab0state",1,"cut/release 0")


def features(builder):
    from .gameplay import readmap

    g = builder.g
    for index in rooms:
        box = index-24
        room = f"expansion/box {box}"
        init,clear = f"level data/load {index}",f"level data/clear {index}"
        g.toggle("boot/start",room,False)
        g.move("boot/start",room,1536,0)
        g.move(init,room,-1536,0)
        g.move(clear,room,1536,0)
        g.toggle(init,room,True)
        g.toggle(clear,room,False)
        g.toggle(init,"expansion/cardboard",False)
        g.toggle(clear,"expansion/cardboard",True)
        key = f"backgrounds/bgr_0{box}_p1#image"
        builder.sprite(key,284.5,206,569,320,(room,"viewport/world"),-3)
        presentation.quad(builder,"char_supports",box-1,("game/target",room),roundlayers.support)
        scale,parts = readmap(index)
        g.compare("game/contacts","game/layout",index,f"expansion/tick {index}")
        if box==2:
            for n,part in enumerate(p for p in parts if p[0].tag=="pump"):
                pump(builder,n,*part,scale,room)
        elif box==3:
            rail(builder,*next(p for p in parts if p[0].tag=="grab"),scale,room)
        else:
            hats(builder,[p for p in parts if p[0].tag=="sock"],scale,room)
