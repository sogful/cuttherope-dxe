def buildmusic(demo):
    g = demo.g
    clock = g.item("music clock")
    context = "music context"
    intro,menu,roundtrack = 1,2,3

    listener = g.group("music/listener")
    speaker = g.group("music/round speaker")
    for group in (listener,speaker):
        g.object(2016,150,285,{57:group})
    distance = {51:speaker,71:listener,421:1,422:0,423:0,424:1,425:2,426:3}

    def timer(node,duration,target):
        g.edge(node,target,3614,{80:clock,467:0,470:1,473:duration,474:1,469:1},"timer")

    def stop(node):
        g.trigger(node,3617,{80:clock,472:1})
        for channel in (intro,menu,roundtrack,4,5):
            g.trigger(node,3605,{36:1,417:1,432:channel})

    def song(node,channel,track,start,end,loop=False,fade=0,alternate=None):
        def prepare(event,output):
            g.trigger(event,1934,{36:1,392:track,406:1,408:start,410:end,411:fade,413:int(loop),
                                 421:1,422:.5,432:output,399:1,**(distance if channel==roundtrack else {})})

        def play(event,output):
            g.trigger(event,1934,{36:1,400:1,432:output})

        prepare("boot/start",channel)
        if alternate is None:
            play(node,channel)
            return
        side = f"music next channel {channel}"
        for current,output,other in ((0,channel,alternate),(1,alternate,channel)):
            choice = f"{node} channel {output}"
            g.compare(node,side,current,choice)
            play(choice,output)
            if channel==roundtrack:
                g.trigger(choice,3605,{36:1,432:output,**distance})
            prepare(choice,other)
            g.spawn(choice,choice+" used",.02)
            g.assign(choice+" used",side,1-current)

    def enter(node,mode,play):
        stop(node)
        g.assign(node,context,mode)
        g.compare(node,"music",1,play)
        g.compare("settings/music 1 apply",context,mode,play)

    stop("boot/start")
    g.assign("boot/start",context,0)
    enter("music/intro",intro,"music/play intro")
    enter("music/menu",menu,"music/play menu")
    enter("music/round",roundtrack,"music/play round")
    stop("settings/music 0 apply")

    if "intro/reveal custom screen" in g.groups:
        g.spawn("intro/reveal custom screen","music/intro")
    g.spawn("intro/show home","music/menu")
    stop("music/loading")
    g.assign("music/loading",context,0)
    g.compare("music/hide round","music round hidden",0,"music/park speaker")
    g.move("music/park speaker","music/round speaker",900,0)
    g.assign("music/park speaker","music round hidden",1)
    g.compare("music/show round","music round hidden",1,"music/restore speaker")
    g.move("music/restore speaker","music/round speaker",-900,0)
    g.assign("music/restore speaker","music round hidden",0)
    g.compare("music/show round",context,0,"music/round")

    song("music/play intro",intro,1607852,36400,38700)
    timer("music/play intro",2.3,"music/end intro")
    stop("music/end intro")
    g.assign("music/end intro",context,0)

    song("music/play menu",menu,1607964,23127,80018,True,alternate=4)
    song("music/play round",roundtrack,1573070,0,94870,fade=4070,alternate=5)
    timer("music/play round",90.8,"music/fade round")
    for channel in (roundtrack,5):
        g.trigger("music/fade round",3605,{36:1,432:channel,418:1,406:0,10:4.07,**distance})
        g.trigger("music/round silence",3605,{36:1,432:channel,417:1})
    timer("music/fade round",4.07,"music/round silence")
    timer("music/round silence",.2,"music/play round")
