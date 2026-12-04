import math
from functools import cache
import json
from pathlib import Path

from PIL import Image

from . import ropes, roundlayers


images = Path(__file__).resolve().parents[3] / "content/images"
center = (284,206)
unit = 2/9


@cache
def atlas(name):
    frames = json.loads((images/(name+".json")).read_bytes())["frames"]
    origins = []
    with Image.open(images/(name+".png")) as image:
        alpha = image.getchannel("A")
        for frame in frames:
            rect = frame["frame"]
            x,y,w,h = (rect[k] for k in ("x","y","w","h"))
            bounds = alpha.crop((x,y,x+w,y+h)).getbbox() or (0,0,0,0)
            trim,size = frame["spriteSourceSize"],frame["sourceSize"]
            origins.append((trim["x"]+bounds[0]-size["w"]/2,
                            trim["y"]+bounds[1]-size["h"]/2))
    return origins


def quad(builder,name,index,groups,z,x=center[0],y=center[1],scale=unit,angle=0,restore=True):
    key = f"{name}#{index}"
    frame = builder.demo.catalog[key]
    width,height = frame["width"],frame["height"]
    if restore:
        with Image.open(builder.demo.data/frame["source"]) as source:
            bounds = source.getchannel("A").getbbox() or (0,0,0,0)
        ox,oy = atlas(name)[index]
        dx = (ox-bounds[0]+width/2)*scale
        dy = -(oy-bounds[1]+height/2)*scale
        c,s = math.cos(math.radians(angle)),math.sin(math.radians(angle))
        x,y = x+dx*c+dy*s,y-dx*s+dy*c
    if name!="hud_ui":
        groups = (*groups,"viewport/world")
    return builder.sprite(key,x,y,width*scale,height*scale,groups,z,angle)


#//////////////////////////////////////////////////////////////////////#


def cycle(builder,name,frames,draw,clock="animation/advance"):
    g = builder.g
    step = f"animation/{name}"
    g.compare(clock,step,len(frames)-1,step+" wrap")
    g.assign(step+" wrap",step,-1)
    g.trigger(clock,1817,{80:g.item(step),77:1})
    for i,frame in enumerate(frames):
        group = f"{step} image {i}"
        draw(frame,group)
        g.toggle("game/initialize",group,i==0)
        event = f"{step} step {i}"
        g.compare(clock,step,i,event)
        g.toggle(event,f"{step} image {(i-1)%len(frames)}",False)
        g.toggle(event,group,True)
    g.assign("game/initialize",step,0)


def characters(builder):
    def target(frame,pose,group):
        quad(builder,"char_animations",frame,("game/target","game/pose "+pose,group),roundlayers.target)

    quad(builder,"char_supports",0,("game/target",),roundlayers.support)
    cycle(builder,"idle",(0,2,4,6,8,10,12,14,16,18),
          lambda frame,group:target(frame,"idle",group))
    g = builder.g
    g.trigger("animation/open step",1817,{80:g.item("animation/open frame"),77:1})
    for i,frame in enumerate(range(19,28,2)):
        group = f"animation/open image {i}"
        target(frame,"open",group)
        g.toggle("game/open mouth now",group,i==0)
        if i:
            change = f"animation/open step {i}"
            g.compare("animation/open step","animation/open frame",i,change)
            g.toggle(change,f"animation/open image {i-1}",False)
            g.toggle(change,group,True)
    g.assign("game/open mouth now","animation/open frame",0)
    g.compare("animation/advance","game/mouth",1,"animation/opening")
    g.compare("animation/opening","animation/open frame",4,"animation/open step",2)
    cycle(builder,"mouth",range(32,41),lambda frame,group:target(frame,"chewing",group),"animation/mouth advance")
    g.toggle("game/initialize","game/pose chewing",False)
    frames = range(28,32)
    for frame in frames:
        group = f"animation/chew image {frame}"
        target(frame,"bite",group)
        g.toggle("game/initialize",group,frame==28)
    g.assign("game/fed commit","animation/winning",1)
    g.assign("game/fed commit","animation/bite frame",0)
    g.assign("game/initialize","animation/winning",0)
    g.compare("animation/in game","animation/winning",1,"animation/eat")
    g.trigger("animation/eat",1817,{80:g.item("animation/bite frame"),77:1})
    for i,(previous,current) in enumerate(zip(frames,frames[1:]),1):
        change = f"animation/bite {i}"
        g.compare("animation/eat","animation/bite frame",i,change)
        g.toggle(change,f"animation/chew image {previous}",False)
        g.toggle(change,f"animation/chew image {current}",True)
    g.compare("animation/eat","animation/bite frame",4,"animation/chewing loop")
    g.toggle("animation/chewing loop","game/pose bite",False)
    g.toggle("animation/chewing loop","game/pose chewing",True)
    g.assign("animation/chewing loop","animation/mouth",-1)
    for index in range(9):
        g.toggle("animation/chewing loop",f"animation/mouth image {index}",False)
    g.compare("animation/eat","animation/bite frame",3,"animation/mouth advance",1)


def stars(builder):
    from . import levelart

    frames = (1,3,5,7,9,11,13,15,17)
    def draw(i,group):
        for n in range(3):
            quad(builder,"obj_star_idle",frames[(i+3*n)%len(frames)],(f"game/star{n}",group),roundlayers.star)
    cycle(builder,"stars",range(len(frames)),draw)
    for n in range(3):
        star = builder.demo.catalog["obj_star_idle#0"]
        levelart.stamp(builder,levelart.glow(builder.demo.data/star["source"]),
                       f"star halo {n}",*center,star["width"],star["height"],unit,
                       (f"game/star{n}","viewport/world"),roundlayers.starhalo)
        x,y = (n+.5)*86*unit,366-87*unit/2
        hudstar(builder,n,x,y)


def hudstar(builder,n,x,y):
    g = builder.g
    item = f"animation/hud {n}"
    flip = item+" flip"
    g.assign("game/initialize",item,-1)
    g.compare(f"game/show star {n}",item,-1,flip)
    g.assign(flip,item,0)
    g.compare("animation/hud advance",item,-1,item+" playing",1)
    g.compare(item+" playing",item,5,item+" step",2)
    g.trigger(item+" step",1817,{80:g.item(item),77:1})
    for i,frame in enumerate((1,3,5,7,9,11)):
        group = f"{item} image {i}"
        quad(builder,"hud_ui",frame,(group,),roundlayers.hud,x,y,restore=False)
        g.toggle("game/initialize",group,i==0)
        if i:
            change = f"{item} step {i}"
            g.compare(item+" step",item,i,change)
            g.toggle(change,f"{item} image {i-1}",False)
            g.toggle(change,group,True)


def hooks(builder,slots,readmap):
    g = builder.g
    drawn = set()
    for level in range(1,26):
        scale,parts = readmap(level)
        grabs = [entry for entry,_,_ in parts if entry.tag=="grab"]
        init,clear = f"level data/load {level}",f"level data/clear {level}"
        for n,entry in enumerate(grabs):
            radius = float(entry.get("radius",-1))
            base = 4 if radius>=0 else 2*(n%2)
            slot = f"game/grab{n}"
            group = f"hook art/{n} base {base}"
            if group not in drawn:
                drawn.add(group)
                quad(builder,"obj_hook",base,(slot,group),roundlayers.hookback)
                quad(builder,"obj_hook",base+1,(slot,group),roundlayers.firstrope+2*n+1)
                g.toggle("boot/start",group,False)
            g.toggle(init,group,True)
            g.toggle(clear,group,False)
            if radius<0:
                continue
            ring = f"hook art/{n} radius {radius*scale:.3f}"
            fade = g.group(f"hook art/{n} fade")
            if ring not in drawn:
                drawn.add(ring)
                groups = (builder.demo.viewgroup("rainbow"),g.group(slot),g.group(ring),fade,g.group("viewport/world"))
                count = max(8,round(radius*3/4))
                extent = radius*scale
                for i in range(count):
                    a,b = (2*math.pi*(i+j)/count for j in (0,.5))
                    x,y = (math.cos(a)+math.cos(b))*extent/2,(math.sin(a)+math.sin(b))*extent/2
                    g.rect(center[0]+x,center[1]+builder.demo.park["rainbow"]+y,
                           2*extent*math.sin((b-a)/2),scale,g.tint("3380e6"),
                           groups,z=roundlayers.hookradius,angle=-90-math.degrees((a+b)/2))
                g.toggle("boot/start",ring,False)
            g.toggle(init,ring,True)
            g.toggle(clear,ring,False)
            g.trigger(init,1007,{51:fade,35:1,10:0})
    for n in range(slots):
        g.trigger(f"contact/take grab{n}",1007,{51:g.group(f"hook art/{n} fade"),35:0,10:2/3})
        ropes.strand(builder,n)


#//////////////////////////////////////////////////////////////////////#


def clock(g):
    from .prototype import states

    g.spawn("boot/start","animation/clock",.05)
    g.spawn("animation/clock","animation/clock",.05)
    g.compare("animation/clock","scene",states["rainbow"],"animation/in game")
    g.compare("animation/clock","animation/winning",1,"animation/win clock")
    g.compare("animation/win clock","scene",states["results"],"animation/in game")
    g.trigger("animation/in game",1817,{80:g.item("animation/phase"),77:1})
    g.compare("animation/in game","animation/phase",2,"animation/decimated")
    g.assign("animation/decimated","animation/phase",0)
    g.compare("animation/decimated","game/active",1,"animation/advance")
    g.spawn("animation/advance","animation/hud advance")
    g.compare("animation/decimated","animation/winning",1,"animation/hud advance")


def build(builder,slots,segments,readmap):
    from . import levelart, pickups

    g = builder.g
    backdrop(builder)
    clock(g)
    characters(builder)
    stars(builder)
    pickups.build(builder,slots)
    mass = f"game/draw{segments}"
    for frame in range(3):
        quad(builder,"candies/obj_candy_01_new",frame,(mass,"game/candy"),roundlayers.candy+frame,scale=unit*.71)
    quad(builder,"obj_bubble",0,(mass,"game/floating bubble"),roundlayers.attachedbubble)
    for n in range(slots["bubble"]):
        group = (f"game/bubble{n}",)
        quad(builder,"obj_bubble",n+1,group,roundlayers.bubbleback)
        orb = f"animation/bubble {n}"
        quad(builder,"obj_bubble",0,(*group,orb),roundlayers.bubblefront)
        g.toggle("game/initialize",orb,True)
    hooks(builder,slots["grab"],readmap)
    edge = 569-31-8*unit
    top = 366-8*unit
    for key,index,action in (("pause",12,"hud/pause request"),("restart",0,"game/restart request")):
        art = builder.demo.catalog[f"hud_ui#{index}"]
        w,h = art["width"]*unit,art["height"]*unit
        x,y = edge-w/2,top-h/2
        if index==0:
            levelart.restart(builder,x,y,unit)
        else:
            quad(builder,"hud_ui",index,("animation/hud buttons",),roundlayers.hud,x,y,restore=False)
        builder.demo.button("rainbow",key,x,y,w+2,h+2,action,caption=False)
        edge -= w+8*unit
    g.trigger("boot/start",1007,{51:g.group("animation/hud buttons"),35:.67,10:0})
    g.compare("hud/pause request","game/active",1,builder.demo.route("rainbow","pause"))
    g.compare("game/restart request","game/active",1,"rainbow/restart")


def backdrop(builder):
    demo,g = builder.demo,builder.g
    upper,lower = "viewport/upper cardboard","viewport/bottom cardboard"
    extra = "viewport/cardboard seam"
    base = "backgrounds/bgr_01_p1#image"
    key = "backgrounds/bgr_01_p2#image"
    tile,seam = demo.catalog[base],demo.catalog[key]
    pack = json.loads((images.parent/"ctroriginal_packs.json").read_bytes())[0]
    seamtop = pack["boxBackgroundP2Y"]*unit
    seambottom = seamtop+seam["height"]*unit
    tileheight = tile["height"]*unit
    first = len(g.objects)
    builder.sprite(base,284.5,206,569,320,("viewport/world",),-3)
    origin = 206+tileheight/2+demo.park["rainbow"]
    bridge = g.group("object/rainbow/cardboard seam backing")
    baseobjects = g.objects[first:]
    del g.objects[first:]
    for row in baseobjects:
        g.objects.append(row)
        angle = math.radians(row.get(6,0))
        extent = 20*(abs(row[128]*math.sin(angle))+abs(row[129]*math.cos(angle)))+1
        depth = origin-row[3]
        above = depth-extent <= seamtop
        below = tileheight+depth+extent >= seambottom
        groups = row[57]
        row[57] = f"{groups}.{g.group(upper if above else lower)}"
        if above and below:
            g.objects.append({**row,3:row[3]-tileheight/2,57:f"{groups}.{g.group(extra)}",108:bridge})
    y = 206+tileheight-seamtop-seam["height"]*unit/2
    builder.sprite(key,284.5,y,seam["width"]*unit,seam["height"]*unit,(extra,"viewport/world"),-1)
    g.toggle("boot/start",extra,False)
    for node,direction in (("level data/load 15",1),("level data/clear 15",-1)):
        g.move(node,upper,0,direction*tileheight/2)
        g.move(node,lower,0,-direction*tileheight/2)
        g.toggle(node,extra,direction==1)
