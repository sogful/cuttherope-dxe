from .graph import number


def particles():
    fields = [0]*72
    fields[0:5] = (1,.035,.10,0,1000)
    fields[17],fields[29] = 5.2,1
    for i in (21,23,25,27,33,35,37):
        fields[i] = 1
    return {145:"a".join(number(value) for value in fields),123:1,121:1,134:1}


def burst(g,node,marker):
    g.trigger(node,3608,{51:g.group("trail/white particle"),71:g.group(marker),554:1})


#//////////////////////////////////////////////////////////////////////#


def buildtrail(builder):
    from . import roundlayers

    g,demo = builder.g,builder.demo
    view = demo.viewgroup("rainbow")
    y = 206+demo.park["rainbow"]
    group = g.group("trail/white particle")
    g.object(2065,284,y,{**particles(),57:f"{view}.{group}",24:roundlayers.cuttrail,25:100})
    for sample in range(1,17):
        marker = f"trail/point {sample}"
        groups = (view,g.group(marker),g.group("trail/origin"),
                  *(g.group(f"trail/step {bit}") for bit in range(5) if sample & (1<<bit)))
        g.rect(284,y,.2,.2,g.tint("ffffff",0),groups,4)
        gate = "trail/draw" if sample==16 else "trail/medium" if sample%4==0 else "trail/long"
        burst(g,gate,marker)

    for event in ("game/release","game/pop bubble","game/pause request","game/restart request","game/prepare",
                  "game/fed commit","game/lost commit","rainbow/open pause","rainbow/open loading"):
        g.assign(event,"trail armed",0)
    g.compare("game/sample","trail armed",1,"trail/check scene")
    g.compare("trail/check scene","scene",8,"trail/check round")
    g.compare("trail/check round","game/active",1,"trail/sample")
    for axis in ("x","y"):
        builder.calc("trail/sample","trail span"+axis,"pointer"+axis,2,"previous"+axis)
        builder.calc("trail/sample","trail length"+axis,"trail span"+axis,absolute=True)
    builder.calc("trail/sample","trail distance","trail lengthx",1,"trail lengthy")
    g.compare("trail/sample","trail distance",1,"trail/place",1)
    builder.calc("trail/place","trail screen y","previousy",1,"viewport/offset")
    for axis in ("x","y"):
        source = "trail screen y" if axis=="y" else "previousx"
        builder.position("trail/place","trail/origin",axis,source,1)
        for bit in range(5):
            builder.position("trail/place",f"trail/step {bit}",axis,"trail span"+axis,(1<<bit)/16)
    g.compare("trail/place","trail distance",0,"trail/draw",1)
    g.compare("trail/place","trail distance",5,"trail/medium",1)
    g.compare("trail/place","trail distance",19,"trail/long",1)
