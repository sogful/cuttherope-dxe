import cv2
import numpy as np
from PIL import Image

from .materials import geometry
from functools import cache


def mascot(tile):
    from shapely import union_all
    from .materials import polygons
    from .trace import objects

    pixels = np.asarray(tile)
    colors = ((35,44,31),(101,151,41),(154,206,0),(255,255,255),(0,0,0))
    rgb = pixels[:,:,:3].astype(np.int32)
    visible = pixels[:,:,3]>90
    palette = np.argmin([np.square(rgb-color).sum(axis=2) for color in colors],axis=0)
    remaining = union_all(list(polygons(visible,.6,4)))
    art = []
    for i in (4,3,2,1,0):
        mask = visible & (palette==i)
        shape = remaining.intersection(union_all(list(polygons(mask,.55,4)))) if i else remaining
        remaining = remaining.difference(shape)
        for top in range(0,tile.height,6):
            for part in polygonslices(shape,top,top+6,tile.width):
                left,low,right,high = part.bounds
                if abs(part.area-(right-left)*(high-low))<.001:
                    rows = [(495,(left+right)/2,(low+high)/2,(right-left)/38.4,(high-low)/38.4,0)]
                else:
                    rows = []
                    for record in objects(part,1,0j,0,.003):
                        fields = record.rstrip(";").split(",")
                        data = dict(zip(map(int,fields[::2]),map(float,fields[1::2])))
                        rows.append((693,data[2],-data[3],data[128],data[129],data[6]))
                art.extend((*row,0,0,*colors[i],255,5,i,0) for row in rows)
    return art


def polygonslices(shape,top,bottom,width):
    from shapely import box, get_parts

    for part in get_parts(shape.intersection(box(-1,top,width+1,bottom))):
        if part.geom_type!="Polygon" or part.area<.01:
            continue
        left,low,right,high = part.bounds
        if high-low<bottom-top-.001:
            yield part
            continue
        upper = part.intersection(box(left-.01,top-.01,right+.01,top+.001))
        lower = part.intersection(box(left-.01,bottom-.001,right+.01,bottom+.01))
        if upper.is_empty or lower.is_empty:
            yield part
            continue
        coreleft = max(upper.bounds[0],lower.bounds[0])
        coreright = min(upper.bounds[2],lower.bounds[2])
        if coreleft>=coreright:
            yield part
            continue
        core = box(coreleft,top,coreright,bottom)
        if not part.covers(core):
            yield part
            continue
        yield core
        yield from (piece for piece in get_parts(part.difference(core))
                    if piece.geom_type=="Polygon" and piece.area>=.01)


#//////////////////////////////////////////////////////////////////////#


@cache
def stripart(sheet,index,width=18):
    import json
    from shapely import Polygon
    from .trace import objects

    frame = json.loads(sheet.with_suffix(".json").read_bytes())["frames"][index]["frame"]
    x,y,w,h = (frame[k] for k in ("x","y","w","h"))
    with Image.open(sheet) as source:
        image = source.crop((x,y,x+w,y+h)).convert("RGBA")
    pixels = np.asarray(image,dtype=np.float32)
    pixels[:,:,:3] *= pixels[:,:,3:4]/255
    pixels = cv2.GaussianBlur(pixels,(0,0),1.05)
    rows = []
    for left in range(0,w,width):
        right = min(w,left+width)
        mid = (left+right-1)//2
        colors = pixels[:,max(left,mid-1):min(right,mid+2)].mean(1)
        cuts = [0]
        for i in range(1,h):
            if np.max(np.abs(colors[i]-colors[cuts[-1]]))>17:
                cuts.append(i)
        cuts.append(h)
        aligned = []
        for edge in (left,right-1):
            line = pixels[:,edge]
            bounds = [0]
            for n,cut in enumerate(cuts[1:-1],1):
                before,after = colors[cut-1],colors[cut]
                low = max(bounds[-1],cut-4,(cuts[n-1]+cut)//2,1)
                high = min(h-1,cut+4,(cut+cuts[n+1])//2)
                at = np.arange(low,high+1)
                cost = np.abs(line[at-1]-before).sum(1)+np.abs(line[at]-after).sum(1)+np.abs(at-cut)
                bounds.append(int(at[cost.argmin()]))
            aligned.append([*bounds,h])
        for n,(start,end) in enumerate(zip(cuts,cuts[1:])):
            rgb = colors[start:end].mean(0)
            opacity = round(float(rgb[3]))
            if opacity<16:
                continue
            color = tuple(map(int,(rgb[:3]*(255/opacity)).round().clip(0,255)))
            a,b = (column[n] for column in aligned)
            c,d = (column[n+1] for column in aligned)
            top,bottom = max(a,b),min(c,d)
            if bottom>=top:
                if bottom>top:
                    rows.append((495,(left+right)/2,(top+bottom)/2,(right-left+.12)/38.4,
                                 (bottom-top+.15)/38.4,0,0,0,*color,opacity,5,0,0))
                caps = []
                if a!=b:
                    caps.append([(left,a),(right,b),(left if a<b else right,top)])
                if c!=d:
                    caps.append([(left,c),(right,d),(left if c>d else right,bottom)])
            else:
                caps = [[(left,a),(right,b),(right,d),(left,c)]]
            for points in caps:
                poly = Polygon(points)
                if poly.area<.1:
                    continue
                for record in objects(poly,1,0j,0,.003):
                    fields = record.rstrip(";").split(",")
                    data = dict(zip(map(int,fields[::2]),map(float,fields[1::2])))
                    rows.append((693,data[2],-data[3],data[128],data[129],data[6],0,0,*color,opacity,5,0,0))
    return rows


#//////////////////////////////////////////////////////////////////////#


def fabric(source,paints):
    from .paper import segment

    with Image.open(source) as im:
        pixels = np.asarray(im.convert("RGBA"))
    h,w = pixels.shape[:2]
    rgb = pixels[:,:,:3]
    white = (rgb.min(2)>175)&(pixels[:,:,3]>100)
    xs = np.arange(w)
    edges = []
    for low,high in ((0,h//3),(h//3,h)):
        subset = white[low:high]
        ys = np.argmax(subset,axis=0)+low
        runs = np.arange(high-low)[:,None]+ys
        values = white[np.minimum(runs,h-1),xs]
        thickness = np.argmin(values,axis=0)
        valid = subset.any(axis=0)&(thickness>0)&(thickness<25)
        for a in (ys,ys+thickness):
            curve = np.interp(xs,xs[valid],a[valid]).astype("float32")[None,:]
            edges.append(cv2.GaussianBlur(curve,(9,1),1.6)[0])
    kept = []
    for row in paints:
        x = int(np.clip(row[1],0,w-1))
        if min(row[8:11])>133 and any(abs(row[2]-(edges[i][x]+edges[i+1][x])/2)<18 for i in (0,2)):
            continue
        kept.append(row)
    rank = 1+max(r[13] for r in kept)
    for i in (0,2):
        a,b = edges[i:i+2]
        for x in range(0,w-1,8):
            end = min(w-1,x+8)
            at = [x,end]
            mid = (x+end)//2
            y = int(b[mid])
            color = tuple(map(int,np.median(rgb[y+3:y+8,mid],axis=0)))
            kept.extend(segment(x,end,b[at]-.5,b[at]+7,color,255,rank))
            if i:
                y = int(a[mid])
                color = tuple(map(int,np.median(rgb[y-7:y-2,mid],axis=0)))
                kept.extend(segment(x,end,a[at]-6,a[at]+.5,color,255,rank))
            stops = rgb[max(0,int(a[mid])-2):int(b[mid])+2,x:end]
            paper = stops[stops.min(2)>201]
            color = tuple(map(int,np.median(paper,axis=0))) if len(paper) else (248,246,236)
            kept.extend(segment(x,end,a[at],b[at],color,255,rank+1))
    return kept
