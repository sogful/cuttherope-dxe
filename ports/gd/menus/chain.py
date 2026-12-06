import math
import struct
import re
from fractions import Fraction
from functools import cache


def dimensions(entry):
    radius = float(entry.get("radius",-1))
    length = float(entry.get("length")) if radius<0 else radius+14
    return math.ceil(length/35),int(length/35)+2,length%35 or 35


@cache
def capacities():
    from .gameplay import readmap,slots
    sizes = [0]*slots["grab"]
    for room in range(1,101):
        hooks = (entry for entry,_,_ in readmap(room)[1] if entry.tag=="grab")
        for index,hook in enumerate(hooks):
            sizes[index] = max(sizes[index],dimensions(hook)[0])
    return sizes


class equations:
    def __init__(self,g,node,*gates):
        self.g,self.node = g,node
        self.groups = ".".join(str(g.group(name)) for name in (node,*gates))

    def value(self,dest,a,b=None,op=1,factor=1,*,mode=0,source=2,other=2,target=2,absolute=False,divide=False):
        g=self.g
        fields={57:self.groups,51:g.item(dest),478:target,80:g.item(a),476:source,479:factor,482:4 if divide else 3}
        if b is not None:
            fields.update({95:g.item(b),477:other,481:op})
        if target==1:
            fields[485]=1
        if mode:
            fields[480]=mode
        if absolute:
            fields[578]=1
        g.trigger(self.node,3619,fields)
        # perform one binary32 position addition inside the double-precision gd timer.
        if mode and re.fullmatch(r"world (?:candy|\d+\.\d+) [xy]|chain head [xy]",dest):
            bias="chain single precision"
            self.value(bias,dest,"chain float shift",3)
            for operation in (1,2):
                g.trigger(self.node,3619,{57:self.groups,51:g.item(dest),478:2,80:g.item(bias),476:2,479:1,482:3,480:operation})

    def const(self,dest,number):
        if abs(number-round(number,3))<1e-10:
            self.value(dest,"game/one",source=1,factor=number)
        else:
            whole=round(number)
            part=Fraction(number-whole).limit_denominator(1000000)
            self.value(dest,"game/one",source=1,factor=part.numerator)
            self.value(dest,dest,factor=part.denominator,divide=True)
            if whole:
                self.value(dest,"game/one",source=1,factor=whole,mode=1)


def link(n,j):
    return f"chain {n}.{j} "


def world(n,j):
    return f"world {n}.{j} "


def f32(value):
    return struct.unpack("f",struct.pack("f",value))[0]


def display(v,axis,raw,dest):
    v(dest,raw,"chain origin "+axis,2)
    v(dest,dest,"chain unit",3)


def worldcandy(v,axis,public):
    raw="world candy "+public
    v(raw,"chain candy "+public,"chain unit",4)
    v(raw,"chain origin "+axis,mode=1)


def member(n,j):
    return f"chain/member {n}.{j}"


def endpoint(n,j):
    return f"chain/endpoint {n}.{j}"


def attach(n):
    return f"chain/attached {n}"


def level(builder,init,clear,parts,width,height,scale,speed,force):
    from .gameplay import precision
    g=builder.g
    eq=equations(g,init)
    unit=scale*precision/3
    # 2**29 expands a double ulp to the float ulp at the coordinate's own magnitude.
    eq.value("chain float shift","game/one",source=1,factor=32768)
    eq.value("chain float shift","chain float shift",factor=16384)
    eq.const("chain unit",unit)
    eq.const("chain origin x",1280)
    eq.const("chain origin y",-height*1.5)
    eq.const("chain point gravity",-force*.016**2*speed)
    eq.const("chain candy gravity",-force*(.016*speed)**2)
    g.assign(init,"game/gravity",round(-4*force*(.016*speed)**2*unit*1024))
    eq.const("chain bubble lift",40*.016)
    eq.const("chain bubble drag",1/(14*speed))
    eq.const("chain rest",105)
    eq.const("chain minimum",1)
    candy=next(entry for entry,_,_ in parts if entry.tag=="candy")
    def coords(entry):
        return (float(entry.get("x"))-width/2)*scale*precision,(height/2-float(entry.get("y")))*scale*precision
    for axis,coord in zip("xy",coords(candy)):
        for name in (axis,"last"+axis):
            eq.const("chain candy "+name,coord)
            g.assign(init,"chain published "+name,round(coord))
    hooks=[entry for entry,_,_ in parts if entry.tag=="grab"]
    for n,capacity in enumerate(capacities()):
        g.assign(init,f"chain linger {n}",0)
        g.assign(init,f"chain fresh {n}",1)
        g.toggle(clear,attach(n),False)
        if n>=len(hooks):
            g.toggle(init,attach(n),False)
            continue
        hook=hooks[n]
        count,divisor,last=dimensions(hook)
        attached=float(hook.get("radius",-1))<0
        g.toggle(init,attach(n),attached)
        for j in range(1,capacity+1):
            g.toggle(init,member(n,j),j<=count)
            g.toggle(init,endpoint(n,j),j==count)
        eq.const(f"chain tail rest {n}",last*3)
        eq.const(f"chain spacing {n}",1/divisor)
        for axis,coord,goal in zip("xy",coords(hook),coords(candy)):
            origin=1280 if axis=="x" else -height*1.5
            pin=origin+coord/unit
            increment=f32(f32((goal-coord)/unit)/divisor)
            eq.const(world(n,0)+axis,pin)
            eq.const(link(n,0)+axis,coord)
            g.assign(init,f"chain pin {n} {axis}",round(coord))
            for j in range(1,count+1):
                pin=f32(pin+increment)
                eq.const(world(n,j)+axis,pin)
                eq.const(world(n,j)+"last"+axis,pin)
                eq.const(link(n,j)+axis,(pin-origin)*unit)
        g.assign(init,f"chain cut delay {n}",math.ceil(.05/(.016*speed))-1)
        g.assign(init,f"chain fade duration {n}",math.ceil(2/(.016*speed)))


#//////////////////////////////////////////////////////////////////////#


def constraint(eq,head,tail,rest,parentfixed=False,candy=False):
    v=eq.value
    for axis in "xy":
        v("chain d"+axis,head+axis,tail+axis,2)
        v("chain sq"+axis,"chain d"+axis,"chain d"+axis,3)
        v("chain abs"+axis,"chain d"+axis,absolute=True)
    v("chain sq","chain sqx","chain sqy")
    v("chain norm","chain absx","chain absy")
    for _ in range(3):
        v("chain quotient","chain sq","chain norm",4)
        v("chain norm","chain norm","chain quotient",factor=.5)
    v("chain stretch","chain norm",rest,2)
    v("chain difference","chain norm","chain minimum",2,absolute=True)
    v("chain divisor","chain norm","chain minimum")
    v("chain divisor","chain divisor","chain difference",factor=.5)
    v("chain ratio","chain stretch","chain divisor",4)
    for axis in "xy":
        v("chain delta","chain d"+axis,"chain ratio",3)
        if candy:
            v("chain delta","chain delta",factor=51,divide=True)
            v(tail+axis,"chain delta",mode=1)
            v(head+axis,"chain delta",factor=50,mode=2)
        else:
            v(tail+axis,"chain delta",factor=.5,mode=1)
            if not parentfixed:
                v(head+axis,"chain delta",factor=.5,mode=2)


def build(builder):
    g=builder.g
    node=builder.tick
    v=equations(g,node).value
    for axis in "xy":
        for key in (axis,"last"+axis):
            v("chain external",key,"chain published "+key,2,source=1,other=1)
            v("chain candy "+key,"chain external",mode=1)
            worldcandy(v,axis,key)
    g.assign(node,"chain active count",0)
    for n in range(len(capacities())):
        g.compare(node,f"grab{n}state",1,"chain/count attached")
    g.trigger("chain/count attached",1817,{80:g.item("chain active count"),77:1})
    for n,capacity in enumerate(capacities()):
        make=f"contact/take grab{n}"
        cut=f"cut/release {n}"
        active=f"chain/rope {n}"
        linger=f"chain/linger {n}"
        aftercut=f"chain/detached {n}"
        sweep=f"chain/sweep {n}"
        layout=f"chain/initialize {n}"
        g.toggle(make,attach(n),True)
        g.spawn(make,layout)
        builder.calc(cut,f"chain lingering full {n}",f"chain cut delay {n}")
        builder.calc(cut,f"chain linger {n}",f"chain fade duration {n}")
        g.compare(node,f"grab{n}state",1,active)
        capture=f"chain/capture {n}"
        g.compare(node,f"grab{n}state",2,capture)
        for axis in "xy":
            display(equations(g,capture).value,axis,"world candy "+axis,"chain candy "+axis)
        g.compare(capture,"game/one",1,f"contact/grab{n}")
        g.compare(node,f"chain linger {n}",0,linger,1)
        g.trigger(linger,1817,{80:g.item(f"chain linger {n}"),77:-1})
        g.compare(linger,f"chain lingering full {n}",1,aftercut,2)
        g.toggle(aftercut,attach(n),False)
        g.compare(aftercut,"chain active count",0,f"chain/loose sweep {n}",1)
        g.compare(linger,f"chain lingering full {n}",0,active,1)
        g.trigger(linger,1817,{80:g.item(f"chain lingering full {n}"),77:-1})
        g.assign(make,f"chain fresh {n}",1)
        fresh=f"chain/first {n}"
        g.compare(active,f"chain fresh {n}",1,fresh)
        g.assign(fresh,f"chain fresh {n}",0)
        start=equations(g,layout).value
        hold=equations(g,active).value
        for axis in "xy":
            start("chain spacing "+axis,"world candy "+axis,world(n,0)+axis,2)
            start("chain spacing "+axis,"chain spacing "+axis,f"chain spacing {n}",3)
            hold("chain pin change",f"grab{n}{axis}fixed",f"chain pin {n} {axis}",2,source=1,other=1)
            hold("chain pin change","chain pin change","chain unit",4)
            hold(world(n,0)+axis,"chain pin change",mode=1)
            hold(f"chain pin {n} {axis}",f"grab{n}{axis}fixed",source=1,target=1)
        tail=f"chain/tail {n}"
        g.trigger("chain/tails",1811,{57:f"{g.group('chain/tails')}.{g.group(attach(n))}",80:g.item("game/one"),77:1,51:g.group(tail),56:1})
        for j in range(1,capacity+1):
            prefix=world(n,j)
            first=equations(g,fresh,endpoint(n,j)).value
            for axis in "xy":
                first(prefix+"last"+axis,prefix+axis)
            start=equations(g,layout,member(n,j)).value
            hold=equations(g,active,member(n,j)).value
            for axis in "xy":
                start(prefix+axis,world(n,j-1)+axis,"chain spacing "+axis)
                start(prefix+"last"+axis,prefix+axis)
                hold("chain speed",prefix+axis,prefix+"last"+axis,2)
                if axis=="y":
                    hold("chain speed","chain point gravity",mode=1)
                hold(prefix+"last"+axis,prefix+axis)
                hold(prefix+axis,"chain speed",mode=1)
            constraint(equations(g,sweep,member(n,j)),world(n,j-1),prefix,"chain rest",parentfixed=j==1)
            for axis in "xy":
                equations(g,tail,endpoint(n,j)).value("chain head "+axis,prefix+axis)
        constraint(equations(g,tail),"chain head ","world candy ",f"chain tail rest {n}",candy=True)
        for j in range(1,capacity+1):
            for axis in "xy":
                equations(g,tail,endpoint(n,j)).value(world(n,j)+axis,"chain head "+axis)
        g.compare(sweep,"game/one",1,"chain/tails")
        for iteration in range(30):
            instance=n*30+iteration+1
            g.repeat(active,sweep,instance)
            g.repeat(f"chain/loose sweep {n}","chain/tails",instance)
        draw=f"chain/material {n}"
        eq=equations(g,draw)
        # the first segment controls the braid, and the endpoint distance controls slack.
        for title,point in (("first",world(n,1)),("span","world candy ")):
            for axis in "xy":
                eq.value("chain d"+axis,point+axis,world(n,0)+axis,2)
                eq.value("chain sq"+axis,"chain d"+axis,"chain d"+axis,3)
            eq.value("chain sq","chain sqx","chain sqy")
            eq.value("chain norm",f"grab{n}radius",source=1)
            for _ in range(5):
                eq.value("chain quotient","chain sq","chain norm",4)
                eq.value("chain norm","chain norm","chain quotient",factor=.5)
            if title=="first":
                eq.value("chain norm","chain rest",mode=2)
            eq.value("length" if title=="span" else "excess","chain norm","chain unit",3,target=1)
        from . import ropes
        ropes.bow(builder,n,draw)
        for j in range(1,capacity+1):
            out=equations(g,draw,member(n,j)).value
            for axis in "xy":
                display(out,axis,world(n,j)+axis,link(n,j)+axis)
    for n in range(len(capacities())):
        g.compare(node,f"grab{n}state",1,f"chain/material {n}")
    for axis in "xy":
        pos="world candy "+axis
        prev="world candy last"+axis
        v("chain speed",pos,prev,2)
        if axis=="y":
            v("chain speed","chain candy gravity",mode=1)
        v("chain candy step "+axis,"chain speed")
        v(prev,pos)
        v(pos,"chain speed",mode=1)
    for key in ("x","y","lastx","lasty"):
        display(v,key[-1],"world candy "+key,"chain candy "+key)
        v(key,"chain candy "+key,target=1)
        v("chain published "+key,key,source=1,target=1)

def bubble(builder):
    g=builder.g
    node="chain/bubble"
    g.compare(builder.tick,"game/float",1,node)
    v=equations(g,node).value
    for axis in "xy":
        pos="world candy "+axis
        v("chain velocity","chain candy step "+axis)
        v("chain external",axis,"chain published "+axis,2,source=1,other=1)
        v("chain external","chain external","chain unit",4)
        v(pos,"chain external",mode=1)
        v("chain impulse","chain velocity","chain bubble drag",3,factor=-1)
        if axis=="y":
            v("chain impulse","chain bubble lift",mode=1)
        v(pos,"chain impulse",mode=1)
        display(v,axis,pos,"chain candy "+axis)
        v(axis,"chain candy "+axis,target=1)
        v("chain published "+axis,axis,source=1,target=1)
