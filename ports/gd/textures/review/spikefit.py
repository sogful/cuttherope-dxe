from functools import lru_cache
from itertools import product

import cv2
import numpy as np
from shapely import Polygon, box, make_valid

from detailfit import pieces


def pigment(rgb, mask):
    colors, counts = np.unique(rgb[mask].astype(np.uint8), axis=0, return_counts=True)
    return tuple(map(int, colors[counts.argmax()]))


def coverage(rgb, dark, light):
    span = np.subtract(light, dark, dtype=np.float32)
    return np.clip(((rgb-dark)*span).sum(axis=2) / (span @ span), 0, 1)


def runs(mask):
    edges = np.flatnonzero(np.diff(np.r_[False, mask, False]))
    return list(zip(edges[::2], edges[1::2], strict=True))


def polygonmesh(path):
    polygon = Polygon(path)
    if not polygon.is_valid:
        polygon = make_valid(polygon, method="structure", keep_collapsed=False)
    return [(693,*part) for part in pieces(polygon,.10)]


class profile:
    def __init__(self, field, color, left=0):
        self.field = np.float32(field)
        self.color = color
        self.left = left
        self.sampled = cv2.resize(np.pad(self.field, 1), None, fx=4, fy=4, interpolation=cv2.INTER_LINEAR)
        self.contour = lru_cache(maxsize=32)(self.contour)
        self.mesh = lru_cache(maxsize=180)(self.mesh)

    def contour(self, threshold, edge=None, down=False):
        factor = 4
        mask = np.uint8(self.sampled >= threshold)
        if edge is not None:
            split = round((edge+1)*factor)
            if down:
                mask[:split] = 0
            else:
                mask[split:] = 0
        paths, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        line = max(paths, key=cv2.contourArea)
        line = (line.astype(np.float32)+.5)/factor-1
        line[:, 0, 0] += self.left
        return line

    def mesh(self, threshold, tolerance):
        line = cv2.approxPolyDP(self.contour(threshold), tolerance, True)
        return polygonmesh(line[:, 0])


def railfield(field, occluded):
    result = field.copy()
    xs = np.arange(field.shape[1])
    for row in result:
        row[occluded] = np.interp(xs[occluded], xs[~occluded], row[~occluded])
    return result


def lens(bounds, cap):
    l,t,r,b = bounds
    w,h = r-l,b-t
    ry = min(h*.46,cap)
    x,y = (l+r)/2,(t+b)/2
    return [(495,x,y,w/38.4,(h-2*ry+.15)/38.4,0),
            (497,x,t+ry,w/50,ry/25,0),(497,x,b-ry,w/50,ry/25,0)]


def cone(points, edge, downward, smoothing):
    points = points.copy()
    if downward:
        points[:,1] *= -1
        edge = -edge
    a = points[points[:,1] < edge+.15]
    top = a[:,1].min()
    tip = a[a[:,1] <= top+.55,0].mean()
    lower = a[(a[:,1] > top+(edge-top)*.43) & (a[:,1] <= edge-2.4)]
    left,right = lower[:,0].min(),lower[:,0].max()
    xmax = a[a[:,0] >= right-.5,1].mean()
    xmin = a[a[:,0] <= left+.5,1].mean()
    cy = (xmin+xmax)/2
    x = (left+right)/2
    rx = (right-left)/2
    ry = min(rx*.98,max(2,edge-cy+.5)) * (.91+.10*smoothing)
    offset = min(.83,ry/max(ry+.15,cy-top))
    dx = rx*np.sqrt(1-offset*offset)
    triangle = np.array([(tip,top),(x-dx,cy-ry*offset),(x+dx,cy-ry*offset)])
    if downward:
        triangle[:,1] *= -1
        cy = -cy
    return [(693,*part) for part in pieces(Polygon(triangle),.10)] + [(497,x,cy,2*rx/50,2*ry/50,0)]


def shaft(layer, positions, cut, smoothing):
    mask = layer.field >= cut
    xs = np.flatnonzero(mask.any(axis=0))
    first = mask[:,xs].argmax(axis=0)
    last = mask.shape[0]-1-mask[::-1,xs].argmax(axis=0)
    values = layer.field
    top = first+.5-(values[first,xs]-cut)/np.maximum(.001, values[first,xs]-values[first-1,xs])
    bottom = last+.5+(values[last,xs]-cut)/np.maximum(.001, values[last,xs]-values[last+1,xs])
    center = (top+bottom)/2
    heights = bottom-top
    caps = []
    start, end = xs[0]+.5,xs[-1]+.5
    for x, sign in ((start,1),(end,-1)):
        inner = (xs-x)*sign
        index = (inner>4) & (inner<14)
        h = float(np.median(heights[index]))
        rx = h*(.33+.075*smoothing)
        caps.append((497,x+sign*rx,np.median(center[index]),2*rx/50,h/50,0))
    points = [caps[0][1],*positions,caps[1][1]]
    for left,right in zip(points[:-1],points[1:],strict=True):
        margin = min((right-left)*.32,17)
        sel = (xs+.5 >= left+margin) & (xs+.5 <= right-margin)
        slope, intercept = np.polyfit(xs[sel]+.5,center[sel],1)
        h = float(np.median(heights[sel]))
        x = (left+right)/2
        caps.append((495,x,slope*x+intercept,np.hypot(right-left,slope*(right-left))/38.4,h/38.4,
                     np.rad2deg(np.arctan(slope))))
    return caps


class spike:
    def __init__(self, layers):
        self.layers = layers
        self.geometry = lru_cache(maxsize=128)(self.geometry)

    def geometry(self, threshold, tolerance, model):
        ink, face = [self.layers[i].contour(threshold)[:,0] for i in (0,2)]
        bounds = Polygon(face).bounds
        l,t,r,b = bounds
        width,height = r-l,b-t
        outer = Polygon(ink)
        left,_,right,_ = outer.bounds
        stroke = ((right-left)-width)/2
        shoulder = max(1.8,stroke*.83)
        black = lens((left,t-shoulder,right,b+shoulder),height*.22)
        for edge, down in ((t-shoulder-1.4,False),(b+shoulder+1.4,True)):
            oriented = ink * (1,-1) if down else ink
            yy = -edge if down else edge
            point = oriented[:,1].min()
            apex = oriented[oriented[:,1] <= point+.5,0].mean()
            clipped = Polygon(oriented).intersection(box(left-1,point-1,right+1,yy))
            ltip,_,rtip,_ = clipped.bounds
            base = yy+6
            growth = (base-point)/max(1,yy-point)
            triangle = np.array([(apex,point), (apex+(ltip-apex)*growth,base),
                                 (apex+(rtip-apex)*growth,base)])
            if down:
                triangle[:,1] *= -1
            black.extend((693,*p) for p in pieces(Polygon(triangle),.11))
        metal = []
        for edge,down in ((t+.15,False),(b-.15,True)):
            tips = self.layers[1].contour(threshold,edge,down)[:,0]
            if model == "curved tips":
                metal.extend(cone(tips,edge,down,min(1.7,tolerance)))
            else:
                path = cv2.approxPolyDP(tips,tolerance,True)[:,0]
                metal.extend(polygonmesh(path))
        full = (l-.42,t-.16,r+.42,b+.38)
        if model == "rounded corners":
            x,y = (l+r)/2,(t+b)/2
            w,h = full[2]-full[0],full[3]-full[1]
            rx,ry = w*(.20+.045*min(2,tolerance)),h*.27
            top = [(495,x,y,w/38.4,(h-2*ry)/38.4,0), (495,x,y,(w-2*rx)/38.4,h/38.4,0)]
            for xx in (x-w/2+rx,x+w/2-rx):
                for yy in (y-h/2+ry,y+h/2-ry):
                    top.append((497,xx,yy,rx/25,ry/25,0))
        else:
            top = lens(full,height*((.18 if model == "curved tips" else .23)+.045*min(tolerance,2)))
        return black,metal,top


class analysis:
    def __init__(self, pixels):
        self.vertical = pixels.shape[0] > pixels.shape[1]
        pixels = np.rot90(pixels) if self.vertical else pixels
        self.height, self.width = pixels.shape[:2]
        rgb = pixels[:, :, :3].astype(np.float32)
        alpha = pixels[:, :, 3].astype(np.float32)/255
        chroma = rgb[:, :, 0]-rgb[:, :, 2]
        warm = np.clip((chroma-1)/45, 0, 1)
        metal = (1-warm)*alpha
        columns = (metal > .65).sum(axis=0) > 5
        spans = [(left,right) for left,right in runs(columns) if right-left > 8]
        occluded = cv2.dilate(columns.astype(np.uint8)[None,:], np.ones((1,11),np.uint8))[0] != 0
        valid = (alpha > .9) & (warm > .8)
        red = rgb[:, :, 0]
        middle = (red[valid].max()+np.median(red[valid]))/2
        wood = pigment(rgb, valid & (red < middle))
        orange = pigment(rgb, valid & (red > middle))
        rail = railfield(warm*alpha, occluded)
        railface = railfield(warm*alpha*coverage(rgb,wood,orange), occluded)
        self.rails = [profile(rail,wood), profile(railface,orange)]
        self.rail = lru_cache(maxsize=48)(self.rail)
        self.heads = []
        self.shadows = []
        for left,right in spans:
            left, right = max(0,left-3), min(self.width,right+3)
            patch = rgb[:, left:right]
            mask = metal[:, left:right]
            bright = patch.mean(axis=2)
            cy = int(np.argmax((mask > .7).sum(axis=1)))
            usable = mask > .9
            ink = pigment(patch, usable & (bright < 85))
            band = (np.arange(self.height) < self.height*.32)[:,None]
            tip = pigment(patch, usable & band & (bright > 120))
            rows = np.arange(self.height)[:,None]
            middle = abs(rows-cy) < self.height*.1
            face = pigment(patch, usable & middle & (bright > 125))
            under = mask*coverage(patch,ink,tip)
            surface = mask*coverage(patch,tip,face)
            self.heads.append(spike((profile(mask,ink,left), profile(under,tip,left), profile(surface,face,left))))
            binmask = np.uint8(mask > .55)
            x,y,w,h = cv2.boundingRect(binmask)
            self.shadows.append((left+x+w/2,y+h/2,w,h))

    def rail(self, index, cut, smoothing):
        return shaft(self.rails[index], [s[0] for s in self.shadows], cut, smoothing)


# //////////////////////////////////////////////////////////////////////#


def prepare(pixels):
    return analysis(np.asarray(pixels))


def presets(count, rng, source=None):
    plans = list(product((.34,.43,.50,.58,.67), (.47,.68,.86,1.12,1.48), (.5,.85,1.2), (0,1,2),
                         ("curved tips","rounded corners","traced tips")))
    rng.shuffle(plans)
    first = [(.50,.68,.50,1,"curved tips"),(.43,.47,.85,2,"rounded corners"),
             (.58,1.12,1.2,0,"curved tips")]
    for cut, metal, rail, shadow, model in dict.fromkeys([*first,*plans]):
        yield {"cut":cut, "metal":metal, "rail":rail, "shadow":shadow, "model":model,
               "label":f"{model.capitalize()}, metal {metal:g} px, rail {rail:g} px, edge {cut:.0%}"}
        count -= 1
        if not count:
            break


def trace(source, preset, limit):
    cut = preset["cut"]
    shadow = preset["shadow"]
    rows = []
    def append(shape, color, opacity, rank):
        kind,x,y,sx,sy,angle = shape
        if source.vertical:
            x,y,angle = source.height-y,x,angle+90
        rows.append([kind, round(float(x),4), round(float(y),4), round(float(sx),6), round(float(sy),6),
                     round(float(angle),5),
                     0,0,*color,opacity,5,rank,len(rows)])

    for x,y,w,h in source.shadows:
        append((3958,x,y+1,w*(2.2+.15*shadow)/32,h*(1.57+.10*shadow)/32,0),(0,0,0),62-shadow*6,1)
    first, last = source.shadows[0], source.shadows[-1]
    width = source.width
    for left,right in zip([.037*width,*[i[0] for i in source.shadows]],
                           [*[i[0] for i in source.shadows],.963*width],strict=True):
        append((3958,(left+right)/2,(first[1]+last[1])/2,(right-left+35)/32,54/32,0),(0,0,0),49,1)
    for i,layer in enumerate(source.rails):
        if preset["rail"] < .7:
            for shape in source.rail(i,max(.15,cut-.29),preset["rail"]):
                append(shape,layer.color,100,2+i*2)
        for shape in source.rail(i,cut,preset["rail"]):
            append(shape,layer.color,255,3+i*2)
    start = len(rows)
    for factor in (1,1.28,1.7,2.3,3.1,4.3):
        del rows[start:]
        for head in source.heads:
            tol = preset["metal"]*factor
            soft = (preset["shadow"] != 0 and factor < 2)
            passes = [(max(.14,cut-.3),115),(min(.85,cut+.13),255)] if soft else [(cut,255)]
            for number,(threshold,opacity) in enumerate(passes):
                shapeplan = head.geometry(threshold,tol,preset["model"])
                for i,(layer,shapes) in enumerate(zip(head.layers,shapeplan,strict=True)):
                    for shape in shapes:
                        append(shape,layer.color,opacity,6+2*i+number)
        if len(rows) <= limit:
            return rows
    return []
