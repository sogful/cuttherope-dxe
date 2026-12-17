import math
import struct
from fractions import Fraction
from functools import cache


# replay-tested passes per room, with 30 as the reference fallback
sweeps = (
    (4, 9, 12, 4, 4, 4, 12, 7, 4, 4, 4, 28, 9, 4, 4, 5, 30, 14, 15, 4, 4, 4, 6, 26, 4),
    (26, 4, 4, 26, 9, 4, 9, 4, 10, 7, 9, 30, 10, 8, 15, 8, 20, 7, 4, 8, 4, 22, 8, 26, 13),
    (4, 15, 4, 4, 8, 12, 7, 24, 28, 30, 18, 16, 5, 6, 4, 24, 13, 4, 22, 4, 8, 5, 4, 5, 4),
    (4, 4, 13, 4, 26, 9, 4, 4, 16, 30, 22, 13, 4, 4, 24, 13, 14, 18, 28, 6, 7, 7, 4, 24, 12),
)


crowded = {2:7, 3:12, 7:2, 36:5, 39:8, 62:11, 86:22, 87:13, 99:6}


def budget(g,init,index):
    box,room = divmod(index-1,25)
    count = sweeps[box][room] if box<len(sweeps) else 30
    g.assign(init,"chain/full passes",count)
    busy = min(count,crowded.get(index,4))
    if index==23:
        for detail,passes in enumerate((1,busy)):
            select = f"chain/detail {detail}"
            g.compare(init,"boot/full detail",detail,select)
            g.assign(select,"chain/busy passes",passes)
    else:
        g.assign(init,"chain/busy passes",busy)
    g.assign(init,"chain/budget mode",-1)


def selectbudget(g,node):
    g.assign(node,"chain/count",0)
    for n in range(len(capacities())):
        attached = f"chain/count attached {n}"
        g.compare(node,f"grab{n}state",1,attached)
        g.trigger(attached,1817,{80:g.item("chain/count"),77:1})
    budgets = sorted({1,30,*crowded.values(),*(v for box in sweeps for v in box)})
    for mode,key in enumerate(("full","busy")):
        check = f"chain/check {key}"
        change = f"chain/set {key}"
        g.compare(node,"chain/count",2 if mode else 3,check,1 if mode else 2)
        g.compare(check,"chain/budget mode",mode,change,2)
        if not mode:
            g.compare(check,"chain/budget mode",mode,change,1)
        g.assign(change,"chain/budget mode",mode)
        if mode:
            g.compare(change,"game/layout",7,"chain/local solve")
            for comparison in (1,2):
                g.compare(change,"game/layout",7,"chain/shared solve",comparison)
        else:
            g.spawn(change,"chain/shared solve")
        for count in budgets:
            g.compare(change,f"chain/{key} passes",count,f"chain/budget {count}")
    for local in (False,True):
        select = "chain/local solve" if local else "chain/shared solve"
        g.toggle(select,"chain/local ends",local)
        g.toggle(select,"chain/shared ends",not local)
        tune = "chain/stiffen" if local else "chain/restore stiffness"
        g.compare(select,"game/layout",7,tune)
        for n in range(6):
            adjust = f"{tune} {n}"
            g.compare(tune,f"grab{n}state",1,adjust)
            mass = 10 if local else 50
            eq = equations(g,adjust)
            eq.const(f"chain tail mass {n}",mass)
            eq.const(f"chain tail total {n}",mass+1)
            for j in range(1,4):
                g.assign(adjust,f"chain correction {n}.{j}",(95 if j==1 else 68) if local else 50)
    from .ropes import strainbias
    for count in budgets:
        g.assign(f"chain/budget {count}","rope strain bias",strainbias(count))
        for bit in range(5):
            g.toggle(f"chain/budget {count}",f"chain/passes {bit}",bool(count & (1<<bit)))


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
            origin=1280 if axis=="x" else -height*1.5
            eq.const("world candy "+name,origin+coord/unit)
            eq.const("chain candy "+name,coord)
            g.assign(init,"chain published "+name,round(coord))
    hooks=[entry for entry,_,_ in parts if entry.tag=="grab"]
    for n,capacity in enumerate(capacities()):
        if n<6:
            g.toggle(init,f"chain/normal passes {n}",True)
            g.toggle(init,f"chain/loose passes {n}",False)
        g.assign(init,f"chain linger {n}",0)
        g.assign(init,f"chain fresh {n}",1)
        eq.const(f"chain tail mass {n}",50)
        eq.const(f"chain tail total {n}",51)
        g.assign(init,f"cut link {n}",capacity+1)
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
            g.assign(init,f"chain correction {n}.{j}",50)
            g.toggle(init,endpoint(n,j),j==count)
        eq.const(f"chain tail rest {n}",last*3)
        eq.const(f"chain spacing {n}",divisor)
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


def constraint(eq,head,tail,rest,parentfixed=False,candy=False,slot=None,correction=None):
    v=eq.value
    for axis in "xy":
        v("chain d"+axis,head+axis,tail+axis,2)
        v("chain sq"+axis,"chain d"+axis,"chain d"+axis,3)
        v("chain abs"+axis,"chain d"+axis,absolute=True)
    v("chain sq","chain sqx","chain sqy")
    v("chain norm","chain absx","chain absy",factor=.828)
    for _ in range(2):
        v("chain quotient","chain sq","chain norm",4)
        v("chain norm","chain norm","chain quotient",factor=.5)
    v("chain whole","chain norm",target=1)
    v("chain fraction","chain norm","chain whole",2,other=1)
    v("chain residual","chain sq")
    v("chain residual","chain whole","chain whole",3,source=1,other=1,mode=2)
    v("chain residual","chain fraction","chain whole",3,other=1,factor=2,mode=2)
    v("chain residual","chain fraction","chain fraction",3,mode=2)
    v("chain norm","chain residual","chain norm",4,factor=.5,mode=1)
    v("chain stretch","chain norm",rest,2)
    v("chain difference","chain norm","chain minimum",2,absolute=True)
    v("chain divisor","chain norm","chain minimum")
    v("chain divisor","chain divisor","chain difference",factor=8192 if candy else .5,divide=candy)
    if candy:
        v("chain divisor","chain divisor",f"chain tail total {slot}",3)
    else:
        v("chain divisor","chain divisor",factor=100)
    v("chain ratio","chain stretch","chain divisor",4,factor=4096 if candy else 1,divide=candy)
    if candy:
        v("chain head ratio","chain ratio",f"chain tail mass {slot}",3)
    else:
        v("chain head ratio","chain ratio",correction,3,other=1)
    for axis in "xy":
        v("chain delta","chain d"+axis,"chain ratio" if candy else "chain head ratio",3)
        v(tail+axis,"chain delta",mode=1)
        if not parentfixed:
            if candy:
                v("chain delta","chain d"+axis,"chain head ratio",3)
            v(head+axis,"chain delta",mode=2)


def build(builder):
    g=builder.g
    node=builder.tick
    v=equations(g,node).value
    for axis in "xy":
        for key in (axis,"last"+axis):
            v("chain external",key,"chain published "+key,2,source=1,other=1)
            v("chain external","chain external","chain unit",4)
            v("world candy "+key,"chain external",mode=1)
    node="chain/ropes"
    selectbudget(g,node)
    g.compare(builder.tick,"game/one",1,node)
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
        g.compare(node,f"grab{n}state",2,capture+" available")
        g.compare(capture+" available","hats/transit",0,capture)
        for axis in "xy":
            display(equations(g,capture).value,axis,"world candy "+axis,"chain candy "+axis)
        g.compare(capture,"game/one",1,f"contact/grab{n}")
        g.compare(node,f"chain linger {n}",0,linger,1)
        g.trigger(linger,1817,{80:g.item(f"chain linger {n}"),77:-1})
        g.compare(linger,f"chain lingering full {n}",0,aftercut)
        if n<6:
            loose = f"chain/loosen {n}"
            g.compare(aftercut,"game/layout",7,loose)
            g.toggle(loose,f"chain/normal passes {n}",False)
            g.toggle(loose,f"chain/loose passes {n}",True)
        weakened=equations(g,aftercut)
        weakened.const(f"chain tail mass {n}",100000)
        weakened.const(f"chain tail total {n}",100001)
        for j in range(1,capacity+1):
            g.assign(aftercut,"chain edge",255+j)
            builder.calc(aftercut,"chain edge","chain edge",2,f"cut link {n}",factor=256,divide=True,rounding=2)
            builder.calc(aftercut,f"chain correction {n}.{j}","chain edge",factor=50)
        g.compare(aftercut,f"cut link {n}",capacity+1,aftercut+" tail")
        g.toggle(aftercut+" tail",attach(n),False)
        g.compare(linger,"game/one",1,active)
        g.compare(linger,f"chain linger {n}",0,linger+" end")
        g.toggle(linger+" end",attach(n),False)
        g.trigger(linger,1817,{80:g.item(f"chain lingering full {n}"),77:-1})
        g.assign(make,f"chain fresh {n}",1)
        fresh=f"chain/first {n}"
        g.compare(active,f"chain fresh {n}",1,fresh)
        g.assign(fresh,f"chain fresh {n}",0)
        start=equations(g,layout).value
        hold=equations(g,active).value
        for axis in "xy":
            start("chain spacing "+axis,"world candy "+axis,world(n,0)+axis,2)
            start("chain spacing "+axis,"chain spacing "+axis,f"chain spacing {n}",4)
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
            edge=f"chain/pair {n}.{(j-1)//2}"
            if j%2:
                g.trigger(sweep,1811,{57:f"{g.group(sweep)}.{g.group(member(n,j))}",80:g.item("game/one"),77:1,51:g.group(edge),56:1})
            enabled=() if j%2 else (member(n,j),)
            constraint(equations(g,edge,*enabled),world(n,j-1),prefix,"chain rest",
                       parentfixed=j==1,correction=f"chain correction {n}.{j}")
            for axis in "xy":
                equations(g,tail,endpoint(n,j)).value("chain head "+axis,prefix+axis)
        constraint(equations(g,tail),"chain head ","world candy ",f"chain tail rest {n}",candy=True,slot=n)
        for j in range(1,capacity+1):
            for axis in "xy":
                equations(g,tail,endpoint(n,j)).value(world(n,j)+axis,"chain head "+axis)
        for gate,target in (("chain/shared ends","chain/tails"),("chain/local ends",tail)):
            groups = [g.group(sweep),g.group(gate)]
            if target==tail:
                groups.append(g.group(attach(n)))
            elif n<6:
                groups.append(g.group(f"chain/normal passes {n}"))
            g.trigger(sweep,1811,{57:".".join(map(str,groups)),80:g.item("game/one"),
                                  77:1,51:g.group(target),56:1})
        for iteration in range(1,32):
            bit = iteration.bit_length()-1
            g.repeat(active,sweep,n*31+iteration,gate=f"chain/passes {bit}")
            if n<6:
                fields = g.pending[active][-1][1]
                fields[57] += "."+str(g.group(f"chain/normal passes {n}"))
        if n<6:
            for step in range(2):
                g.repeat(active,sweep,500+2*n+step,gate=f"chain/loose passes {n}")
        draw=f"chain/material {n}"
        eq=equations(g,draw)
        # the first segment controls the braid, and the endpoint distance controls slack.
        for title,point in (("first",world(n,1)),("span","world candy ")):
            for axis in "xy":
                eq.value("chain d"+axis,point+axis,world(n,0)+axis,2)
                eq.value("chain sq"+axis,"chain d"+axis,"chain d"+axis,3)
            eq.value("chain sq","chain sqx","chain sqy")
            if title=="first":
                eq.value("rope strain squared","chain sq",target=1)
                continue
            eq.value("chain norm",f"grab{n}radius",source=1)
            for _ in range(5):
                eq.value("chain quotient","chain sq","chain norm",4)
                eq.value("chain norm","chain norm","chain quotient",factor=.5)
            eq.value("length","chain norm","chain unit",3,target=1)
        from . import ropes
        ropes.bow(builder,n,draw)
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
