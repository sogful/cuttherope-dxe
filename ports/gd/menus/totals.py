from .fontatlas import covered, nativeadvance
from .menutext import meshmetrics


def build(demo,scene,right,y,park):
    from .gameplay import roundbuilder

    g = demo.g
    builder = roundbuilder(demo)
    value = "total stars" if scene=="box" else "pack/stars"
    refresh = scene+"/refresh number"
    paint = scene+"/paint total"
    g.spawn(refresh,paint,.045)
    size = 11.5
    step = nativeadvance("0")*size/28
    if scene=="levels":
        suffix = nativeadvance("/75")*size/28
        demo.label(scene,"/75",right-suffix/2,y,size,42,False)
        right -= suffix
    else:
        for digits in range(1,4):
            prefix = f"pack/prefix {digits}"
            for code in demo.locales:
                word = demo.translations[code]["total"].replace("%d","").strip()
                advance = (nativeadvance(word)*size/28 if covered(word)
                           else meshmetrics(word,size,120,code,True)[0])
                demo.label(scene,word,right-digits*step-advance/2-2,y,size,120,
                           extra=(prefix,),codes=(code,),literal=True)
        for digits in range(1,4):
            g.toggle(paint,f"pack/prefix {digits}",False)
        g.compare(paint,value,10,"pack/prefix 1",2)
        g.compare(paint,value,9,"pack/check tens",1)
        g.compare("pack/check tens",value,100,"pack/prefix 2",2)
        g.compare(paint,value,99,"pack/prefix 3",1)
    for place in range(3):
        group = f"{scene}/total column {place}"
        if place:
            g.toggle(paint,group,False)
            g.compare(paint,value,10**place-1,group,1)
        builder.calc(paint,"total quotient",value,factor=10**place,divide=True,rounding=2)
        builder.calc(paint,"total tens","total quotient",factor=10,divide=True,rounding=2)
        builder.calc(paint,"total tens","total tens",factor=10)
        builder.calc(paint,"total digit","total quotient",2,"total tens")
        for n in range(10):
            glyph = f"{group}.{n}"
            demo.label(scene,str(n),right-(place+.5)*step,y,size,18,False,(group,glyph))
            g.toggle(paint,glyph,False)
            g.compare(paint,"total digit",n,glyph)


#//////////////////////////////////////////////////////////////////////#


def pausescore(builder,right,y):
    from .fontatlas import emheight,layout

    demo,g = builder.demo,builder.g
    refresh = "pause/refresh number"
    prefix = "art/pause best caption"
    widths = [max(1,round(nativeadvance(str(n))*11.5/28)) for n in range(10)]
    columns = tuple(f"art/pause left of {i}" for i in range(4))
    for code in demo.locales:
        text = demo.translations[code]["bestscore"].rstrip(":")+":"
        if demo.font6 and covered(text):
            _,(left,_,end,_) = layout(text)
            width = min(80,(end-left)*10/emheight)
        else:
            width = meshmetrics(text,10,80,code,False)[0]
        demo.label("pause",text,right-2-width/2,y,10,80,extra=(prefix,*columns),
                   codes=(code,),literal=True,color="000000")
    builder.calc(refresh,"pause best","round/best score")
    draw = "pause/draw score"
    g.spawn(refresh,draw,.01)
    for place in range(4):
        digits = f"pause/score digit {place}"
        builder.calc(draw,"pause remaining","pause best",factor=10**place,divide=True,rounding=2)
        builder.calc(draw,"pause high","pause remaining",factor=10,divide=True,rounding=2)
        builder.calc(draw,"pause tens","pause high",factor=10)
        builder.calc(draw,"pause digit","pause remaining",2,"pause tens")
        for n in range(10):
            g.toggle(draw,f"art/pause digit {place}.{n}",False)
        last = f"pause/old width {place}"
        for width in sorted(set(widths)):
            undo = f"pause/unshift {place} by {width}"
            g.compare(draw,last,width,undo)
            g.move(undo,columns[place],width,0)
        g.assign(draw,last,0)
        if place:
            g.compare(draw,"pause remaining",0,digits,1)
        for n,width in enumerate(widths):
            group = f"art/pause digit {place}.{n}"
            demo.label("pause",str(n),right-width/2,y,11.5,12,False,(group,*columns[:place]),color="000000")
            g.toggle("boot/start",group,False)
            visible = digits if place else draw
            g.compare(visible,"pause digit",n,group)
            shift = f"pause/shift {place} by {width}"
            g.compare(visible,"pause digit",n,shift)
            if shift not in g.pending:
                g.move(shift,columns[place],-width,0)
                g.assign(shift,last,width)
