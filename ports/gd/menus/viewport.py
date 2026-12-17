def build(builder):
    g = builder.g
    group = "viewport/world"
    step = "viewport/intro tick"
    track = "viewport/track"
    draw = "viewport/draw"
    from .gameplay import mapdoc
    start,end = "viewport/start tall room","viewport/clear tall room"
    for i in range(1,101):
        height = int(mapdoc(i).find("./layer/map").get("height"))
        if height>480:
            load=f"level data/load {i}"
            for box in range(1,5):
                g.toggle(load,f"viewport/scroll box {box}",box==(i-1)//25+1)
            sign=1 if float(mapdoc(i).find(".//candy").get("y"))>height/2 else -1
            g.assign(load,"viewport/direction",sign)
            g.assign(load,"viewport/start offset",-sign*160)
            g.spawn(load,start)
            g.spawn(f"level data/clear {i}",end)
    g.assign(start,"viewport/tall",1)
    g.assign(end,"viewport/tall",0)
    g.assign("boot/start","viewport/input",1)
    g.assign(start,"viewport/input",0)
    g.assign(end,"viewport/input",1)
    g.assign(start,"viewport/intro running",1)
    g.assign(end,"viewport/intro running",0)
    g.assign(start,"viewport/fast",0)
    g.assign(start,"viewport/distance",0)
    g.assign(start,"viewport/speed",200)
    builder.calc(start,"viewport/offset","viewport/start offset")
    camera = "viewport/camera motion"
    objects = "viewport/object motion"
    hud = "viewport/overlay"
    from . import roundlayers
    for row in g.objects:
        if row.get(24) in (roundlayers.hud,roundlayers.cuttrail) and str(row.get(57,"")).split(".")[0]==str(builder.demo.viewgroup("rainbow")):
            row[57] = f"{row[57]}.{g.group(hud)}"
    g.assign(start,"viewport/camera active",1)
    g.toggle(start,camera,True)
    g.toggle(start,objects,False)
    g.compare(start,"game/one",1,draw)
    reset = "viewport/settle camera"
    for node in ("rainbow/open pause","rainbow/restart","game/fed commit","game/lost commit",
                 "game/popped commit","cursor/check jetpack",end):
        g.compare(node,"viewport/camera active",1,reset)
    g.compare("viewport/finish","cursor/mod",0,"viewport/check vanilla")
    g.compare("viewport/check vanilla","viewport/camera active",1,reset)
    g.assign(reset,"viewport/camera active",0)
    builder.calc(reset,"viewport/saved offset","viewport/offset")
    g.assign(reset,"viewport/offset",0)
    g.compare(reset,"game/one",1,draw)
    g.toggle(reset,camera,False)
    g.toggle(reset,objects,True)
    builder.calc(reset,"viewport/offset","viewport/saved offset")
    g.spawn(reset,draw)
    g.assign(end,"viewport/follow offset",0)
    g.assign(end,"viewport/offset",0)
    g.spawn(end,draw)
    g.compare("game/allow pointer","viewport/intro running",1,"viewport/accelerate")
    g.assign("viewport/accelerate","viewport/fast",1)
    g.compare("game/before physics","viewport/tall",1,"viewport/update")
    g.compare("viewport/update","viewport/intro running",0,track)
    builder.calc(step,"viewport/distance","viewport/distance",1,"viewport/speed")
    g.compare(step,"viewport/distance",1439*625,"viewport/finish",1)
    g.assign("viewport/finish","viewport/distance",1440*625)
    g.assign("viewport/finish","viewport/intro running",0)
    g.compare(step,"viewport/distance",1340*625,"viewport/unlock",1)
    g.assign("viewport/unlock","viewport/input",1)
    g.compare(step,"viewport/fast",1,"viewport/fast step")
    g.compare("viewport/fast step","viewport/speed",5500*10,"viewport/boost",2)
    builder.calc("viewport/boost","viewport/speed","viewport/speed",factor=1.5)
    g.compare(step,"viewport/fast",0,"viewport/normal step")
    g.compare("viewport/normal step","viewport/distance",720*625,"viewport/speed up",2)
    g.compare("viewport/normal step","viewport/distance",720*625-1,"viewport/slow down",1)
    for node,amount,bound,test in (("speed up",128,10000,1),("slow down",-64,3000,2)):
        change = "viewport/"+node
        g.trigger(change,1817,{80:g.item("viewport/speed"),77:amount})
        g.compare(change,"viewport/speed",bound,change+" limit",test)
        g.assign(change+" limit","viewport/speed",bound)
    builder.calc(step,"viewport/offset","viewport/distance",3,"viewport/direction",factor=2812.5,divide=True)
    builder.calc(step,"viewport/offset","viewport/offset",1,"viewport/start offset")
    builder.calc(step,"viewport/follow offset","viewport/offset",factor=256)
    g.spawn(step,draw)
    builder.calc(track,"viewport/target","y",factor=-16)
    for mode,value,endname in ((1,160,"bottom"),(2,-160,"top")):
        node = "viewport/"+endname
        g.compare(track,"viewport/target",value*256,node,mode)
        g.assign(node,"viewport/target",value*256)
    builder.calc(track,"viewport/gap","viewport/target",2,"viewport/follow offset")
    builder.calc(track,"viewport/delta","viewport/gap",factor=.016*14)
    builder.calc(track,"viewport/magnitude","viewport/gap",absolute=True)
    g.compare(track,"viewport/magnitude",3,"viewport/settle",2)
    builder.calc("viewport/settle","viewport/delta","viewport/gap")
    builder.calc(track,"viewport/follow offset","viewport/follow offset",1,"viewport/delta")
    builder.calc(track,"viewport/offset","viewport/follow offset",factor=256,divide=True)
    g.compare("game/visual contacts","viewport/tall",1,draw)
    builder.calc(draw,"viewport/change","viewport/offset",2,"viewport/last offset")
    builder.calc(draw,"viewport/last offset","viewport/offset")
    builder.calc(draw,"viewport/remaining","viewport/change",absolute=True)
    moving="viewport/scroll"
    g.compare(draw,"viewport/remaining",0,moving,1)
    small="viewport/short scroll"
    large="viewport/long scroll"
    g.compare(moving,"viewport/remaining",17,small,2)
    g.compare(moving,"viewport/remaining",16,large,1)
    groups=[group,*(f"game/rope{n}" for n in range(7)),*(f"rope/pieces {n}" for n in range(7))]
    for sign,test in ((1,1),(-1,2)):
        for size in sorted(set(range(1,17))|{32,64,128,256,512},reverse=True):
            amount=sign*size
            shift=f"viewport/shift {amount}"
            if size<=16:
                g.compare(small,"viewport/change",amount,shift)
            if size&(size-1)==0:
                g.compare(large,"viewport/change",amount-sign,shift,test)
            g.trigger(shift,1817,{80:g.item("viewport/change"),77:-amount})
            for target in ("camera/frame center","camera/matte",hud):
                g.trigger(shift,901,{57:f"{g.group(shift)}.{g.group(camera)}",51:g.group(target),
                                     28:0,29:-amount,10:0})
            g.trigger(shift,1914,{57:f"{g.group(shift)}.{g.group(camera)}",71:g.group("camera/frame center"),
                                  155:1,212:1,10:0})
            for target in groups:
                g.trigger(shift,901,{57:f"{g.group(shift)}.{g.group(objects)}",51:g.group(target),
                                     28:0,29:amount,10:0})
            for box in range(1,5):
                g.trigger(shift,901,{57:f"{g.group(shift)}.{g.group(objects)}.{g.group(f'viewport/scroll box {box}')}",
                                     51:g.group(f"viewport/backdrop {box}"),28:0,29:amount,10:0})
