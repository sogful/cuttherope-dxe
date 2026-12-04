from .packmenu import add, copy, packs


def rooms(d):
    g = d.g
    scene = "levels"
    d.placed(scene,d.matches(scene,"menu_pack_ui#3")[0],1)
    tiles = d.matches(scene,"menu_level_ui#0")+d.matches(scene,"menu_level_ui#1")
    tiles.sort(key=lambda r:(round((320-r[2])/57),r[1]))
    for n,(_,x,y,w,h,_) in enumerate(tiles,1):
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
        from .presentation import atlas,unit
        offsets = atlas("menu_level_ui")
        base = d.catalog["menu_level_ui#0"]
        for score in range(4):
            key = f"menu_level_ui#{2+score}"
            frame = d.catalog[key]
            dx,dy = (offsets[2+score][i]-offsets[0][i]+(frame[k]-base[k])/2 for i,k in enumerate(("width","height")))
            star = f"grid/rating {n}.{score}"
            d.sprite(scene,key,x+dx*unit,y-dy*unit,frame["width"]*unit,frame["height"]*unit,(g.group(openart),g.group(star)),5)
            g.toggle("grid/paint",star,False)
            g.compare("grid/paint",f"grid/stars {n}",score,star)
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
    g.assign("about/unlock all","save/all boxes",1)
    g.assign("pack/count","total stars",0)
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
            copy(g,load,"round/best stars",stars)
            copy(g,load,"round/best score",score)
            g.assign(load,"room",n)
            copy(g,bank,f"grid/stars {n}",stars)
            add(g,bank,"pack/stars",stars)
            add(g,"pack/count","total stars",stars)
            if n>1:
                cleared = f"save/cleared {index}"
                copy(g,bank,f"grid/open {n}",cleared)
                g.assign(load,cleared,1)
                g.assign("about/unlock all",cleared,1)
            update = f"save/round {index}"
            g.compare("results/mark level","level",index,update)
            copy(g,update,stars,"round/best stars")
            copy(g,update,score,"round/best score")
            if n<25:
                g.assign(update,f"save/cleared {index+1}",1)
                skip = f"pause/skip {index}"
                g.compare("pause/skip","level",index,skip)
                g.assign(skip,f"save/cleared {index+1}",1)
    g.spawn("box/refresh number","pack/count")
    g.spawn("levels/refresh number","grid/read")
    g.spawn("grid/read","grid/paint",.01)
    g.spawn("pause/skip","save/request",.03)
