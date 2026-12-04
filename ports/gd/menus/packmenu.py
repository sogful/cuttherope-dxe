import json
from functools import cache

import cv2
import numpy as np
from PIL import Image

from .materials import geometry
from .presentation import images


packs = json.loads((images.parent/"ctroriginal_packs.json").read_bytes())[:4]
pitch = 142
strip = "pack/strip"


def copy(g,node,dest,src):
    g.trigger(node,3619,{80:g.item(src),476:1,51:g.item(dest),478:1,481:1,482:3,479:1,485:1})


def add(g,node,dest,src):
    g.trigger(node,3619,{80:g.item(dest),476:1,95:g.item(src),477:1,51:g.item(dest),478:1,481:1,482:3,479:1,485:1})


@cache
def trimart(index):
    atlas = json.loads((images/"menu_pack_ui.json").read_bytes())["frames"][index]["frame"]
    x,y,w,h = (atlas[k] for k in ("x","y","w","h"))
    with Image.open(images/"menu_pack_ui.png") as page:
        tile = page.crop((x,y,x+w,y+h)).convert("RGBA")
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


def icon(d,index,x,y,group,mirror=False):
    key = f"menu_pack_ui#{index}"
    w,h,art = trimart(index)
    d.catalog.setdefault(key,{"width":w,"height":h})
    if mirror:
        art = [(r[0],w-r[1],r[2],r[3],r[4],-r[5],1,0,*r[8:]) for r in art]
    d.sprite("box",key,x,y,w*2/9,h*2/9,tuple(d.g.group(v) for v in group),z=6,geometry=art)


def draw(d):
    g = d.g
    scene = "box"
    _,cx,cy,w,h,_ = d.matches(scene,"menu_pack_selection#0")[0]
    g.assign("boot/start","pack",1)
    for n,pack in enumerate(packs,1):
        offset = (n-1)*pitch
        x = cx+offset
        unlocked,locked = f"pack/open {n}",f"pack/locked {n}"
        for sprite,z in (("menu_pack_ui#0",1),("char_animations#0",3)):
            d.placed(scene,d.matches(scene,sprite)[0],z,(g.group(strip),g.group(unlocked)),dx=offset)
        key = f"menu_pack_selection#{n-1}"
        frame = d.catalog[key]
        d.sprite(scene,key,x,cy,frame["width"]*2/9,frame["height"]*2/9,(g.group(strip),),z=5)
        for code in d.locales:
            strings = json.loads((images.parent/"locales"/(code+".json")).read_bytes())
            d.label(scene,f"{n}. "+strings[pack["packName"]],x,239,11,w-8,codes=(code,),literal=True,extra=(strip,))
        if n>1:
            icon(d,2,x,cy-12,(strip,locked))
            d.label(scene,str(pack["unlockStars"]),x,cy-18,12,38,False,(strip,locked))
        g.toggle("pack/refresh",unlocked,n==1)
        if n>1:
            g.toggle("pack/refresh",locked,True)
            ready = f"pack/allow {n}"
            g.compare("pack/refresh","total stars",pack["unlockStars"]-1,ready,1)
            g.compare("pack/refresh","save/all boxes",1,ready)
            g.toggle(ready,locked,False)
            g.toggle(ready,unlocked,True)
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
    for sign,x in ((-1,47),(1,522)):
        arrow = f"pack/arrow {sign}"
        icon(d,6,x,206,(arrow,),mirror=sign==1)
        d.button(scene,arrow,x,206,39,51,"pack/shift "+str(sign),caption=False)
        g.toggle("pack/refresh",arrow,True)
        end = f"{arrow} end"
        g.compare("pack/refresh","pack",1 if sign<0 else 4,end)
        g.toggle(end,arrow,False)
    d.placed(scene,d.matches(scene,"menu_results#13")[0],5)
    d.startotal(scene,546,352)
    d.back(scene,d.route(scene,"home"))
    g.spawn("box/refresh number","pack/refresh",.01)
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
    b.position("pack/draw",strip,"x","pack/offset",1)
    g.assign("pack/release","pack/drag",0)
    b.calc("pack/release","pack/distance","pack/dx",absolute=True)
    g.compare("pack/release","pack/distance",5,"pack/swipe",1)
    g.compare("pack/release","pack/distance",6,"pack/tap",2)
    for sign in (-1,1):
        g.compare("pack/swipe","pack/dx",0,f"pack/shift {sign}",1 if sign<0 else 2)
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
        g.assign(pos,"pack/offset",-(n-1)*pitch)
    g.spawn("pack/snap","pack/draw",.01)
