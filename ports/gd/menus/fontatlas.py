from functools import lru_cache
import math
from pathlib import Path
import re


resources = Path(__file__).resolve().parents[1]/"game/Resources"
emheight = 112


@lru_cache(maxsize=2)
def glyphs(suffix=""):
    descriptor = resources/f"gjFont05{suffix}.fnt"
    result = {}
    for line in descriptor.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("char id="):
            fields = {key:int(value) for key,value in re.findall(r"(\w+)=(-?\d+)",line)}
            result[chr(fields["id"])] = fields
    return result


@lru_cache(maxsize=1)
def facepixels():
    import numpy as np
    from PIL import Image

    with Image.open(resources/"gjFont05-uhd.png") as source:
        rgba = np.array(source.convert("RGBA"),dtype="float32")/255
    return rgba[:,:,1]*rgba[:,:,3]


@lru_cache(maxsize=128)
def glyphshape(char):
    from contourpy import contour_generator
    import numpy as np
    from shapely.geometry import MultiPolygon, Polygon

    info = glyphs("-uhd")[char]
    x,y = info["x"],info["y"]
    face = facepixels()[y:y+info["height"],x:x+info["width"]]
    points,rings = contour_generator(z=np.pad(face,1),fill_type="OuterOffset").filled(.5,1.1)
    polygons = []
    for vertices,offsets in zip(points,rings,strict=True):
        loops = [vertices[i:j]-.5 for i,j in zip(offsets,offsets[1:])]
        polygons.append(Polygon(loops[0],loops[1:]))
    shape = MultiPolygon(polygons)
    if shape.is_empty:
        raise ValueError(f"missing ink in GD font 6 for {char!r}")
    return shape


@lru_cache(maxsize=256)
def glyphmesh(char, detail=1, corner=0):
    from ports.gd.allium.trace import objects

    shape = glyphshape(char)
    x1,y1,x2,y2 = shape.bounds
    origin = complex(-(x1+x2)/2,(y1+y2)/2)
    result = []
    for line in objects(shape.simplify(detail, preserve_topology=True),1,origin,1,corner):
        parts = line.rstrip(";").split(",")
        row = dict(zip(parts[::2],parts[1::2]))
        result.append(tuple(float(row[key]) for key in ("2","3","6","128","129")))
    return result


#//////////////////////////////////////////////////////////////////////#


@lru_cache(maxsize=512)
def layout(text):
    info = glyphs("-uhd")
    pen = 0
    placed = []
    left,top,right,bottom = math.inf,math.inf,-math.inf,-math.inf
    for char in text:
        glyph = info[char]
        if not char.isspace():
            a,b,c,d = glyphshape(char).bounds
            ax,bx = pen+glyph["xoffset"]+a,pen+glyph["xoffset"]+c
            ay,by = glyph["yoffset"]+b,glyph["yoffset"]+d
            left,top,right,bottom = min(left,ax),min(top,ay),max(right,bx),max(bottom,by)
            placed.append((char,(ax+bx)/2,(ay+by)/2))
        pen += glyph["xadvance"]
    return placed,(left,top,right,bottom)


def positions(text,x,y,size,maxwidth):
    placed,(left,top,right,bottom) = layout(text)
    if not placed:
        return
    scale = min(size/emheight,maxwidth/(right-left))
    for char,cx,cy in placed:
        yield char,x+(cx-(left+right)/2)*scale,y-(cy-(top+bottom)/2)*scale,scale


def inkrows(text,x,y,size,colour=255,maxwidth=math.inf,language=None,outline_colour=None,detail=1,corner=0):
    from .menutext import textrows

    if not all(char in glyphs("-uhd") for char in text):
        return textrows(text,x,y,size,colour,maxwidth,language,outline_colour)
    rows = []
    for char,cx,cy,scale in positions(text,x,y,size,maxwidth):
        for px,py,angle,sx,sy in glyphmesh(char,detail,corner):
            rows.append({1:693,2:round(cx+px*scale,4),3:round(cy+py*scale,4),6:round(angle,3),
                         21:colour,22:colour,64:1,67:1,96:1,128:round(sx*scale,7),129:round(sy*scale,7)})
    return rows
