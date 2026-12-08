from functools import cache
from math import ceil, floor

from .roomfeatures import displace


step = 7.5
bits = 10
bias = .375


@cache
def firstpoint(index):
    return 5000 if index==1 else firstpoint(index-1)+len(entries(index-1))


@cache
def entries(index):
    from .roommarkers import markers
    rows = {}
    counts = {"star": 0, "bubble": 0, "target": 0}
    for entry,x,y,_ in markers(index):
        kind = entry.tag
        if kind not in counts:
            continue
        n = counts[kind]
        counts[kind] += 1
        if not entry.get("path"):
            slot = kind if kind=="target" else kind+str(n)
            rows[entry] = (slot,firstpoint(index)+len(rows),x,y)
    return rows


def stripe(index,axis,bit):
    if axis==2:
        return 1600+sizeids()[index]
    return 1500+(index-1)//25*2*bits+axis*bits+bit


@cache
def sizeids():
    from .roommarkers import rooms
    sizes = {}
    ids = {}
    for index,_,_,width,height in rooms(0,0):
        key = (index-1)//25,width,height
        ids[index] = sizes.setdefault(key,len(sizes))
    return ids


def probe(g,index,entry,x,y,linked):
    data = entries(index).get(entry)
    if data:
        left,top,_,_ = g.roommarkers[index]
        bx,by = g.markerbanks[(index-1)//25]
        bank = g.group(f"markers/probes {(index-1)//25+1}")
        g.object(1816,bx+(x-left),by+(y-top),{20:45,57:bank,80:data[1],94:1,
                                              108:linked,128:.001,129:.001,155:1})


def sensors(g,index,left,top,width,height):
    box = (index-1)//25
    left,top = g.markerbanks[box]
    def block(x,y,w,h,item):
        columns,rows = ceil(w/120),ceil(h/120)
        cellw,cellh = w/columns,h/rows
        for col in range(columns):
            for row in range(rows):
                cx = left+x-w/2+(col+.5)*cellw
                cy = top-y+h/2-(row+.5)*cellh
                g.object(1816,cx,cy,{20:45,80:item,128:cellw/30,129:cellh/30,155:1})
    if sizeids()[index] not in g.markerareas:
        block(width/2,height/2,width,height,stripe(index,2,0))
        g.markerareas.add(sizeids()[index])
    if (index-1)%25:
        return
    g.toggle("boot/start",f"markers/probes {box+1}",False)
    boxrooms = [g.roommarkers[n] for n in range(25*box+1,25*box+26)]
    width = max(room[2] for room in boxrooms)
    height = max(room[3] for room in boxrooms)
    for axis,length in enumerate((width,height)):
        for bit in range(floor((length+bias)/step).bit_length()):
            half = step*(1<<bit)
            start = half-bias
            while start < length:
                end = min(start+half,length)
                mid = (start+end)/2
                if axis:
                    block(width/2,mid,width,end-start,stripe(index,axis,bit))
                else:
                    block(mid,height/2,end-start,height,stripe(index,axis,bit))
                start += 2*half


#//////////////////////////////////////////////////////////////////////#


def load(builder,index,init,clear,width,height,scale):
    g = builder.g
    cell = "marker cell"
    bank = f"markers/probes {(index-1)//25+1}"
    wake = f"markers/wake {(index-1)//25+1}"
    if wake not in g.pending:
        g.toggle(wake,bank,True)
    g.compare("game/prepare","level",index,wake)
    for slot,point,x,y in entries(index).values():
        g.assign(init,"marker present",0)
        present = f"markers/room {index} {slot} inside"
        g.assign(present,"marker present",1)
        g.trigger(init,3609,{80:point,95:stripe(index,2,0),51:g.group(present)})
        for col,(axis,position,length) in enumerate(zip("xy",(x,y),(width,height))):
            g.assign(init,cell,-floor((position+bias)/step))
            for bit in range(floor((length+bias)/step).bit_length()):
                hit = f"markers/room {index} {slot} {axis}{bit}"
                g.trigger(hit,1817,{80:g.item(cell),77:1<<bit})
                g.trigger(init,3609,{80:point,95:stripe(index,col,bit),51:g.group(hit)})
            offset = "marker offset "+slot+axis
            builder.calc(init,offset,cell,3,"marker present",factor=step*scale*(1,-1)[col])
            builder.calc(init,slot+axis,slot+axis,1,offset)
            if slot=="target":
                from .chain import equations
                from .gameplay import precision
                for bound in ("low","high"):
                    equations(g,init).value("mouth "+bound+" "+axis,offset,
                                            source=1,factor=precision,mode=1)
            builder.calc(init,"feature delta",offset)
            displace(g,init,"game/"+slot,axis)
            builder.calc(clear,"feature delta",offset,factor=-1)
            displace(g,clear,"game/"+slot,axis)
    g.toggle(init,bank,False)
