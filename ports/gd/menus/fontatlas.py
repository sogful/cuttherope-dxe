from functools import lru_cache
import math
from pathlib import Path
import re
import unicodedata


resources = Path(__file__).resolve().parents[1]/"game/Resources"
emheight = 112
punctuation = str.maketrans({"\u00a0":" ","\u202f":" ","’":"'","‘":"'","“":'"',"”":'"',"…":"..."})
accents = {"\u0300":("\\",17,16),"\u0301":("/",17,16),"\u0302":("^",25,14),
           "\u0303":("~",29,11),"\u0308":(".",11,11),"\u0327":(",",13,17)}


def fonttext(text):
    return unicodedata.normalize("NFC",text).translate(punctuation)


@lru_cache(maxsize=512)
def basechar(char):
    if char in glyphs():
        return char
    if char in ("¡","¿"):
        return {"¡":"!","¿":"?"}[char]
    parts = unicodedata.normalize("NFD",char)
    if len(parts)==2 and parts[0] in glyphs() and parts[1] in accents:
        return parts[0]
    return None


def covered(text):
    return all(basechar(char) is not None for char in fonttext(text))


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
def atlascut(char):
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


@lru_cache(maxsize=128)
def additions(char):
    from shapely.affinity import rotate,scale,translate
    base = basechar(char)
    body = atlascut(base)
    if char==base:
        return body,()
    if char in ("¡","¿"):
        return rotate(body,180),()
    mark = unicodedata.normalize("NFD",char)[1]
    if base in ("i","j"):
        body = max(body.geoms,key=lambda part:part.area)
    left,top,right,bottom = body.bounds
    letter,w,h = accents[mark]
    shape = atlascut(letter)
    a,b,c,d = shape.bounds
    shape = scale(shape,xfact=w/(c-a),yfact=h/(d-b),origin=(a,b))
    cx = (left+right)/2
    y = bottom-1 if mark=="\u0327" else top-4-h
    centers = (cx-10,cx+10) if mark=="\u0308" else (cx,)
    return body,tuple(translate(shape,xoff=x-w/2-a,yoff=y-b) for x in centers)


@lru_cache(maxsize=256)
def glyphshape(char):
    from shapely.ops import unary_union

    body,marks = additions(char)
    return unary_union((body,*marks)) if marks else body


@lru_cache(maxsize=256)
def glyphmesh(char, detail=1, corner=0):
    from ports.gd.menus.trace import lighter, objects

    shape = glyphshape(char)
    x1,y1,x2,y2 = shape.bounds
    origin = complex(-(x1+x2)/2,(y1+y2)/2)
    result = []
    for line in objects(lighter(shape,emheight*.009).simplify(detail, preserve_topology=True),1,origin,1,corner):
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
    for char in fonttext(text):
        glyph = info[basechar(char)]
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


#//////////////////////////////////////////////////////////////////////#


@lru_cache(maxsize=128)
def decoration(char):
    from shapely.affinity import translate
    from ports.gd.menus.trace import lighter, objects

    shape = additions(char)[0]
    edge = shape.buffer(3.5,quad_segs=2)
    edge = edge.union(translate(edge,xoff=1.5,yoff=3))
    rows = []
    for back,layer in ((True,edge),(False,lighter(shape,emheight*.009))):
        for raw in objects(layer.simplify(1.3,preserve_topology=True),1,0j,1,.9):
            pairs = raw.rstrip(";").split(",")
            row = dict(zip(pairs[::2],pairs[1::2]))
            rows.append((back,*(float(row[key]) for key in ("2","3","6","128","129"))))
    return rows


@lru_cache(maxsize=128)
def accentpieces(char):
    if char in ("¡","¿"):
        label = basechar(char)
        info = glyphs("-uhd")[label]
        a,b,c,d = atlascut(label).bounds
        dx = (info["xoffset"]+(a+c)/2-info["xadvance"]/2)/4-3
        dy = 17.5+1.6-(info["yoffset"]+(b+d)/2)/4
        return ((label,180,1,1,(a+c)/8+dx,-(b+d)/8+dy),)
    marks = additions(char)[1]
    if not marks:
        return ()
    char = accents[unicodedata.normalize("NFD",char)[1]][0]
    label = "-" if char in ("/","\\") else char
    turn = {"/":-48,"\\":48}.get(char,0)
    info = glyphs("-uhd")[label]
    a,b,c,d = atlascut(label).bounds
    offset = complex((info["xoffset"]+(a+c)/2-info["xadvance"]/2)/4-3,
                     17.5+1.6-(info["yoffset"]+(b+d)/2)/4)
    result = []
    for shape in marks:
        x1,y1,x2,y2 = shape.bounds
        sx,sy = (x2-x1)/(c-a),(y2-y1)/(d-b)
        if turn:
            sx,sy = math.hypot(x2-x1,y2-y1)/(c-a),.49
        scaled = complex(offset.real*sx,offset.imag*sy)
        angle = math.radians(-turn)
        center = complex((x1+x2)/8,-(y1+y2)/8)
        pivot = center-scaled*complex(math.cos(angle),math.sin(angle))
        result.append((label,turn,sx,sy,pivot.real,pivot.imag))
    return tuple(result)


def nativeadvance(text):
    info = glyphs("-uhd")
    return sum(info[basechar(c)]["xadvance"] for c in fonttext(text))/4


def inkrows(text,x,y,size,colour=255,maxwidth=math.inf,language=None,outline_colour=None,detail=1,corner=0):
    from .menutext import textrows

    if not covered(text):
        return textrows(text,x,y,size,colour,maxwidth,language,outline_colour)
    rows = []
    for char,cx,cy,scale in positions(text,x,y,size,maxwidth):
        for px,py,angle,sx,sy in glyphmesh(char,detail,corner):
            rows.append({1:693,2:round(cx+px*scale,4),3:round(cy+py*scale,4),6:round(angle,3),
                         21:colour,22:colour,64:1,67:1,96:1,128:round(sx*scale,7),129:round(sy*scale,7)})
    return rows
