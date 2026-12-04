import math
from dataclasses import dataclass
from functools import cache

import numpy as np


ropeweight = .02
relaxations = 30
restlength = 105


@dataclass
class point:
    x: float
    y: float
    weight: float
    pinned: bool = False
    previous: tuple | None = None

    def advance(self, gravity):
        px,py = self.previous or (self.x,self.y)
        self.previous = self.x,self.y
        self.x += self.x-px
        self.y += self.y-py+gravity


def relax(tail,head,rest):
    dx,dy = head.x-tail.x,head.y-tail.y
    if dx==0 and dy==0:
        dx,dy = 1,1
    distance = math.hypot(dx,dy)
    share = (distance-rest)/(max(1,distance)*(tail.weight+head.weight))
    tail.x += dx*share*head.weight
    tail.y += dy*share*head.weight
    if not head.pinned:
        head.x -= dx*share*tail.weight
        head.y -= dy*share*tail.weight


#//////////////////////////////////////////////////////////////////////#


@cache
def axialresponse(links):
    # linearize the source constraint passes along a taut rope, including the external candy update.
    state = np.eye(2*links)
    position,previous = state[:links],state[links:]
    old = position[:-1].copy()
    position[:-1] = 2*position[:-1]-previous[:-1]
    previous[:-1] = old
    for _ in range(relaxations):
        for i in range(links):
            share = .5 if i+1<links else ropeweight/(1+ropeweight)
            error = position[i]-position[i-1] if i else position[i].copy()
            position[i] -= share*error
            if i:
                position[i-1] += (1-share)*error
    old = position[-1].copy()
    position[-1] = 2*position[-1]-previous[-1]
    previous[-1] = old
    # two DX updates per GD tick. retain the slowest-decaying stretch mode of this chain.
    mode = max((v for v in np.linalg.eigvals(state) if v.imag>0),key=abs)**2
    retention = abs(mode)**2
    spring = 1-2*mode.real+retention
    return spring,1-retention


def chains(parts,width,height):
    def coord(entry):
        return (float(entry.get("x"))-width/2)*3,(float(entry.get("y"))-height/2)*3

    candy = point(*coord(next(e for e,_,_ in parts if e.tag=="candy")),1)
    candy.previous = candy.x,candy.y
    ropes,tails = [],[]
    for entry,_,_ in parts:
        if entry.tag!="grab" or float(entry.get("radius",-1))>=0:
            continue
        x,y = coord(entry)
        length = int(entry.get("length"))*3
        links = int(length/restlength)+2
        chain = [point(x,y,ropeweight,True)]
        for j in range(1,math.ceil(length/restlength)+1):
            chain.append(point(x+(candy.x-x)*j/links,y+(candy.y-y)*j/links,ropeweight))
        ropes.append(chain)
        tails.append((chain[-1],length%restlength or restlength))
    return candy,ropes,tails


def advance(candy,ropes,tails,gravity,speed):
    for chain in ropes:
        for part in chain:
            if not part.pinned:
                part.advance(gravity*.016**2*speed)
        for _ in range(relaxations):
            for child,parent in zip(chain[1:],chain):
                relax(child,parent,restlength)
            for head,length in tails:
                relax(candy,head,length)
    candy.advance(gravity*(.016*speed)**2)


def sample(candy,gravity,speed):
    px,py = candy.previous
    return candy.x,candy.y,2*px-candy.x,2*py-candy.y+gravity*(.016*speed)**2


def opening(parts,width,height,gravity,speed):
    candy,ropes,tails = chains(parts,width,height)
    if not ropes or height>480:
        return
    ticks = min(30,18+max(len(chain) for chain in ropes))
    for frame in range(2*ticks):
        advance(candy,ropes,tails,gravity,speed)
        if frame%2:
            yield sample(candy,gravity,speed)

def level(g,index,init,parts,width,height,scale,precision,gravity,speed):
    positions = list(opening(parts,width,height,gravity,speed))
    g.assign(init,"rope settling",int(bool(positions)))
    g.assign(init,"rope settling tick",0)
    g.assign(init,"rope settling released",0)
    if not positions:
        return
    stage = f"rope opening/room {index}"
    g.compare("rope opening/step","game/layout",index,stage)
    scale *= precision/3
    for i,position in enumerate(positions,1):
        moment = f"{stage}.{i}"
        g.compare(stage,"rope settling tick",i,moment)
        for name,value in zip(("x","y","lastx","lasty"),position):
            g.assign(moment,name,round(value*scale*(-1 if name.endswith("y") else 1)))
        if i==len(positions):
            g.assign(moment,"rope settling",0)
    from . import slings
    slings.build(g,index,stage,len(positions),parts,width,height,scale,gravity,speed)
