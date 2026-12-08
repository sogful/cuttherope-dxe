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
    arrowwidth = round(normal["width"]*factor)
    arrowheight = round(normal["height"]*factor)
    dx,dy = -arrowwidth-2,arrowheight+2
    tip = "cursor/ship tip"
    raw = "cursor/uncorrected tip"
    touch = "cursor/touch artwork"
    cursorshelf = 900
    for source,ox,oy in ((mouse,0,0),(ship,dx,dy),(touch,0,0)):
        group = g.group(source)
        g.object(2016,*anchor,{57:group,274:group,155:1})
        art = (group,g.group(tip)) if source==ship else (group,)
        if source==ship:
            for name in (raw,tip):
                marker = g.group(name)
                g.object(2016,anchor[0]+dx,anchor[1]+dy,{57:f"{group}.{marker}",274:marker,155:1})
        for key,state,hotx,hoty in (("cursor#image",idle,10,2),("cursor_active#image",held,4,1)):
            frame = demo.catalog[key]
            width,height = frame["width"]*factor,frame["height"]*factor
            directions = ((0,0),(1,0),(0,1),(1,1)) if source==ship else ((0,0),)
            for flipx,flipy in directions:
                facing = (g.group(f"cursor/face x {flipx}"),g.group(f"cursor/face y {flipy}")) if source==ship else ()
                first = len(g.objects)
                demo.sprite("cursor",key,anchor[0]+ox+width/2-hotx*factor,anchor[1]+oy-height/2+hoty*factor,width,height,
                            extra=(*art,*facing,g.group(state),g.group(display)),z=11,order=28000)
                for row in g.objects[first:]:
                    if flipx:
                        row[2] = 2*(anchor[0]+ox)-row[2]
                        row[4] = 1-int(row.get(4,0))
                    if flipy:
                        row[3] = 2*(anchor[1]+oy)-row[3]
                        row[5] = 1-int(row.get(5,0))
                    if flipx!=flipy and 6 in row:
                        row[6] = -row[6]
                    row[2] -= cursorshelf
    g.move("boot/start",display,cursorshelf,0)
    for axis in ("x","y"):
        g.toggle("boot/start",f"cursor/face {axis} 1",False)
    g.toggle("boot/start",display,False)
    g.toggle("intro/show home",display,True)
    for event,usekeys in (("boot/start",False),("cursor/default jetpack",True),
                          ("cursor/check jetpack",True),("cursor/hide jetpack",False)):
        g.trigger(event,1007,{51:g.group(mouse),35:int(not usekeys),10:0})
        g.trigger(event,1007,{51:g.group(ship),35:int(usekeys),10:0})
    physical = "cursor/physical pointer"
    marker = g.group(physical)
    g.object(2016,*anchor,{57:marker,274:marker,155:1})
    g.text(f"inf_inp:2 cursor {marker}",700,1420)
    g.text(f"inf_inp:2 modLoaded {g.group('cursor/mod ready')}",700,1395)
    g.assign("cursor/mod ready","cursor/mod",1)
    g.text(f"inf_inp:2 modLoadedMobile {g.group('cursor/mobile ready')}",700,1370)
    g.assign("cursor/mobile ready","cursor/mobile",1)
    for event,visible in (("boot/start",False),("cursor/check jetpack",False),("cursor/touch press",True)):
        g.trigger(event,1007,{51:g.group(touch),35:int(visible),10:0})
    g.trigger("cursor/mobile ready",1007,{51:g.group(mouse),35:0,10:0})
    g.trigger("cursor/touch press",1007,{51:g.group(mouse),35:0,10:0})
    g.trigger("cursor/touch press",1007,{51:g.group(ship),35:0,10:0})
    g.trigger("cursor/touch press",2899,{162:1})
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
    g.compare(check,"cursor/screen extent x",0,"cursor/mod ready",1)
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
    g.compare("cursor/hide jetpack","cursor/mobile",1,"cursor/mobile ready")
    g.spawn("cursor/desktop press","cursor/hide jetpack")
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
    floor = bottom+arrowheight+4
    rightwall = left+camera_width-arrowwidth-4
    ceiling = bottom+camera_height-dy+8
    solid = {57:g.group(arena),64:1,67:1,96:1,135:1,155:1}
    for x in range(leftwall-60,rightwall+61,30):
        for y in (floor-30,ceiling+30):
            g.object(1,x,y,{**solid,128:1.1,129:2})
    for y in range(floor-60,ceiling+61,30):
        for x in (leftwall-30,rightwall+30):
            g.object(1,x,y,{**solid,128:2,129:1.1})

    block = 40
    grid = "cursor/jetpack surface"
    g.object(1816,anchor[0]+dx,anchor[1]+dy,{57:f"{g.group(ship)}.{g.group(grid)}",80:block,94:1,128:.01,129:.01,155:1})
    poll = "cursor/poll jetpack"
    arm = "cursor/schedule jetpack sample"
    tick = "cursor/advance jetpack sample"
    g.assign(arm,"cursor/poll queued",1)
    g.spawn(arm,poll,1/30)
    g.assign(poll,"cursor/poll queued",0)
    g.compare(poll,"cursor/source",1,tick)
    g.compare(tick,"cursor/one",1,sample)
    g.compare(tick,"cursor/poll queued",0,arm)
    for event in ("cursor/check jetpack","cursor/default jetpack"):
        g.compare(event,"cursor/poll queued",0,arm)
    g.trigger(sample,901,{51:g.group(ship),100:1,138:1,10:0})
    g.assign("boot/start","cursor/one",1)
    for axis,edge,extent,startvalue in (("x",left,camera_width,round(pointeroriginx)),
                                       ("y",bottom,camera_height,round(pointeroriginy+camera_bottom))):
        cross = camera_height if axis=="x" else camera_width
        crossedge = bottom if axis=="x" else left
        shelf = "cursor/jetpack shelf "+axis
        shift = -3700 if axis=="x" else -4200
        g.move("boot/start",shelf,0,-shift)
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
                        g.object(1816,x,y+shift,{57:f"{g.group(shelf)}.{g.group(grid)}",80:block,128:w/30,129:h/30,155:1})
            switch = f"cursor/read jetpack {axis} {step}"
            parity = g.item("cursor/binary "+axis)
            dest = g.item("cursor/jetpack "+axis)
            g.trigger(sample,3609,{80:40,95:block,51:g.group(switch)})
            g.trigger(switch,3619,{80:g.item("cursor/one"),476:1,95:parity,477:1,51:parity,
                                   478:1,481:2,482:3,479:1})
            g.trigger(sample,3619,{80:parity,476:1,51:dest,478:1,480:1,482:3,479:step})

    g.toggle("boot/start",grid,False)
    for active,events in ((True,("cursor/check jetpack","cursor/default jetpack")),
                          (False,("cursor/hide jetpack","cursor/touch press"))):
        change = "cursor/enable jetpack grid" if active else "cursor/disable jetpack grid"
        for event in events:
            g.compare(event,"cursor/grid enabled",int(not active),change)
        g.toggle(change,grid,active)
        g.assign(change,"cursor/grid enabled",int(active))
    g.trigger(sample,901,{51:g.group(tip),71:g.group(raw),100:1,10:0})
    for axis,sign,edge,amount,size in (("x",1,round(pointeroriginx)+camera_width,arrowwidth+13-dx,arrowwidth),
                                       ("y",-1,round(pointeroriginy+camera_bottom),arrowheight+13+dy,arrowheight)):
        name = "cursor/jetpack "+axis
        correction = "cursor/edge "+axis
        delta = g.item(correction)
        g.trigger(sample,3619,{80:g.item(name),476:1,51:delta,478:1,482:3,479:sign})
        g.trigger(sample,1817,{80:delta,77:2*amount-sign*edge})
        g.compare(sample,correction,amount,correction+" limit",1)
        g.assign(correction+" limit",correction,amount)
        for bit in reversed(range(amount.bit_length())):
            step = 1<<bit
            shift = correction+" "+str(step)
            g.compare(sample,correction,step-1,shift,1)
            g.trigger(shift,1817,{80:delta,77:-step})
            g.trigger(shift,1817,{80:g.item(name),77:sign*step})
            g.move(shift,tip,step if axis=="x" else 0,-step if axis=="y" else 0)
        threshold = edge-sign*(size+2)
        for flipped,test in ((1,1 if sign==1 else 2),(0,2 if sign==1 else 1)):
            face = f"cursor/face {axis}"
            check = f"{face} check {flipped}"
            change = f"{face} set {flipped}"
            g.compare(sample,name,threshold,check,test)
            g.compare(check,face,1-flipped,change)
            g.assign(change,face,flipped)
            g.toggle(change,f"{face} {1-flipped}",False)
            g.toggle(change,f"{face} {flipped}",True)

    compatible = "cursor/read screen coordinates"
    align = "cursor/align mouse artwork"
    g.trigger(align,901,{51:g.group(mouse),71:marker,100:1,10:0})
    for event in ("intro/show home","cursor/mouse press"):
        g.compare(event,"rail/desktop",1,align)
    for axis,center,screen,extent in (("x",cx,"mouseX","windowWidth"),
                                      ("y",pointeroriginy+camera_bottom+camera_height/2,"mouseY","windowHeight")):
        position = g.item("cursor/screen "+axis)
        previous = g.item("cursor/last visual "+axis)
        delta = g.item("cursor/visual delta "+axis)
        g.trigger(compatible,3619,{80:position,476:1,95:previous,477:1,51:delta,478:1,481:2,482:3,479:1,578:1})
        g.trigger(align,3619,{80:position,476:1,51:previous,478:1,482:3,479:1})
        size = g.item("cursor/screen extent "+axis)
        offset = g.item("cursor/from center "+axis)
        dest = g.item("mouse "+axis)
        g.text(f"inf_inp:2 {screen} {position}",660,1390 if axis=="x" else 1365)
        g.text(f"inf_inp:2 {extent} {size}",660,1340 if axis=="x" else 1315)
        g.trigger(compatible,3619,{80:size,476:1,51:offset,478:1,482:3,479:.5,485:1})
        g.trigger(compatible,3619,{80:position,476:1,95:offset,477:1,51:offset,478:1,481:2,482:3,479:camera_width})
        g.trigger(compatible,3619,{80:offset,476:1,95:g.item("camera/zoom width"),477:1,
                                   51:dest,478:1,481:4,482:3,479:1,485:1})
        residual = g.item("cursor/residual "+axis)
        rounded = g.item("cursor/rounded coordinate")
        g.trigger(compatible,3619,{80:offset,476:1,95:g.item("camera/zoom width"),477:1,
                                   51:residual,478:1,481:4,482:3,479:16,485:1})
        g.trigger(compatible,3619,{80:dest,476:1,51:rounded,478:1,482:3,479:16})
        g.trigger(compatible,3619,{80:residual,476:1,95:rounded,477:1,51:residual,478:1,481:2,479:1,482:3})
        g.trigger(compatible,1817,{80:dest,77:round(center)})
    g.assign("boot/start","camera/zoom width",camera_width)
    g.trigger(compatible,3619,{80:g.item("cursor/visual delta x"),476:1,95:g.item("cursor/visual delta y"),477:1,
                                51:g.item("cursor/visual motion"),478:1,481:1,482:3,479:1})
    g.compare(compatible,"cursor/visual motion",0,align,1)

    for source,name,index in (("screen","mouse",0),("jetpack","key",1)):
        read = "cursor/read "+name
        if index:
            for axis in ("x","y"):
                g.assign(read,"cursor/residual "+axis,0)
                g.trigger(read,3619,{80:g.item("cursor/"+source+" "+axis),476:1,51:g.item("mouse "+axis),
                                     478:1,479:1,482:3})
        else:
            g.spawn(read,compatible)
        for tick in ("game/clock","game/physics playing","about/frame"):
            g.compare(tick,"cursor/source",index,read)
            g.pending[tick].insert(0,g.pending[tick].pop())
        press = f"cursor/{name} press"
        release = f"cursor/{name} release"
        if not index:
            g.compare(press,"cursor/mobile",0,"cursor/desktop press")
            press = "cursor/desktop press"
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
    from . import pointerprecision
    pointerprecision.build(g,physical,round(cx),round(pointeroriginy+camera_bottom+camera_height/2))
    from .touch import mobile
    mobile(g,touch,left,bottom,camera_width,camera_height,pointeroriginy-originy)
    beneathplayer(g)

#//////////////////////////////////////////////////////////////////////#


def beneathplayer(g):
    from .menulayers import beneathplayer as arrange
    arrange(g)
