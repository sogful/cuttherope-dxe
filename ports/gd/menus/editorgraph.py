import math


categories = {
    "ropes": ("rope","rope solve","rope opening","cut","hook art"),
    "physics": ("game","contact","movement","draw x","draw y"),
    "rooms": ("level data","tutorial","trail","animation","hud"),
    "menus": ("home","box","levels","settings","language","about","quit","reset","pause","rainbow"),
    "results": ("results",),
    "transitions": ("switch","doors","loading","transition","shadow","splash","intro"),
    "captions": ("captions","caption positions","caption shelf","locale"),
    "system": ("boot","input","camera","viewport","shelf","audio","music"),
}
titles = {"rope":"rope movement","cut":"cut detection","rope solve":"rope constraints","draw x":"horizontal movement",
          "draw y":"vertical movement","level data":"room setup","about":"credits","game":"round simulation"}
columns = 16
rows = 7
pitch = 39
width = columns*pitch+28
rowpitch = 52
height = rows*rowpitch+49
perrow = 3
tiers = 11
scale = .455
base = 190
top = 5000


#//////////////////////////////////////////////////////////////////////#


def panels(nodes):
    panel = []
    taken = [0]*rows
    for name,events in nodes:
        caption = name.partition("/")[2] or name
        start = 0
        while start<len(events):
            count = min(columns*rows,len(events)-start)
            minimum = math.ceil((len(caption)+10)*3.9/pitch)
            w = min(columns,max(2,minimum,count))
            h = math.ceil(count/w)
            mask = (1<<w)-1
            place = next(((x,y) for y in range(rows-h+1) for x in range(columns-w+1)
                          if all(not occupied & (mask<<x) for occupied in taken[y:y+h])),None)
            if place is None:
                yield panel
                panel = []
                taken = [0]*rows
                continue
            x,y = place
            for iy in range(y,y+h):
                taken[iy] |= mask<<x
            panel.append((name,start,x,y,w,h,events[start:start+count]))
            start += count
    if panel:
        yield panel


def shelves(sections):
    lanes = [[] for i in range(tiers)]
    for key,nodes in sections.items():
        previous = None
        for panel in panels(nodes):
            if previous!=panel[0][0]:
                lane = min(lanes,key=len)
            lane.append((key,panel))
            previous = panel[-1][0]
    return lanes


def heading(key,panel):
    names = {part[0].partition("/")[2] for part in panel}
    if key=="level data" and len(names)==1:
        action,room = next(iter(names)).split(" ",1)
        return f"Room {room} "+("setup" if action=="load" else "cleanup")
    actions = {name.partition(" ")[0] for name in names}
    names = {"rope":{"material":"Rope shading","lift":"Rope lift","lower":"Rope drop","limit":"Rope slack"},
             "cut":{"tap":"Tap to cut","swipe":"Swipe to cut"},
             "levels":{"show":"Earned stars","hide":"Empty stars"},
             "results":{"flight":"Star flight","mark":"Awarded stars","score":"Score display","record":"Best scores",
                        "rewind":"Score reset","confetti":"Confetti","unlock":"Unlock next room"}}
    if len(actions)==1:
        title = names.get(key,{}).get(next(iter(actions)))
        if title:
            return title
    return titles.get(key,key).capitalize()


def blocked(objects,low,high):
    spans = set()
    for obj in objects:
        scale = abs(obj.get(32,1))
        sx = abs(obj.get(128,scale))
        sy = abs(obj.get(129,scale))
        side = 32
        if obj[1] == 914:
            side = max(side,len(obj[31])*12)
        radius = side*math.hypot(sx,sy)
        if obj[3]+radius >= low and obj[3]-radius <= high:
            spans.add((math.floor(obj[2]-radius)-40,math.ceil(obj[2]+radius)+40))
    merged = []
    for left,right in sorted(spans):
        if merged and left<=merged[-1][1]:
            merged[-1][1] = max(right,merged[-1][1])
        else:
            merged.append([left,right])
    return merged


def freeleft(x,length,spans):
    for left,right in spans:
        if x+length<left:
            break
        if x<=right:
            x = math.ceil((right+16)/30)*30
    return x


def draw(g,section):
    lookup = {key:group for group,keys in categories.items() for key in keys}
    sections = {}
    for name,events in g.pending.items():
        if events:
            key = section(name)
            sections.setdefault(lookup.get(key,"system"),{}).setdefault(key,[]).append((name,events))
    white = g.tint("ffffff")
    from .shelf import parkintro
    parkintro(g)
    spans = [(a/scale,b/scale) for a,b in blocked(g.objects,(base-30)*scale,(top+30)*scale)]
    indexwidth = 330
    index = freeleft(450,indexwidth+24,spans)
    cursor = index+indexwidth+36
    plans = []
    for rank,title in enumerate(categories):
        lanes = shelves(sections.get(title,{}))
        length = max(map(len,lanes))
        count = math.ceil(length/perrow)
        for number in range(count):
            page = [(row,col,part) for row,lane in enumerate(lanes)
                    for col,part in enumerate(lane[number*perrow:(number+1)*perrow])]
            extent = 44+min(perrow,length-number*perrow)*(width+26)
            left = freeleft(cursor,extent,spans)
            plans.append((35+rank,title,number+1,count,left,extent,page))
            cursor = left+extent+24

    def rule(x,y,length,vertical=False,thickness=2.4):
        pieces = max(1,math.ceil(length/420))
        step = length/pieces
        for i in range(pieces):
            offset = (i+.5)*step
            w,h = (thickness,step+.4) if vertical else (step+.4,thickness)
            g.object(495,(x+(0 if vertical else offset))*scale,(y+(offset if vertical else 0))*scale,
                     {21:white,22:white,24:3,20:editor,64:1,67:1,96:1,121:1,128:w*scale/40,129:h*scale/40,134:1})

    def label(text,x,y,size,groups=()):
        g.text(text,x*scale,y*scale,size*scale,white,groups)
        g.objects[-1][20] = editor

    editor = 0
    tag = (g.group("editor/directions"),)
    for x,y in ((235,195),(1200,1160)):
        for text,dy,size in ((f"Trigger index  >  X {int(index*scale)}",0,.42),("Select All layers",-24,.32)):
            label(text,x/scale,(y+dy)/scale,size/scale,tag)
            g.objects[-1][135] = 1

    firsts = [(layer,title,left) for layer,title,n,count,left,extent,page in plans if n==1]
    indexbase = 125
    indexheight = (len(firsts)+2)*34
    for y in (indexbase,indexbase+indexheight):
        rule(index,y,indexwidth)
    for x in (index,index+indexwidth):
        rule(x,indexbase,indexheight,True)
    label("Trigger index",index+indexwidth/2,indexbase+indexheight-22,.62)
    for i,(layer,title,left) in enumerate(firsts):
        label(f"{title.title()}   L{layer}   X {int(left*scale)}",index+indexwidth/2,indexbase+indexheight-64-i*34,.44)

    lastx = {}
    for editor,title,num,count,left,extent,page in plans:
        physics = title in ("ropes","physics")
        spacing = 3 if physics else 1
        pagehead = f"{title.title()}   {num}/{count}" if count>1 else title.title()
        rule(left,base,top-base,True,5)
        rule(left+extent-9,base,top-base,True,5)
        label(pagehead,left+extent/2,top-20,.85)
        label(pagehead,left+extent/2,base-23,.58)
        for row,col,(key,panel) in page:
            x = left+21+col*(width+26)
            y = top-55-row*(height+20)
            for line in (y,y-height):
                rule(x,line,width)
            for line in (x,x+width):
                rule(line,y-height,height,True)
            label(heading(key,panel),x+width/2,y-16,.47)
            rule(x,y-30,width)
            for node,start,ix,iy,span,depth,events in panel:
                xx = x+28+ix*pitch
                yy = y-71-iy*rowpitch
                text = f"{g.group(node)}  {node.partition('/')[2] or node}"
                if start:
                    text += f"  +{start}"
                size = min(.25,(pitch*span-3)/(len(text)*15))
                label(text,xx+(span-1)*pitch/2,yy+22,size)
                for i,(kind,data) in enumerate(events):
                    across,down = divmod(i,depth)
                    tx = xx+across*pitch+spacing*down
                    column = math.floor(tx*scale) if physics else tx*scale
                    if node in lastx and column<=lastx[node]:
                        raise ValueError(f"overlapping trigger columns in {node}")
                    lastx[node] = column
                    g.object(kind,tx*scale,(yy-down*rowpitch)*scale,
                             {20:editor,32:scale,57:g.group(node),62:1,87:1,**data})
