import math

from . import presentation, roundlayers


segments = 24


def name(n):
    return f"star/timer {n}"


def artwork(builder,n):
    g,demo = builder.g,builder.demo
    ring = name(n)
    cx,cy = presentation.center
    unit = presentation.unit
    cx -= 4.5*unit
    cy += 4.5*unit+demo.park["rainbow"]
    common = [demo.viewgroup("rainbow"),g.group(f"game/star{n}"),g.group("viewport/world"),g.group(ring)]
    link = g.group("object/rainbow/"+ring)
    z = roundlayers.starhalo
    def paint(kind,point,width,height,angle,color,opacity,groups):
        size = 38.4 if kind==495 else 30
        channel = g.tint(color,opacity)
        g.object(kind,cx+point.real*unit,cy-point.imag*unit,{
            6:angle,21:channel,22:channel,24:z,25:-2,57:".".join(map(str,groups)),
            64:1,67:1,96:1,108:link,121:1,128:width*unit/size,129:height*unit/size,134:1,
        })
    half = math.pi/segments
    for i in range(segments):
        angle = (2*i+1)*half
        radial = complex(math.sin(angle),-math.cos(angle))
        side = radial*1j
        wedge = [*common,g.group(f"{ring}/{i}")]
        for inner,outer,color,alpha,groups in (
            (80,87.5,"f5d100",.30,common),
            (66,87.5,"f6d900",.32,wedge),
            (40,66,"f8f300",.42,wedge),
            (0,40,"fafa00",.53,wedge),
        ):
            a,b = inner*math.cos(half),outer*math.cos(half)
            w,v = inner*math.sin(half),outer*math.sin(half)
            if w:
                paint(495,radial*(a+b)/2,2*w,b-a,math.degrees(angle),color,alpha,groups)
            for sign in (-1,1):
                corner = radial*b+side*w*sign
                u,vv = radial*(a-b),side*((v-w)*sign)
                if (u.conjugate()*vv).imag<0:
                    u,vv = vv,u
                paint(693,corner+(u+vv)/2,abs(u),abs(vv),math.degrees(math.atan2(-u.imag,-u.real)),color,alpha,groups)
    g.toggle("boot/start",ring,False)


#//////////////////////////////////////////////////////////////////////#


def load(g,n,init,clear,duration):
    ring = name(n)
    g.assign(init,ring+" duration",duration)
    g.toggle(init,ring,True)
    g.toggle(clear,ring,False)
    for i in range(segments):
        g.toggle(init,f"{ring}/{i}",True)


def countdown(builder,n,tick):
    g = builder.g
    ring = name(n)
    artwork(builder,n)
    builder.calc(tick,ring+" phase",f"star{n} expires",4,ring+" duration",factor=segments,rounding=3)
    for i in range(segments):
        g.trigger(tick,1811,{80:g.item(ring+" phase"),77:segments-i-1,88:0,56:0,51:g.group(f"{ring}/{i}")})
