def build(builder):
    g = builder.g
    group = "viewport/world"
    step = "viewport/intro half step"
    track = "viewport/track"
    draw = "viewport/draw"
    from .gameplay import mapdoc
    start,end = "viewport/start tall room","viewport/clear tall room"
    for i in range(1,101):
        height = int(mapdoc(i).find("./layer/map").get("height"))
        if height>480:
            g.spawn(f"level data/load {i}",start)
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
    g.assign(start,"viewport/speed",60)
    g.assign(start,"viewport/offset",-160)
    g.spawn(start,draw)
    g.assign(end,"viewport/offset",0)
    g.spawn(end,draw)
    g.compare("game/allow pointer","viewport/input",0,"viewport/accelerate")
    g.assign("viewport/accelerate","viewport/fast",1)
    g.compare("game/contacts","viewport/tall",1,"viewport/update")
    g.compare("viewport/update","viewport/intro running",0,track)
    g.compare("viewport/update","viewport/intro running",1,"viewport/intro tick")
    for _ in range(2):
        g.compare("viewport/intro tick","viewport/intro running",1,step)
    builder.calc(step,"viewport/distance","viewport/distance",1,"viewport/speed")
    g.compare(step,"viewport/distance",1440*180-1,"viewport/finish",1)
    g.assign("viewport/finish","viewport/distance",1440*180)
    g.assign("viewport/finish","viewport/intro running",0)
    g.compare(step,"viewport/distance",1340*180,"viewport/unlock",1)
    g.assign("viewport/unlock","viewport/input",1)
    g.compare(step,"viewport/fast",1,"viewport/fast step")
    g.compare("viewport/fast step","viewport/speed",5500*3,"viewport/boost",2)
    builder.calc("viewport/boost","viewport/speed","viewport/speed",factor=1.5)
    g.compare(step,"viewport/fast",0,"viewport/normal step")
    g.compare("viewport/normal step","viewport/distance",720*180,"viewport/speed up",2)
    g.compare("viewport/normal step","viewport/distance",720*180-1,"viewport/slow down",1)
    for node,amount,bound,test in (("speed up",40,3000,1),("slow down",-20,900,2)):
        change = "viewport/"+node
        g.trigger(change,1817,{80:g.item("viewport/speed"),77:amount})
        g.compare(change,"viewport/speed",bound,change+" limit",test)
        g.assign(change+" limit","viewport/speed",bound)
    builder.calc("viewport/intro tick","viewport/offset","viewport/distance",factor=810,divide=True)
    g.trigger("viewport/intro tick",1817,{80:g.item("viewport/offset"),77:-160})
    g.spawn("viewport/intro tick",draw)
    builder.calc(track,"viewport/target","posy",factor=-1)
    for mode,value,endname in ((1,160,"bottom"),(2,-160,"top")):
        node = "viewport/"+endname
        g.compare(track,"viewport/target",value,node,mode)
        g.assign(node,"viewport/target",value)
    builder.calc(track,"viewport/gap","viewport/target",2,"viewport/offset")
    builder.calc(track,"viewport/delta","viewport/gap",factor=1-(1-14/60)**2)
    builder.calc(track,"viewport/magnitude","viewport/gap",absolute=True)
    g.compare(track,"viewport/magnitude",2,"viewport/settle",2)
    builder.calc("viewport/settle","viewport/delta","viewport/gap")
    builder.calc(track,"viewport/offset","viewport/offset",1,"viewport/delta")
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
