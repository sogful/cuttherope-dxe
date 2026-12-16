def buildmusic(demo):
    g = demo.g
    clock = g.item("music clock")
    context = "music context"
    intro,menu,roundtrack = 1,2,3

    def timer(node,duration,target):
        g.edge(node,target,3614,{80:clock,467:0,470:1,473:duration,474:1,469:1},"timer")

    def stop(node):
        g.trigger(node,3617,{80:clock,472:1})
        for channel in (intro,menu,roundtrack,4,5,6):
            g.trigger(node,3605,{36:1,417:1,432:channel})

    def song(node,channel,track,start,end,loop=False,fade=0,alternate=None,gain=1):
        def prepare(event,output):
            g.trigger(event,1934,{36:1,392:track,406:gain,408:start,410:end,411:fade,413:int(loop),
                                 421:1,422:.5,432:output,399:1})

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
            prepare(choice,other)
            g.spawn(choice,choice+" used",.02)
            g.assign(choice+" used",side,1-current)

    def enter(node,mode,play):
        stop(node)
        g.assign(node,context,mode)
        g.compare(node,"music",1,play)
        g.compare("settings/music 1 apply",context,mode,play)

    stop("boot/start")
    g.trigger("boot/start",3605,{36:1,417:1,432:0})
    g.assign("boot/start",context,0)
    enter("music/intro",intro,"music/play intro")
    enter("music/menu",menu,"music/play menu")
    enter("music/round",roundtrack,"music/play round")
    stop("settings/music 0 apply")

    if "intro/reveal custom screen" in g.groups:
        g.spawn("intro/reveal custom screen","music/intro")
    g.spawn("intro/show home","music/menu")
    stop("quit/throw menu")
    g.assign("quit/throw menu",context,0)
    g.compare("quit/throw menu","music",1,"music/play quit")
    song("music/play quit",6,1209305,57650,60000)
    stop("music/loading")
    g.assign("music/loading",context,0)
    g.compare("music/show round",context,0,"music/round")

    song("music/play intro",intro,1607852,36400,38700)
    timer("music/play intro",2.3,"music/end intro")
    stop("music/end intro")
    g.assign("music/end intro",context,0)

    song("music/play menu",menu,1607964,23127,80018,True,alternate=4,gain=.628)
    song("music/play round",roundtrack,1573070,0,94870,fade=4070,alternate=5)
    timer("music/play round",90.8,"music/fade round")
    for channel in (roundtrack,5):
        g.trigger("music/fade round",3605,{36:1,432:channel,418:1,406:0,10:4.07})
        g.trigger("music/round silence",3605,{36:1,432:channel,417:1})
    timer("music/fade round",4.07,"music/round silence")
    timer("music/round silence",.2,"music/play round")

    position = g.item("round song position")
    def track(node,start):
        g.trigger(node,3614,{80:position,467:start,470:1})

    track("music/play round",0)
    pause = "rainbow/open pause"
    g.trigger(pause,3619,{80:position,476:2,51:g.item("song quarter seconds"),478:1,482:3,479:4,485:1})
    g.trigger(pause,3617,{80:position,472:1})
    stop(pause)
    g.assign(pause,context,4)
    g.spawn("pause/open rainbow","music/unpause")
    g.compare("music/show round",context,4,"music/unpause")
    g.assign("music/unpause",context,roundtrack)
    g.compare("music/unpause","music",1,"music/resume round")
    g.trigger("music/resume round",1934,{36:1,392:1573070,406:1,408:0,410:94870,411:4070,432:5,399:1})
    g.assign("music/resume round","music next channel 3",1)
    resume = "music/resume round"
    g.trigger(resume,3619,{80:g.item("song quarter seconds"),476:1,51:g.item("song seek page"),
                           478:1,482:4,479:20,485:2})
    for page in range(20):
        gate = f"music/seek bank {page}"
        enable = f"music/select bank {page}"
        g.toggle(resume,gate,False)
        g.compare(resume,"song seek page",page,enable)
        g.toggle(enable,gate,True)
    for slot in range(381):
        start = slot/4
        node = f"music/seek {slot}"
        bank,column = divmod(slot,20)
        g.groups[node] = g.group(f"music/seek column {column}")
        membership = f"{g.group(node)}.{g.group(f'music/seek bank {bank}')}"
        g.compare(resume,"song quarter seconds",slot,node)
        if start>=94.87:
            timer(node,max(.01,95.07-start),"music/play round")
        else:
            track(node,start)
            gain = min(1,(94.87-start)/4.07)
            g.trigger(node,1934,{36:1,392:1573070,406:gain,408:slot*250,410:94870,411:4070,432:roundtrack})
            if start<90.8:
                timer(node,90.8-start,"music/fade round")
            else:
                g.trigger(node,3605,{36:1,432:roundtrack,418:1,406:0,10:94.87-start})
                timer(node,94.87-start,"music/round silence")
        for _,fields in g.pending[node]:
            fields[57] = membership
