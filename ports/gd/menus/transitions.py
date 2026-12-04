def choreograph(demo):
    from .prototype import camera_bottom, camera_height, camera_width, originx, originy, shared_art

    g = demo.g
    cx = camera_width/2+originx
    cy = camera_bottom+camera_height/2+originy
    shared = ("covers","binding","loading dim")
    pages = {"home","box","levels","settings","language","about","reset"}
    flaptime = 31/60

    def alpha(node,group,value,duration=0):
        g.trigger(node,1007,{51:g.group(group),35:value,10:duration})

    def scale(node,group,pivot,x,y,duration=0,inverse=False):
        g.trigger(node,2067,{51:g.group(group),71:g.group(pivot),150:x,151:y,
                             153:int(inverse),154:int(inverse),10:duration})

    def after(node,delay,label):
        event = node+" "+label
        g.spawn(node,event,delay)
        return event

    def defer(node,event,predicate):
        entries = g.pending[node]
        move = [entry for entry in entries if predicate(*entry)]
        g.group(event)
        g.pending.setdefault(event,[]).extend(move)
        g.pending[node] = [entry for entry in entries if not predicate(*entry)]

    def switch(node,delay):
        event = "switch/"+node.replace("/"," ")
        defer(node,event,lambda kind,props:True)
        g.spawn(node,event,delay)
        g.assign(node,"menu transition",1)
        return event

    def deferpark(node,event,layers,extras=()):
        layers = {g.group("art/"+layer) for layer in layers}
        groups = {g.groups[name] for name in extras if name in g.groups}
        defer(node,event,lambda kind,p:(kind in (901,1049) and p.get(51) in layers)
                                     or (kind==1268 and p.get(51) in groups))

    for color in ("000000","ffffff"):
        group = "art/fade "+color
        g.rect(cx,cy,camera_width+3,camera_height+3,g.tint(color),(g.group(group),),11,2500)
        alpha("boot/start",group,0)

    def fade(node,duration,color="000000"):
        group = "art/fade "+color
        event = switch(node,duration)
        alpha(node,group,1,duration)
        alpha(event,group,0,duration)
        g.assign(after(event,duration,"clear"),"menu transition",0)
        return event

    g.rect(cx,cy,.1,.1,g.tint("000000",0),(g.group("art/screen pivot"),))
    restart = "rainbow/restart"
    g.spawn(restart,"transition/reload round")
    switch(restart,.15)
    alpha(restart,"art/fade ffffff",1,.15)
    g.assign(restart,"room reveal",2)
    g.assign("pause/advance","menu transition",1)
    g.assign("pause/advance","room reveal",3)
    g.spawn("game/ready","transition/room settled",.08)
    for mode,event in ((1,"loading/reveal round"),(2,"transition/reveal reload"),(3,"transition/reveal skip")):
        g.compare("transition/room settled","room reveal",mode,event)
        g.assign(event,"room reveal",0)
    g.assign("transition/reveal skip","menu transition",0)
    alpha("transition/reveal reload","art/fade ffffff",0,.15)
    g.assign(after("transition/reveal reload",.15,"clear"),"menu transition",0)
    g.assign(restart,"game/active",0)
    g.spawn("pause/advance","transition/reload round")
    for level in range(1,101):
        caption = f"captions/hide tutorial {level}"
        if caption in g.groups:
            g.compare("transition/reload round","game/layout",level,caption)
    g.spawn("transition/reload round","game/prepare",.016)
    for side in ("left","right"):
        shade = "art/flap shade "+side
        alpha("boot/start",shade,.15)
        for action,reverse,t in (("fold",False,flaptime),("unfold",True,flaptime),("close results",True,flaptime),
                                 ("fold now",False,0),("unfold now",True,0)):
            scale("doors/"+action,"art/cover "+side,"art/hinge "+side,.0125,1.1,t,reverse)
            scale("doors/"+action,"art/cover tape "+side,"art/hinge "+side,.0125,1.3,t,reverse)
            opacity = .15 if reverse else (0 if side=="left" else .6)
            alpha("doors/"+action,shade,0 if action=="close results" else opacity,t)

    def showdoors(node):
        for layer in shared:
            g.toggle(node,"art/"+layer,True)
            g.move(node,"art/"+layer,0,-demo.park[layer])

    def reseal(node,source,target):
        closing = flaptime+.015 if source=="pause" else 0
        hold = .3
        core = switch(node,closing+hold+.208)
        g.spawn(node,"music/loading")
        g.spawn(core,"music/menu")
        loader = after(node,closing,"seal")
        darken = after(loader,hold,"fade")
        alpha(darken,"art/fade 000000",1,.208)
        alpha(core,"art/fade 000000",0,.208)
        g.assign(after(core,.208,"ready"),"menu transition",0)
        if source=="pause":
            deferpark(core,node,("pause",),("captions/hide pause",))
            deferpark(core,loader,("rainbow",),("shelf/return","captions/hide rainbow"))
            showdoors(node)
            g.spawn(node,"doors/fold now")
            g.spawn(node,"doors/unfold",.012)
        else:
            deferpark(core,node,("results",),("captions/hide results",))
            g.assign(node,"scene",0)
        for layer in shared:
            group = demo.viewgroup(layer)
            g.pending[core] = [(k,p) for k,p in g.pending[core]
                               if k not in (901,1049) or p.get(51)!=group]
            if target not in shared_art[layer]:
                g.move(core,"art/"+layer,0,demo.park[layer])
                g.toggle(core,"art/"+layer,False)
        g.move(loader,"art/loading",0,-demo.park["loading"])
        g.toggle(loader,"art/loading",True)
        alpha(loader,"art/loading",1)
        alpha(loader,"art/binding",1)
        for side in ("left","right"):
            alpha(loader,"art/flap shade "+side,.15)
        g.toggle(loader,"art/loading cutter",False)
        g.toggle(loader,"art/tape roll",True)
        g.move(loader,"art/tape roll",0,-249,.22)
        scale(loader,"art/binding","art/tape start",1,.04)
        scale(after(loader,.012,"lay tape"),"art/binding","art/tape start",1,.04,.21,True)
        g.move(core,"art/tape roll",0,249)
        g.toggle(core,"art/tape roll",False)
        g.toggle(core,"art/loading cutter",True)
        g.move(core,"art/loading",0,demo.park["loading"])
        g.toggle(core,"art/loading",False)
        if "captions/show loading" in g.groups:
            g.spawn(loader,"captions/show loading")
            g.spawn(core,"captions/hide loading")

    g.rect(cx,camera_bottom+camera_height+originy-80*camera_height/1440,
           .1,.1,g.tint("000000",0),(g.group("art/tape start"),))

    for node,(source,target) in g.routes.items():
        if source in pages and target in pages:
            core = fade(node,.208)
            if node.startswith("language/select ") and "captions/show settings" in g.groups:
                show = g.group("captions/show settings")
                for kind,fields in g.pending[core]:
                    if kind==1268 and fields.get(51)==show:
                        fields[63] = .035
        elif target=="quit":
            pivot = "art/popup pivot"
            art = "art/popup content"
            g.assign(node,"menu transition",1)
            alpha(node,art,0)
            scale(after(node,.015,"place"),art,pivot,.05,.05)
            grow = after(node,.03,"grow")
            alpha(grow,art,1)
            scale(grow,art,pivot,22,22,.3)
            scale(after(node,.33,"settle"),art,pivot,9/11,9/11,.1)
            scale(after(node,.43,"rest"),art,pivot,10/9,10/9,.2)
            g.assign(after(node,.64,"ready"),"menu transition",0)
        elif source=="quit":
            core = switch(node,.34)
            scale(node,"art/popup content","art/popup pivot",.05,.05,.3)
            hidden = after(node,.305,"hide paper")
            alpha(hidden,"art/popup content",0)
            scale(hidden,"art/popup content","art/popup pivot",.05,.05,inverse=True)
            alpha(core,"art/popup content",1)
            g.assign(core,"menu transition",0)
        elif source in ("levels","box") and target=="loading":
            dissolve = 19/60
            core = switch(node,dissolve)
            g.spawn(node,"music/loading")
            group = demo.viewgroup("loading dim")
            defer(core,node,lambda k,p:k in (901,1049) and p.get(51)==group)
            alpha(node,"art/loading dim",0)
            alpha(after(node,.01,"darken covers"),"art/loading dim",1,dissolve-.01)
            for layer in (source,"navigation"):
                alpha(node,"art/"+layer,0,dissolve)
                alpha(core,"art/"+layer,1)
            scale(node,"art/rotating shadow","art/screen pivot",2.5,2.5,dissolve)
            scale(core,"art/rotating shadow","art/screen pivot",2.5,2.5,inverse=True)
            alpha(core,"art/loading",1)
            alpha(core,"art/binding",1)
            g.move(core,"art/loading cutter",0,278,.2)
            g.assign(core,"first opening",1)
            g.spawn(core,"loading/open rainbow",.3)
        elif source=="loading":
            g.assign(node,"room reveal",1)
            ready = "loading/reveal round"
            hidden = after(ready,flaptime+.005,"hide flaps")
            done = after(ready,flaptime+.035,"park flaps")
            g.spawn(done,"music/show round")
            deferpark(node,done,shared)
            g.compare(node,"first opening",1,"loading/return cutter")
            g.move("loading/return cutter","art/loading cutter",0,-278)
            g.spawn(ready,"doors/fold")
            g.spawn(hidden,"doors/unfold now")
            for layer in shared:
                alpha(hidden,"art/"+layer,0)
                alpha(done,"art/"+layer,1)
            g.assign(after(done,.015,"ready"),"menu transition",0)
        elif source=="rainbow" and target=="results":
            g.assign(node,"menu transition",1)
            alpha(node,"art/binding",0)
            done = after(node,flaptime+.02,"park round")
            deferpark(node,done,("rainbow",),("shelf/return","captions/hide rainbow"))
            g.assign(done,"animation/winning",0)
            g.spawn(node,"doors/fold now")
            g.spawn(node,"doors/close results",.012)
            g.assign(done,"menu transition",0)
        elif source=="pause" and target in ("levels","home"):
            reseal(node,source,target)
        elif source=="results" and target=="loading":
            g.assign(node,"menu transition",1)
            done = after(node,.08,"park result")
            deferpark(node,done,("results",),("captions/hide results",))
            alpha(node,"art/loading",1)
            alpha(node,"art/binding",0)
            g.toggle(node,"art/loading cutter",False)
            g.toggle("loading/reveal round","art/loading cutter",True)
            g.assign(node,"first opening",0)
            g.spawn(node,"loading/open rainbow",.3)
        elif source=="results" and target in ("levels","home"):
            reseal(node,source,target)
