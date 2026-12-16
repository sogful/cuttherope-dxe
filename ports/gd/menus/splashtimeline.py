import json
import math
from pathlib import Path
import re
import xml.etree.ElementTree as xml


def keys(text):
    current = 0
    for entry in text.split("+"):
        values,mode,delay = re.fullmatch(r"([^()]+)\((\d)\)@(.+)",entry).groups()
        current += round(float(delay)*42)
        yield current,int(mode),values.split(",")


def curve(i,t):
    if i==1:
        return 1
    if i==2:
        return t*t
    if i==3:
        return 1-(1-t)**2
    if i==4:
        return 2*t*t if t<.5 else 1-2*(1-t)**2
    if i==5:
        return .5*(1-(2*t-1)**2) if t<.5 else .5*(1+(2*t-1)**2)
    return 0 if i==6 else t


def value(track,t):
    then,_,previous = track[0]
    for now,mode,nextvalue in track[1:]:
        if t<now:
            mix = curve(mode,(t-then)/(now-then))
            return tuple(a+(b-a)*mix for a,b in zip(previous,nextvalue))
        then,previous = now,nextvalue
    return previous


def simplify(samples,dimensions):
    def divide(first,last):
        if last<=first+1:
            return []
        a,b = samples[first],samples[last]
        strongest = 0
        split = first
        for j in range(first+1,last):
            ratio = (j-first)/(last-first)
            error = max(abs(x-y-(z-y)*ratio)*weight for x,y,z,weight in zip(samples[j],a,b,dimensions))
            if error>strongest:
                strongest,split = error,j
        if strongest<=.42:
            return []
        return [*divide(first,split),split,*divide(split,last)]
    return [0,*divide(0,len(samples)-1),len(samples)-1]


#//////////////////////////////////////////////////////////////////////#


def animation(root):
    source = xml.parse(root/"content/images/animations/zepto_splash.xml").getroot()
    assets = json.loads(Path(__file__).with_name("splashparts.json").read_bytes())
    parts = []
    for part in source.findall("Image"):
        track = part.find("Timeline")
        actions = list(keys(track.findtext("Action")))
        on = next(t for t,_,v in actions if v[0]=="AC_SV" and v[-1]=="1")
        off = next((t for t,_,v in actions if t>on and v[0]=="AC_SV" and v[-1]=="0"),135)
        quad = next(int(v[2]) for _,_,v in actions if v[0]=="AC_SDQ")
        tracks = {key:[(t,mode,tuple(map(float,v))) for t,mode,v in keys(track.findtext(key))]
                  for key in ("Pos","Scale","Color","Skew")}
        shape = assets[quad]
        w,h = (n/1.56 for n in shape["size"])
        px = int(w)//2+float(part.get("rotationCenterX"))
        py = int(h)//2+float(part.get("rotationCenterY"))
        dx = px-float(part.get("anchorX"))
        dy = py-float(part.get("anchorY"))
        samples = []
        for t in range(on,off+1):
            when = min(t,off-1e-5)
            x,y = value(tracks["Pos"],when)
            sx,sy = value(tracks["Scale"],when)
            a = value(tracks["Color"],when)[-1]
            if sx<1e-4 or sy<1e-4:
                if samples:
                    samples.append(samples[-1])
                    continue
                raise ValueError("opening part has no initial size")
            samples.append((x+dx,y+dy,sx,sy,a))
        fx = round(value(tracks["Skew"],on)[1])==180
        nodes = simplify(samples,(.5625,.5625,w*.28,h*.28,45))
        parts.append((part.get("name").strip(),shape["rows"],px,py,fx,off,[(on+t,samples[t]) for t in nodes]))
    end = max(t for t,_,_ in keys(source.findtext("Timeline/Action")))
    return parts,end/42


def movingparts(g,root,cx,top,height,shelve,variantfilter=None):
    from .splash import hsv
    parts,end = animation(root)
    stage = height/960
    ink = g.group("art/intro ink")
    native = g.group("art/intro native")
    ticks = set()

    def event(t):
        node = f"intro/key {t}"
        if t not in ticks:
            ticks.add(t)
            tick = f"intro/clock {t}"
            g.spawn("intro/start",tick,.025+t/42)
            g.spawn(tick,node)
        return node

    for order,(name,rows,px,py,flipped,off,nodes) in enumerate(parts):
        body = "intro part/"+name
        position = "intro position/"+name
        pivot = "intro pivot/"+name
        bodyid,posid,pivotid = (g.group(n) for n in (body,position,pivot))
        first,(x,y,sx,sy,alpha) = nodes[0]
        ox,oy = cx+(x-320)*stage,top-y*stage
        start = len(g.objects)
        if variantfilter:
            largest = max(max(pose[2:4]) for _,pose in nodes)
            paints = [(*row,i) for i,row in enumerate(rows)]
            kept, = variantfilter("intro part/"+name,[paints],largest*stage/1.56)
            rows = [rows[row[14]] for row in kept]
        for kind,mx,my,sw,sh,angle,fx,fy,r,green,b,a,_,rank in rows:
            dx = (mx/1.56-px)*(-1 if flipped else 1)
            flags = {k:v for k,v in ((4,int(bool(fx)^flipped)),(5,fy),(6,-angle if flipped else angle)) if v}
            g.object(kind,ox+dx*sx*stage,oy-(my/1.56-py)*sy*stage,{
                **flags,20:1,21:a,24:11,25:3010+order*16+rank,41:1,43:hsv(r,green,b),
                57:f"{ink}.{native}.{bodyid}.{posid}",64:1,67:1,96:1,121:1,
                128:sw*sx*stage/1.56,129:sh*sy*stage/1.56,134:1})
        g.object(2016,ox,oy,{57:f"{ink}.{posid}.{pivotid}",155:1})
        for row in g.objects[start:]:
            shelve(row,event(first),body)
        g.trigger(event(first),1007,{51:bodyid,35:alpha,10:0})
        for (t,previous),(nexttime,future) in zip(nodes,nodes[1:]):
            x,y,sx,sy,a = previous
            u,v,k,l,b = future
            seconds = (nexttime-t)/42
            node = event(t)
            if (x,y)!=(u,v):
                g.move(node,position,(u-x)*stage,(y-v)*stage,seconds)
            if (sx,sy)!=(k,l):
                g.trigger(node,2067,{51:bodyid,71:pivotid,150:k/sx,151:l/sy,10:seconds})
            if abs(a-b)>.001:
                g.trigger(node,1007,{51:bodyid,35:b,10:seconds})
        _,(x0,y0,sx0,sy0,_) = nodes[0]
        _,(x1,y1,sx1,sy1,_) = nodes[-1]
        hidden = off<round(end*42)
        g.move("save/rewind intro",position,(x0-x1)*stage,(y1-y0)*stage-(5000 if hidden else 0))
        if (sx0,sy0)!=(sx1,sy1):
            g.trigger("save/rewind intro",2067,{51:bodyid,71:pivotid,150:sx0/sx1,151:sy0/sy1,10:0})
        if hidden:
            g.toggle("save/resume",body,True)
            g.toggle(event(off),body,False)
            g.move(event(off),position,0,5000)
    return end
