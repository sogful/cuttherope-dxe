def build(demo):
    from .prototype import camera_bottom, camera_height, camera_width, originx, originy, pointeroriginx, pointeroriginy

    g = demo.g
    mouse = "cursor/mouse artwork"
    held = "cursor/pressed artwork"
    idle = "cursor/idle artwork"
    anchor = 600,1440
    g.object(2016,*anchor,{57:g.group(mouse),274:g.group(mouse),155:1})
    demo.park["cursor"] = 0
    for key,state in (("cursor#image",idle),("cursor_active#image",held)):
        frame = demo.catalog[key]
        width,height = frame["width"]*camera_width/2560,frame["height"]*camera_width/2560
        demo.sprite("cursor",key,anchor[0]+width/2,anchor[1]-height/2,width,height,
                    extra=(g.group(mouse),g.group(state)),z=11,order=28000)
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
    g.compare(check,"mouse x",0,"cursor/mod ready",1)
    g.compare(check,"mouse x",0,"cursor/mod ready",2)
    g.compare(check,"cursor/mod",0,enable)
    g.assign(enable,"cursor/keys",1)
    g.trigger(enable,2899,{162:-1,163:1,165:-1,160:1})
    start = g.group("cursor/jetpack start")
    cx,cy = originx+camera_width/2,originy+camera_bottom+camera_height/2
    g.object(2016,cx,cy,{57:start,155:1})
    g.trigger(enable,3022,{51:start,155:1,13:1,350:1,460:1})
    arena = "cursor/jetpack bounds"
    g.toggle("boot/start",arena,False)
    g.toggle(enable,arena,True)
    g.trigger(enable,1007,{51:g.group(arena),35:0,10:0})
    for kind in (13,286):
        g.object(kind,cx,cy,{57:g.group(arena),155:1,460:1})
    left,bottom = round(originx),round(originy+camera_bottom)
    for x,y,w,h in ((cx,bottom-16,camera_width+90,30),(cx,bottom+camera_height+16,camera_width+90,30),
                    (left-16,cy,30,camera_height+90),(left+camera_width+16,cy,30,camera_height+90)):
        g.object(1,x,y,{57:g.group(arena),128:w/30,129:h/30,64:1,67:1,96:1,155:1})

    sensor = g.group("cursor/probe")
    block = 40
    g.object(1816,cx,cy,{57:sensor,80:block,94:1,128:.012,129:.012,155:1})
    g.spawn(enable,sample,1/60)
    g.trigger(sample,901,{51:sensor,100:1,138:1,10:0})
    for axis,edge,extent,startvalue in (("x",left,camera_width,round(pointeroriginx)),
                                       ("y",bottom,camera_height,round(pointeroriginy+camera_bottom))):
        g.assign(sample,"mouse "+axis,startvalue+1)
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
            g.trigger(add,1817,{80:g.item("mouse "+axis),77:step})
    g.spawn(sample,sample,1/60)

    for code,action in ((69,"input/click"),(70,"game/release"),(71,"game/restart request"),(73,"hud/pause request")):
        key = "cursor/key "+str(code)
        g.object(3604,0,1410+(code-69)*30,{430:code,525:2,51:g.group(key),155:1})
        g.compare(key,"cursor/keys",1,action)

    for slot in range(2):
        stamp = f"save/write {slot}"
        park = f"save/park {slot}"
        point = g.group(f"save/checkpoint {slot}")
        home = g.group(f"cursor/checkpoint shelf {slot}")
        g.object(2016,600+30*slot,15,{57:home,155:1})
        for node,fields in ((stamp,{138:1}),(park,{71:home})):
            for kind,props in g.pending[node]:
                if kind==901 and props.get(51)==point:
                    props.pop(28,None)
                    props.pop(29,None)
                    props.update({100:1,**fields})
