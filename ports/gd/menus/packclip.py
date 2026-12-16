import math

from shapely import Polygon, box
from shapely.affinity import affine_transform

from .trace import objects


width = 4
leftedge = 64
rightedge = 505
triangle = Polygon(((-15,15),(15,15),(15,-15)))
rectangle = box(-19.2,-19.2,19.2,19.2)
circle = Polygon([(25*math.cos(i*math.pi/24),25*math.sin(i*math.pi/24)) for i in range(48)])
shapes = {495:rectangle,693:triangle,497:circle}


def slices(row):
    kind = row[1]
    if kind not in shapes:
        yield row
        return
    scale = row.get(32,1)
    sx = row.get(128,scale)*(-1 if row.get(4) else 1)
    sy = row.get(129,scale)*(-1 if row.get(5) else 1)
    angle = math.radians(row.get(6,0))
    c,s = math.cos(angle),math.sin(angle)
    x,y = row[2],-row[3]
    shape = shapes[kind]
    if (abs(c*sx)+abs(s*sy))*(shape.bounds[2]-shape.bounds[0])<=width*1.25:
        yield row
        return
    polygon = affine_transform(shape,[sx*c,-sy*s,sx*s,sy*c,x,y])
    xmin,top,xmax,bottom = polygon.bounds
    for col in range(math.floor(xmin/width),math.ceil(xmax/width)):
        piece = polygon.intersection(box(col*width,top-1,(col+1)*width,bottom+1))
        if piece.area<.001:
            continue
        clean = {k:v for k,v in row.items() if k not in (4,5,6,32)}
        l,t,r,b = piece.bounds
        if abs(piece.area-(r-l)*(b-t))<.001:
            yield {**clean,1:495,2:(l+r)/2,3:-(t+b)/2,128:(r-l)/38.4,129:(b-t)/38.4}
            continue
        for record in objects(piece,1,0j,0,.003):
            fields = record.rstrip(";").split(",")
            data = dict(zip(map(int,fields[::2]),map(float,fields[1::2])))
            yield {**clean,1:693,**{k:data[k] for k in (2,3,6,128,129)}}


#//////////////////////////////////////////////////////////////////////#


def groupcolumns(g,rows):
    columns = {}
    for row in rows:
        for part in slices(row):
            mid = width*(math.floor(part[2]/width)+.5)
            columns.setdefault(mid,[]).append(part)
    return columns


def margins(d):
    g = d.g
    source = str(d.viewgroup("backdrop"))
    mask = g.group("pack/margins")
    linked = g.group("object/box/margins/0")
    shift = d.park["box"]-d.park["backdrop"]
    for row in tuple(g.objects):
        if str(row.get(57))!=source or 108 not in row:
            continue
        if row[1]!=495 or row.get(6,0):
            raise ValueError("expected axis-aligned menu backdrop")
        half = 19.2*row[128]
        left,right = row[2]-half,row[2]+half
        for a,b in ((left,min(right,leftedge)),(max(left,rightedge),right)):
            if b>a:
                g.objects.append({**row,2:(a+b)/2,3:row[3]+shift,128:(b-a)/38.4,
                                  57:f"{d.viewgroup('box')}.{mask}",108:linked})


def cardwindow(g,card,x):
    left = card+" starts"
    active = card+" visible"
    g.toggle("pack/clip cards",card,False)
    g.compare("pack/clip cards","pack/offset",math.floor(leftedge-74-x),left,1)
    g.compare(left,"pack/offset",math.ceil(rightedge+74-x),active,2)
    g.toggle(active,card,True)


def reveal(g,rows,cx,pitch):
    columns = groupcolumns(g,rows)
    g.spawn("pack/draw","pack/clip cards")
    radius = 100*2/9
    intervals = {mid:(math.ceil(mid-cx-radius),math.floor(mid-cx+radius)) for mid in columns}
    split = max(low for low,high in intervals.values())
    assert all(low<=split<=high for low,high in intervals.values())
    for n in range(1,5):
        shift = (n-1)*pitch
        node = f"pack/reveal {n}"
        g.compare("pack/reveal","pack/available "+str(n),1,node)
        g.compare(node,"pack/offset",split-shift+1,node+" left",2)
        g.compare(node,"pack/offset",split-shift,node+" right",1)
        for mid,(first,last) in intervals.items():
            key = g.group(f"pack/mascot {int(mid)}")
            for side,bound,mode in ((" left",first-shift-1,1),(" right",last-shift+1,2)):
                g.trigger(node+side,1811,{80:g.item("pack/offset"),77:bound,88:mode,51:key,56:1})
    for mid,parts in columns.items():
        key = f"pack/mascot {int(mid)}"
        g.toggle("pack/draw",key,False)
        for row in parts:
            row[57] += f".{g.group(key)}"
            g.objects.append(row)
    g.spawn("pack/draw","pack/reveal")
