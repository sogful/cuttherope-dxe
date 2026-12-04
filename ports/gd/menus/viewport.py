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
    g.spawn(start,draw)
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
    g.spawn(track,draw)
    builder.position(draw,group,"y","viewport/offset",1)
    world = g.group(group)
    for node,commands in list(g.pending.items()):
        if not node.startswith(f"draw y/{group} bit "):
            continue
        for kind,fields in commands.copy():
            if kind==901 and fields[51]==world:
                for n in range(7):
                    g.move(node,f"game/rope{n}",0,fields[29])
                    g.move(node,f"rope/pieces {n}",0,fields[29])
