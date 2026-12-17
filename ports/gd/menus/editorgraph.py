import gzip
import json
import math
from pathlib import Path
from collections import defaultdict
from dataclasses import dataclass

from . import editoroutline
from .shelf import bounds, parkintro


sections = {
    "controls": (42, ("input", "camera")),
    "system": (42, ("boot", "save", "viewport")),
    "ropes": (35, ("rope", "rope solve", "rope opening", "cut", "hook art")),
    "physics": (36, ("game", "contact", "movement", "draw x", "draw y")),
    "rooms": (37, ("level data", "hud")),
    "menus": (38, ("home", "box", "levels", "settings", "language", "about", "quit", "reset", "pause", "rainbow")),
    "results": (39, ("results",)),
    "effects": (37, ("tutorial", "trail", "animation", "pickups")),
    "transitions": (40, ("switch", "doors", "loading", "transition", "shadow", "splash", "intro")),
    "captions": (41, ("captions", "caption positions", "caption shelf", "caption scene", "locale")),
    "audio": (42, ("audio", "music", "shelf")),
}
titles = {
    "boot": "startup", "about": "credits", "game": "round simulation", "draw x": "horizontal movement",
    "draw y": "vertical movement", "cut": "cut detection", "rope": "rope movement", "rope solve": "rope constraints",
    "rainbow": "round navigation", "viewport": "camera transitions", "switch": "scene changes",
    "audio": "sound effects", "captions": "translated labels", "results": "results navigation",
}
unit = 20
rowpitch = 21
nodesize = .32
trigger_scale = .455


#//////////////////////////////////////////////////////////////////////#


@dataclass
class tile:
    width: float
    height: float
    contents: object


def pack(items, limit, gap, vertical=False):
    lanes = []
    placed = []
    extent = 0
    for item in sorted(items, key=lambda item: item.width if vertical else item.height, reverse=True):
        length, depth = (item.height, item.width) if vertical else (item.width, item.height)
        lane = next((line for line in lanes if line[1]+length <= limit), None)
        if lane is None:
            lane = [extent, 0]
            lanes.append(lane)
            extent += depth+gap
        x, y = (lane[0], lane[1]) if vertical else (lane[1], lane[0])
        placed.append((x, y, item))
        lane[1] += length+gap
    return placed


def dimensions(placed):
    return max(x+item.width for x,y,item in placed), max(y+item.height for x,y,item in placed)


def textwidth(text, size):
    return len(text)*16*size+12


def panelname(key, node):
    words = node.partition("/")[2].split()
    action = words[0] if words else ""
    if key=="markers" and action=="room":
        return "room "+words[1]+" marker positions"
    if key=="level data" and len(words)==2:
        return "room "+words[1]
    if key=="rope opening" and action=="room":
        return "opening swing "+words[1].partition(".")[0]
    if key=="rope" and action in ("material","lift","lower","limit"):
        return {"material":"rope shading","lift":"rope lift","lower":"rope drop","limit":"rope slack"}[action]
    if key=="cut" and action in ("tap","swipe"):
        return action+" to cut"
    if key=="tutorial" and action in ("hide","show","hand","rewind"):
        return "tutorial "+action
    if key=="results" and action in ("mark","flight","score","unpaid","record","rewind","minutes","seconds","unlock","confetti"):
        return {"mark":"awarded stars","flight":"star flight","score":"score display","unpaid":"pending points",
                "record":"best scores","rewind":"score reset","minutes":"minute counter","seconds":"second counter",
                "unlock":"unlock next room","confetti":"confetti"}[action]
    if key=="trail" and action=="stroke":
        return "cursor stroke "+words[1]
    if key=="levels" and action in ("show","hide"):
        return {"show":"earned stars","hide":"empty stars"}[action]
    return titles.get(key,key)


def nodebox(g, name, events):
    label = f"{g.group(name)}  {name.partition('/')[2] or name}".lower().replace("_"," ")
    depth = min(12, math.ceil(math.sqrt(len(events))))
    across = math.ceil(len(events)/depth)
    width = max(textwidth(label,nodesize), 22+(across-1)*unit+(depth-1)*1.1)
    return tile(width, 33+(depth-1)*rowpitch, (name,label,events,depth))


def panelbox(title, nodes, narrow):
    area = sum(node.width*node.height for node in nodes)
    target = 154 if narrow else max(240,min(1350,math.sqrt(area)*1.18))
    layout = pack(nodes,target,9)
    width,height = dimensions(layout)
    while not narrow and height>2010:
        target *= 1.25
        layout = pack(nodes,target,9)
        width,height = dimensions(layout)
    return tile(max(textwidth(title,.65),width+16),height+45,(title,layout))


def categorybox(title, panels):
    area = sum(p.width*p.height for p in panels)
    target = max(340,math.sqrt(area))
    layout = pack(panels,target,12,vertical=True)
    while dimensions(layout)[0]>max(3600,1.5*math.sqrt(area)) and target<sum(p.height+12 for p in panels):
        target *= 1.5
        layout = pack(panels,target,12,vertical=True)
    width,height = dimensions(layout)
    return tile(width+22,height+55,(title,layout))


#//////////////////////////////////////////////////////////////////////#


scripts = {
    "controls":"GameScene.Input.cs", "system":"GameScene.Initialize.cs", "ropes":"Bungee.cs",
    "physics":"GameScene.GameLogic.cs", "rooms":"GameScene.LoadObjects.cs", "menus":"MenuController.cs",
    "results":"GameScene.PostEatSleep.cs", "effects":"GameScene.Draw.cs",
    "transitions":"GameScene.Show.cs", "captions":"GameScene.LoadMetadata.cs", "audio":"CTRSoundMgr.cs",
}
corekeys = {"boot","cursor","touch","input","camera","intro","splash","save"}
ropekeys = {"chain","strand","hook","sling","rope","cut"}


def scriptname(title,panel):
    name = panel.lower()
    for prefix,filename in (
        ("star","Star.cs"), ("bubble","Bubble.cs"), ("pump","Pump.cs"), ("spike","Spikes.cs"),
        ("hat","Sock.cs"), ("sock","Sock.cs"), ("rope","Bungee.cs"), ("hook","Grab.cs"),
        ("cut","GameScene.Input.cs"), ("cursor","GameScene.Input.cs"), ("level data","GameScene.LoadObjects.cs"),
        ("camera","GameScene.Show.cs"), ("startup","GameScene.Initialize.cs"),
    ):
        if name==prefix or name.startswith(prefix+" "):
            return filename.lower()
    return scripts[title].lower()


def plan(g,section):
    lookup = {key:title for title,(_,keys) in sections.items() for key in keys}
    sounds = set(json.loads(Path(__file__).with_name("sounds.json").read_bytes()))
    buckets = defaultdict(lambda: defaultdict(list))
    readers = defaultdict(list)
    for name,events in g.pending.items():
        if not events:
            continue
        if name.startswith("markers/room "):
            _,room,slot,_ = name.split()
            readers[room,slot].extend(events)
            continue
        key = section(name)
        title = lookup.get(key,"system")
        if key in corekeys or key.startswith("cursor"):
            title = "controls"
        elif key.split(" ")[0] in ropekeys:
            title = "ropes"
        elif key=="markers":
            title = "rooms"
        elif key=="shelf":
            title = "captions"
        panel = panelname(key,name)
        if key=="music" and not name.startswith(("music/play intro","music/play menu","music/play round")):
            title,panel = "system","music playback"
        elif key=="music":
            if "menu" in name:
                panel = "menu_music"
            elif "intro" in name:
                panel = "custom splash"
            else:
                panel = "game_music"
        if title=="audio" and name.startswith("audio/"):
            clip = name.partition("/")[2].split()[0]
            if clip in sounds:
                panel = clip
            else:
                title,panel = "system","sound playback"
        buckets[title][panel].append(nodebox(g,name,events))
    for (room,slot),events in readers.items():
        depth = math.ceil(len(events)/2)
        caption = slot+" coordinates"
        width = max(textwidth(caption,nodesize),22+unit+(depth-1)*1.1)
        panel = "room "+room+" marker positions"
        buckets["rooms"][panel].append(tile(width,33+(depth-1)*rowpitch,(None,caption,events,depth)))
    cards = {}
    for title,panels in buckets.items():
        folders = []
        for label,nodes in panels.items():
            caption = label if title=="audio" else scriptname(title,label)+" / "+label
            folders.append(panelbox(caption,nodes,False))
        cards[title] = categorybox(title,folders)
    controls = cards.pop("controls",None)
    audio = cards.pop("audio",None)
    return cards,controls,audio


#//////////////////////////////////////////////////////////////////////#


def draw(g, section):
    parkintro(g)
    artleft,_,artright,_ = bounds(g.objects)
    tag = g.group("editor/directions")
    g.toggle("boot/start","editor/directions",False)
    from . import roommarkers
    cards,controls,audio = plan(g,section)
    positions = []
    floor = 60
    left = math.ceil(artright/30)*30+60
    if audio:
        positions.append((left,floor+audio.height,audio))
        left += audio.width+45
    right = roommarkers.draw(g,left,floor,tag)
    if cards:
        height = max(4200,math.sqrt(sum(c.width*c.height for c in cards.values())))
        layout = pack(cards.values(),height,36,vertical=True)
        top = floor+dimensions(layout)[1]
        positions.extend((right+90+x,top-y,card) for x,y,card in layout)
    indexright = min(-24,artleft-18)
    indexwidth = 300
    indexleft = indexright-indexwidth
    indexheight = 50+len(positions)*38+(38 if controls else 0)
    indextop = 180+indexheight
    if controls:
        positions.insert(0,(indexright-controls.width,indextop+controls.height+24,controls))

    white = g.tint("ffffff")
    divider = g.tint("ffffff",.5)
    layer = 0
    decorations = []

    def decorate():
        row = g.objects.pop()
        row[20] = layer
        decorations.append(row)

    def label(value,x,y,size):
        g.text(value,x,y,size,white,(tag,))
        decorate()

    def line(x,y,length,vertical=False,color=white):
        editoroutline.line(g,x,y,length,vertical,layer,tag,color)

    def frame(x,y,w,h):
        editoroutline.frame(g,x,y,w,h,layer,tag)

    roomleft,roomtop,_,_ = g.roommarkers[1]
    layer = roommarkers.markerlayer
    label("rooms / markers",roomleft+118,roomtop+69,.72)
    label("43 objects    44 properties",roomleft+118,roomtop+46,.42)
    layer = 0
    frame(indexleft,indextop,indexwidth,indexheight)
    label("trigger index",indexleft+indexwidth/2,indextop-16,.78)
    for i,(left,top,category) in enumerate(positions):
        title = category.contents[0]
        y = indextop-43-i*38
        label(f"{title}   layer {sections[title][0]}",indexleft+indexwidth/2,y,.51)
        label(f"x {round(left)}   y {round(top)}",indexleft+indexwidth/2,y-16,.38)

    for left,top,category in positions:
        title,panels = category.contents
        layer = sections[title][0]
        frame(left,top,category.width,category.height)
        label("gamemain / "+title,left+category.width/2,top-17,.92)
        for px,py,panel in panels:
            name,nodes = panel.contents
            x,y = left+11+px,top-40-py
            frame(x,y,panel.width,panel.height)
            label(name,x+panel.width/2,y-13,.65)
            line(x,y-26,panel.width,color=divider)
            for nx,ny,node in nodes:
                group,caption,events,depth = node.contents
                xx,yy = x+8+nx,y-34-ny
                if nx:
                    line(xx-5,yy-node.height+3,node.height,True,color=divider)
                label(caption,xx+node.width/2,yy-3,nodesize)
                for i,(kind,data) in enumerate(events):
                    col,row = divmod(i,depth)
                    membership = data[57] if group is None else g.group(group)
                    g.object(kind,xx+10+col*unit+row*1.1,yy-22-row*rowpitch,
                             {20:layer,32:trigger_scale,57:membership,62:1,87:1,**data})

    layer = 0
    text = "This space intentionally left blank"
    right = max(artright,*(x+c.width for x,y,c in positions))
    label(text,right+100+textwidth(text,1.8)/2,180,1.8)
    g.objects.extend(decorations)
    smile = Path(__file__).with_name("smile.json.gz")
    for kind,x,y,sx,sy,angle,warp,tilt,tint,z,order in json.loads(gzip.decompress(smile.read_bytes())):
        g.object(kind,x-150,y+135,{6:angle,21:255,22:255,24:z,25:order,41:1,42:1,43:tint,44:tint,
                                   57:tag,64:1,67:1,96:1,121:1,128:sx,129:sy,131:warp,132:tilt,372:1})
