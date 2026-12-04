def frame(g,cx,cy,width,height):
    anchor = g.group("camera/frame center")
    g.object(2016,cx,cy,{57:anchor,155:1,371:1,506:1})
    lock = {71:anchor,155:1,212:1,10:0}
    g.object(2899,0,450,{532:1})
    g.object(1914,0,465,lock)
    g.trigger("boot/start",1914,lock)
    black = g.tint("000000")
    margin = 1600
    matte = "camera/matte"
    groups = (g.group(matte),)
    shelf = 36000
    g.rect(cx+shelf,cy,.1,.1,g.tint("000000",0),groups)
    g.object(3662,0,480,{51:groups[0],155:1})
    for sign in (-1,1):
        g.rect(cx+shelf+sign*(width+margin)/2,cy,margin,height+2*margin,black,groups,11,32000,unit=40)
        g.rect(cx+shelf,cy+sign*(height+margin)/2,width,margin,black,groups,11,32000,unit=40)
    g.move("boot/start",matte,-shelf,0)
    fit(g,cx,cy,width,anchor)


#//////////////////////////////////////////////////////////////////////#


def fit(g,cx,cy,width,guide):
    left = g.group("camera/left edge")
    right = g.group("camera/right edge")
    for group,side in ((left,3),(right,4)):
        g.object(3613,0,520+side*30,{51:group,71:guide,385:side,386:7,155:1})
    sensor = 1
    g.object(1816,cx,cy,{57:right,80:sensor,94:1,128:.01,129:1,155:1})
    widths = [*range(480,561,8),width]
    decide = "camera/measure change"
    for i,logical in enumerate(widths):
        start = logical-.5 if i else 0
        end = widths[i+1]-.5 if i+1<len(widths) else 4096
        center = (start+end)/2
        block = 2+i
        g.object(1816,cx+center-480,cy,{57:left,80:block,128:(end-start)/30,129:1,155:1})
        node = f"camera/fit {logical}"
        g.object(1815,0,690+i*30,{51:g.group(node),80:sensor,95:block,56:1,155:1})
        scale = logical/width
        g.trigger(node,1913,{371:scale,10:0})
        g.assign(node,"camera/zoom width",logical)
        if i+1==len(widths):
            g.compare(decide,"camera/logical width",logical-2,node,1)
        else:
            check = decide
            if i:
                check = f"camera/at least {logical}"
                g.compare(decide,"camera/logical width",logical-2,check,1)
            g.compare(check,"camera/logical width",widths[i+1]-1,node,2)

    def edit(node,out,a,op=1,b=None,factor=1,absolute=False,divide=False):
        g.trigger(node,3619,{80:g.item(a),476:1,95:g.item(b) if b else 0,477:int(b is not None),
                             51:g.item(out),478:1,480:0,481:op,482:4 if divide else 3,
                             479:factor,578:int(absolute),485:1})

    g.text(f"inf_inp:2 mouseX {g.item('camera/screen x')}",700,1465)
    g.object(3641,0,510,{80:g.item("camera/screen x"),491:1})
    g.assign("boot/start","camera/center x",round(cx))
    sample = "camera/sample viewport"
    g.spawn("boot/start",sample,.4)
    g.spawn(sample,sample,.25)
    read = "camera/read viewport"
    g.compare(sample,"cursor/physical x",0,read,1)
    g.compare(sample,"cursor/physical x",0,read,2)
    edit(read,"camera/from center","cursor/physical x",2,"camera/center x")
    edit(read,"camera/on screen","camera/from center",3,"camera/zoom width")
    edit(read,"camera/on screen","camera/on screen",factor=width,divide=True)
    edit(read,"camera/logical width","camera/screen x",2,"camera/on screen",2)
    edit(read,"camera/width difference","camera/logical width",2,"camera/last width",absolute=True)
    g.compare(read,"camera/width difference",3,decide,1)
    edit(decide,"camera/last width","camera/logical width")
