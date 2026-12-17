from . import roundlayers


def position(builder,node,group,axis,source,divisor):
    g = builder.g
    previous = group+" "+axis
    builder.calc(node,"trail coordinate",source,factor=divisor,divide=True)
    delta = previous+" delta"
    builder.calc(node,delta,"trail coordinate",2,previous)
    builder.calc(node,previous,"trail coordinate")
    bank = "trail/position "+axis
    target = "trail/marker"
    read = previous+" read"
    builder.calc(read,"trail delta",delta)
    remap = (g.group(target),g.group(group),g.group("trail/read"),g.group(read))
    g.trigger(node,1268,{51:g.group(bank),63:0,442:".".join(map(str,remap))})


def movement(builder,axis):
    g = builder.g
    node = "trail/position "+axis
    group = "trail/marker"
    g.compare(node,"game/one",1,"trail/read")
    move = node+" positive"
    g.compare(node,"trail delta",0,move,1)
    negative = move+" negative"
    g.compare(node,"trail delta",0,negative,2)
    g.move(negative,group,-1024 if axis=="x" else 0,-1024 if axis=="y" else 0)
    g.trigger(negative,1817,{80:g.item("trail delta"),77:1024})
    g.compare(negative,"trail delta",-1,move,1)
    for bit in range(10):
        builder.calc(move,"trail half","trail delta",factor=.5,rounding=2)
        builder.calc(move,"trail even","trail half",factor=2)
        builder.calc(move,"trail bit","trail delta",2,"trail even")
        step = move+f" {bit}"
        g.compare(move,"trail bit",1,step)
        g.move(step,group,1<<bit if axis=="x" else 0,1<<bit if axis=="y" else 0)
        builder.calc(move,"trail delta","trail half")


#//////////////////////////////////////////////////////////////////////#


def buildtrail(builder):
    g,demo = builder.g,builder.demo
    view = demo.viewgroup("rainbow")
    white = g.tint("ffffff")
    steps = 32
    for axis in ("x","y"):
        movement(builder,axis)
    for event in ("game/release","game/pop bubble","game/prepare","game/fed commit",
                  "game/lost commit","rainbow/open pause","rainbow/open loading"):
        g.assign(event,"trail armed",0)
    g.compare("game/sample","trail armed",1,"trail/check scene")
    g.compare("trail/check scene","scene",8,"trail/check round")
    g.compare("trail/check round","game/active",1,"trail/sample")
    for axis in ("x","y"):
        builder.calc("game/press","trail previous "+axis,"pointer"+axis)
        builder.calc("trail/sample","trail span"+axis,"pointer"+axis,2,"trail previous "+axis)
        builder.calc("trail/sample","trail length"+axis,"trail span"+axis,absolute=True)
    builder.calc("trail/sample","trail distance","trail lengthx",1,"trail lengthy")
    g.compare("trail/sample","trail distance",1,"trail/place",1)
    builder.calc("trail/place","trail screen y","trail previous y",1,"viewport/last offset")
    builder.calc("trail/place","trail current","trail next")
    for bank in range(3):
        stroke = f"trail/stroke {bank}"
        draw = f"trail/draw {bank}"
        g.compare("trail/place","trail current",bank,draw)
        g.assign(draw,"trail next",(bank+1)%3)
        for axis in ("x","y"):
            source = "trail screen y" if axis=="y" else "trail previous x"
            position(builder,draw,stroke+" origin",axis,source,1)
            for bit in range(6):
                position(builder,draw,stroke+f" offset {bit}",axis,"trail span"+axis,steps>>bit)
        for sample in range(steps+1):
            groups = [view,g.group(stroke),g.group(stroke+" origin")]
            groups.extend(g.group(stroke+f" offset {bit}") for bit in range(6) if sample & (1<<bit))
            width = .8 if sample==steps else 2.8+2.7*sample/steps
            g.object(497,284,206+demo.park["rainbow"],{
                21:white,22:white,24:roundlayers.cuttrail,25:100,57:".".join(map(str,groups)),
                64:1,67:1,96:1,121:1,128:width/50,129:width/50,134:1,
            })
        pending = stroke+" pending"
        ready = stroke+" placed"
        reveal = stroke+" show"
        for event in ("boot/start","game/prepare","game/initialize","rainbow/open pause","rainbow/open loading"):
            g.assign(event,pending,0)
            g.trigger(event,1007,{51:g.group(stroke),35:0,10:0})
        g.assign(draw,pending,1)
        g.trigger(draw,1007,{51:g.group(stroke),35:0,10:0})
        g.spawn(draw,ready,.018)
        g.compare(ready,pending,1,reveal)
        g.trigger(reveal,1007,{51:g.group(stroke),35:1,10:0})
        fade = f"trail/fade {bank}"
        g.spawn(draw,fade,2/30)
        g.trigger(fade,1007,{51:g.group(stroke),35:0,10:1/30})
    for axis in ("x","y"):
        builder.calc("trail/sample","trail previous "+axis,"pointer"+axis)
