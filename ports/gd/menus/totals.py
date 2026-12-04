from .fontatlas import covered, nativeadvance
from .menutext import meshmetrics


def build(demo,scene,right,y,park):
    g = demo.g
    size = 11.5
    scale = size/28

    def width(text,code=None):
        if demo.font6 and covered(text):
            return nativeadvance(text)*scale
        return meshmetrics(text,size,120,code,True)[0]

    refresh = f"{scene}/refresh number"
    select = f"{scene}/select number"
    dispatch = f"{scene}/select total"
    shown = f"{scene} total shown"
    prefix = f"art/{scene} total prefix"
    native = []
    traced = []
    if scene=="box":
        for code in demo.locales:
            pattern = demo.translations[code]["total"]
            if demo.font6 and covered(pattern%0):
                native.append(code)
            else:
                traced.append(code)
                word = pattern.replace("%d","").strip()
                gap = 3 if " %d" in pattern else 1
                demo.label(scene,word,right-gap-width(word,code)/2,y,size,120,extra=(prefix,),codes=(code,),literal=True)
    g.spawn(refresh,select,.02)
    g.compare(select,shown,0,dispatch)
    for value in range(76):
        number = str(value) if scene=="box" else f"{value}/75"
        advance = width(number)
        art = f"art/{scene} total {value}"
        hide = f"{scene}/hide total {value}"
        show = f"{scene}/show total {value}"
        for code in native:
            text = demo.translations[code]["total"]%value
            demo.label(scene,"total",right-width(text,code)/2,y+park,size,120,extra=(art,),formatvalue=value,codes=(code,))
        if scene=="levels":
            demo.label(scene,number,right-advance/2,y+park,size,80,False,(art,))
        elif traced:
            demo.label(scene,number,right-advance/2,y+park,size,80,extra=(art,),codes=traced,literal=True)
            g.move(show,prefix,-advance,0)
            g.move(hide,prefix,advance,0)
        g.toggle("boot/start",art,False)
        g.compare(refresh,shown,value+1,hide)
        g.move(hide,art,0,park)
        g.toggle(hide,art,False)
        g.assign(hide,shown,0)
        g.compare(dispatch,"total stars",value,show)
        g.move(show,art,0,-park)
        g.toggle(show,art,True)
        g.assign(show,shown,value+1)


#//////////////////////////////////////////////////////////////////////#


def pausescore(builder,right,y):
    from .fontatlas import emheight,layout

    demo,g = builder.demo,builder.g
    refresh = "pause/refresh number"
    prefix = "art/pause best caption"
    cell = 7
    for code in demo.locales:
        text = demo.translations[code]["bestscore"].rstrip(":")+":"
        if demo.font6 and covered(text):
            _,(left,_,end,_) = layout(text)
            width = min(80,(end-left)*10/emheight)
        else:
            width = meshmetrics(text,10,80,code,False)[0]
        demo.label("pause",text,right-cell-2-width/2,y,10,80,extra=(prefix,),
                   codes=(code,),literal=True,color="000000")
    for index in range(1,26):
        read = f"pause/read score {index}"
        g.compare(refresh,"level",index,read)
        builder.calc(read,"pause best",f"results/best score {index}")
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
        if place:
            left = f"pause/extend caption {place}"
            undo = f"pause/restore caption {place}"
            g.compare(draw,left,1,undo)
            g.move(undo,prefix,cell,0)
            g.assign(undo,left,0)
            g.compare(draw,"pause remaining",0,digits,1)
            g.compare(digits,"pause remaining",0,left,1)
            g.move(left,prefix,-cell,0)
            g.assign(left,left,1)
        for n in range(10):
            group = f"art/pause digit {place}.{n}"
            demo.label("pause",str(n),right-(place+.5)*cell,y,11.5,cell,False,(group,),color="000000")
            g.toggle("boot/start",group,False)
            g.compare(digits if place else draw,"pause digit",n,group)