from . import frameblend, roundlayers
from .presentation import quad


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
        "wave":("char_animations2",range(47,77),idle),
        "sad":("char_animations3",range(13),None),
        "bite":(primary,range(28,32),"chew"),
        "chew":(primary,range(32,41),"chew"),
    }
    quad(builder,"char_supports",0,("game/target","expansion/cardboard"),roundlayers.support)
    reduced = getattr(builder.demo,"halfrate",False)
    keys = list(dict.fromkeys((atlas,frame) for name,(atlas,frames,following) in sequences.items()
                              for _,frame in frameblend.sampled(builder,frames,loop=name==following)))
    def draw(key):
        return quad(builder,*key,("game/target",),roundlayers.target)

    images = frameblend.layers(g,"animation/target",keys,draw)
    eyes = "animation/blinking eyes"
    quad(builder,primary,41,("game/target",eyes),roundlayers.target+.5)
    g.toggle("boot/start",eyes,False)
    groups = frozenset().union(*images.values())
    cursor = "animation/target frame"
    sample = "animation/target sample"
    clock = "animation/target tick"
    active = "animation/target playing"
    g.compare("animation/in game",active,1,clock)
    g.trigger(clock,1817,{80:g.item(cursor),77:1})
    builder.calc(clock,sample,cursor)
    offset = 0
    for name,(atlas,frames,following) in sequences.items():
        start = "animation/pose "+name
        begin = start+" begin" if reduced else start
        g.toggle(begin,eyes,False)
        if reduced:
            g.spawn(start,begin)
        g.assign(begin,cursor,offset)
        g.assign(begin,active,1)
        first = images[atlas,frames[0]]
        frameblend.select(g,start,groups,first)
        samples = frameblend.sampled(builder,frames,loop=name==following)
        advance = clock
        if reduced:
            advance = start+" tick"
            g.assign(begin,"animation/target pose",offset)
            g.compare(clock,"animation/target pose",offset,advance)
        for (_,previous),(i,current) in zip(samples,samples[1:]):
            old,new = images[atlas,previous],images[atlas,current]
            for on,changed in ((0,old-new),(1,new-old)):
                for group in sorted(changed):
                    g.trigger(advance,1811,{80:g.item(sample),77:offset+i,88:0,51:group,56:on})
        stop = start+" end"
        g.compare(advance,sample,offset+len(frames),stop)
        if following and reduced:
            nextatlas,nextframes,_ = sequences[following]
            frameblend.switch(g,stop,images[atlas,samples[-1][1]],images[nextatlas,nextframes[0]])
            g.spawn(stop,"animation/pose "+following+" begin")
        elif following:
            g.spawn(stop,"animation/pose "+following)
        else:
            g.assign(stop,active,0)
        if name==idle:
            cadence = "animation/idle cadence"
            g.compare(advance,sample,offset+1,cadence)
            g.trigger(cadence,1817,{80:g.item("blink cycles"),77:-1})
            g.compare(cadence,"blink cycles",0,"animation/blink")
            g.assign("animation/blink","blink cycles",3)
            g.toggle("animation/blink",eyes,True)
            g.trigger(advance,1811,{80:g.item(sample),77:offset+3,88:0,51:g.group(eyes),56:0})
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
    g.assign("game/initialize","blink cycles",3)
    for event in ("levels/open loading","results/advance","pause/advance"):
        g.assign(event,"wave pending",1)
    for event in ("rainbow/restart","results/open loading","game/fed commit","game/lost commit","game/popped commit"):
        g.assign(event,"wave pending",0)
    g.compare("game/frame start","game/frame",78,"animation/check greeting")
    g.compare("animation/check greeting","wave pending",1,"animation/greet")
    g.assign("animation/greet","wave pending",0)
    g.compare("animation/greet","game/mouth",0,"animation/pose wave")
    choose("animation/vary idle",timers)
    choose("animation/vary idle",("animation/pose idle one","animation/pose idle two"))
    for event,name in (("game/initialize",idle),("game/open mouth now","open"),
                       ("game/close mouth now","close"),("game/fed commit","bite"),
                       ("game/lost commit","sad")):
        g.spawn(event,"animation/pose "+name)
    g.spawn("game/popped commit","animation/hazard reaction",.3)
    g.compare("animation/hazard reaction","game/failed",1,"animation/pose sad")
    g.assign("game/fed commit","animation/winning",1)
    g.assign("game/initialize","animation/winning",0)
