import json
from functools import cache

import numpy as np
from PIL import Image

from .materials import geometry
from .presentation import atlas, images, unit
from .packmenu import add, copy, packs


@cache
def ratingart():
    frames = json.loads((images/"menu_level_ui.json").read_bytes())["frames"][2:6]
    layers = []
    previous = None
    with Image.open(images/"menu_level_ui.png") as sheet:
        for score,entry in enumerate(frames):
            x,y,w,h = (entry["frame"][field] for field in ("x","y","w","h"))
            canvas = Image.new("RGBA",(139,72))
            canvas.paste(sheet.crop((x,y,x+w,y+h)),(0,0))
            red,green,blue,alpha = np.array(canvas).transpose(2,0,1)
            outer = (alpha>125)&(green>116)&(red<green*1.22)
            if score:
                fresh = outer&~previous
                regions = [(fresh,(255,255,255)),(fresh&(blue<128),(255,234,0))]
            else:
                rim = (alpha>125)&(red>92)
                regions = [(alpha>125,(0,0,1)),(rim,(216,141,81)),(rim&(red<182),(148,95,61))]
            rows = []
            for rank,(mask,color) in enumerate(regions):
                rows.extend((*row,0,0,*color,255,5,rank,0) for row in geometry(mask,.78))
            layers.append(rows)
            previous = outer
    return layers


def rooms(d):
    g = d.g
    scene = "levels"
    d.placed(scene,d.matches(scene,"menu_pack_ui#3")[0],1)
    tiles = d.matches(scene,"menu_level_ui#0")+d.matches(scene,"menu_level_ui#1")
    tiles.sort(key=lambda r:(round((320-r[2])/57),r[1]))
    for n,(_,_,_,w,h,_) in enumerate(tiles,1):
        row,column = divmod(n-1,5)
        x = 284.041+(column-2)*50.664
        y = 206+(2-row)*57.2
        openart = f"grid/tile {n}"
        lock = f"grid/lock {n}"
        check = f"grid/check {n}"
        select = f"grid/select {n}"
        d.button(scene,str(n),x,y,w,h,check,False,caption=False)
        g.compare(check,f"grid/open {n}",1,select)
        copy(g,select,"level","pack/first")
        g.trigger(select,1817,{80:g.item("level"),77:n-1})
        g.assign(select,"room",n)
        g.spawn(select,d.route(scene,"loading"))
        if n>1:
            d.placed(scene,("menu_level_ui#1",x,y,w,h,0),3,(g.group(lock),))
        d.sprite(scene,"menu_level_ui#0",x,y,42.23,43.56,(g.group(openart),),3)
        d.label(scene,str(n),x+.5,y+3,18.4,28,False,(openart,))
        offsets = atlas("menu_level_ui")
        base = d.catalog["menu_level_ui#0"]
        for score in range(4):
            key = f"menu_level_ui#{2+score}"
            frame = d.catalog[key]
            dx,dy = (offsets[2+score][i]-offsets[0][i]+(frame[k]-base[k])/2 for i,k in enumerate(("width","height")))
            star = f"grid/rating {n}.{score}"
            groups = (g.group(openart),g.group(star)) if score else (g.group(openart),)
            d.sprite(scene,key,x+dx*unit,y-dy*unit,frame["width"]*unit,frame["height"]*unit,
                     groups,5,4+score*4,geometry=ratingart()[score])
            if score:
                g.toggle("grid/paint",star,False)
                g.compare("grid/paint",f"grid/stars {n}",score-1,star,1)
        g.toggle("grid/paint",openart,False)
        g.compare("grid/paint",f"grid/open {n}",1,openart)
        if n>1:
            g.toggle("grid/paint",lock,False)
            g.compare("grid/paint",f"grid/open {n}",0,lock)
    d.startotal(scene,546,352)
    d.back(scene,d.route(scene,"box"))


def records(d):
    g = d.g
    g.assign("boot/start","room",1)
    g.assign("boot/start","pack/first",1)
    g.assign("boot/start","grid/open 1",1)
    g.assign("reset/confirm","save/all boxes",0)
    g.assign("pack/count","total stars",0)
    gates = [g.group(f"save/box bank {n}") for n in range(1,len(packs)+1)]
    for box,_ in enumerate(packs,1):
        first = 25*(box-1)+1
        bank = f"grid/box {box}"
        g.compare("grid/read","pack",box,bank)
        g.assign(bank,"pack/first",first)
        g.assign(bank,"pack/stars",0)
        for n in range(1,26):
            index = first+n-1
            stars = f"save/stars {index}"
            score = f"results/best score {index}"
            load = f"level data/load {index}"
            for i,gate in enumerate(gates,1):
                g.trigger(load,1049,{51:gate,56:int(i==box)})
            copy(g,load,"round/best stars",stars)
            copy(g,load,"round/best score",score)
            g.assign(load,"room",n)
            copy(g,bank,f"grid/stars {n}",stars)
            add(g,bank,"pack/stars",stars)
            add(g,"pack/count","total stars",stars)
            if n>1:
                cleared = f"save/cleared {index}"
                copy(g,bank,f"grid/open {n}",cleared)
            update = f"save/round {index}"
            g.groups[update] = g.group(f"save/room column {n}")
            g.compare("results/mark level","level",index,update)
            copy(g,update,stars,"round/best stars")
            copy(g,update,score,"round/best score")
            if n<25:
                g.assign(update,f"save/cleared {index+1}",1)
                skip = f"pause/skip {index}"
                g.groups[skip] = g.group(f"pause/skip column {n}")
                g.compare("pause/skip","level",index,skip)
                g.assign(skip,f"save/cleared {index+1}",1)
            for event in ((update,skip) if n<25 else (update,)):
                for _,fields in g.pending[event]:
                    fields[57] = f"{g.group(event)}.{gates[box-1]}"
    g.spawn("box/refresh number","pack/count")
    g.spawn("levels/refresh number","grid/read")
    g.spawn("grid/read","grid/check unlock",.01)
    g.compare("grid/check unlock","save/all boxes",1,"grid/open all rooms")
    for n in range(2,26):
        g.assign("grid/open all rooms",f"grid/open {n}",1)
    g.spawn("grid/check unlock","grid/paint",.01)
    g.spawn("pause/skip","save/request",.03)
