def build(demo):
    from .prototype import camera_bottom, camera_height, camera_width, originx, originy, pointeroriginx, pointeroriginy

    g = demo.g
    mouse = "cursor/mouse artwork"
    held = "cursor/pressed artwork"
    idle = "cursor/idle artwork"
    ship = "cursor/ship artwork"
    display = "cursor/display"
    anchor = 600,1440
    demo.park["cursor"] = 0
    hint = demo.catalog["tutorial_signs#9"]
    factor = hint["height"]*(camera_height/480)/3/demo.catalog["cursor#image"]["height"]
    normal = demo.catalog["cursor#image"]
    dx,dy = -round(normal["width"]*factor*.72),round(normal["height"]*factor*.72)
    for source,ox,oy in ((mouse,0,0),(ship,dx,dy)):
        group = g.group(source)
        g.object(2016,*anchor,{57:group,274:group,155:1})
        for key,state in (("cursor#image",idle),("cursor_active#image",held)):
            frame = demo.catalog[key]
            width,height = frame["width"]*factor,frame["height"]*factor
            demo.sprite("cursor",key,anchor[0]+ox+width/2,anchor[1]+oy-height/2,width,height,
                        extra=(group,g.group(state),g.group(display)),z=11,order=28000)
    g.toggle("boot/start",display,False)
    g.toggle("intro/show home",display,True)
    for event,usekeys in (("boot/start",False),("cursor/default jetpack",True),
                          ("cursor/check jetpack",True),("cursor/hide jetpack",False)):
        g.trigger(event,1007,{51:g.group(mouse),35:int(not usekeys),10:0})
        g.trigger(event,1007,{51:g.group(ship),35:int(usekeys),10:0})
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
    g.assign("cursor/check jetpack","cursor/source",1)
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
    for kind in (13,286,101):
        g.object(kind,stationx,cy,{57:g.group(arena),111:1,155:1,460:1})
    left,bottom = round(originx),round(originy+camera_bottom)
    leftwall = left-dx-9
    floor = bottom-dy-9
    rightwall = left+camera_width-dx+8
    ceiling = bottom+camera_height-dy+8
    solid = {57:g.group(arena),64:1,67:1,96:1,135:1,155:1}
    for x in range(leftwall-15,rightwall+30,30):
        for y in (floor-15,ceiling+15):
            g.object(1,x,y,solid)
    for y in range(floor-15,ceiling+30,30):
        for x in (leftwall-15,rightwall+15):
            g.object(1,x,y,solid)

    block = 40
    g.object(1816,anchor[0]+dx,anchor[1]+dy,{57:g.group(ship),80:block,94:1,128:.01,129:.01,155:1})
    poll = "cursor/poll jetpack"
    g.spawn(enable,poll,1/30)
    g.compare(poll,"cursor/source",1,sample)
    g.spawn(poll,poll,1/30)
    g.trigger(sample,901,{51:g.group(ship),100:1,138:1,10:0})
    g.assign("boot/start","cursor/one",1)
    for axis,edge,extent,startvalue in (("x",left,camera_width,round(pointeroriginx)),
                                       ("y",bottom,camera_height,round(pointeroriginy+camera_bottom))):
        cross = camera_height if axis=="x" else camera_width
        crossedge = bottom if axis=="x" else left
        g.assign(sample,"cursor/jetpack "+axis,startvalue)
        g.assign(sample,"cursor/binary "+axis,0)
        g.assign("boot/start","cursor/jetpack "+axis,startvalue+extent//2)
        for bit in reversed(range(extent.bit_length())):
            step = 1<<bit
            block += 1
            for pos in range(step,extent,4*step):
                span = min(2*step,extent-pos)
                for stripe in range(0,span,48):
                    band = min(48,span-stripe)
                    along = edge+pos+stripe+band/2
                    for offset in range(-2,cross+2,64):
                        length = min(64,cross+2-offset)
                        center = crossedge+offset+length/2
                        x,y,w,h = (along,center,band,length) if axis=="x" else (center,along,length,band)
                        g.object(1816,x,y,{80:block,128:w/30,129:h/30,155:1})
            switch = f"cursor/read jetpack {axis} {step}"
            parity = g.item("cursor/binary "+axis)
            dest = g.item("cursor/jetpack "+axis)
            g.trigger(sample,3609,{80:40,95:block,51:g.group(switch)})
            g.trigger(switch,3619,{80:g.item("cursor/one"),476:1,95:parity,477:1,51:parity,
                                   478:1,481:2,482:3,479:1})
            g.trigger(sample,3619,{80:parity,476:1,51:dest,478:1,480:1,482:3,479:step})

    compatible = "cursor/read screen coordinates"
    for axis,center,screen,extent in (("x",cx,"mouseX","windowWidth"),
                                      ("y",pointeroriginy+camera_bottom+camera_height/2,"mouseY","windowHeight")):
        position = g.item("cursor/screen "+axis)
        size = g.item("cursor/screen extent "+axis)
        offset = g.item("cursor/from center "+axis)
        dest = g.item("mouse "+axis)
        g.text(f"inf_inp:2 {screen} {position}",660,1390 if axis=="x" else 1365)
        g.text(f"inf_inp:2 {extent} {size}",660,1340 if axis=="x" else 1315)
        g.trigger(compatible,3619,{80:size,476:1,51:offset,478:1,482:3,479:.5,485:1})
        g.trigger(compatible,3619,{80:position,476:1,95:offset,477:1,51:offset,478:1,481:2,482:3,479:camera_width})
        g.trigger(compatible,3619,{80:offset,476:1,95:g.item("camera/zoom width"),477:1,
                                   51:dest,478:1,481:4,482:3,479:1,485:1})
        g.trigger(compatible,1817,{80:dest,77:round(center)})
    g.assign("boot/start","camera/zoom width",camera_width)

    for source,name,index in (("physical","mouse",0),("jetpack","key",1)):
        read = "cursor/read "+name
        for axis in ("x","y"):
            g.trigger(read,3619,{80:g.item("cursor/"+source+" "+axis),476:1,51:g.item("mouse "+axis),
                                 478:1,479:1,482:3})
        if not index:
            g.compare(read,"cursor/physical x",0,compatible)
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
    beneathplayer(g)

#//////////////////////////////////////////////////////////////////////#


def beneathplayer(g):
    cover = {str(g.group(name)) for name in ("camera/matte","art/intro curtain")}
    rows = [row for row in g.objects if row.get(24,0)>=3 and str(row.get(57,"")) not in cover]
    pairs = sorted({(row[24],row.get(25,0)) for row in rows})
    if len(pairs)>60001:
        raise ValueError("too many distinct draw orders below the player")
    order = {key:i-len(pairs)//2 for i,key in enumerate(pairs)}
    for row in rows:
        row[25] = order[row[24],row.get(25,0)]
        row[24] = 3
