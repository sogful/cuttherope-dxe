import argparse
import colorsys
import json
import math
from pathlib import Path
import random

from .graph import export, graph
from .underpaint import underpaint


root = Path(__file__).resolve().parents[3]
defaultdata = root / ".claude/gd/textures/review/data"
screens = ("home","box","levels","settings","language","about","loading","rainbow","pause","results","reset","quit")
states = {name:i+1 for i,name in enumerate(screens)}
navigation_screens = {"box","levels","settings","language","about","reset"}
shared_art = {
    "backdrop": set(screens)-{"rainbow","pause","levels","results","loading"},
    "covers": {"levels","results","loading"},
    "binding": {"levels","results","loading"},
    "loading dim": {"loading","results"},
    "ribbons": {"home","quit"},
    "shadow": {"home","quit","box","levels","settings","language","reset","about"},
    "logo": {"home","quit","about"},
    "navigation": navigation_screens,
}
originx = 915.5
originy = 604
statepark = 1200
camera_width = 569
camera_height = 320
camera_bottom = 46
pointeroriginx = originx
pointeroriginy = originy+90
ink = "000000"
cream = "ffffff"


def locales():
    from .languages import languageoptions, menulabels
    from .menutext import textrows
    return languageoptions(),menulabels(),textrows


#//////////////////////////////////////////////////////////////////////#


class demo:
    def __init__(self,data,bootstrap=False,font6=True):
        self.g = graph()
        self.data = data
        catalog = json.loads((data/"index.json").read_bytes())
        self.catalog = {frame["id"]:frame for frame in catalog["frames"]}
        self.stationcache = {}
        self.placements = json.loads(Path(__file__).with_name("placements.json").read_bytes())
        self.languages,self.translations,self.textrows = locales()
        self.inkrows = self.textrows
        self.font6 = font6
        if font6:
            from .fontatlas import inkrows
            from .menutext import nativefontrows
            self.textrows = nativefontrows
            self.inkrows = inkrows
        if bootstrap:
            self.languages = {"en":self.languages["en"]}
        self.locales = list(self.languages)
        assert self.locales[0]=="en"
        self.park = {scene:3500+i*640 for i,scene in enumerate(screens)}
        self.park.update(backdrop=11600,covers=12600,ribbons=13600,navigation=14600,shadow=2700,logo=15600)
        self.park["binding"] = self.park["loading dim"] = self.park["covers"]
        self.langpark = {code:18000+i*690 for i,code in enumerate(self.locales)}
        self.hitboxes = {scene:[] for scene in screens}
        self.heldbuttons = {}
        self.g.item("scene")
        self.g.item("level")
        self.g.item("language")
        self.g.item("mouse x")
        self.g.item("mouse y")

    def viewgroup(self,scene):
        return self.g.group("art/"+scene)

    def shade(self,scene,opacity,color="201913"):
        center = camera_bottom+camera_height/2
        extent = 1.3 if scene=="quit" else 1
        self.g.rect(camera_width/2,center+self.park[scene],camera_width*extent,camera_height*extent,
                    self.g.tint(color,opacity),(self.viewgroup(scene),),9 if scene=="quit" else 1,-1000)

    def label(self,scene,text,x,y,size=11,width=220,locale=True,extra=(),color=cream,prefix="",suffix="",formatvalue=None,render=None,codes=None,literal=False):
        foreground = self.g.tint(color)
        outline = self.g.tint(ink) if color!=ink else None
        if render is None:
            render = self.inkrows if color==ink else self.textrows
        level = self.viewgroup(scene)
        marks = tuple(self.g.group(group) for group in extra)
        for code in ((self.locales if codes is None else codes) if locale else (None,)):
            word = self.translations[code][text] if code and not literal else text
            if formatvalue is not None:
                word = (word.replace("%d","").strip() if formatvalue=="prefix" else word % formatvalue)
            word = prefix+word+suffix
            hidden = self.langpark[code] if code and code!="en" else 0
            language = (self.g.group("locale/"+code),) if code else ()
            groups = ".".join(map(str,(level,*language,*marks)))
            for row in render(word,x,y+self.park[scene]+hidden,size,
                              colour=foreground,maxwidth=width,language=code,outline_colour=outline):
                self.g.objects.append({**row,57:groups,24:9 if scene=="quit" else 7,121:1,134:1})

    def sprite(self,scene,key,x,y,width,height,extra=(),z=5,order=4,rotation=0,geometry=None):
        frame = self.catalog[key]
        scale = min(width/frame["width"],height/frame["height"])
        if geometry is None and frame.get("source"):
            source = self.data/frame["source"]
            if key in ("menu_buttons#0","menu_buttons#1","menu_buttons#2","menu_buttons#3",
                       "menu_options_packed#0","menu_options_packed#1"):
                from .buttonart import button
                geometry = button(source)
            elif key=="menu_pack_selection#0":
                from .materials import carton
                geometry = carton(source)
            elif key=="menu_pause#0":
                from .paper import paper
                geometry = paper(source)
            elif key=="backgrounds/bgr_01_p1#image":
                from .cardboard import background
                geometry = background(source,self.data/frame["geometry"],tuple(frame["layers"]),scale)
        if geometry is None:
            if frame["geometry"] not in self.stationcache:
                from ..textures.rectangles import join
                layers = json.loads((self.data/frame["geometry"]).read_bytes())["layers"]
                self.stationcache[frame["geometry"]] = {group:join(rows) for group,rows in layers.items()}
            layers = self.stationcache[frame["geometry"]]
            paints = [sorted(layers[str(layer)],key=lambda row:(row[12],row[13],row[14])) for layer in frame["layers"]]
            if any(paints) and frame.get("source"):
                backdrop = key in ("backgrounds/bgr_01_p1#image","menu_bgr#0","bgr_01_cover#0")
                paints.insert(0,underpaint(self.data/frame["source"],scale,backdrop))
        else:
            paints = [geometry]
        if getattr(self,"variantfilter",None):
            paints = self.variantfilter(key,paints,scale,rotation)
        cosine = math.cos(math.radians(rotation))
        sine = math.sin(math.radians(rotation))
        linked = self.g.group("object/"+scene+"/"+key+"/"+str(len(self.g.objects)))
        groups = ".".join(map(str,(self.viewgroup(scene),*extra)))
        for base in paints:
            for row in base:
                obj,cx,cy,sx,sy,angle,fx,fy,r,g,b,alpha,_,rank,_ = row
                hue,sat,value = colorsys.rgb_to_hsv(r/255,g/255,b/255)
                dx = (cx-frame["width"]/2)*scale
                dy = (frame["height"]/2-cy)*scale
                angle = (angle+rotation)%360
                orientation = {key:value for key,value in ((4,fx),(5,fy),(6,angle)) if value}
                self.g.object(obj,x+dx*cosine+dy*sine,y-dx*sine+dy*cosine+self.park[scene],{
                    **orientation,21:alpha,24:z,25:order+rank,41:1,
                    43:f"{hue*360:.4f}a{sat:.5f}a{value:.5f}a0a0",57:groups,64:1,67:1,
                    96:1,108:linked,121:1,128:sx*scale,129:sy*scale,134:1,
                })

        return linked

    def matches(self,scene,sprite):
        return [row for row in self.placements[scene] if row[0]==sprite]

    def placed(self,scene,row,z=5,extra=(),offset=0,order=4,dx=0):
        key,x,y,w,h,rotation = row
        self.sprite(scene,key,x+dx,y+offset,w,h,extra,z,order,rotation)

    def control(self,scene,row,text,action,caption=True,size=16):
        key,x,y,w,h,_ = row
        self.placed(scene,row,3)
        self.heldbutton(scene,row,action,3)
        if caption:
            self.label(scene,text,x,y+.5,size,w-12)
        self.button(scene,text,x,y,w,h,action,caption=False)

    def back(self,scene,action):
        self.button(scene,"back",23,69,46,45,action,caption=False)

    def heldbutton(self,scene,row,action,z,order=80):
        variants = {"menu_buttons#0":"menu_buttons#1","menu_buttons#3":"menu_buttons#2",
                    "menu_options_packed#0":"menu_options_packed#1"}
        key,x,y,w,h,angle = row
        if key not in variants:
            return
        linked = self.sprite(scene,variants[key],x,y,w,h,z=z,order=order,rotation=angle)
        self.heldbuttons[scene,action] = linked
        self.g.trigger("boot/start",1007,{51:linked,35:0,10:0})
        self.g.trigger("game/release",1007,{51:linked,35:0,10:0})

    def button(self,scene,text,x,y,w,h,action,localized=True,caption=True,art=None):
        area = w-10
        if art:
            frame = self.catalog[art]
            scale = min(w/frame["width"],h/frame["height"])
            w = frame["width"]*scale
            h = frame["height"]*scale
            area = w-14
            self.sprite(scene,art,x,y,w,h,z=9 if scene=="quit" else 5,order=-600 if scene=="quit" else 4)
            self.heldbutton(scene,(art,x,y,w,h,0),action,9 if scene=="quit" else 5,-540 if scene=="quit" else 80)
        if caption:
            size = min(16.5,h*.43) if art else min(13,h*.38)
            self.label(scene,text,x,y,size,area,localized)
        self.hitboxes[scene].append((text,x-w/2,y-h/2,x+w/2,y+h/2,action))

    def navigation(self):
        self.placed("navigation",self.matches("settings","menu_extra_buttons#0")[0])

    def startotal(self,scene,right,y):
        from .totals import build
        build(self,scene,right,y,statepark)

    def backdrop(self):
        scene = "backdrop"
        center = camera_width/2
        self.sprite(scene,"menu_bgr#0",center,camera_bottom+camera_height/2,camera_width,camera_height,z=-3)
        middle = camera_bottom+camera_height/2
        key = "bgr_01_cover#0"
        frame = self.catalog[key]
        width = camera_height*frame["width"]/frame["height"]
        from .flaps import reviewed
        paper = reviewed(self.data,frame)
        scale = camera_height/1440
        for side,direction in (("left",-1),("right",1)):
            x = center+direction*width/2
            y = middle+(.5*scale if direction==1 else 0)
            self.sprite("covers",key,x,y,width,camera_height,(self.g.group("art/cover "+side),),-3,
                        rotation=180 if direction==1 else 0,geometry=paper)
            self.g.rect(x,middle+self.park["loading dim"],width+.2,camera_height,
                        self.g.tint(ink),(self.viewgroup("loading dim"),self.g.group("art/cover "+side),
                                          self.g.group("art/flap shade "+side)),-1,-900)
            self.g.rect(center+direction*width,middle+self.park["covers"],.1,.1,self.g.tint(ink,0),
                        (self.viewgroup("covers"),self.g.group("art/hinge "+side)))
        source = json.loads((root/"content/images/menu_level_ui.json").read_bytes())["frames"]
        for index,side in ((6,"left"),(7,"right")):
            region = source[index]["spriteSourceSize"]
            width,height = region["w"]*scale,region["h"]*scale
            x = center+(region["x"]+region["w"]/2-1280)*scale
            y = camera_bottom+camera_height-80*scale-height/2
            key = f"menu_level_ui#{index}"
            self.sprite("binding",key,x,y,width,height,(self.g.group("art/cover tape "+side),),1,
                        geometry=reviewed(self.data,self.catalog[key]))
        self.placed("ribbons",self.matches("home","menu_bgr#1")[0],-1)
        from .shadow import curtain
        curtain(self,center,middle,2*camera_height/1440)

    def route(self,source,target,action=None):
        node = action or f"{source}/open {target}"
        if node in self.g.routes:
            assert self.g.routes[node]==(source,target)
            return node
        self.g.routes[node] = (source,target)
        retain = target=="quit" or (source,target)==("rainbow","pause")
        resume = source=="quit" or (source,target)==("pause","rainbow")
        if not retain:
            self.g.move(node,"art/"+source,0,self.park[source])
            self.g.toggle(node,"art/"+source,False)
        if source=="pause" and target!="rainbow":
            self.g.move(node,"art/rainbow",0,self.park["rainbow"])
            self.g.toggle(node,"art/rainbow",False)
        self.g.assign(node,"scene",states[target])
        if not resume:
            self.g.toggle(node,"art/"+target,True)
            self.g.move(node,"art/"+target,0,-self.park[target])
        if target in ("box","levels","results","pause"):
            self.g.spawn(node,f"{target}/refresh number",.04)
        if source=="about" or target=="about":
            entering = target=="about"
            axis = self.g.group("art/logo pivot")
            self.g.trigger(node,2067,{51:self.g.group("art/logo ink"),71:axis,
                                      150:.4,151:.4,153:int(not entering),154:int(not entering),10:0})
            self.g.move(node,"art/logo",-2 if entering else 2,22 if entering else -22)
        if source=="quit" or target=="quit":
            return node
        for layer,scenes in shared_art.items():
            was_visible = source in scenes
            visible = target in scenes
            if was_visible != visible:
                offset = -self.park[layer] if visible else self.park[layer]
                if offset:
                    self.g.move(node,"art/"+layer,0,offset)
                self.g.toggle(node,"art/"+layer,visible)
        return node

    def markedstars(self,index,x,y,identities,offset):
        from .presentation import atlas, unit

        g = self.g
        event = f"results/mark {index:02}"
        best = f"level {index:02} best"
        g.compare("results/mark level","level",index,event)
        groups = [f"art/level {index:02} rating {n}" for n in range(4)]
        origins = atlas("menu_level_ui")
        tile = self.catalog["menu_level_ui#0"]
        for score,group in enumerate(groups):
            key = f"menu_level_ui#{2+score}"
            frame = self.catalog[key]
            dx = origins[2+score][0]-origins[0][0]+(frame["width"]-tile["width"])/2
            dy = origins[2+score][1]-origins[0][1]+(frame["height"]-tile["height"])/2
            hidden = (score+1)*statepark if score else 0
            self.sprite("levels",key,x+dx*unit+hidden,y-dy*unit+offset,
                        frame["width"]*unit,frame["height"]*unit,(*identities,g.group(group)),5)
            if score:
                g.toggle("boot/start",group,False)

        def change(node,old,new):
            g.toggle(node,groups[old],False)
            g.move(node,groups[old],(old+1)*statepark,0)
            g.move(node,groups[new],-(new+1)*statepark,0)
            g.toggle(node,groups[new],True)
            g.assign(node,best,new)

        for score in range(1,4):
            check = f"{event} score {score}"
            g.compare(event,"stars",score,check)
            g.compare("save/restore",f"save/stars {index}",score,f"{check} from 0")
            for old in range(score):
                node = f"{check} from {old}"
                g.compare(check,best,old,node)
                change(node,old,score)
                g.assign(node,f"save/stars {index}",score)
                g.trigger(node,1817,{80:g.item("total stars"),77:score-old})
            clear = f"reset/clear {index:02} rating {score}"
            g.compare("reset/confirm",best,score,clear)
            change(clear,score,0)

    def drawhome(self):
        scene = "home"
        scroll = self.g.group("art/credits scroll")
        inkgroup = self.g.group("art/logo ink")
        logo = self.matches(scene,"menu_logo_new#52")[0]
        self.g.rect(logo[1],logo[2]+self.park["logo"],.1,.1,self.g.tint(ink,0),
                    (self.viewgroup("logo"),scroll,self.g.group("art/logo pivot")),3)
        self.placed("logo",logo,3,(inkgroup,scroll))
        self.placed("logo",self.matches(scene,"menu_logo_new#0")[0],5,(inkgroup,scroll))
        play,options,quitbutton = self.matches(scene,"menu_buttons#0")
        self.control(scene,play,"play",self.route(scene,"box"))
        action = "home/settings"
        self.g.assign(action,"settings origin",states["home"])
        self.control(scene,options,"settings",self.route(scene,"settings",action))
        self.control(scene,quitbutton,"exit",self.route(scene,"quit"))

    def drawquit(self):
        scene = "quit"
        self.shade(scene,.5,"000000")
        self.g.rect(284.5,206+self.park[scene],.1,.1,self.g.tint(ink,0),
                    (self.viewgroup(scene),self.g.group("art/popup pivot")))
        start = len(self.g.objects)
        from .popup import drawpopup
        drawpopup(self)
        content = self.g.group("art/popup content")
        languages = {self.g.group("locale/"+code) for code in self.locales}
        textgroups = languages | {self.g.group("art/sound question")}
        for row in self.g.objects[start:]:
            if not textgroups.isdisjoint(map(int,str(row[57]).split("."))):
                row[24] = 11
            row[57] = f"{row[57]}.{content}"
        for mode,source in enumerate(("home","settings")):
            enter = self.route(source,scene)
            close = self.route(scene,source)
            self.g.assign(enter,"popup mode",mode)
            for index,question in enumerate(("quit","sound")):
                self.g.trigger(enter,1007,{51:self.g.group(f"art/{question} question"),35:int(mode==index),10:0})
            self.g.compare("quit/no","popup mode",mode,close)
        self.g.compare("quit/yes","popup mode",0,"quit/end level")
        self.g.compare("quit/yes","popup mode",1,"settings/confirm sound")
        self.g.spawn("settings/confirm sound","settings/sound 1")
        self.g.spawn("settings/confirm sound","quit/open settings")
        self.g.assign("quit/end level","menu transition",1)
        self.g.trigger("quit/end level",1007,{51:self.g.group("art/fade 000000"),35:1,10:.18})
        self.g.spawn("quit/end level","quit/finish",.20)
        self.g.trigger("quit/finish",3600,{71:self.g.group("camera/frame center"),460:1,461:1,487:1})

    def drawbox(self):
        scene = "box"
        for sprite,z in (("menu_pack_ui#0",1),("char_animations#0",3),
                         ("menu_pack_selection#0",5),("menu_results#13",5)):
            self.placed(scene,self.matches(scene,sprite)[0],z,dx=-23 if sprite=="menu_results#13" else 0)
        _,x,y,w,h,_ = self.matches(scene,"menu_pack_selection#0")[0]
        self.label(scene,"cardboard",x,239,11,w-8,prefix="1. ")
        self.startotal(scene,523,352)
        self.button(scene,"cardboard",x,y,w,h,self.route(scene,"levels"),caption=False)
        self.back(scene,self.route(scene,"home"))

    def drawlevels(self):
        scene = "levels"
        self.placed(scene,self.matches(scene,"menu_pack_ui#3")[0],1,dx=-23)
        tiles = self.matches(scene,"menu_level_ui#0")+self.matches(scene,"menu_level_ui#1")
        tiles.sort(key=lambda row:(round((320-row[2])/57),row[1]))
        for index,row in enumerate(tiles,1):
            action = f"levels/select {index:02}"
            self.g.assign(action,"level",index)
            _,x,y,w,h,_ = row
            self.g.spawn(action,self.route(scene,"loading"))
            select = action if index==1 else f"levels/check tile {index:02}"
            self.button(scene,str(index),x,y,w,h,select,False,caption=False)
            groups = ()
            offset = 0
            if index!=1:
                locked = f"art/level {index:02} lock"
                unlocked = f"art/level {index:02} unlocked"
                self.placed(scene,row,3,(self.g.group(locked),))
                groups = (unlocked,)
                offset = statepark
                self.g.toggle("boot/start",unlocked,False)
                marked = f"level {index:02} cleared"
                show = f"results/unlock tile {index:02}"
                clear = f"reset/lock tile {index:02}"
                self.g.compare(select,marked,1,action)
                self.g.compare(f"results/mark {index-1:02}",marked,0,show)
                skip = f"pause/skip to {index:02}"
                self.g.compare("pause/skip","level",index-1,skip)
                self.g.compare(skip,marked,0,show)
                self.g.spawn(skip,"save/request",.03)
                self.g.compare("reset/confirm",marked,1,clear)
                for event,active in ((show,True),(clear,False)):
                    self.g.assign(event,marked,int(active))
                    self.g.toggle(event,unlocked,active)
                    self.g.toggle(event,locked,not active)
                    delta = statepark if active else -statepark
                    self.g.move(event,locked,0,delta)
                    self.g.move(event,unlocked,0,-delta)
            identities = tuple(self.g.group(group) for group in groups)
            self.sprite(scene,"menu_level_ui#0",x,y+offset,42.23,43.56,identities,3)
            self.markedstars(index,x,y,identities,offset)
            self.label(scene,str(index),x+.5,y+3+offset,18.4,28,False,groups)
        self.startotal(scene,523,352)
        self.back(scene,self.route(scene,"box"))

    def audiotoggle(self,key):
        off = f"art/{key} off"
        for mode in (0,1):
            update = f"settings/{key} {mode}"
            target = self.route("settings","quit") if key=="sound" and mode else update
            self.g.compare(f"settings/{key}",key,1-mode,target)
            apply = update+" apply"
            self.g.spawn(update,apply,.01)
            self.g.assign(apply,key,mode)
            self.g.move(apply,off,0,statepark if mode else -statepark)
            self.g.toggle(apply,off,mode==0)

    def audio(self,scene):
        from .audioicons import iconmesh

        for key,row,icon,mark in zip(("sound","music"),self.matches(scene,"menu_options_packed#0"),
                ("menu_options_packed#2","menu_options_packed#3"),self.matches(scene,"menu_options_packed#4"),strict=True):
            self.control(scene,row,key,f"settings/{key}",False)
            start = len(self.g.objects)
            _,x,y,w,h,angle = self.matches(scene,icon)[0]
            self.sprite(scene,icon,x,y,w,h,z=5,rotation=angle,
                        geometry=iconmesh(self.data/self.catalog[icon]["source"]))
            linked = self.g.objects[start][108]
            self.g.trigger("boot/start",1007,{51:linked,35:.5,10:0})
            for mode in (0,1):
                self.g.trigger(f"settings/{key} {mode} apply",1007,{51:linked,35:1 if mode else .5,10:0})
            self.placed(scene,mark,7,(self.g.group(f"art/{key} off"),))

    def drawsettings(self):
        scene = "settings"
        self.back(scene,"settings/return")
        for source in ("home","pause"):
            self.g.compare("settings/return","settings origin",states[source],self.route(scene,source))
        language,reset,credits = self.matches(scene,"menu_buttons#0")
        self.control(scene,language,"language",self.route(scene,"language"))
        self.control(scene,reset,"reset",self.route(scene,"reset"))
        action = "settings/credits"
        self.g.assign(action,"credits origin",states[scene])
        self.control(scene,credits,"about",self.route(scene,"about",action))
        self.audio(scene)
        for key in ("music","sound"):
            self.audiotoggle(key)
        for key in ("menu_options_packed#5","menu_options_packed#6","menu_options_packed#9","menu_options_packed#10"):
            self.placed(scene,self.matches(scene,key)[0],3)
        self.label(scene,"dragcut",251,95,9,58,color=ink)
        self.label(scene,"clickcut",318,95,9,58,color=ink)
        left,right = sorted((self.matches(scene,key)[0] for key in ("menu_options_packed#9","menu_options_packed#10")),key=lambda row:row[1])
        check = self.matches(scene,"menu_options_packed#7")[0]
        self.placed(scene,check,5,(self.g.group("art/cut option"),))
        for n,entry in enumerate((left,right)):
            _,x,y,_,_,_ = entry
            event = f"settings/cut {n}"
            apply = event+" apply"
            self.button(scene,("dragcut","clickcut")[n],x,110,60,91,event,caption=False)
            self.g.compare(event,"cut option",1-n,apply)
            self.g.assign(apply,"cut option",n)
            self.g.move(apply,"art/cut option",(right[1]-left[1])*(2*n-1),right[2]-left[2] if n else left[2]-right[2])

    def drawreset(self):
        scene = "reset"
        cancel = self.route(scene,"settings")
        self.back(scene,cancel)
        self.label(scene,"reset_prompt",284.5,250.4,19,410)
        action = "reset/confirm"
        self.g.assign(action,"level",1)
        self.g.assign(action,"stars",3)
        self.g.assign(action,"total stars",0)
        self.control(scene,("menu_buttons#0",284.5,186.4,165,39,0),"yes",self.route(scene,"settings",action))
        self.control(scene,("menu_buttons#0",284.5,137.85,165,39,0),"no",cancel)

    def drawlanguage(self):
        scene = "language"
        self.back(scene,self.route(scene,"settings"))
        rows = self.matches(scene,"menu_buttons#3")+self.matches(scene,"menu_buttons#2")
        rows.sort(key=lambda row:(round((267-row[2])/40),row[1]))
        for (code,name),row in zip(self.languages.items(),rows):
            _,x,y,w,h,_ = row
            action=f"language/select {code}"
            self.sprite(scene,"menu_buttons#3",x,y,w,h,z=1)
            self.heldbutton(scene,("menu_buttons#3",x,y,w,h,0),action,1)
            self.button(scene,name,x,y,w,h,action,False,caption=False)
            self.label(scene,name,x,y+1,15,w-12,False)
            if code in self.locales:
                self.route(scene,"settings",action)
            if len(self.locales)>1:
                self.changelanguage(code,action,x,y)

    def changelanguage(self,code,select,x,y):
        target = self.locales.index(code)
        dot = f"art/language tick {code}"
        tickoffset = 0 if code=="en" else statepark
        self.sprite("language","menu_buttons#2",x,y+tickoffset,93.35,38.67,
                    (self.g.group(dot),),3)
        if code!="en":
            self.g.toggle("boot/start","locale/"+code,False)
            self.g.toggle("boot/start",dot,False)
        change = f"language/change {code}"
        show = f"language/show {code}"
        hide = f"language/hide {code}"
        for mode in (1,2):
            self.g.compare(select,"language",target,change,mode)
        self.g.spawn(change,"language/hide current")
        self.g.spawn(change,show,.01)
        self.g.compare("language/hide current","language",target,hide)
        self.g.move(hide,"locale/"+code,0,self.langpark[code])
        self.g.toggle(hide,"locale/"+code,False)
        self.g.move(hide,dot,0,statepark)
        self.g.toggle(hide,dot,False)
        self.g.assign(show,"language",target)
        self.g.toggle(show,"locale/"+code,True)
        self.g.move(show,"locale/"+code,0,-self.langpark[code])
        self.g.move(show,dot,0,-statepark)
        self.g.toggle(show,dot,True)

    def drawabout(self):
        from .credits import drawcredits

        scene = "about"
        self.back(scene,self.route(scene,"settings"))
        drawcredits(self)

    def drawtest(self):
        self.sprite("loading","menu_level_ui#9",194,123,185.6,175.4,(self.g.group("art/loading cutter"),))
        self.sprite("loading","menu_level_ui#8",275,343,68.2,90.45,(self.g.group("art/tape roll"),))
        self.g.toggle("boot/start","art/tape roll",False)
        self.label("loading","loading",284.5,206,17.3,132)
        from .gameplay import drawgameplay
        builder = drawgameplay(self)
        self.shade("pause",.5,"1a1a1a")
        self.placed("pause",self.matches("pause","menu_pause#0")[0],3)
        from .totals import pausescore
        pausescore(builder,548,353)
        resume,skip,levels,home = self.matches("pause","menu_buttons#0")
        self.control("pause",resume,"resume",self.route("pause","rainbow"))
        self.control("pause",levels,"levels",self.route("pause","levels"))
        self.control("pause",home,"mainmenu",self.route("pause","home"))
        self.control("pause",skip,"skip","pause/skip")
        self.g.compare("pause/skip","level",25,self.route("pause","levels"))
        self.g.compare("pause/skip","level",25,"pause/advance",2)
        self.g.trigger("pause/advance",1817,{80:self.g.item("level"),77:1})
        self.route("pause","rainbow","pause/advance")
        self.audio("pause")

    def drawresults(self):
        scene = "results"
        self.placed(scene,self.matches(scene,"menu_results#15")[0],3)
        stars = sorted(self.matches(scene,"menu_results#13"),key=lambda row:row[1])
        for n in range(1,4):
            _,x,y,w,h,_ = stars[n-1]
            group = f"art/results star {n}"
            empty = f"art/results shadow {n}"
            self.sprite(scene,"menu_results#14",x,y,w*.92,h*.93,(self.g.group(empty),),5)
            self.sprite(scene,"menu_results#13",x,y+statepark,w,h,
                        (self.g.group(group),),5)
            self.g.toggle("boot/start",group,False)
            shown = f"results star {n}"
            reset = f"results/park star {n}"
            self.g.compare("rainbow/open results",shown,1,reset)
            self.g.assign(reset,shown,0)
            self.g.move(reset,group,0,statepark)
            self.g.move(reset,empty,0,-statepark)
            self.g.toggle(reset,group,False)
            self.g.toggle(reset,empty,True)
            show = f"results/show star {n}"
            self.g.compare("results/mark level","stars",n-1,show,1)
            self.g.assign(show,shown,1)
            self.g.move(show,group,0,-statepark)
            self.g.move(show,empty,0,statepark)
            self.g.toggle(show,group,True)
            self.g.toggle(show,empty,False)
        replay,nextbutton,menu = self.matches(scene,"menu_buttons#3")
        self.route(scene,"loading")
        self.route(scene,"levels")
        self.control(scene,replay,"restart","results/press restart")
        self.control(scene,nextbutton,"next","results/press next")
        self.control(scene,menu,"menu","results/press menu")
        self.g.compare("results/next","level",25,self.route(scene,"levels"))
        self.g.compare("results/next","level",25,"results/advance",2)
        self.g.trigger("results/advance",1817,{80:self.g.item("level"),77:1})
        self.route(scene,"loading","results/advance")
        self.g.spawn("rainbow/open results","results/mark level",.02)
        from .results import resultpanel
        resultpanel(self).build()

    def wirehitboxes(self):
        self.g.assign("input/click","input/releasing",0)
        self.g.assign("input/click","input/release id",0)
        self.g.compare("game/release","input/held button",0,"input/release button",1)
        self.g.assign("input/release button","input/releasing",1)
        self.g.trigger("input/release button",3619,{80:self.g.item("input/held button"),476:1,
            51:self.g.item("input/release id"),478:1,479:1,481:1,482:3,485:1})
        self.g.assign("input/release button","input/held button",0)
        self.g.compare("input/release button","menu transition",0,"input/check cover")
        self.g.compare("input/click","menu transition",0,"input/check cover")
        self.g.compare("input/check cover","box opening",0,"input/ready")
        for scene,targets in self.hitboxes.items():
            self.g.compare("input/ready","scene",states[scene],f"{scene}/hit dispatch")
            checks = {}
            for n,(label,left,bottom,right,top,action) in enumerate(targets):
                contact = f"{scene}/{n+1:02} {label}"
                hit = f"{scene}/hit dispatch"
                edges=((left+pointeroriginx,"mouse x",1),(right+pointeroriginx,"mouse x",2),
                       (bottom+pointeroriginy,"mouse y",1),(top+pointeroriginy,"mouse y",2))
                for i,(value,item,mode) in enumerate(edges):
                    check = hit,item,math.floor(value),mode
                    if check not in checks:
                        link = f"{contact} edge {i+1}"
                        self.g.compare(hit,item,check[2],link,mode)
                        checks[check] = link
                    hit = checks[check]
                commit = f"{contact} commit"
                held = self.heldbuttons.get((scene,action))
                if held is None:
                    if any(page==scene for page,_ in self.heldbuttons):
                        self.g.compare(hit,"input/releasing",0,commit)
                    else:
                        self.g.spawn(hit,commit,.01)
                else:
                    press = f"{contact} press"
                    self.g.compare(hit,"input/releasing",0,press)
                    self.g.trigger(press,1007,{51:held,35:1,10:0})
                    self.g.assign(press,"input/held button",held)
                    self.g.compare(hit,"input/release id",held,commit)
                ready = f"{contact} ready"
                self.g.compare(commit,"scene",states[scene],ready)
                self.g.compare(ready,"menu transition",0,action)

    def build(self):
        hidden = self.g.tint("142a32",0)
        for x,y in ((-34,105),(34,105),(0,137)):
            self.g.object(1,x,y,{21:hidden,22:hidden,121:1,134:1})
        self.g.object(1268,0,420,{51:self.g.group("boot/start"),63:.01})
        starter = self.g.objects[-1]
        self.g.trigger("boot/start",2899,{161:1,162:1,165:1,195:1,532:1})
        self.g.trigger("boot/start",3605,{417:1,432:0})
        from .camera import frame
        frame(self.g,originx+camera_width/2,originy+camera_bottom+camera_height/2,camera_width,camera_height)
        self.g.assign("boot/start","scene",states["home"])
        self.g.assign("boot/start","level",1)
        self.g.assign("boot/start","stars",3)
        self.g.assign("boot/start","language",0)
        for scene in screens:
            self.g.toggle("boot/start","art/"+scene,scene=="home")
        self.g.move("boot/start","art/home",0,-self.park["home"])
        self.backdrop()
        self.navigation()
        for layer,scenes in shared_art.items():
            visible = "home" in scenes
            self.g.toggle("boot/start","art/"+layer,visible)
            if visible:
                self.g.move("boot/start","art/"+layer,0,-self.park[layer])
        self.drawhome()
        self.drawquit()
        self.drawbox()
        self.drawlevels()
        self.drawsettings()
        self.drawreset()
        self.drawlanguage()
        self.drawabout()
        self.drawtest()
        self.drawresults()
        from .progress import buildsave
        buildsave(self)
        for index in range(2,26):
            previous = f"save/check prior score {index:02}"
            self.g.compare("save/restore",f"save/cleared {index}",0,previous)
            self.g.compare(previous,f"results/best score {index-1}",0,f"results/unlock tile {index:02}",1)
        self.route("loading","rainbow")
        from .shelf import gateboot, parkcaptions, parkroundsprites
        parkroundsprites(self)
        parkcaptions(self)
        self.wirehitboxes()
        from .transitions import choreograph
        choreograph(self)
        scenery = {self.viewgroup(scene):i+1 for i,scene in enumerate((*screens,*shared_art))}
        for row in self.g.objects:
            primary = int(str(row.get(57, "0")).split(".")[0])
            if primary in scenery:
                if row[1]==1615 or (row[1]==914 and not self.font6):
                    raise ValueError("native GD text cannot be part of playable menu artwork")
                if primary==self.viewgroup("rainbow"):
                    row[25] = row.get(25,0)+1000*row.get(24,0)
                    row[24] = -5
                row[2] += originx
                row[3] += originy
                row[20] = scenery[primary]
        self.g.text(f"inf_inp:2 worldMouseX {self.g.item('mouse x')}",700,1570)
        self.g.text(f"inf_inp:2 worldMouseY {self.g.item('mouse y')}",700,1545)
        self.g.text(f"inf_inp:1 leftMouse 1 {self.g.group('input/click')}",700,1520)
        from .splash import opening
        opening(self)
        from .shelf import localizescenes
        localizescenes(self)
        from .sound import buildsound
        buildsound(self)
        from .music import buildmusic
        buildmusic(self)
        from .cursor import build as buildcursor
        buildcursor(self)
        self.g.labels(lambda event:event.split("/")[0])
        gateboot(self.g,starter)
        return self.g


#//////////////////////////////////////////////////////////////////////#


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--data",type=Path,default=defaultdata)
    parser.add_argument("--fixture",action="store_true")
    parser.add_argument("--english-test",action="store_true")
    fonts = parser.add_mutually_exclusive_group()
    fonts.add_argument("--font6",dest="font6",action="store_true",help="use the main GD font 6 build")
    fonts.add_argument("--dx-font",dest="font6",action="store_false",help="use the outlined DX font comparison")
    parser.set_defaults(font6=True)
    parser.add_argument("--name",help="level name shown in the local level list")
    args = parser.parse_args()
    compiled=demo(args.data,args.english_test,args.font6).build()
    title = "Swipe test" if args.fixture else "Cut the Rope DX"
    export(args.output,args.name or title,compiled.objects,compiled.colors,
           font=5 if args.font6 else None,description=None if args.fixture else "meow")
    if args.font6 and not args.english_test and not args.fixture and args.data == defaultdata:
        from ..textures.review.costs import publish
        publish(compiled)
    print(f"{len(compiled.objects)} objects, {len(compiled.groups)} groups")
