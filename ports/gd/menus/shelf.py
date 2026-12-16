import math
from collections import Counter, defaultdict


class gallery:
    def __init__(self, left):
        self.left = left
        self.top = 2180
        self.bottom = 140

    def arrange(self, entries, grid=1, sprites=None):
        if not entries:
            return
        column = self.left
        upper = self.top
        width = 0
        measured = [(key,rows,bounds(rows)) for key,rows in entries.items()]
        if sprites is None:
            measured.sort(key=lambda entry:entry[2][0]-entry[2][2])
        else:
            measured.sort(key=lambda entry:(-math.ceil((entry[2][2]-entry[2][0])/48),sprites[entry[0]]))
        for key,rows,(x0,y0,x1,y1) in measured:
            gap = 60 if len(rows)>=500 else 20
            dx = math.ceil((column-x0)/grid)*grid
            dy = math.floor((upper-y1)/grid)*grid
            if y0+dy < self.bottom and upper != self.top:
                column += width
                upper = self.top
                width = 0
                dx = math.ceil((column-x0)/grid)*grid
                dy = math.floor((upper-y1)/grid)*grid
            if y0+dy<self.bottom:
                raise ValueError(f"editor artwork too tall: {key} {y1-y0}")
            upper = y0+dy-gap
            width = max(width,x1+dx-column+gap)
            yield key,rows,dx,dy
        self.left = math.ceil(column+width+90)


def bounds(rows):
    x0 = y0 = math.inf
    x1 = y1 = -math.inf
    for row in rows:
        kind = row[1]
        sx,sy = (abs(row.get(key,row.get(32,1))) for key in (128,129))
        extent = {495:19.2,497:25,693:15}.get(kind,20)
        w,h = extent*sx,extent*sy
        if kind==914:
            w = max(20,len(row[31])*12)*sx
        angle = math.radians(row.get(6,0))
        c,s = abs(math.cos(angle)),abs(math.sin(angle))
        w,h = w*c+h*s,w*s+h*c
        x0,y0 = min(x0,row[2]-w),min(y0,row[3]-h)
        x1,y1 = max(x1,row[2]+w),max(y1,row[3]+h)
    return x0,y0,x1,y1


#//////////////////////////////////////////////////////////////////////#


def parkroundsprites(demo):
    from .prototype import originx,originy

    g = demo.g
    art = demo.gallery = gallery(2000-originx)
    art.top -= originy
    art.bottom -= originy
    sprites = defaultdict(list)
    for row in g.objects:
        if 108 in row:
            sprites[row[108]].append(row)
    names = {}
    for name,group in g.groups.items():
        if group in sprites:
            sprite = name.split("/",2)[-1].rsplit("/",1)[0]
            family,_,index = sprite.partition("#")
            names[group] = family,int(index) if index.isdecimal() else -1
    for linked,rows,dx,dy in art.arrange(sprites,sprites=names):
        g.trigger("boot/start",901,{51:linked,28:-dx,29:-dy,10:0})
        for row in rows:
            row[2] += dx
            row[3] += dy
            row[57] = f"{row[57]}.{linked}"

    for node,(source,target) in g.routes.items():
        if source in ("rainbow","pause") and target not in ("rainbow","pause"):
            g.spawn(node,"shelf/return")


#//////////////////////////////////////////////////////////////////////#


def parkcaptions(demo):
    if len(demo.locales)>1:
        parktranslations(demo)
    g = demo.g
    scenes = {demo.viewgroup(name) for name in demo.park}
    strands = {str(group) for name,group in g.groups.items()
             if (name.startswith("game/rope") and name.removeprefix("game/rope").isdigit())
             or name.startswith("rope/pieces ")
             or (name.startswith("trail/stroke ") and name.removeprefix("trail/stroke ").isdigit())}
    weights = {}
    for name,group in g.groups.items():
        if name.startswith(("rope/pin ","rope/head weight ","rope/tail weight ")):
            direction = -1 if name.startswith("rope/tail") else 1
            weights[str(group)] = direction*int(name.rsplit(".",1)[1])/4
        elif name.startswith("trail/stroke ") and " offset " in name and name.count(" ")==3:
            weights[str(group)] = 1<<int(name.rsplit(" ",1)[1])
    offsets = {}
    lines = defaultdict(list)
    entries = defaultdict(list)
    translated = {id(row) for code,run in demo.captionruns for row in run}
    for row in g.objects:
        if 108 in row or 57 not in row or id(row) in translated:
            continue
        groups = str(row[57])
        rope = next((group for group in groups.split(".") if group in strands),None)
        if rope:
            for group in groups.split("."):
                if group in weights:
                    row[2] += weights[group]
                    offsets[group] = weights[group]
            lines[rope].append(row)
        elif int(groups.split(".",1)[0]) in scenes:
            key = int(groups.split(".",1)[0]),math.floor(row[2]/400),math.floor(row[3]/240)
            if row[1] in (693,914):
                key += (groups,)
            entries[key].append(row)
    for group,offset in offsets.items():
        g.trigger("boot/start",901,{51:int(group),28:-offset,29:0,10:0})
    for group,rows,dx,dy in demo.gallery.arrange(lines):
        g.trigger("boot/start",901,{51:int(group),28:-dx,29:-dy,10:0})
        for row in rows:
            row[2] += dx
            row[3] += dy
    def place():
        yield from demo.gallery.arrange(entries,grid=32)
        yield from languagerows(demo)

    placements = list(place())
    limits = {}
    for _,rows,dx,dy in placements:
        remaining = min(9-str(row[57]).count(".") for row in rows)
        shift = dx,dy
        limits[shift] = min(remaining,limits.get(shift,10))
    moves = shelfmoves(limits)
    groups = {}
    for _,rows,dx,dy in placements:
        ids = []
        for x,y in moves[dx,dy]:
            if (x,y) not in groups:
                name = f"caption positions/{x} {y}"
                groups[x,y] = str(g.group(name))
                g.move("boot/start",name,-x,-y)
            ids.append(groups[x,y])
        for row in rows:
            row[57] = ".".join([str(row[57]),*ids])
            row[2] += dx
            row[3] += dy
    from .prototype import originx
    g.galleryend = demo.gallery.left+originx


def shelfmoves(limits):
    def components(value):
        high,low = divmod(value,1024)
        split = tuple(n for n in (high*1024,low) if n)
        return (split,(value,)) if len(split)>1 else (split,)

    choices = {}
    frequency = Counter()
    for (dx,dy),limit in limits.items():
        options = {tuple((x,0) for x in xs)+tuple((0,y) for y in ys)
                   for xs in components(dx) for ys in components(dy)}
        if dx and dy:
            options.add(((dx,dy),))
        options = sorted(parts for parts in options if len(parts)<=limit)
        if not options:
            raise ValueError(f"no group slot for shelf move {dx}, {dy}")
        choices[dx,dy] = options
        frequency.update({part for parts in options for part in parts})

    used = set()
    result = {}
    for shift,options in sorted(choices.items(),key=lambda pair:len(pair[1])):
        parts = min(options,key=lambda parts:(sum(1/frequency[p] for p in parts if p not in used),len(parts)))
        used.update(parts)
        result[shift] = parts
    return result


def languagerows(demo):
    art = demo.gallery
    bylanguage = defaultdict(list)
    for code,rows in demo.captionruns:
        bylanguage[code].append((rows,bounds(rows)))
    right = art.left
    top = art.top
    for code in demo.locales:
        runs = bylanguage[code]
        if not runs:
            continue
        left = art.left
        tallest = max(box[3]-box[1] for rows,box in runs)
        for rows,(x0,y0,x1,y1) in runs:
            dx = math.ceil((left-x0)/32)*32
            dy = round((top-tallest/2-(y0+y1)/2)/32)*32
            yield code,rows,dx,dy
            left = x1+dx+16
        top -= tallest+60
        right = max(right,left)
    art.left = math.ceil(right+60)
    demo.captionruns.clear()


#//////////////////////////////////////////////////////////////////////#


def parktranslations(demo):
    graph = demo.g
    scenes = {demo.viewgroup(name):name for name in demo.hitboxes}
    languages = {graph.groups["locale/"+code]:code for code in demo.locales}
    chapters = {graph.groups[name]:n for n in range(1,101)
                if (name := f"tutorial/level {n}") in graph.groups}
    strip = graph.groups.get("pack/strip")
    banks = {}
    memberships = {}
    pages = {}
    for row in graph.objects:
        if row[1] not in (693,914) or 43 in row or 57 not in row or 108 in row:
            continue
        groups = str(row[57])
        if groups not in memberships:
            ids = tuple(map(int,groups.split(".")))
            scene = scenes.get(ids[0])
            if scene is None or not demo.park[scene] or strip in ids:
                memberships[groups] = None
                continue
            code = next((languages[i] for i in ids if i in languages),None)
            if scene=="quit" and code is not None:
                memberships[groups] = None
                continue
            chapter = next((chapters[i] for i in ids if i in chapters),0)
            page = f"tutorial {chapter}" if chapter else scene
            key = page,code
            if key not in banks:
                index = len(banks)
                group = "caption shelf/"+page+" "+(code or "common")
                dx = 1200+830*(index%28)
                sourcey = demo.park[scene]+(demo.langpark[code] if code and code!="en" else 0)
                dy = 19500+800*(index//28)-sourcey
                banks[key] = graph.group(group),dx,dy
                pages.setdefault(page,set()).add(code)
            group,dx,dy = banks[key]
            memberships[groups] = f"{groups}.{group}",dx,dy
        entry = memberships[groups]
        if entry:
            row[57],dx,dy = entry
            row[2] += dx
            row[3] += dy

    hooks = set()
    for node,triggers in graph.pending.items():
        for kind,fields in triggers:
            scene = scenes.get(fields.get(51))
            if kind!=901 or scene not in pages or fields.get(28)!=0:
                continue
            movement = fields.get(29)
            if abs(movement)==demo.park[scene]:
                action = "show" if movement<0 else "hide"
                hooks.add((node,f"captions/{action} {scene}"))
    for node,event in sorted(hooks):
        if node!="boot/start" or event!="captions/show home":
            graph.spawn(node,event)
    for num in chapters.values():
        page = f"tutorial {num}"
        if page in pages:
            graph.spawn(f"level data/load {num}","captions/show "+page)
            graph.compare("shelf/return","game/layout",num,"captions/hide "+page)
    gates = {}
    for code in demo.locales:
        gate = "captions/enabled "+code
        gates[code] = graph.group(gate)
        graph.toggle("boot/start",gate,code=="en")
        graph.toggle("language/show "+code,gate,True)
        graph.toggle("language/hide "+code,gate,False)
    for (page,code),(group,dx,dy) in banks.items():
        if page=="home":
            restore = "save/restore"
            if code is not None:
                restore = "captions/restore home "+code
                graph.compare("save/restore language","save/language",demo.locales.index(code),restore)
            graph.trigger(restore,901,{51:group,28:-dx,29:-dy,10:0})
        for action,sign in (("show",-1),("hide",1)):
            node = f"captions/{action} {page}"
            fields = {51:group,28:sign*dx,29:sign*dy,10:0}
            if code is not None:
                fields[57] = f"{graph.group(node)}.{gates[code]}"
            graph.trigger(node,901,fields)


#//////////////////////////////////////////////////////////////////////#


def localizescenes(demo):
    if len(demo.locales)<2:
        return
    g = demo.g
    scenes = {demo.viewgroup(scene):scene for scene in ("rainbow","results")}
    languages = {g.group("locale/"+code):(i,code) for i,code in enumerate(demo.locales)}
    banks = {scene:{} for scene in scenes}
    cached = {}
    for row in g.objects:
        membership = str(row.get(57,""))
        if membership not in cached:
            cached[membership] = None
            pieces = membership.split(".")
            scene = int(pieces[0]) if pieces[0] else 0
            if scene in scenes:
                ids = set(map(int,pieces[1:]))
                locale = next((value for key,value in languages.items() if key in ids),None)
                if locale is not None:
                    index,code = locale
                    bank = f"caption scene/{scenes[scene]} {code}"
                    banks[scene][index] = g.group(bank)
                    cached[membership] = ".".join([str(banks[scene][index]),*pieces[1:]])
        if replacement := cached[membership]:
            row[57] = replacement

    operations = {}
    for node,triggers in list(g.pending.items()):
        g.pending[node] = []
        for kind,fields in triggers:
            g.pending[node].append((kind,fields))
            scene = fields.get(51)
            if kind not in (901,1007,1049) or scene not in banks:
                continue
            if node=="boot/start":
                for bank in banks[scene].values():
                    g.trigger(node,kind,{**fields,51:bank})
                continue
            key = kind,tuple(sorted(fields.items()))
            if key not in operations:
                action = {901:"move",1007:"fade",1049:"toggle"}[kind]
                event = f"caption scene/{scenes[scene]} {action} {len(operations)+1}"
                operations[key] = event
                for i,bank in banks[scene].items():
                    enabled = g.group("captions/enabled "+demo.locales[i])
                    membership = f"{g.group(event)}.{enabled}"
                    g.trigger(event,kind,{**fields,51:bank,57:membership})
            g.spawn(node,operations[key])


#//////////////////////////////////////////////////////////////////////#


def parkintro(g):
    shelves = {str(v) for k,v in g.groups.items() if k.startswith("art/intro shelf ")}
    entries = defaultdict(list)
    reveal = {str(fields[51]):fields for event,actions in g.pending.items() if event.startswith("intro/")
              for kind,fields in actions if kind==901 and str(fields.get(51)) in shelves}
    for row in g.objects:
        last = str(row.get(57,"")).rsplit(".",1)[-1]
        if last in shelves:
            entries[last].append(row)
    intro = gallery(0)
    placements = list(intro.arrange(entries))
    for key,rows,dx,dy in placements:
        dx -= intro.left + 60
        for row in rows:
            row[2] += dx
            row[3] += dy
        reveal[key][28] -= dx
        reveal[key][29] -= dy
        g.trigger("save/rewind intro",901,{51:int(key),28:-reveal[key][28],29:-reveal[key][29],10:0})


#//////////////////////////////////////////////////////////////////////#


def gateboot(g,starter):
    target = starter[51]
    gate = g.group("boot/runtime")
    starter[51] = gate
    g.object(1811,starter[2]+30,starter[3],{57:gate,62:1,87:1,80:g.item("boot/runtime"),
             77:0,88:0,56:1,51:target})
    gateobject = g.objects.pop()
    index = next(i for i,row in enumerate(g.objects) if row is starter)
    g.objects.insert(index+1,gateobject)
