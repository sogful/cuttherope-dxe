import math
from functools import cache
import json
from pathlib import Path

from PIL import Image

from . import frameblend, ropes, roundlayers


images = Path(__file__).resolve().parents[3] / "content/images"
center = (284,206)
unit = 2/9


@cache
def atlas(name):
    frames = json.loads((images/(name+".json")).read_bytes())["frames"]
    origins = []
    with Image.open(images/(name+".png")) as image:
        alpha = image.convert("RGBA").getchannel("A")
        for frame in frames:
            rect = frame["frame"]
            x,y,w,h = (rect[k] for k in ("x","y","w","h"))
            bounds = alpha.crop((x,y,x+w,y+h)).getbbox() or (0,0,0,0)
            trim,size = frame["spriteSourceSize"],frame["sourceSize"]
            origins.append((trim["x"]+bounds[0]-size["w"]/2,
                            trim["y"]+bounds[1]-size["h"]/2))
    return origins


def frameoffset(builder,name,index):
    frame = builder.demo.catalog[f"{name}#{index}"]
    with Image.open(builder.demo.data/frame["source"]) as source:
        bounds = source.convert("RGBA").getchannel("A").getbbox() or (0,0,0,0)
    ox,oy = atlas(name)[index]
    return ox-bounds[0],oy-bounds[1]


def quad(builder,name,index,groups,z,x=center[0],y=center[1],scale=unit,angle=0,restore=True):
    key = f"{name}#{index}"
    frame = builder.demo.catalog[key]
    width,height = frame["width"],frame["height"]
    if restore:
        ox,oy = frameoffset(builder,name,index)
        dx = (ox+width/2)*scale
        dy = -(oy+height/2)*scale
        c,s = math.cos(math.radians(angle)),math.sin(math.radians(angle))
        x,y = x+dx*c+dy*s,y-dx*s+dy*c
    if name!="hud_ui":
        groups = (*groups,"viewport/world")
    return builder.sprite(key,x,y,width*scale,height*scale,groups,z,angle)


#//////////////////////////////////////////////////////////////////////#


def cycle(builder,name,frames,draw,clock="animation/advance",fullrate=False):
    g = builder.g
    step = f"animation/{name}"
    g.compare(clock,step,len(frames)-1,step+" wrap")
    g.assign(step+" wrap",step,-1)
    g.trigger(clock,1817,{80:g.item(step),77:1})
    reduced = getattr(builder.demo, "halfrate", False)
    samples = list(enumerate(frames)) if fullrate else frameblend.sampled(builder,frames,loop=True)
    if reduced:
        images = frameblend.layers(g,step,[frame for _,frame in samples],
                                   lambda frame:draw(frame,step+" artwork"))
        groups = frozenset().union(*images.values())
        frameblend.select(g,"game/initialize",groups,images[samples[0][1]])
    for j,(i,frame) in enumerate(samples):
        event = f"{step} step {i}"
        g.compare(clock,step,i,event)
        if reduced:
            frameblend.switch(g,event,images[samples[j-1][1]],images[frame])
        else:
            group = f"{step} image {i}"
            draw(frame,group)
            g.toggle("game/initialize",group,i==0)
            g.toggle(event,f"{step} image {(i-1)%len(frames)}",False)
            g.toggle(event,group,True)
    g.assign("game/initialize",step,0)


def stars(builder):
    from . import levelart

    frames = (1,3,5,7,9,11,13,15,17)
    def draw(i,group):
        for n in range(3):
            quad(builder,"obj_star_idle",frames[(i+3*n)%len(frames)],(f"game/star{n}",group),roundlayers.star)
    cycle(builder,"stars",range(len(frames)),draw,fullrate=True)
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
    samples = ((0,1),(2,5),(3,7),(5,11))
    if getattr(builder.demo,"halfrate",False):
        images = frameblend.layers(g,item,[frame for _,frame in samples],
                                   lambda frame:quad(builder,"hud_ui",frame,(),roundlayers.hud,x,y,restore=False))
        frameblend.select(g,"game/initialize",frozenset().union(*images.values()),images[samples[0][1]])
        for (_,previous),(i,current) in zip(samples,samples[1:]):
            change = f"{item} step {i}"
            g.compare(item+" step",item,i,change)
            frameblend.switch(g,change,images[previous],images[current])
        return
    previous = None
    for i,frame in samples:
        group = f"{item} image {i}"
        quad(builder,"hud_ui",frame,(group,),roundlayers.hud,x,y,restore=False)
        g.toggle("game/initialize",group,i==0)
        if i:
            change = f"{item} step {i}"
            g.compare(item+" step",item,i,change)
            g.toggle(change,previous,False)
            g.toggle(change,group,True)
        previous = group


def hooks(builder,slots,readmap):
    g = builder.g
    drawn = set()
    for level in range(1,101):
        scale,parts = readmap(level)
        grabs = [entry for entry,_,_ in parts if entry.tag=="grab"]
        init,clear = f"level data/load {level}",f"level data/clear {level}"
        for n,entry in enumerate(grabs):
            radius = float(entry.get("radius",-1))
            slot = f"game/grab{n}"
            if float(entry.get("moveLength",-1))<=0:
                base = 4 if radius>=0 else 2*(n%2)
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
    g.compare("animation/decimated","game/failed",1,"animation/advance")
    g.spawn("animation/advance","animation/hud advance")
    g.compare("animation/decimated","animation/winning",1,"animation/hud advance")


def roomnumber(builder):
    demo,g = builder.demo,builder.g
    label = "hud/room number"
    fade = g.group(label)
    start = len(g.objects)
    demo.label("rainbow","room",20,70,9.5,38,True,(label,))
    for index in range(1,101):
        box,room = divmod(index-1,25)
        gate = f"level data/enabled {index}"
        g.roomslots.setdefault(index,0)
        demo.label("rainbow",f"{box+1} - {room+1}",20,55,14,38,False,(label,gate))
    for row in g.objects[start:]:
        row[24] = roundlayers.hud
    g.trigger("game/initialize",1007,{51:fade,35:0,10:0})
    g.assign("game/initialize",label,0)
    g.compare("animation/in game",label,40,"hud/room tick",2)
    g.trigger("hud/room tick",1817,{80:g.item(label),77:1})
    for tick,opacity in ((10,1),(40,0)):
        node = f"hud/room opacity {opacity}"
        g.compare("hud/room tick",label,tick,node)
        g.trigger(node,1007,{51:fade,35:opacity,10:.5})


def build(builder,slots,segments,readmap):
    from . import character, fragments, levelart, pickups

    g = builder.g
    backdrop(builder)
    clock(g)
    roomnumber(builder)
    character.build(builder)
    stars(builder)
    pickups.build(builder,slots)
    mass = f"game/draw{segments}"
    fragments.build(builder,mass)
    for frame in range(3):
        quad(builder,"candies/obj_candy_01_new",frame,(mass,"game/candy"),roundlayers.candy+frame,scale=unit*.71)
    def attached(frame,group):
        return quad(builder,"obj_bubble",frame,(mass,"game/floating bubble",group),roundlayers.attachedbubble)
    g.compare("animation/in game","game/float",1,"animation/attached bubble tick")
    cycle(builder,"attached bubble",range(4,17),attached,"animation/attached bubble tick")
    for n in range(slots["bubble"]):
        group = (f"game/bubble{n}",)
        quad(builder,"obj_bubble",n%3+1,group,roundlayers.bubbleback)
        orb = f"animation/bubble {n}"
        quad(builder,"obj_bubble",0,(*group,orb),roundlayers.bubblefront)
        g.toggle("game/initialize",orb,True)
    hooks(builder,slots["grab"],readmap)
    edge = 569-8*unit
    bottom = 46+8*unit
    for key,index,action in (("pause",12,"hud/pause request"),("restart",0,"game/restart request")):
        art = builder.demo.catalog[f"hud_ui#{index}"]
        w,h = art["width"]*unit,art["height"]*unit
        x,y = edge-w/2,bottom+h/2
        artwork = levelart.hud(builder.demo.data/art["source"])
        builder.demo.sprite("rainbow",f"hud_ui#{index}",x,y,w,h,z=roundlayers.hud,geometry=artwork)
        builder.demo.button("rainbow",key,x,y,w+2,h+2,action,caption=False)
        edge -= w+8*unit
    g.compare("hud/pause request","scene",8,"hud/check pause")
    g.compare("hud/check pause","game/active",1,builder.demo.route("rainbow","pause"))
    g.compare("game/restart request","scene",8,"game/check restart")
    g.compare("game/check restart","game/active",1,"rainbow/restart")


def backdrop(builder,box=1):
    from .gameplay import mapdoc
    demo,g = builder.demo,builder.g
    upper,lower = f"viewport/upper box {box}",f"viewport/bottom box {box}"
    extra = f"viewport/box {box} seam"
    base = f"backgrounds/bgr_{box:02}_p1#image"
    key = f"backgrounds/bgr_{box:02}_p2#image"
    active = "expansion/cardboard" if box==1 else f"expansion/box {box}"
    tile,seam = demo.catalog[base],demo.catalog[key]
    pack = json.loads((images.parent/"ctroriginal_packs.json").read_bytes())[box-1]
    seamtop = pack["boxBackgroundP2Y"]*unit
    seambottom = seamtop+seam["height"]*unit
    tileheight = tile["height"]*unit
    first = len(g.objects)
    backdropgroup=f"viewport/backdrop {box}"
    builder.sprite(base,284.5,206,569,320,(backdropgroup,active),-16)
    origin = 206+tileheight/2+demo.park["rainbow"]
    bridge = g.group(f"object/rainbow/box {box} seam backing")
    from .seam import feather,match
    from .backgroundhsv import apply
    optimizer = getattr(demo,"variantfilter",None)
    baseobjects = g.objects[first:]
    mainlift,looplift = ((11,1),(7,4),(7,7),(5,5))[box-1]
    match(baseobjects,demo.data/tile["source"],206+demo.park["rainbow"],unit,mainlift)
    apply(baseobjects,base,optimizer)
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
    start = len(g.objects)
    builder.sprite(key,284.5,y,seam["width"]*unit,seam["height"]*unit,(extra,backdropgroup,active),-8)
    match(g.objects[start:],demo.data/seam["source"],y+demo.park["rainbow"],unit,looplift)
    feather(g,demo.data/seam["source"],g.objects[-1],y+demo.park["rainbow"],unit)
    apply(g.objects[start:],key,optimizer)
    g.toggle("boot/start",extra,False)
    for index in range(box*25-24,box*25+1):
        if int(mapdoc(index).find("./layer/map").get("height"))<=480:
            continue
        for node,direction in ((f"level data/load {index}",1),(f"level data/clear {index}",-1)):
            g.move(node,upper,0,direction*tileheight/2)
            g.move(node,lower,0,-direction*tileheight/2)
            g.toggle(node,extra,direction==1)
