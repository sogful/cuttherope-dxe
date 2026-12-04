def buildsave(demo):
    from .prototype import states

    g = demo.g
    restore = "save/restore"
    g.spawn("boot/start",restore,.06)
    persistent = ["save/has data"]
    for index in range(1,26):
        stars = f"save/stars {index}"
        persistent.extend((stars,f"results/best score {index}",f"results/best stars {index}"))
        g.assign("reset/confirm",stars,0)
        if index>1:
            cleared = f"save/cleared {index}"
            persistent.append(cleared)
            show = f"results/unlock tile {index:02}"
            g.assign(show,cleared,1)
            g.compare(restore,cleared,1,show)
            g.assign("reset/confirm",cleared,0)

    g.compare(restore,"save/has data",0,"settings/music 1 apply")
    g.compare(restore,"save/has data",1,"save/restore music")
    for setting in ("music","sound","cut"):
        stored = "save/confirmed sound" if setting=="sound" else "save/"+setting
        persistent.append(stored)
        source = "save/restore music" if setting=="music" else restore
        g.compare(source,stored,1,f"settings/{setting} 1 apply")
        for value in (0,1):
            apply = f"settings/{setting} {value} apply"
            g.assign(apply,stored,value)
            g.spawn(f"settings/{setting} {value}","save/request",.03)
    persistent.append("save/language")
    for index,code in enumerate(demo.locales):
        if index:
            g.compare(restore,"save/language",index,f"language/en to {code}")
        for previous in demo.locales:
            if code!=previous:
                apply = f"language/{previous} to {code}"
                g.assign(apply,"save/language",index)
                g.spawn(apply,"save/request")

    for item in persistent:
        g.object(3641,0,420,{80:g.item(item),491:1})
    g.assign(restore,"save/ready",1)
    g.spawn("results/mark level","save/request",.08)
    g.spawn("reset/confirm","save/request",.08)
    g.compare("intro/ready","save/has data",1,"save/request")
    g.compare("save/request","save/ready",1,"save/queue")
    g.assign("save/queue","save/dirty",1)
    g.assign("save/queue","save/has data",1)
    g.compare("save/queue","save/busy",0,"save/wait")
    g.assign("save/wait","save/busy",1)
    g.spawn("save/wait","save/check scene",.15)
    g.compare("save/check scene","menu transition",0,"save/stable scene")

    for scene in ("home","box","levels","settings","language","about","reset","results"):
        g.compare("save/stable scene","scene",states[scene],"save/write")
        if scene!="home":
            route = demo.route(scene,"home")
            if scene=="about":
                g.spawn(route,"about/rewind")
            g.compare("save/return to title","scene",states[scene],route)
    g.compare("save/check scene","save/dirty",1,"save/retry write")
    g.spawn("save/retry write","save/check scene",.10)
    g.assign("save/resume","level",1)
    g.spawn("save/resume","music/menu")
    g.spawn("save/resume","save/return to title",.02)
    g.assign("save/write","save/dirty",0)
    g.trigger("save/write",3619,{80:g.item("save/slot"),476:1,51:g.item("save/current"),478:1,
                                480:0,481:1,482:3,479:1,485:1})
    for slot in range(2):
        point = f"save/checkpoint {slot}"
        stamp = f"save/write {slot}"
        park = f"save/park {slot}"
        x = 600+30*slot
        g.object(2063,x,15,{57:g.group(point),99:1,11:1,36:1,448:g.group("save/resume")})
        g.compare("save/write","save/current",slot,stamp)
        g.assign(stamp,"save/slot",1-slot)
        shelf = g.group(f"save/checkpoint shelf {slot}")
        g.object(2016,x,15,{57:shelf,155:1})
        g.trigger(stamp,901,{51:g.group(point),100:1,138:1,10:0})
        g.spawn(stamp,park,.15)
        g.trigger(park,901,{51:g.group(point),100:1,71:shelf,10:0})
        g.assign(park,"save/busy",0)
        g.compare(park,"save/dirty",1,"save/wait")
