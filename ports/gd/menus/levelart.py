from functools import cache

import numpy as np
from contourpy import contour_generator
from PIL import Image
from shapely import Polygon

from ..allium.trace import objects


def ink(rgb):
    return bytes(np.clip(np.rint(rgb),0,255).astype("uint8")).hex()


def ellipse(mask):
    inside = np.maximum.accumulate(mask,axis=1)&np.maximum.accumulate(mask[:,::-1],axis=1)[:,::-1]
    y,x = np.nonzero(inside)
    values,directions = np.linalg.eigh(np.cov(x,y,bias=True))
    w,h = 4*np.sqrt(values)
    angle = np.degrees(np.arctan2(directions[1,0],directions[0,0]))
    return 497,x.mean()+.5,y.mean()+.5,w/50,h/50,angle


@cache
def glow(source):
    with Image.open(source) as image:
        pixels = np.array(image.convert("RGBA"))
    alpha = pixels[:,:,3].astype(float)
    layers = []
    previous = np.zeros(3)
    coverage = 0
    for cutoff in range(3,int(alpha.max())-3,8):
        band = (alpha>=cutoff)&(alpha<cutoff+8)
        color = np.median(pixels[band,:3],axis=0)
        fraction = alpha[band].mean()/255
        change = (fraction-coverage)/(1-coverage)
        premultiplied = fraction*color
        color = (premultiplied-(1-change)*previous)/change
        layers.append((*ellipse(alpha>=cutoff),ink(color),change))
        previous,coverage = premultiplied,fraction
    return layers


def stamp(builder,rows,name,x,y,width,height,scale,groups,z):
    g,demo = builder.g,builder.demo
    link = g.group(f"object/rainbow/{name}/{len(g.objects)}")
    membership = ".".join(map(str,(demo.viewgroup("rainbow"),*(g.group(k) for k in groups))))
    for rank,(kind,cx,cy,sx,sy,angle,color,opacity) in enumerate(rows):
        channel = g.tint(color,round(opacity,5))
        g.object(kind,x+(cx-width/2)*scale,y+(height/2-cy)*scale+demo.park["rainbow"],{
            6:angle,21:channel,22:channel,24:z,25:rank,57:membership,64:1,67:1,
            96:1,108:link,121:1,128:sx*scale,129:sy*scale,134:1,
        })


#//////////////////////////////////////////////////////////////////////#


def arrow(mask):
    yy,xx = np.indices(mask.shape)
    distance = np.zeros(mask.shape,dtype=int)
    interior = mask.copy()
    while interior.any():
        distance += interior
        padded = np.pad(interior,1)
        interior = np.logical_and.reduce([padded[y:y+mask.shape[0],x:x+mask.shape[1]]
                                          for y in range(3) for x in range(3)])
    while distance.max()>=3:
        y,x = np.unravel_index(distance.argmax(),distance.shape)
        radius = distance[y,x]-.5
        yield 497,x+.5,y+.5,2*radius/50,2*radius/50,0
        distance[(xx-x)**2+(yy-y)**2<=radius**2] = 0
    paths,offsets = contour_generator(z=np.pad(mask,1),fill_type="OuterOffset").filled(.5,1.1)
    for vertices,cuts in zip(paths,offsets,strict=True):
        rings = [vertices[i:j]-.5 for i,j in zip(cuts,cuts[1:])]
        shape = Polygon(rings[0],rings[1:])
        if shape.area<3:
            continue
        for line in objects(shape.simplify(.45),1,0j,1,.15):
            fields = line.rstrip(";").split(",")
            row = dict(zip(fields[::2],fields[1::2]))
            x,y,sx,sy,angle = (float(row[k]) for k in ("2","3","128","129","6"))
            yield 693,x,-y,sx+min(sx*.025,.012),sy+min(sy*.025,.012),angle


def restart(builder,x,y,scale):
    from . import roundlayers

    demo = builder.demo
    source = demo.catalog["hud_ui#0"]
    with Image.open(demo.data/source["source"]) as image:
        pixels = np.array(image.convert("RGBA"))
    with Image.open(demo.data/demo.catalog["backgrounds/bgr_01_p1#image"]["source"]) as background:
        ax = round(x*background.width/569)
        ay = round((366-y)*background.height/320)
        matte = np.array(background.crop((ax-30,ay-30,ax+30,ay+30)).convert("RGB")).mean((0,1))
    rgb,alpha = pixels[:,:,:3],pixels[:,:,3]
    white = (rgb.min(2)>220)&(alpha>190)
    face = ellipse(white)
    rows = [(*ellipse(alpha>44),"000000",.58),(*face,ink(matte*.4+255*.6),1)]
    h,w = alpha.shape
    yy,xx = np.ogrid[:h,:w]
    interior = ((xx-face[1])/(w*.40))**2+((yy-face[2])/(h*.40))**2<1
    opacity = alpha.astype(float)[:,:,None]*(.67/255)
    composited = rgb*opacity+matte*(1-opacity)
    for mask in (interior&(rgb.max(2)<170),interior&(rgb.max(2)<35)&(alpha>125)):
        if mask.any():
            color = ink(np.median(composited[mask],axis=0))
            rows.extend((*shape,color,1) for shape in arrow(mask))
    stamp(builder,rows,"restart face",x,y,w,h,scale,(),roundlayers.hud)
