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
    shelf = 3600
    shelfy = cy-2700
    g.rect(cx+shelf,shelfy,.1,.1,g.tint("000000",0),groups)
    g.object(3662,0,480,{51:groups[0],155:1})
    for sign in (-1,1):
        g.rect(cx+shelf+sign*(width+margin)/2,shelfy,margin,height+2*margin,black,groups,11,32000,unit=40)
        g.rect(cx+shelf,shelfy+sign*(height+margin)/2,width,margin,black,groups,11,32000,unit=40)
    g.move("boot/start",matte,-shelf,cy-shelfy)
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

    logical = g.item("camera/logical width")
    last = g.item("camera/last width")
    diff = g.item("camera/width difference")
    sample = "camera/sample viewport"
    g.spawn("boot/start",sample,.4)
    g.spawn(sample,sample,.25)
    g.trigger(sample,3619,{80:g.item("cursor/screen extent x"),476:1,51:logical,478:1,482:3,479:1})
    g.trigger(sample,3619,{80:logical,476:1,95:last,477:1,51:diff,478:1,481:2,482:3,479:1,578:1})
    g.compare(sample,"camera/width difference",3,decide,1)
    g.trigger(decide,3619,{80:logical,476:1,51:last,478:1,482:3,479:1})
