from collections import defaultdict

from .prototype import states
from .shelf import bounds


def brushorders(g):
    import math
    import numpy as np

    images = defaultdict(list)
    for row in g.objects:
        if row.get(20)==states["rainbow"] and row.get(24,0)<=-8 and 108 in row:
            images[row[108]].append(row)
    for rows in images.values():
        x,y,right,top = bounds(rows)
        depth = np.zeros((math.ceil(top-y)+3,math.ceil(right-x)+3),dtype=np.int32)
        for row in sorted(rows,key=lambda r:r.get(25,0)):
            left,bottom,right,top = bounds((row,))
            region = depth[math.floor(bottom-y):math.ceil(top-y)+2,
                           math.floor(left-x):math.ceil(right-x)+2]
            row[25] = int(region.max())+1
            region.fill(row[25])


#//////////////////////////////////////////////////////////////////////#


def beneathplayer(g):
    brushorders(g)
    backdrop = g.group("art/backdrop")
    ribbons = g.group("art/ribbons")
    logo = g.group("art/logo")
    navigation = g.group("art/navigation")
    flaps = g.group("art/covers")
    cover = {str(g.group(name)) for name in ("camera/matte","art/intro curtain")}
    intro = {g.group(name) for name in ("art/intro screen","art/intro ink","art/intro white fade")}
    strip = str(g.group("pack/strip"))
    margins = str(g.group("pack/margins"))
    pages = {states[s] for s in ("box","levels","language","about","pause","results","reset")}
    underpopup = {states["home"],states["settings"]}
    orders = defaultdict(set)
    batches = {}
    for row in g.objects:
        if 24 not in row:
            continue
        source = row[24]
        members = str(row.get(57,""))
        if members in cover:
            continue
        primary = int(members.split(".",1)[0]) if members else 0
        scene = row.get(20)
        band = 1
        if primary in intro:
            target = 3
        elif scene==states["box"] and margins in members.split("."):
            target,band = 1,3
        elif scene==states["box"] and strip in members.split(".") and source==7 and 108 not in row:
            target = 3
        elif scene==states["box"] and (strip in members.split(".") or source==3):
            target,band = 1,1
        elif primary==navigation:
            target,band = 1,4
        elif primary==flaps:
            target = -3
            band = 2
        elif scene==states["rainbow"]:
            target = -7 if source<=-8 else -5 if source<=0 else -3
            band = 0
        elif primary==backdrop:
            target = -5
        elif primary==ribbons:
            target = -3
        elif source<3:
            target = source
        elif scene in underpopup or primary==logo:
            target = -1 if source<=5 else 1
        elif scene in pages:
            target = 1 if source<=6 else 3
        elif scene==states["quit"]:
            target = 1 if source<=9 else 3
            band = 5
        else:
            target = 3
        pair = (band,source,row.get(25,0))
        orders[target].add(pair)
        batches.setdefault((target,pair),[]).append(row)
    for target,pairs in orders.items():
        if len(pairs)>60000:
            raise ValueError("too many distinct draw orders below the player")
        for order,pair in enumerate(sorted(pairs),-(len(pairs)//2)):
            if order>=0:
                order += 1
            for row in batches[target,pair]:
                row[24],row[25] = target,order
