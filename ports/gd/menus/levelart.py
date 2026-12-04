from functools import cache

import numpy as np
import cv2
from .buttonart import capsule, hull
from .materials import geometry
from PIL import Image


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
    visible = enumerate(rows)
    if getattr(demo,"variantfilter",None):
        paints = [(*row[:6],0,0,*bytes.fromhex(row[6]),row[7]*255,5,i,0) for i,row in enumerate(rows)]
        kept, = demo.variantfilter(name,[paints],scale)
        visible = ((row[13],rows[row[13]]) for row in kept)
    for rank,(kind,cx,cy,sx,sy,angle,color,opacity) in visible:
        channel = g.tint(color,round(opacity,5))
        g.object(kind,x+(cx-width/2)*scale,y+(height/2-cy)*scale+demo.park["rainbow"],{
            6:angle,21:channel,22:channel,24:z,25:rank,57:membership,64:1,67:1,
            96:1,108:link,121:1,128:sx*scale,129:sy*scale,134:1,
        })


#//////////////////////////////////////////////////////////////////////#


@cache
def hud(source,matte):
    with Image.open(source) as image:
        pixels = np.asarray(image.convert("RGBA"),dtype=float)
    rgb,alpha = pixels[:,:,:3],pixels[:,:,3]/255
    white = (rgb.min(2)>206)&(alpha>.8)
    face = hull(white)
    outer = hull(alpha>.40)
    canvas = np.array(matte,dtype=float)
    coverage = alpha[:,:,None]*.67
    composite = canvas+(rgb-canvas)*coverage
    result = []
    circular = abs(alpha.shape[0]-alpha.shape[1])<=3
    for rank,(cut,opacity) in enumerate(((.08,.065),(.30,.14),(.58,.26))):
        mask = hull(alpha>cut)
        if circular:
            result.append((*ellipse(mask),0,0,0,0,0,round(255*opacity),5,rank,0))
        else:
            result.extend(capsule(mask,(0,0,0),round(255*opacity),rank))
    for mask,color,rank in ((outer,canvas*.68,4),(face,canvas*.33+255*.67,5)):
        color = np.rint(color).astype(int)
        for row in ([ellipse(mask)] if circular else geometry(mask,.44)):
            result.append((*row,0,0,*color,255,5,rank,0))
    intensity = composite.mean(2)
    inside = cv2.erode(face.astype("uint8"),np.ones((7,7),"uint8")).astype(bool)
    whitelevel = (canvas*.33+255*.67).mean()
    for rank,shade in enumerate((.96,.85,.75,.63,.50,.42,.33),6):
        mask = inside&(intensity<whitelevel*shade)
        group = mask&(intensity>=whitelevel*(shade-.10))
        if not np.any(group):
            continue
        color = np.rint(np.median(composite[group],axis=0)).astype(int)
        for row in geometry(mask,.65):
            result.append((*row,0,0,*color,255,5,rank,0))
    return result


def hudmatte(demo,x,y):
    source = demo.data/demo.catalog["backgrounds/bgr_01_p1#image"]["source"]
    with Image.open(source) as background:
        cx = round(x*background.width/569)
        cy = round((366-y)*background.height/320)
        sample = background.crop((cx-44,cy-44,cx+44,cy+44)).convert("RGB")
        return tuple(map(int,np.rint(np.array(sample).mean((0,1)))))
