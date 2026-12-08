import json
import math
from functools import cache

import cv2
import numpy as np
from PIL import Image

from . import packclip
from .materials import geometry
from .presentation import images


packs = json.loads((images.parent/"ctroriginal_packs.json").read_bytes())[:4]
pitch = 142
strip = "pack/strip"


def copy(g,node,dest,src):
    g.trigger(node,3619,{80:g.item(src),476:1,51:g.item(dest),478:1,481:1,482:3,479:1,485:1})


def add(g,node,dest,src):
    g.trigger(node,3619,{80:g.item(dest),476:1,95:g.item(src),477:1,51:g.item(dest),478:1,481:1,482:3,479:1,485:1})


def lockart(tile):
    rgba = np.array(tile)
    alpha = rgba[:,:,3]
    rgb = rgba[:,:,:3]
    light = cv2.GaussianBlur(rgb[:,:,1],(0,0),1.25)
    mask = np.zeros(light.shape,np.uint8)
    h,w = light.shape
    mask[round(h*.405):,round(w*.30):round(w*.70)] = 1
    mask &= (light>86).astype(np.uint8)
    _,islands,stats,_ = cv2.connectedComponentsWithStats(mask)
    body = islands==(1+np.argmax(stats[1:,cv2.CC_STAT_AREA]))
    for y in np.flatnonzero(body.any(axis=1)):
        light[y,body[y]] = round(138-28*(y/h))
    masks = [(alpha>14,(0,0,0),27),(alpha>47,(0,0,0),48),(alpha>97,(0,0,0),87),
             (alpha>166,(15,19,22),255)]
    solid = alpha>166
    levels = (40,74,101,120,144,174,216)
    for i,low in enumerate(levels):
        mask = solid&(light>=low)
        sample = rgb[mask&(light<(levels[i+1] if i+1<len(levels) else 256))]
        if sample.size:
            masks.append((mask,tuple(map(int,np.median(sample,axis=0))),255))
    art = []
    for rank,(mask,color,opacity) in enumerate(masks):
        art.extend((*row,0,0,*color,opacity,5,rank,0) for row in geometry(mask,3))
    return art


@cache
def trimart(index):
    atlas = json.loads((images/"menu_pack_ui.json").read_bytes())["frames"][index]["frame"]
    x,y,w,h = (atlas[k] for k in ("x","y","w","h"))
    with Image.open(images/"menu_pack_ui.png") as page:
        tile = page.crop((x,y,x+w,y+h)).convert("RGBA")
    if index==1:
        from .packpaint import mascot
        return w,h,mascot(tile)
    if index==2:
        return w,h,lockart(tile)
    rgb = tile.convert("RGB").quantize(12,method=Image.Quantize.MEDIANCUT)
    palette = rgb.getpalette()
    colors = np.array(rgb)
    alpha = np.array(tile.getchannel("A"))
    regions = [(alpha>100,(45,29,24))]
    for i in range(12):
        regions.append(((alpha>100)&(colors==i),palette[i*3:i*3+3]))
    art = []
    for rank,(mask,color) in enumerate(regions):
        for kind,cx,cy,sx,sy,angle in geometry(mask,.7):
            art.append((kind,cx,cy,sx,sy,angle,0,0,*color,255,5,rank,0))
    return w,h,art


def icon(d,index,x,y,group=(),mirror=False,vertical=False,z=6):
    key = f"menu_pack_ui#{index}"
    w,h,art = trimart(index)
    d.catalog.setdefault(key,{"width":w,"height":h})
    if mirror:
        art = [(r[0],w-r[1],r[2],r[3],r[4],-r[5],1,0,*r[8:]) for r in art]
    if vertical:
        art = [(r[0],r[1],h-r[2],r[3],r[4],-r[5],r[6],1,*r[8:]) for r in art]
    d.sprite("box",key,x,y,w*2/9,h*2/9,tuple(d.g.group(v) for v in group),z=z,geometry=art)


def draw(d):
    from .packpaint import stripart
    g = d.g
    scene = "box"
    _,cx,cy,w,h,_ = d.matches(scene,"menu_pack_selection#0")[0]
    g.assign("boot/start","pack",1)
    from .prototype import camera_bottom, camera_height, camera_width

    center = camera_width/2
    middle = camera_bottom+camera_height/2
    ui = json.loads((images/"menu_pack_ui.json").read_bytes())["frames"]
    cards = json.loads((images/"menu_pack_selection.json").read_bytes())["frames"]
    def anchor(tile):
        source,part = tile["sourceSize"],tile["spriteSourceSize"]
        return (center+(part["x"]+(part["w"]-source["w"])/2)*2/9,
                middle-(part["y"]+(part["h"]-source["h"])/2)*2/9)
    mx,my = anchor(ui[1])
    first = len(g.objects)
    icon(d,1,mx,my,z=3)
    rows = g.objects[first:]
    del g.objects[first:]
    packclip.reveal(g,rows,center+(340-ui[1]["sourceSize"]["w"]/2)*2/9,pitch)
    for n,pack in enumerate(packs,1):
        offset = (n-1)*pitch
        x = cx+offset
        card = f"pack/card {n}"
        start = len(g.objects)
        full,partial = g.group(card+" whole"),g.group(card+" partial")
        cover = g.group(card+" cover")
        transforms = [(cover,None)]
        unlocked,locked = f"pack/open {n}",f"pack/locked {n}"
        hx,hy = anchor(ui[0])
        hw,hh = (ui[0]["frame"][axis]*2/9 for axis in ("w","h"))
        color = bytes(pack["boxHoleBgColor"]).hex()
        for column in range(math.ceil(hw/3)):
            span = hw/math.ceil(hw/3)
            g.rect(hx+offset-hw/2+(column+.5)*span,hy+d.park[scene],span+.03,hh,g.tint(color),
                   (d.viewgroup(scene),g.group(strip),g.group(unlocked),cover),1)
        key = f"menu_pack_selection#{n-1}"
        frame = d.catalog[key]
        tx,ty = anchor(cards[n-1])
        d.sprite(scene,key,tx+offset,ty,frame["width"]*2/9,frame["height"]*2/9,(g.group(strip),full,cover),z=5)
        d.sprite(scene,key,tx+offset,ty,frame["width"]*2/9,frame["height"]*2/9,(g.group(strip),partial),z=5,
                 geometry=stripart(images/"menu_pack_selection.png",n-1,12 if n in (1,3) else 18))
        for code in d.locales:
            caption = card+" caption "+code
            gate = g.group("captions/enabled "+code) if len(d.locales)>1 else None
            transforms.append((g.group(caption),gate))
            strings = json.loads((images.parent/"locales"/(code+".json")).read_bytes())
            d.label(scene,f"{n}. "+strings[pack["packName"]],x,239,11,w-8,codes=(code,),literal=True,extra=(strip,caption))
            if n>1:
                hint = strings.get("UNLOCK_HINT")
                if not hint:
                    fallback = "zh" if code=="zh_tw" else "en"
                    hint = json.loads((images.parent/"locales"/(fallback+".json")).read_bytes())["UNLOCK_HINT"]
                hint = hint.replace("*","").replace("%d",str(pack["unlockStars"]))
                d.label(scene,hint,x,144,7,133,codes=(code,),literal=True,extra=(strip,locked,caption))
        if n>1:
            hardware = card+" lock art"
            transforms.append((g.group(hardware),g.group(locked)))
            icon(d,2,x,189,(strip,locked,card+" whole",hardware))
            lw,lh,_ = trimart(2)
            d.sprite(scene,"menu_pack_ui#2",x,189,lw*2/9,lh*2/9,(g.group(strip),g.group(locked),partial),z=6,
                     geometry=stripart(images/"menu_pack_ui.png",2))
            d.sprite(scene,"menu_results#13",x+8,181,13.3,13.3,
                     (g.group(strip),g.group(locked),g.group(hardware)),z=7)
            d.label(scene,str(pack["unlockStars"]),x-6,181,9,21,False,(strip,locked,hardware))
        for row in g.objects[start:]:
            row[57] = f"{row[57]}.{g.group(card)}"
        packclip.clipstrip(g,start,(len(packs)-1)*pitch,full)
        pivot = g.group(card+" center")
        g.rect(x,cy+d.park[scene],.1,.1,g.tint("000000",0),(d.viewgroup(scene),g.group(strip),pivot))
        squash = card+" settle"
        g.compare("pack/finish scroll","pack",n,squash+" check")
        g.compare(squash+" check",squash,0,squash)
        g.assign(squash,squash,1)
        g.spawn(squash,squash+" ready",.61)
        g.assign(squash+" ready",squash,0)
        oldx = oldy = 1
        for i,(sx,sy,delay,dt) in enumerate(((.95,1.05,0,.15),(1.05,.95,.15,.2),(1,1,.35,.25))):
            step = f"{squash} {i}"
            g.spawn(squash,step,delay)
            for target,gate in transforms:
                fields = {51:target,71:pivot,150:sx/oldx,151:sy/oldy,10:dt,30:3}
                if gate is not None:
                    fields[57] = f"{g.group(step)}.{gate}"
                g.trigger(step,2067,fields)
            oldx,oldy = sx,sy
        g.toggle("boot/start",card,n<=2)
        packclip.cardwindow(g,card,x)
        g.toggle("pack/refresh",unlocked,n==1)
        g.assign("pack/refresh",f"pack/available {n}",int(n==1))
        if n>1:
            g.toggle("pack/refresh",locked,True)
            ready = f"pack/allow {n}"
            g.compare("pack/refresh","total stars",pack["unlockStars"]-1,ready,1)
            g.compare("pack/refresh","save/all boxes",1,ready)
            g.toggle(ready,locked,False)
            g.toggle(ready,unlocked,True)
            g.assign(ready,f"pack/available {n}",1)
        enter = f"pack/enter {n}"
        g.compare("pack/tap card","pack",n,enter)
        route = d.route(scene,"levels")
        if n==1:
            g.spawn(enter,route)
        else:
            allowed = enter+" ready"
            g.assign(enter,"pack/access",0)
            g.compare(enter,"total stars",pack["unlockStars"]-1,allowed,1)
            g.compare(enter,"save/all boxes",1,allowed)
            g.assign(allowed,"pack/access",1)
            g.compare(enter,"pack/access",1,route)
    for x,seam,mirror in ((74.8,64,False),(494.1,504.9,True)):
        icon(d,4,x,206,mirror=mirror,vertical=mirror,z=1)
        icon(d,5,seam,206,mirror=mirror,vertical=mirror,z=9)
    for sign,x in ((-1,44),(1,525)):
        arrow = f"pack/arrow {sign}"
        icon(d,6,x,206,(arrow,),mirror=sign==1,z=9)
        d.button(scene,arrow,x,206,39,51,"pack/shift "+str(sign),caption=False)
        g.toggle("pack/refresh",arrow,True)
        end = f"{arrow} end"
        g.compare("pack/refresh","pack",1 if sign<0 else 4,end)
        g.toggle(end,arrow,False)
    d.placed(scene,d.matches(scene,"menu_results#13")[0],5)
    d.startotal(scene,546,352)
    d.back(scene,d.route(scene,"home"))
    g.spawn("box/refresh number","pack/refresh",.01)
    g.spawn("pack/refresh","pack/draw",.01)
    for n in range(1,5):
        g.compare("pack/refresh","pack",n,f"pack/view {n}")
        g.assign(f"pack/view {n}","pack/painted",n-1)
    for delta in (-1,1):
        step = f"pack/shift {delta}"
        move = step+" move"
        g.compare(step,"pack",1 if delta<0 else 4,move,1 if delta<0 else 2)
        g.trigger(move,1817,{80:g.item("pack"),77:delta})
        g.spawn(move,"pack/snap")
        g.spawn(move,"pack/refresh")
    gestures(d,cx,cy,w,h)


def gestures(d,cx,cy,w,h):
    from .gameplay import roundbuilder
    from .prototype import pointeroriginx, pointeroriginy

    g = d.g
    b = roundbuilder(d)
    press = "pack/touch"
    d.button("box","cards",cx,cy,3*pitch,h+10,press,caption=False)
    g.assign(press,"pack/drag",1)
    g.assign(press,"pack/settling",0)
    copy(g,press,"pack/start","mouse x")
    copy(g,press,"pack/base","pack/offset")
    g.compare("game/clock","pack/drag",1,"pack/sample")
    g.compare("game/release","pack/drag",1,"pack/release")
    for node in ("pack/sample","pack/release"):
        b.calc(node,"pack/dx","mouse x",2,"pack/start")
        b.calc(node,"pack/offset","pack/base",1,"pack/dx")
        g.compare(node,"pack/offset",0,"pack/clamp first",1)
        g.compare(node,"pack/offset",-3*pitch,"pack/clamp last",2)
        g.spawn(node,"pack/draw")
    g.assign("pack/clamp first","pack/offset",0)
    g.assign("pack/clamp last","pack/offset",-3*pitch)
    b.calc("pack/sample","pack/nearest","pack/offset",factor=-1/pitch)
    b.calc("pack/sample","pack/page change","pack/nearest",2,"pack/painted",absolute=True)
    g.compare("pack/sample","pack/page change",0,"pack/update view",1)
    for n in range(1,5):
        g.compare("pack/update view","pack/nearest",n-1,f"pack/view {n}")
    b.position("pack/draw",strip,"x","pack/offset",1)
    g.assign("pack/release","pack/drag",0)
    b.calc("pack/release","pack/distance","pack/dx",absolute=True)
    g.compare("pack/release","pack/distance",5,"pack/swipe",1)
    g.compare("pack/release","pack/distance",6,"pack/tap",2)
    b.calc("pack/swipe","pack/nearest","pack/offset",factor=-1/pitch)
    g.trigger("pack/swipe",1817,{80:g.item("pack/nearest"),77:1})
    b.calc("pack/swipe","pack/changed","pack/nearest",2,"pack",absolute=True)
    g.compare("pack/swipe","pack/changed",0,"pack/flick")
    g.compare("pack/swipe","pack/changed",0,"pack/land",1)
    copy(g,"pack/land","pack","pack/nearest")
    g.spawn("pack/land","pack/refresh")
    for sign in (-1,1):
        g.compare("pack/flick","pack/dx",0,f"pack/shift {sign}",1 if sign<0 else 2)
    g.spawn("pack/release","pack/snap",.02)
    g.assign("pack/tap","pack/center",round(pointeroriginx+cx))
    b.calc("pack/tap","pack/click x","mouse x",2,"pack/center")
    b.calc("pack/tap","pack/absolute","pack/click x",absolute=True)
    g.compare("pack/tap","pack/absolute",round(w/2),"pack/tap card",2)
    for sign in (-1,1):
        g.compare("pack/tap","pack/click x",sign*round(pitch/2),f"pack/shift {sign}",2 if sign<0 else 1)
    for n in range(1,5):
        pos = f"pack/rest {n}"
        g.compare("pack/snap","pack",n,pos)
        g.assign(pos,"pack/destination",-(n-1)*pitch)
    g.assign("pack/snap","pack/settling",1)
    g.compare("game/clock","pack/settling",1,"pack/settle")
    b.calc("pack/settle","pack/gap","pack/destination",2,"pack/offset")
    b.calc("pack/settle","pack/remainder","pack/gap",factor=.6)
    b.calc("pack/settle","pack/offset","pack/destination",2,"pack/remainder")
    b.calc("pack/settle","pack/distance","pack/gap",absolute=True)
    g.compare("pack/settle","pack/distance",3,"pack/at rest",2)
    copy(g,"pack/at rest","pack/offset","pack/destination")
    g.assign("pack/at rest","pack/settling",0)
    b.calc("pack/at rest","pack/settled change","pack",2,"pack/last settled",absolute=True)
    g.compare("pack/at rest","pack/settled change",0,"pack/finish scroll",1)
    copy(g,"pack/at rest","pack/last settled","pack")
    g.assign("boot/start","pack/last settled",1)
    g.spawn("pack/settle","pack/draw")
