def build(builder):
    g = builder.g
    rooms = []
    step = "viewport/intro tick"
    track = "viewport/track"
    draw = "viewport/draw"
    from .gameplay import mapdoc
    start,end = "viewport/start tall room","viewport/clear tall room"
    for i in range(1,101):
        height = int(mapdoc(i).find("./layer/map").get("height"))
        if height>480:
            load=f"level data/load {i}"
            rooms.append(i)
            sign=1 if float(mapdoc(i).find(".//candy").get("y"))>height/2 else -1
            g.assign(load,"viewport/direction",sign)
            g.assign(load,"viewport/start offset",-sign*160)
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
    g.compare(start,"game/one",1,draw)
    g.assign(end,"viewport/follow offset",0)
    g.assign(end,"viewport/offset",0)
    g.compare(end,"game/one",1,draw)
    g.spawn(end,"viewport/restore pose",.01)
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
    pulse = "viewport/sample scroll"
    g.compare("game/visual contacts","viewport/tall",1,pulse)
    g.trigger(pulse,1817,{80:g.item("viewport/tick"),77:1})
    g.compare(pulse,"viewport/tick",2,draw,1)
    g.assign(draw,"viewport/tick",0)
    builder.calc(draw,"viewport/change","viewport/offset",2,"viewport/last offset")
    builder.calc(draw,"viewport/last offset","viewport/offset")
    builder.calc(draw,"viewport/remaining","viewport/change",absolute=True)
    moving="viewport/scroll"
    g.compare(draw,"viewport/remaining",0,moving,1)
    posemotion(builder,moving,draw)
    small="viewport/short scroll"
    large="viewport/long scroll"
    g.compare(moving,"viewport/remaining",25,small,2)
    g.compare(moving,"viewport/remaining",24,large,1)
    banks = scrollbanks(builder,rooms)
    for index in rooms:
        g.spawn(f"level data/load {index}",start)
    for sign,test in ((1,1),(-1,2)):
        for size in sorted(set(range(1,25))|{32,64,128,256,512},reverse=True):
            amount=sign*size
            shift=f"viewport/shift {amount}"
            if size<=24:
                g.compare(small,"viewport/change",amount,shift)
            if size&(size-1)==0:
                g.compare(large,"viewport/change",amount-sign,shift,test)
            g.trigger(shift,1817,{80:g.item("viewport/change"),77:-amount})
            for bank,gate in banks:
                g.trigger(shift,901,{57:f"{g.group(shift)}.{gate}",51:bank,28:0,29:amount,10:0})


#//////////////////////////////////////////////////////////////////////#


def posemotion(builder,moving,draw):
    from . import presentation,roundlayers

    g = builder.g
    art = "viewport/animated pose"
    still = "viewport/still pose"
    begin = "viewport/hold pose"
    restore = "viewport/restore pose"
    idle = "viewport/idle check"
    timer = "viewport/pose delay"
    target = str(g.group("game/target"))
    world = str(g.group("viewport/world"))
    for row in g.objects:
        if row.get(24) not in (roundlayers.target,roundlayers.target+.5):
            continue
        groups = str(row.get(57,"")).split(".")
        if target in groups and world in groups:
            groups[groups.index(world)] = str(g.group(art))
            row[57] = ".".join(groups)
    presentation.quad(builder,"char_animations",0,("game/target",still),roundlayers.target)
    x,y = presentation.center
    y += builder.demo.park["rainbow"]
    anchor = g.group("viewport/pose anchor")
    for group,extra in ((anchor,world),(g.group(art),None)):
        ids = [builder.demo.viewgroup("rainbow"),target,group]
        if extra:
            ids.append(extra)
        g.object(2016,x,y,{57:".".join(map(str,ids)),274:group,155:1})
    g.toggle("boot/start",still,False)
    g.compare(moving,timer,0,begin)
    g.toggle(begin,art,False)
    g.toggle(begin,still,True)
    g.assign(moving,timer,2)
    g.compare(draw,timer,0,idle,1)
    g.trigger(idle,1817,{80:g.item(timer),77:-1})
    g.compare(idle,timer,0,restore)
    for event in ("game/fed commit","game/lost commit","game/popped commit","rainbow/open pause"):
        g.compare(event,timer,0,restore,1)
    g.assign(restore,timer,0)
    g.toggle(restore,still,False)
    g.toggle(restore,art,True)
    g.trigger(restore,901,{51:g.group(art),71:anchor,100:1,10:0})


#//////////////////////////////////////////////////////////////////////#


def scrollbanks(builder,rooms):
    from .gameplay import readmap
    from collections import Counter

    g = builder.g
    world = g.group("viewport/world")
    names = {v:k for k,v in g.groups.items()}
    features = {}
    for index in rooms:
        parts = readmap(index)[1]
        counts = Counter(entry.tag for entry,_,_ in parts)
        hooks = [entry for entry,_,_ in parts if entry.tag=="grab"]
        features[index] = {"world",f"backdrop {(index-1)//25+1}"}
        if any(float(h.get("moveLength",-1))>0 for h in hooks):
            features[index].add("rails")
        if any(h.get("spider")=="true" for h in hooks):
            features[index].add("spiders")
        if counts["sock"]:
            features[index].add("hats")
        if counts["pump"] or counts["electro"]:
            features[index].add("machines")
        if counts["bubble"]>1:
            features[index].add("bubbles")

    types = {"rail/":"rails","spider/":"spiders","hats/":"hats","pump/":"machines","electro/":"machines"}
    for row in g.objects:
        ids = str(row.get(57,"")).split(".")
        if str(world) not in ids:
            continue
        name = names.get(int(ids[1]),"")
        kind = next((value for key,value in types.items() if name.startswith(key)),None)
        if name.startswith("game/bubble") and name[11:].isdigit() and int(name[11:])>0:
            kind = "bubbles"
        if kind:
            ids[ids.index(str(world))] = str(g.group("viewport/"+kind))
            row[57] = ".".join(ids)

    banks = []
    for kind in sorted(set.union(*features.values())):
        gate = "viewport/enable "+kind
        for index,used in features.items():
            g.toggle(f"level data/load {index}",gate,kind in used)
        banks.append((g.group("viewport/"+kind),g.group(gate)))
    for kind in ("game/rope","rope/pieces "):
        for n in range(7):
            banks.append((g.group(kind+str(n)),g.group("viewport/enable world")))
    return banks
