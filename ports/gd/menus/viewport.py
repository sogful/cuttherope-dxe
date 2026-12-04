def introduction():
    speed = 20
    position = 0
    samples = [0]
    while position<1440:
        for _ in range(2):
            position = min(1440,position+speed/60)
            if position<720:
                speed = min(1000,speed+800/60)
            else:
                speed = max(300,speed-400/60)
        samples.append(round(position*2/9))
    return samples


def build(builder):
    g = builder.g
    group = "viewport/world"
    step = "viewport/intro"
    track = "viewport/track"
    draw = "viewport/draw"
    start,end = "level data/load 15","level data/clear 15"
    offsets = introduction()
    g.assign("boot/start","viewport/input",1)
    g.assign(start,"viewport/input",0)
    g.assign(end,"viewport/input",1)
    g.assign(start,"viewport/age",0)
    g.assign(start,"viewport/offset",-160)
    g.spawn(start,draw)
    g.assign(end,"viewport/offset",0)
    g.spawn(end,draw)
    g.compare("game/contacts","game/layout",15,"viewport/update")
    g.compare("viewport/update","viewport/age",len(offsets)-1,track)
    g.compare("viewport/update","viewport/age",len(offsets)-1,step,2)
    g.trigger(step,1817,{80:g.item("viewport/age"),77:1})
    touches = next(i for i,offset in enumerate(offsets) if 320-offset<100*2/9)
    g.compare(step,"viewport/age",touches,"viewport/unlock")
    g.assign("viewport/unlock","viewport/input",1)
    previous = None
    for i,(a,b) in enumerate(zip(offsets,offsets[1:]),1):
        change = b-a
        if change!=previous:
            node = f"viewport/pan {change}"
            g.compare(step,"viewport/age",i,node)
            if node not in g.pending:
                g.assign(node,"viewport/speed",change)
        previous = change
    builder.calc(step,"viewport/offset","viewport/offset",1,"viewport/speed")
    g.spawn(step,draw)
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
                for n in range(6):
                    g.move(node,f"game/rope{n}",0,fields[29])
                    g.move(node,f"rope/pieces {n}",0,fields[29])
