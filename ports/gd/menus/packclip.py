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


def edges(d):
    from .prototype import camera_width
    from .shadow import outershade

    g = d.g
    member = d.viewgroup("box")
    rows = [row for row in g.objects if row.get(57)==str(d.viewgroup("backdrop")) and row[1]==495]
    for left,right in ((0,leftedge),(rightedge,camera_width)):
        name = f"pack/edge mask {leftedge if left==0 else rightedge}"
        mark = g.group(f"object/box/edge mask {left}")
        mask = g.group(name)
        members = f"{member}.{mask}"
        g.toggle("boot/start",name,False)
        g.toggle("pack/clear masks",name,False)
        for row in rows:
            x,y = row[2],row[3]-d.park["backdrop"]
            halfw,halfh = row[128]*19.2,row[129]*19.2
            x0,x1 = max(left,x-halfw),min(right,x+halfw)
            y0,y1 = max(126,y-halfh),min(284,y+halfh)
            if x1<=x0 or y1<=y0:
                continue
            if row.get(6,0)%360:
                raise ValueError("rotated cardboard mask needs polygon clipping")
            g.objects.append({**row,2:(x0+x1)/2,3:(y0+y1)/2+d.park["box"],24:7,
                              25:1200+row[25],57:members,108:mark,128:(x1-x0)/38.4,129:(y1-y0)/38.4})
        color,opacity = outershade(d.data/d.catalog["menu_bgr_shadow#0"]["source"])
        g.rect((left+right)/2,205+d.park["box"],right-left,158,g.tint(color,opacity/255),(member,mask),7,6500)


def cardwindow(g,card,x):
    left = card+" starts"
    active = card+" visible"
    g.toggle("pack/clip cards",card,False)
    g.compare("pack/clip cards","pack/offset",math.floor(leftedge-60-x),left,1)
    g.compare(left,"pack/offset",math.ceil(rightedge+60-x),active,2)
    g.toggle(active,card,True)
    g.compare(active,"pack/offset",math.ceil(leftedge+66-x),f"pack/edge mask {leftedge}",2)
    g.compare(active,"pack/offset",math.floor(rightedge-66-x),f"pack/edge mask {rightedge}",1)


def reveal(g,rows,cx,pitch):
    columns = groupcolumns(g,rows)
    g.spawn("pack/draw","pack/clear masks")
    g.spawn("pack/draw","pack/clip cards")
    for n in range(1,5):
        shift = (n-1)*pitch
        node = f"pack/reveal {n}"
        g.compare("pack/reveal","pack/available "+str(n),1,node)
        for mid in columns:
            key = f"pack/mascot {int(mid)}"
            low = math.ceil(mid-cx-shift-100*2/9)
            high = math.floor(mid-cx-shift+100*2/9)
            inside = f"{node} after {int(mid)}"
            g.compare(node,"pack/offset",low-1,inside,1)
            g.trigger(inside,1811,{80:g.item("pack/offset"),77:high+1,88:2,51:g.group(key),56:1})
    for mid,parts in columns.items():
        key = f"pack/mascot {int(mid)}"
        g.toggle("pack/draw",key,False)
        for row in parts:
            row[57] += f".{g.group(key)}"
            g.objects.append(row)
    g.spawn("pack/draw","pack/reveal")
