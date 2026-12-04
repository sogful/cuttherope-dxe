from . import frameblend, roundlayers
from .presentation import frameoffset, quad


def build(builder):
    g = builder.g
    primary = "char_animations"
    idle = "idle"
    sequences = {
        idle:(primary,range(19),idle),
        "idle one":(primary,range(43,68),idle),
        "idle two":(primary,(*range(68,84),*range(68,84)),idle),
        "open":(primary,range(19,28),None),
        "close":(primary,range(28,32),"cheerful"),
        "cheerful":("char_animations2",range(20,47),idle),
        "sad":("char_animations3",range(13),None),
        "bite":(primary,range(28,32),"chew"),
        "chew":(primary,range(32,41),"chew"),
    }
    quad(builder,"char_supports",0,("game/target",),roundlayers.support)
    images = {}
    artwork = {}
    reduced = getattr(builder.demo, "halfrate", False)
    for name,(atlas,frames,following) in sequences.items():
        for _,frame in frameblend.sampled(builder,frames,loop=name==following):
            key = atlas,frame
            if key not in images:
                asset = builder.demo.catalog[f"{atlas}#{frame}"]
                signature = (asset["geometry"],tuple(asset["layers"]),frameoffset(builder,atlas,frame))
                if signature not in artwork:
                    artwork[signature] = quad(builder,atlas,frame,("game/target",),roundlayers.target)
                images[key] = artwork[signature]
    cursor = "animation/target frame"
    sample = "animation/target sample"
    clock = "animation/target tick"
    active = "animation/target playing"
    g.compare("animation/in game",active,1,clock)
    g.trigger(clock,1817,{80:g.item(cursor),77:1})
    builder.calc(clock,sample,cursor)
    offset = 0
    blends = {}
    for name,(atlas,frames,following) in sequences.items():
        start = "animation/pose "+name
        g.assign(start,cursor,offset)
        g.assign(start,active,1)
        first = images[atlas,frames[0]]
        for linked in artwork.values():
            if reduced:
                frameblend.reset(g,start,linked,linked==first)
            else:
                g.trigger(start,1049,{51:linked,56:int(linked==first)})
        samples = frameblend.sampled(builder,frames,loop=name==following)
        for (_,previous),(i,current) in zip(samples,samples[1:]):
            if images[atlas,current]==images[atlas,previous]:
                continue
            if reduced:
                pair = images[atlas,previous],images[atlas,current]
                if pair not in blends:
                    event = start+f" frame {i}"
                    blends[pair] = event
                    frameblend.blend(g,event,*pair,.05)
                g.compare(clock,sample,offset+i-1,blends[pair])
                frameblend.retire(g,clock,sample,offset+i,pair[0])
                continue
            for frame,on in ((previous,0),(current,1)):
                g.trigger(clock,1811,{80:g.item(sample),77:offset+i,88:0,51:images[atlas,frame],56:on})
        if reduced and name==following and images[atlas,samples[-1][1]]!=first:
            wrap = start+" wrap"
            g.compare(clock,sample,offset+len(frames)-1,wrap)
            frameblend.blend(g,wrap,images[atlas,samples[-1][1]],first,.05)
        stop = start+" end"
        g.compare(clock,sample,offset+len(frames),stop)
        if following:
            g.spawn(stop,"animation/pose "+following)
        else:
            g.assign(stop,active,0)
        if name==idle:
            cadence = "animation/idle cadence"
            g.compare(clock,sample,offset+1,cadence)
            g.trigger(cadence,1817,{80:g.item("idle cycles"),77:-1})
            g.compare(cadence,"idle cycles",0,"animation/vary idle")
        offset += len(frames)+1

    def choose(node,choices):
        g.trigger(node,2068,{152:".".join(f"{g.group(choice)}.1" for choice in choices)})

    timers = []
    for cycles in range(5,21):
        node = f"animation/wait {cycles} idle cycles"
        g.assign(node,"idle cycles",cycles)
        timers.append(node)
    choose("game/initialize",timers)
    choose("animation/vary idle",timers)
    choose("animation/vary idle",("animation/pose idle one","animation/pose idle two"))
    for event,name in (("game/initialize",idle),("game/open mouth now","open"),
                       ("game/close mouth now","close"),("game/fed commit","bite"),
                       ("game/lost commit","sad"),("game/popped commit","sad")):
        g.spawn(event,"animation/pose "+name)
    g.assign("game/fed commit","animation/winning",1)
    g.assign("game/initialize","animation/winning",0)
