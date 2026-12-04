from . import roundlayers
from .presentation import quad


def burst(builder,kind,slot,atlas,frames,reference,start):
    g = builder.g
    name = f"pickups/{kind} {slot}"
    position = name+" position"
    marker = g.group(name+" marker")
    g.rect(0,800,.1,.1,g.tint("000000",0),(marker,))
    g.trigger("pickups/follow",1347,{51:g.group(position),71:marker,72:1,73:1,10:600})
    g.trigger(start,901,{51:marker,71:reference,100:1,10:0})
    g.assign(start,name,0)
    g.assign("game/initialize",name,-1)
    step = name+" step"
    g.compare("animation/in game",name,-1,step,1)
    g.trigger(step,1817,{80:g.item(name),77:1})
    previous = None
    for index,frame in enumerate(frames):
        linked = quad(builder,atlas,frame,(position,),roundlayers.pickupeffect)
        for reset in ("boot/start","game/initialize"):
            g.trigger(reset,1049,{51:linked,56:0})
        g.trigger(start,1049,{51:linked,56:int(index==0)})
        if index:
            count = {80:g.item(name),77:index,88:0}
            g.trigger(step,1811,{**count,51:previous,56:0})
            g.trigger(step,1811,{**count,51:linked,56:1})
        previous = linked
    end = name+" end"
    g.compare(step,name,len(frames),end)
    g.trigger(end,1049,{51:previous,56:0})
    g.assign(end,name,-1)


#//////////////////////////////////////////////////////////////////////#


def build(builder,slots):
    g = builder.g
    g.spawn("boot/start","pickups/follow")
    g.spawn("pickups/follow","pickups/follow",600)
    for slot in range(slots["star"]):
        reference = g.group(f"pickups/star {slot} origin")
        g.rect(0,800,.1,.1,g.tint("000000",0),(reference,g.group(f"game/star{slot}")))
        burst(builder,"star",slot,"obj_star_disappear",range(13),reference,f"contact/take star{slot}")
    for event in ("game/fed commit","game/popped commit"):
        g.compare(event,"game/float",1,"pickups/pop")
    g.spawn("game/pop bubble","pickups/pop")
    for slot in range(slots["bubble"]):
        start = f"pickups/pop {slot}"
        g.assign(f"contact/take bubble{slot}","pickups/carried",slot)
        g.compare("pickups/pop","pickups/carried",slot,start)
        burst(builder,"bubble",slot,"obj_bubble",range(18,30),g.group("rope/tail reference"),start)
