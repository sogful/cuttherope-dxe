import math


steps = 256


def project(value, bit):
    return math.copysign(math.floor(abs(value)*(1<<bit)/steps+.5),value)


def weights(value):
    return [bit for bit in range(9) if value & (1<<bit)]


def digits(value, radix):
    mask = radix-1
    shift = 1
    while value:
        part = (value & mask)*shift
        if part:
            yield part
        value //= radix
        shift *= radix


def amounts(radix):
    return sorted({part for value in range(1,steps+1) for part in digits(value,radix)})


def contribution(value, part):
    return sum(project(value,bit) for bit in weights(part))


def strand(builder, slot):
    demo,g = builder.demo,builder.g
    scene = "rainbow"
    for sample in range(1,steps):
        t = sample/steps
        arch = round(steps*4*t*(1-t))
        keys = [
            f"game/rope{slot}",
            *(f"rope/candy {part}" for part in digits(sample,4)),
            *(f"rope/pin {slot}.{part}" for part in digits(steps-sample,16)),
            *(f"rope/sag {slot}.{part}" for part in digits(arch,16)),
        ]
        base = (172,112,70) if (sample//12)%2==0 else (121,78,47)
        shade = .45 if (sample//12)%2==0 else .4
        tint = "".join(f"{round(value*(shade+(1-shade)*round(t*7)/7)):02x}" for value in base)
        groups = (demo.viewgroup(scene),*(g.group(key) for key in keys))
        assert len(groups)<=10
        g.rect(284,206+demo.park[scene],2.45,3.05,g.tint(tint),groups,2)


def place(g, init, clear, slot, x, y):
    for part in amounts(16):
        if part==steps:
            continue
        dx,dy = contribution(x,part),contribution(y,part)
        if dx or dy:
            group = f"rope/pin {slot}.{part}"
            g.move(init,group,dx,dy)
            g.move(clear,group,-dx,-dy)


def followcandy(builder, dest):
    g = builder.g
    reference = g.group("rope/tail reference")
    g.rect(0,800,.1,.1,g.tint("000000",0),(reference,g.group(dest)))
    event = "rope/follow tail"
    g.spawn("boot/start",event)
    for part in amounts(4):
        if part==steps:
            continue
        g.trigger(event,1347,{51:g.group(f"rope/candy {part}"),71:reference,
                              72:part/steps,73:part/steps,10:600})
    g.spawn(event,event,600)


#//////////////////////////////////////////////////////////////////////#


def bow(builder, slot, solve):
    g = builder.g
    name = f"grab{slot}"
    builder.calc(solve,"rope slack",name+"radius",2,"length",factor=1/16)
    builder.calc(solve,"bow change","rope slack",absolute=True)
    builder.calc(solve,"rope slack","rope slack",1,"bow change",.5)
    builder.calc(solve,"rope bucket","rope slack",factor=.19)
    cap = f"rope/limit bow {slot}"
    g.compare(solve,"rope bucket",10,cap,1)
    g.assign(cap,"rope bucket",10)
    builder.calc(solve,"bow change","rope bucket",2,name+"bow",absolute=True)
    update = f"rope/update bow {slot}"
    g.compare(solve,"bow change",0,update,1)
    for bucket in range(1,11):
        for item,sign in ((name+"bow",1),("rope bucket",-1)):
            mode = "lift" if sign==1 else "lower"
            event = f"rope/{mode} {slot}.{bucket}"
            g.compare(update,item,bucket,event)
            for part in amounts(16):
                amount = contribution(bucket*4,part)
                if amount:
                    g.move(event,f"rope/sag {slot}.{part}",0,sign*amount)
    builder.calc(update,name+"bow","rope bucket")
    builder.calc(update,name+"drop","rope bucket",factor=4)


#//////////////////////////////////////////////////////////////////////#


def cutting(builder, slot):
    g = builder.g
    name = f"grab{slot}"
    event,hit = f"cut/test {slot}",f"cut/release {slot}"
    for gate in ("game/sample","game/tap"):
        check = f"{gate} hook {slot}"
        g.compare(gate,"cut accepted",0,check)
        g.compare(check,name+"state",1,event)
    g.assign(hit,name+"state",0)
    g.assign(hit,"cut accepted",1)
    g.toggle(hit,f"game/rope{slot}",False)
    g.assign(event,"cut found",0)
    for axis in ("x","y"):
        builder.calc(event,"rope span"+axis,"pos"+axis,2,name+axis)
        builder.calc(event,"strand start"+axis,name+axis)
    for sample in range(1,5):
        t = sample/4
        for axis in ("x","y"):
            builder.calc(event,"project","rope span"+axis,factor=t)
            builder.calc(event,"strand end"+axis,name+axis,1,"project")
        if sample!=4:
            builder.calc(event,"dip",name+"drop",factor=4*t*(1-t))
            builder.calc(event,"strand endy","strand endy",2,"dip")
        drag = f"cut/swipe {slot}.{sample}"
        tap = f"cut/tap {slot}.{sample}"
        found = f"cut/hit {slot}.{sample}"
        g.compare(event,"cut mode",0,drag)
        g.compare(event,"cut mode",1,tap)
        intersections(builder,drag,tap,found)
        for axis in ("x","y"):
            builder.calc(event,"strand start"+axis,"strand end"+axis)
    g.compare(event,"cut found",1,hit)


def intersections(builder,drag,tap,found):
    calc,g = builder.calc,builder.g
    for axis in ("x","y"):
        calc(drag,"stroke"+axis,"pointer"+axis,2,"previous"+axis)
        calc(drag,"rope"+axis,"strand end"+axis,2,"strand start"+axis)
        calc(drag,"toanchor"+axis,"strand start"+axis,2,"previous"+axis)
        calc(drag,"tocandy"+axis,"strand end"+axis,2,"previous"+axis)
        calc(drag,"tostart"+axis,"previous"+axis,2,"strand start"+axis)
        calc(drag,"toend"+axis,"pointer"+axis,2,"strand start"+axis)

    def cross(out,a,b):
        calc(drag,"cross left",a+"x",3,b+"y")
        calc(drag,"cross right",a+"y",3,b+"x")
        calc(drag,out,"cross left",2,"cross right")

    def sign(out):
        calc(drag,"abs",out,absolute=True)
        calc(drag,"denom","abs",1,"game/one")
        calc(drag,out,out,4,"denom")

    for out,edge,first,second in (("hit stroke","stroke","toanchor","tocandy"),("hit rope","rope","tostart","toend")):
        cross("side a",edge,first)
        sign("side a")
        cross("side b",edge,second)
        sign("side b")
        calc(drag,"same","side a",1,"side b",.5,True,2)
        calc(drag,out,"game/one",2,"same")
    cross("crossing","stroke","rope")
    sign("crossing")
    calc(drag,"moving","crossing",absolute=True)
    calc(drag,"hit","hit rope",3,"hit stroke")
    calc(drag,"hit","hit",3,"moving")
    g.compare(drag,"hit",1,found)
    for axis in ("x","y"):
        calc(tap,"ra"+axis,"strand end"+axis,2,"strand start"+axis)
        calc(tap,"pa"+axis,"pointer"+axis,2,"strand start"+axis)
        calc(tap,"dot"+axis,"pa"+axis,3,"ra"+axis)
        calc(tap,"len"+axis,"ra"+axis,3,"ra"+axis)
    calc(tap,"dot","dotx",1,"doty")
    calc(tap,"len","lenx",1,"leny")
    calc(tap,"a","pax",3,"ray")
    calc(tap,"b","pay",3,"rax")
    calc(tap,"dist","a",2,"b",1,True)
    calc(tap,"span","rax",absolute=True)
    calc(tap,"span y","ray",absolute=True)
    calc(tap,"slack","span",1,"span y",5)
    calc(tap,"off line","dist",2,"slack")
    calc(tap,"end cap","dot",2,"len")
    g.compare(tap,"len",0,tap+" valid",1)
    g.compare(tap+" valid","dot",-5,tap+" start",1)
    g.compare(tap+" start","end cap",5,tap+" end",2)
    g.compare(tap+" end","off line",1,found,2)
    g.assign(found,"cut found",1)
