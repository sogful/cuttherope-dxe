def parkroundsprites(demo):
    graph = demo.g
    scene = demo.viewgroup("rainbow")
    slots = {}
    for row in graph.objects:
        linked = row.get(108)
        if linked is None or str(row.get(57, "")).split(".", 1)[0] != str(scene):
            continue
        if linked not in slots:
            index = len(slots)
            dx = 1200 + 850 * (index % 12)
            dy = 4500 + 650 * (index // 12)
            slots[linked] = dx, dy
            for event, direction in (("shelf/assemble", -1), ("shelf/return", 1)):
                graph.trigger(event, 901, {51:linked, 28:direction*dx, 29:direction*dy, 10:0})
        dx, dy = slots[linked]
        row[2] += dx
        row[3] += dy
        row[57] = f"{row[57]}.{linked}"

    for node, (source, target) in graph.routes.items():
        playing = ("rainbow", "pause")
        if target == "rainbow" and source not in playing:
            graph.spawn(node, "shelf/assemble")
        elif source in playing and target not in playing:
            graph.spawn(node, "shelf/return")


#//////////////////////////////////////////////////////////////////////#


def parkcaptions(demo):
    if len(demo.locales) > 1:
        parktranslations(demo)
    graph = demo.g
    scenes = {demo.viewgroup(name) for name in demo.park}
    dense = {demo.viewgroup(name) for name in ("results","quit")}
    counts = {}
    banks = {}
    shifts = {}
    for row in graph.objects:
        if 57 not in row:
            continue
        groups = str(row[57])
        scene = int(groups.split(".",1)[0])
        caption = row[1] in (693,914) and 43 not in row
        if scene not in scenes or not (caption or scene in dense):
            continue
        cell = int(row[2]//500),int(row[3]//500)
        count = counts.get(cell,0)
        counts[cell] = count+1
        key = *cell,count//150
        if key not in banks:
            index = len(banks)
            dx = 44000+600*(index%35)-500*cell[0]
            dy = 14000+600*(index//35)-500*cell[1]
            membership = []
            for axis,offset in ((28,dx),(29,dy)):
                if not offset:
                    continue
                shift = axis,offset
                if shift not in shifts:
                    group = graph.group(f"caption positions/{axis} {offset}")
                    graph.trigger("boot/start",901,{51:group,axis:-offset,10:0})
                    shifts[shift] = group
                membership.append(str(shifts[shift]))
            banks[key] = dx,dy,".".join(membership)
        dx,dy,extra = banks[key]
        row[2] += dx
        row[3] += dy
        if extra:
            row[57] = groups+"."+extra


#//////////////////////////////////////////////////////////////////////#


def parktranslations(demo):
    graph = demo.g
    scenes = {demo.viewgroup(name):name for name in demo.hitboxes}
    languages = {graph.groups["locale/"+code]:code for code in demo.locales}
    chapters = {graph.groups[name]:n for n in range(1,26)
                if (name := f"tutorial/level {n}") in graph.groups}
    banks = {}
    memberships = {}
    pages = {}
    for row in graph.objects:
        if row[1] not in (693,914) or 43 in row or 57 not in row:
            continue
        groups = str(row[57])
        if groups not in memberships:
            ids = tuple(map(int,groups.split(".")))
            scene = scenes.get(ids[0])
            if scene is None:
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
        graph.spawn(node,event)
    for num in chapters.values():
        page = f"tutorial {num}"
        if page in pages:
            graph.spawn(f"level data/load {num}","captions/show "+page)
            graph.compare("shelf/return","game/layout",num,"captions/hide "+page)
    for (page,code),(group,dx,dy) in banks.items():
        for action,sign in (("show",-1),("hide",1)):
            node = f"captions/{action} {page}"
            if code is not None:
                selected = node+" "+code
                graph.compare(node,"language",demo.locales.index(code),selected)
                node = selected
            graph.trigger(node,901,{51:group,28:sign*dx,29:sign*dy,10:0})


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
                    selected = event+" "+demo.locales[i]
                    g.compare(event,"language",i,selected)
                    g.trigger(selected,kind,{**fields,51:bank})
            g.spawn(node,operations[key])
