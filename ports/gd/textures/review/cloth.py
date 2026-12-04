import cv2
import numpy as np
from PIL import Image


def thin(mask):
    mask = np.pad(mask.astype(bool),1)
    while True:
        changed = False
        for phase in (0,1):
            ring = [mask[:-2,1:-1],mask[:-2,2:],mask[1:-1,2:],mask[2:,2:],
                    mask[2:,1:-1],mask[2:,:-2],mask[1:-1,:-2],mask[:-2,:-2]]
            count = np.sum(ring,axis=0)
            turns = np.sum([~r & s for r,s in zip(ring,ring[1:]+ring[:1])],axis=0)
            n,e,s,w = ring[::2]
            keep = (n&e&w)|(n&s&w) if phase else (n&e&s)|(e&s&w)
            remove = mask[1:-1,1:-1] & (count>=2) & (count<=6) & (turns==1) & ~keep
            if remove.any():
                mask[1:-1,1:-1][remove] = False
                changed = True
        if not changed:
            return mask[1:-1,1:-1]


def filaments(mask,factor):
    radius = cv2.distanceTransform(mask.astype("uint8"),cv2.DIST_L2,5)
    yy,xx = np.nonzero(thin(mask))
    coords = set(zip(map(int,xx),map(int,yy)))
    links = {}
    for x,y in sorted(coords):
        around = []
        for dx,dy in ((1,0),(0,1),(-1,0),(0,-1),(1,1),(-1,-1),(1,-1),(-1,1)):
            nxt = (x+dx,y+dy)
            if nxt in coords and not (dx and dy and ((x+dx,y) in coords or (x,y+dy) in coords)):
                around.append(nxt)
        links[x,y] = around
    seen = set()
    marks = []
    for start in sorted(coords,key=lambda p:(len(links[p])==2,p)):
        for end in links[start]:
            path = [start]
            previous = start
            while (previous,end) not in seen:
                path.append(end)
                seen.update(((previous,end),(end,previous)))
                if len(links[end])!=2:
                    break
                prev,end = end,next(p for p in links[end] if p!=previous)
                previous = prev
            if len(path)<4:
                continue
            curve = cv2.approxPolyDP(np.array(path,np.float32),.82,False)[:,0]
            for a,b in zip(curve,curve[1:]):
                delta = b-a
                length = np.linalg.norm(delta)
                if length<1:
                    continue
                sites = np.rint(np.linspace(a,b,max(2,round(length)))).astype(int)
                thickness = 2*radius[sites[:,1],sites[:,0]].mean()
                mid = (a+b)*.5+.5
                angle = np.degrees(np.arctan2(delta[1],delta[0]))
                marks.append((495,mid[0]/factor,mid[1]/factor,(length+.35)/(38.4*factor),
                              thickness/(38.4*factor),angle))
    return marks


def dots(pixels,factor):
    gray = np.uint8(cv2.cvtColor(pixels,cv2.COLOR_RGB2GRAY).clip(0,255))
    sharpen = cv2.GaussianBlur(gray,(0,0),.85)
    sharpen = cv2.normalize(sharpen,None,0,255,cv2.NORM_MINMAX)
    circles = cv2.HoughCircles(sharpen,cv2.HOUGH_GRADIENT,1,26,param1=24,param2=17,minRadius=15,maxRadius=33)
    rows = []
    if circles is not None:
        for x,y,r in circles[0]:
            if x-r>=0 and y-r>=0 and x+r<=gray.shape[1] and y+r<=gray.shape[0]:
                rows.append((497,x/factor,y/factor,2*r/(50*factor),2*r/(50*factor),0))
    return rows


#//////////////////////////////////////////////////////////////////////#


def decorate(key,image,limit,exe,raw,seed,candidate,render,shape):
    width = 320
    factor = width/image.width
    size = (width,round(image.height*factor))
    pixels = np.asarray(image.convert("RGB").resize(size,Image.Resampling.LANCZOS),dtype=np.float32)
    gray = cv2.cvtColor(pixels,cv2.COLOR_RGB2GRAY)
    if key=="bgr_02_cover#0":
        marks = dots(pixels,factor)
        if len(marks)<5:
            return []
        background = pixels.copy()
        holes = np.zeros(gray.shape,"uint8")
        for _,x,y,sx,_,_ in marks:
            cv2.circle(holes,(round(x*factor),round(y*factor)),round(sx*25*factor+1),255,-1)
        background = cv2.inpaint(np.uint8(pixels),holes,5,cv2.INPAINT_NS)
        reserved = len(marks)
    elif key=="bgr_03_cover#0":
        relief = cv2.GaussianBlur(gray,(0,0),.8)-cv2.GaussianBlur(gray,(0,0),8)
        marks = filaments(relief>1.3,factor)
        background = np.uint8((pixels-np.maximum(0,relief*1.4)[:,:,None]).clip(0,255))
        reserved = min(len(marks),round(limit*.77))
    else:
        return []
    substrate = Image.fromarray(background).resize(image.size,Image.Resampling.BILINEAR)
    base = candidate(exe,raw,substrate,limit-reserved,seed)
    _,canvas = render(base,image,width)
    picks = []
    def fit(mark):
        row = [*mark,0,0,0,0,0,255,5,0,0]
        region = shape(row,factor,size)
        if not region:
            return
        bounds,coverage = region
        mask = coverage.astype(np.float32)/255
        old = canvas[bounds]
        diff = pixels[bounds]-old
        weight = mask.sum()
        if weight<.1:
            return
        avg = (old*mask[:,:,None]).sum((0,1))/weight
        delta = (diff*mask[:,:,None]).sum((0,1))/weight
        alpha = np.clip(np.max(np.where(delta>0,delta/np.maximum(1,255-avg),-delta/np.maximum(1,avg))),.18,1)
        color = np.clip(np.rint(avg+delta/alpha),0,255)
        effect = (color-old)*(mask*alpha)[:,:,None]
        gain = (effect*(2*diff-effect)).sum()
        return gain,[*mark,0,0,*map(int,color),round(alpha*255),5,0,0],bounds,effect
    for mark in marks:
        result = fit(mark)
        if result and result[0]>0:
            picks.append((result[0],mark))
    for _,mark in sorted(picks,key=lambda p:-p[0]):
        result = fit(mark)
        if not result or result[0]<=0:
            continue
        _,row,bounds,effect = result
        canvas[bounds] += effect
        row[13] = len(base)
        base.append([round(float(v),5) if isinstance(v,(float,np.floating)) else int(v) for v in row])
        if len(base)>=limit:
            break
    return base
