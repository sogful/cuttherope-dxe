from .fontatlas import glyphs
from .menutext import meshmetrics


def build(demo,scene,right,y,park):
    g = demo.g
    size = 11.5
    font = glyphs() if demo.font6 else {}
    scale = size/28

    def width(text,code=None):
        if all(char in font for char in text):
            return sum(font[c]["xadvance"] for c in text)*scale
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
            if demo.font6 and all(char in font for char in pattern%0):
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
