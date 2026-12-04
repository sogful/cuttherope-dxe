from functools import cache

import numpy as np
import math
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


def trapezoid(left,right,top,bottom):
    a,b = left
    c,d = right
    innerleft,innerright = max(a,b),min(c,d)
    if innerright<=innerleft:
        center = (min(a,b)+max(c,d))/2
        width = (c-a+d-b)/2
        if width>0:
            yield 495,center,(top+bottom)/2,width/38.4,(bottom-top)/38.4,0
        return
    yield 495,(innerleft+innerright)/2,(top+bottom)/2,(innerright-innerleft)/38.4,(bottom-top)/38.4,0
    for outer,inner,peak in ((min(a,b),innerleft,top if a<b else bottom),
                              (max(c,d),innerright,top if c>d else bottom)):
        if abs(outer-inner)<.05:
            continue
        x=complex(outer-inner,0)
        y=complex(0,(bottom-top)*(1 if peak==bottom else -1))
        if (x.conjugate()*y).imag>0:
            x,y=y,x
        yield 693,(outer+inner)/2,(top+bottom)/2,abs(x)/30,abs(y)/30,-math.degrees(math.atan2(-x.imag,-x.real))


def spans(mask):
    rows=[]
    for line in mask:
        stops=np.flatnonzero(np.diff(np.r_[False,line,False]))
        rows.append(stops.reshape(-1,2))
    y=0
    while y<len(rows):
        first=rows[y]
        end=y+1
        while end<len(rows) and rows[end].shape==first.shape:
            if first.size and np.max(np.abs(rows[end]-rows[end-1]))>3:
                break
            length=end-y
            fit=np.linspace(first,rows[end],length+1)
            if first.size and np.abs(np.array(rows[y:end+1])-fit).max()>.65:
                break
            end+=1
        slope=(rows[end-1]-first)/max(1,end-y-1)
        upper,lower=first-slope/2,rows[end-1]+slope/2
        for (a,c),(b,d) in zip(upper,lower):
            yield from trapezoid((a,b),(c,d),y,end)
        y=end


@cache
def hud(source):
    with Image.open(source) as image:
        size = tuple(round(dim*.65) for dim in image.size)
        sx,sy = image.width/size[0],image.height/size[1]
        samples = np.asarray(image.convert("RGBA").resize(size,Image.Resampling.LANCZOS),dtype=float)
    shade = samples[:,:,:3].mean(axis=2)/255
    opacity = samples[:,:,3]/255*.67
    black = shade*opacity
    white = 1-opacity+black
    paints = ((0,0),(0,.08),(0,.19),(0,.36),(0,.56),(0,.67),
              (80,.42),(155,.50),(210,.59),(255,.67))
    errors = [((black-tone/255*a)**2+(white-(1-a+tone/255*a))**2)
              for tone,a in paints]
    selected = np.argmin(errors,axis=0)
    result = []
    for i,(color,alpha) in enumerate(paints[1:],1):
        for kind,x,y,w,h,angle in spans(selected==i):
            scale = (sy,sx) if abs(angle)%180==90 else (sx,sy)
            result.append((kind,x*sx,y*sy,w*scale[0],h*scale[1],angle,0,0,color,color,color,round(255*alpha),5,i,0))
    return result
