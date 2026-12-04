import copy
import math

from . import settling


def build(g,index,opening,ticks,parts,width,height,scale,gravity,speed):
    hooks = [entry for entry,_,_ in parts if entry.tag=="grab"]
    if any(hook.get("path") or float(hook.get("radius",-1))>=0 for hook in hooks):
        return
    candy,ropes,tails = settling.chains(parts,width,height)
    if len(ropes)<3:
        return
    bearings = []
    for chain,(_,rest) in zip(ropes,tails):
        dx,dy = chain[0].x-candy.x,chain[0].y-candy.y
        if math.hypot(dx,dy)<=(len(chain)-1)*settling.restlength+rest:
            return
        bearings.append(math.atan2(dy,dx))
    bearings.sort()
    if max(b-a for a,b in zip(bearings,(*bearings[1:],bearings[0]+math.tau)))>=math.pi:
        return

    for _ in range(160):
        settling.advance(candy,ropes,tails,gravity,speed)
    state = "sling/state"
    age = "sling/age"
    stop = "sling/stop"
    g.assign(f"{opening}.{ticks}",state,index)
    g.assign("game/prepare",state,0)
    g.assign("game/prepare",stop,0)
    for n in range(len(ropes)):
        cut = f"cut/release {n}"
        start = f"sling/release {index}.{n}"
        running = -(index*10+n)
        step = f"sling/step {index}.{n}"
        g.compare(cut,state,0,"sling/interrupt",2)
        g.compare(cut,state,index,start)
        g.assign(start,state,running)
        g.assign(start,age,0)
        g.compare("sling/advance",state,running,step)
        g.trigger(step,1817,{80:g.item(age),77:1})
        mass,paths,ends = copy.deepcopy((candy,ropes,tails))
        for i in range(1,11):
            if i==2:
                chain = paths[n]
                paths[n] = chain[len(chain)//2:]
                for link in paths[n]:
                    link.weight = .00001
                    link.pinned = False
            for _ in range(2):
                settling.advance(mass,paths,ends,gravity,speed)
            pose = f"{step} {i}"
            g.compare(step,age,i,pose)
            for axis,value in zip(("x","y","lastx","lasty"),settling.sample(mass,gravity,speed)):
                g.assign(pose,axis,round(value*scale*(-1 if axis.endswith("y") else 1)))
            if i==10:
                g.assign(pose,state,0)
    g.assign("sling/interrupt",stop,1)
    g.compare("sling/advance",stop,1,"sling/free")
    g.assign("sling/free",stop,0)
    g.assign("sling/free",state,0)
    for n in range(len(ropes)):
        g.assign("sling/free",f"grab{n}taut ticks",0)
