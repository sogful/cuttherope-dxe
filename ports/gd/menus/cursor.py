def build(demo):
    from .prototype import camera_bottom, camera_height, camera_width, originx, originy, pointeroriginx, pointeroriginy

    g = demo.g
    mouse = "cursor/mouse artwork"
    held = "cursor/pressed artwork"
    idle = "cursor/idle artwork"
    anchor = 600,1440
    g.object(2016,*anchor,{57:g.group(mouse),274:g.group(mouse),155:1})
    demo.park["cursor"] = 0
    hint = demo.catalog["tutorial_signs#9"]
    factor = hint["height"]*(camera_height/480)/3/demo.catalog["cursor#image"]["height"]
    for key,state in (("cursor#image",idle),("cursor_active#image",held)):
        frame = demo.catalog[key]
        width,height = frame["width"]*factor,frame["height"]*factor
        demo.sprite("cursor",key,anchor[0]+width/2,anchor[1]-height/2,width,height,
                    extra=(g.group(mouse),g.group(state)),z=11,order=28000)
    for node,opacity in (("intro/pan to custom screen",0),("intro/reveal custom screen",1),
                         ("intro/pan to home",0),("intro/show home",1)):
        g.trigger(node,1007,{51:g.group(mouse),35:opacity,10:0})
    g.text(f"inf_inp:2 cursor {g.group(mouse)}",700,1420)
    g.text(f"inf_inp:2 modLoaded {g.group('cursor/mod ready')}",700,1395)
    g.assign("cursor/mod ready","cursor/mod",1)
    g.toggle("boot/start",held,False)
    g.toggle("input/click",idle,False)
    g.toggle("input/click",held,True)
    g.toggle("game/release",held,False)
    g.toggle("game/release",idle,True)

    check = "cursor/check controls"
    enable = "cursor/start jetpack"
    sample = "cursor/sample jetpack"
    g.spawn("intro/show home",check,.03)
    g.assign(check,"cursor/controls ready",1)
    g.compare(check,"cursor/physical x",0,"cursor/mod ready",1)
    g.compare(check,"cursor/physical x",0,"cursor/mod ready",2)
    g.spawn(check,enable)
    request = "cursor/request jetpack"
    g.compare(request,"cursor/controls ready",1,"cursor/check jetpack")
    g.trigger("cursor/check jetpack",2899,{162:-1})
    g.assign(enable,"cursor/keys",1)
    g.trigger(enable,2899,{162:-1,163:1,165:-1,160:1})
    g.compare(enable,"cursor/mod",0,"cursor/default jetpack")
    g.assign("cursor/default jetpack","cursor/source",1)
    g.compare(enable,"cursor/mod",1,"cursor/hide jetpack")
    g.trigger("cursor/hide jetpack",2899,{162:1})
    g.spawn("cursor/mouse press","cursor/hide jetpack")
    start = g.group("cursor/jetpack start")
    cx,cy = originx+camera_width/2,originy+camera_bottom+camera_height/2
    station = g.group("cursor/jetpack portals")
    stationx = cx+4000
    g.object(2016,stationx,cy,{57:station,155:1})
    g.object(2016,cx,cy,{57:start,155:1})
    g.trigger(enable,3022,{51:station,155:1,13:1,350:1,460:1})
    arrive = "cursor/position jetpack"
    g.spawn(enable,arrive,.10)
    g.trigger(arrive,1819,{})
    g.trigger(arrive,3022,{51:start,155:1,13:1,350:1,460:1})
    arena = "cursor/jetpack bounds"
    g.toggle("boot/start",arena,False)
    g.toggle(enable,arena,True)
    g.trigger(enable,1007,{51:g.group(arena),35:0,10:0})
    for kind in (13,286):
        g.object(kind,stationx,cy,{57:g.group(arena),155:1,460:1})
    left,bottom = round(originx),round(originy+camera_bottom)
    for x,y,w,h in ((cx,bottom-16,camera_width+90,30),(cx,bottom+camera_height+16,camera_width+90,30),
                    (left-16,cy,30,camera_height+90),(left+camera_width+16,cy,30,camera_height+90)):
        g.object(1,x,y,{57:g.group(arena),128:w/30,129:h/30,64:1,67:1,96:1,155:1})

    sensor = g.group("cursor/probe")
    block = 40
    g.object(1816,cx,cy,{57:sensor,80:block,94:1,128:.012,129:.012,155:1})
    poll = "cursor/poll jetpack"
    g.spawn(enable,poll,1/30)
    g.compare(poll,"cursor/source",1,sample)
    g.spawn(poll,poll,1/30)
    g.trigger(sample,901,{51:sensor,100:1,138:1,10:0})
    for axis,edge,extent,startvalue in (("x",left,camera_width,round(pointeroriginx)),
                                       ("y",bottom,camera_height,round(pointeroriginy+camera_bottom))):
        g.assign(sample,"cursor/jetpack "+axis,startvalue+1)
        g.assign("boot/start","cursor/jetpack "+axis,startvalue+extent//2)
        for bit in range(1,extent.bit_length()):
            step = 1<<bit
            block += 1
            for pos in range(step,extent,2*step):
                span = min(step,extent-pos)
                along = edge+pos+span/2
                cross = camera_height if axis=="x" else camera_width
                for offset in range(0,cross,80):
                    length = min(80,cross-offset)
                    center = offset+length/2
                    x,y,w,h = (along,bottom+center,span,length) if axis=="x" else (left+center,along,length,span)
                    g.object(1816,x,y,{80:block,128:w/30,129:h/30,155:1})
            add = f"cursor/read {axis} {step}"
            g.trigger(sample,3609,{80:40,95:block,51:g.group(add)})
            g.trigger(add,1817,{80:g.item("cursor/jetpack "+axis),77:step})

    for source,name,index in (("physical","mouse",0),("jetpack","key",1)):
        read = "cursor/read "+name
        for axis in ("x","y"):
            g.trigger(read,3619,{80:g.item("cursor/"+source+" "+axis),476:1,51:g.item("mouse "+axis),
                                 478:1,479:1,482:3})
        for tick in ("game/clock","about/frame"):
            g.compare(tick,"cursor/source",index,read)
            g.pending[tick].insert(0,g.pending[tick].pop())
        press = f"cursor/{name} press"
        release = f"cursor/{name} release"
        g.assign(press,"cursor/source",index)
        if index:
            g.pending[press].extend(g.pending[sample])
        g.pending[press].extend(g.pending[read])
        g.spawn(press,"input/click")
        dispatch = release+" active"
        g.compare(release,"cursor/source",index,dispatch)
        for kind,fields in g.pending[read]:
            g.trigger(dispatch,kind,fields)
        g.spawn(dispatch,"game/release")
    g.spawn("cursor/key press",request)
    for code in (71,73):
        g.object(3604,0,1350+(code-71)*10,{430:code,525:1,51:g.group(request),155:1})
    for i,key in enumerate(("upArrow","space")):
        g.text(f"inf_inp:1 {key} 1 {g.group(request)}",770,1395-25*i)
    for code,action in ((69,"cursor/key press"),(70,"cursor/key release"),(71,"game/restart request"),(73,"hud/pause request")):
        g.object(3604,0,1410+(code-69)*30,{430:code,525:2,51:g.group(action),155:1})
    for i,key in enumerate(("r","escape","f4","p")):
        action = "hud/pause request" if key=="p" else "game/restart request"
        g.text(f"inf_inp:1 {key} 1 {g.group(action)}",735,1395-25*i)
    g.assign("game/clock","cursor/capture shortcuts",0)
    g.pending["game/clock"].insert(0,g.pending["game/clock"].pop())
    g.compare("game/while playing","game/active",1,"cursor/enable shortcuts")
    g.assign("cursor/enable shortcuts","cursor/capture shortcuts",1)
    g.text(f"inf_inp:2 captureShortcuts {g.item('cursor/capture shortcuts')}",735,1295)
    g.text(f"inf_inp:2 dragPixelsSquared {g.item('cursor/pixel drag')}",735,1270)
    g.assign("boot/start","cursor/pixel drag",-1)
