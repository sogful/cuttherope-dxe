import cv2
import numpy as np
from PIL import Image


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
