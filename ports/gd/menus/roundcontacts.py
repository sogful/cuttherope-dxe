import math


def bounds(g, init, scale, precision, width, height):
    unit = scale * precision / 3
    # Desktop candy and star collision rectangles are offset from their atlas centers.
    boxes = {
        "star": (-9, 6.5, 97, 93),
        "pop": (0, 0, 60, 60),
    }
    for name, (cx, cy, hx, hy) in boxes.items():
        for axis, offset, half in (("x", cx, hx), ("y", cy, hy)):
            g.assign(init, name+" center "+axis, round(offset*unit))
            g.assign(init, name+" half "+axis, round(half*unit))
    g.assign(init, "mouth reach squared", round((200*scale/3)**2))
    g.assign(init, "kill x", round((width/2 + 2560/3)*scale*precision))
    g.assign(init, "kill y", round((height/2 + 400/3)*scale*precision))


def rectangle(builder, node, kind, hit):
    g = builder.g
    for axis in ("x", "y"):
        builder.calc(node, "contact gap "+axis, "contact "+axis, 2, kind+" center "+axis, absolute=True)
        builder.calc(node, "contact gap "+axis, "contact gap "+axis, 2, kind+" half "+axis)
    g.compare(node, "contact gap x", 1, node+" column", 2)
    g.compare(node+" column", "contact gap y", 1, hit, 2)


def mouthbounds(g,node,entry,width,height,scale,precision):
    from .chain import equations
    eq = equations(g,node)
    unit = scale*precision/3
    for axis,center,low,high in (("x",(float(entry.get("x"))-width/2)*3,-114,106),
                                 ("y",(height/2-float(entry.get("y")))*3,-84,22)):
        eq.const("mouth low "+axis,(center+low)*unit)
        eq.const("mouth high "+axis,(center+high)*unit)


def feed(builder,node):
    from .chain import equations
    g = builder.g
    for axis in "xy":
        for bound,sign in (("low",1),("high",-1)):
            equations(g,node).value("mouth outside","chain candy "+axis,"mouth "+bound+" "+axis,2,
                                    factor=sign*4096,target=1)
            inside = "mouth/inside "+bound+" "+axis
            g.compare(node,"mouth outside",-math.ceil(1.5*(2/9)*16*4096),inside,1)
            node = inside
    g.compare(node,"game/one",1,"game/fed")


def subpixel(g,node,slot,entry,width,height,scale,precision):
    for axis,dimension,sign in (("x",width,1),("y",height,-1)):
        value=(float(entry.get(axis))-dimension/2)*scale*sign
        g.assign(node,slot+axis+" residual",round(value*precision)-round(value)*precision)
        if entry.tag=="bubble":
            from .chain import equations
            origin=1280 if axis=="x" else -height*1.5
            equations(g,node).const(slot+" capture offset "+axis,origin+(value-round(value))*3/scale)


def bubble(builder,node,slot,hit):
    from .chain import equations
    g=builder.g
    v=equations(g,node).value
    for axis,sign in (("x",1),("y",-1)):
        v("bubble center",slot+axis,source=1,factor=4.5)
        v("bubble center",slot+" capture offset "+axis,mode=1)
        v("bubble gap "+axis,"world candy "+axis,"bubble center",2,factor=sign*32768,target=1)
        builder.calc(node,"bubble gap "+axis,"bubble gap "+axis,factor=2)
        builder.calc(node,"bubble gap "+axis,"bubble gap "+axis,1,"game/one",absolute=True)
    g.compare(node,"bubble gap x",85*65536,node+" column",2)
    g.compare(node+" column","bubble gap y",85*65536,hit,2)


def relative(builder, node, slot, precision):
    for axis in ("x", "y"):
        builder.calc(node, "contact origin "+axis, slot+axis, factor=precision)
        builder.calc(node, "contact origin "+axis, "contact origin "+axis, 1, slot+axis+" residual")
        builder.calc(node, "contact "+axis, axis, 2, "contact origin "+axis)


def spikegeometry(g, init, slot, size, angle, scale, precision):
    unit = scale*precision/3
    half = (212, 333, 453, 566, 433)[size-1] / 2
    dx, dy = math.cos(math.radians(angle)), -math.sin(math.radians(angle))
    for axis, along, cross in (("x", dx, dy), ("y", dy, dx)):
        g.assign(init, slot+axis+"dir", round(1000*along))
        g.assign(init, slot+" extent "+axis, round((half*abs(along)+5*abs(cross)+15)*unit))
    g.assign(init, slot+" half", round(half*unit))
    g.assign(init, slot+" edge", round(5*unit))
    g.assign(init, slot+" strip", round((5+15*(abs(dx)+abs(dy)))*unit))


def spikes(builder, slot, precision):
    g = builder.g
    node = "contact/"+slot
    g.compare("game/contacts", slot+"active", 1, node)
    relative(builder, node, slot, precision)
    for axis in ("x", "y"):
        builder.calc(node, "previous contact "+axis, "last"+axis, 2, "contact origin "+axis)
        builder.calc(node, "contact gap "+axis, "contact "+axis, absolute=True)
        builder.calc(node, "contact gap "+axis, "contact gap "+axis, 2, slot+" extent "+axis)
    for point in ("contact ", "previous contact "):
        for component, a, b, operation in (("along", "x", "y", 1), ("normal", "y", "x", 2)):
            builder.calc(node, "spike first", point+a, 3, slot+"xdir")
            builder.calc(node, "spike second", point+b, 3, slot+"ydir")
            builder.calc(node, point+component, "spike first", operation, "spike second", .001)
    builder.calc(node, "strip gap", "contact normal", absolute=True)
    builder.calc(node, "strip gap", "strip gap", 2, slot+" strip")
    g.compare(node, "contact gap x", 1, node+" x", 2)
    g.compare(node+" x", "contact gap y", 1, node+" xy", 2)
    g.compare(node+" xy", "strip gap", 1, "game/popped", 2)
    builder.calc(node, "sweep run", "contact along", 2, "previous contact along")
    builder.calc(node, "sweep rise", "contact normal", 2, "previous contact normal")
    builder.calc(node, "sweep change", "sweep rise", absolute=True)
    sweep = node+" sweep"
    g.compare(node, "sweep change", 0, sweep, 1)
    for side, op in (("top", 2), ("bottom", 1)):
        crossing = sweep+" "+side
        builder.calc(sweep, "spike entry "+side, "previous contact normal", op, slot+" edge")
        builder.calc(sweep, "spike exit", "contact normal", op, slot+" edge")
        builder.calc(sweep, "spike crosses", "spike entry "+side, 3, "spike exit")
        g.compare(sweep, "spike crosses", 1, crossing, 2)
        builder.calc(crossing, "along offset", "spike entry "+side, 3, "sweep run")
        builder.calc(crossing, "along offset", "along offset", 4, "sweep rise")
        builder.calc(crossing, "spike impact", "previous contact along", 2, "along offset", absolute=True)
        builder.calc(crossing, "spike impact", "spike impact", 2, slot+" half")
        g.compare(crossing, "spike impact", 1, "game/popped", 2)
