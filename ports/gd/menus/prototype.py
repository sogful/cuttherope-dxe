import argparse
import colorsys
import json
import math
from pathlib import Path
import random

from .graph import export, graph


root = Path(__file__).resolve().parents[3]
defaultdata = root / ".claude/gd/textures/review/data"
screens = ("home","box","levels","settings","language","about","loading","rainbow","pause","results","reset","quit")
states = {name:i+1 for i,name in enumerate(screens)}
navigation_screens = {"box","levels","settings","language","about","reset"}
shared_art = {
    "backdrop": set(screens)-{"rainbow","pause","levels","results","loading"},
    "covers": {"levels","results","loading"},
    "binding": {"levels","loading"},
    "loading dim": {"loading"},
    "ribbons": {"home","quit"},
    "shadow": {"home","quit","box","levels","settings","language","reset","about"},
    "logo": {"home","quit","about"},
    "navigation": navigation_screens,
}
originx = 15
originy = -136
statepark = 1200
camera_width = 569
camera_height = 320
camera_bottom = 46
pointeroriginx = 0
pointeroriginy = -camera_bottom
ink = "000000"
cream = "ffffff"


def locales():
    from .languages import languageoptions, menulabels
    from .menutext import textrows
    return languageoptions(),menulabels(),textrows


#//////////////////////////////////////////////////////////////////////#


class demo:
    def __init__(self,data,bootstrap=False,font6=False):
        self.g = graph()
        self.data = data
        catalog = json.loads((data/"index.json").read_bytes())
        self.catalog = {frame["id"]:frame for frame in catalog["frames"]}
        self.stationcache = {}
        self.placements = json.loads(Path(__file__).with_name("placements.json").read_bytes())
        self.languages,self.translations,self.textrows = locales()
        self.font6 = font6
        if font6:
            from .menutext import nativefontrows
            self.textrows = nativefontrows
        if bootstrap:
            self.languages = {"en":self.languages["en"]}
        self.locales = list(self.languages)
        assert self.locales[0]=="en"
        self.park = {scene:3500+i*640 for i,scene in enumerate(screens)}
        self.park.update(backdrop=11600,covers=12600,ribbons=13600,navigation=14600,shadow=0,logo=15600)
        self.park["binding"] = self.park["loading dim"] = self.park["covers"]
        self.langpark = {code:18000+i*690 for i,code in enumerate(self.locales)}
        self.hitboxes = {scene:[] for scene in screens}
        self.g.item("scene")
        self.g.item("level")
        self.g.item("language")
        self.g.item("mouse x")
        self.g.item("mouse y")

    def viewgroup(self,scene):
        return self.g.group("art/"+scene)

    def shade(self,scene,opacity,color="201913"):
        center = camera_bottom+camera_height/2
        self.g.rect(camera_width/2,center+self.park[scene],camera_width,camera_height,
                    self.g.tint(color,opacity),(self.viewgroup(scene),),9 if scene=="quit" else 1,-1000)

    def label(self,scene,text,x,y,size=11,width=220,locale=True,extra=(),color=cream,prefix="",suffix="",formatvalue=None):
        foreground = self.g.tint(color)
        outline = self.g.tint(ink) if color!=ink else None
        level = self.viewgroup(scene)
        marks = tuple(self.g.group(group) for group in extra)
        for code in self.locales if locale else (None,):
            word = self.translations[code][text] if code else text
            if formatvalue is not None:
                word = (word.replace("%d","").strip() if formatvalue=="prefix" else word % formatvalue)
            word = prefix+word+suffix
            hidden = self.langpark[code] if code and code!="en" else 0
            language = (self.g.group("locale/"+code),) if code else ()
            groups = ".".join(map(str,(level,*language,*marks)))
            for row in self.textrows(word,x,y+self.park[scene]+hidden,size,
                                     colour=foreground,maxwidth=width,language=code,outline_colour=outline):
                self.g.objects.append({**row,57:groups,24:9 if scene=="quit" else 7,121:1,134:1})

    def sprite(self,scene,key,x,y,width,height,extra=(),z=5,order=4,rotation=0):
        frame = self.catalog[key]
        if frame["geometry"] not in self.stationcache:
            self.stationcache[frame["geometry"]] = json.loads((self.data/frame["geometry"]).read_bytes())["layers"]
        layers = self.stationcache[frame["geometry"]]
        scale = min(width/frame["width"],height/frame["height"])
        cosine = math.cos(math.radians(rotation))
        sine = math.sin(math.radians(rotation))
        linked = self.g.group("object/"+scene+"/"+key+"/"+str(len(self.g.objects)))
        groups = ".".join(map(str,(self.viewgroup(scene),*extra)))
        for layer in frame["layers"]:
            base = sorted(layers[str(layer)],key=lambda row:(row[12],row[13],row[14]))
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

    def matches(self,scene,sprite):
        return [row for row in self.placements[scene] if row[0]==sprite]

    def placed(self,scene,row,z=5,extra=(),offset=0,order=4,dx=0):
        key,x,y,w,h,rotation = row
        self.sprite(scene,key,x+dx,y+offset,w,h,extra,z,order,rotation)

    def control(self,scene,row,text,action,caption=True,size=16):
        key,x,y,w,h,_ = row
        self.placed(scene,row,3)
        if caption:
            self.label(scene,text,x,y+.5,size,w-12)
        self.button(scene,text,x,y,w,h,action,caption=False)

    def back(self,scene,action):
        self.button(scene,"back",23,69,46,45,action,caption=False)

    def button(self,scene,text,x,y,w,h,action,localized=True,caption=True,art=None):
        area = w-10
        if art:
            frame = self.catalog[art]
            scale = min(w/frame["width"],h/frame["height"])
            w = frame["width"]*scale
            h = frame["height"]*scale
            area = w-14
            self.sprite(scene,art,x,y,w,h,z=9 if scene=="quit" else 5,order=-600 if scene=="quit" else 4)
        if caption:
            size = min(16.5,h*.43) if art else min(13,h*.38)
            self.label(scene,text,x,y,size,area,localized)
        self.hitboxes[scene].append((text,x-w/2,y-h/2,x+w/2,y+h/2,action))

    def navigation(self):
        self.placed("navigation",self.matches("settings","menu_extra_buttons#0")[0])

    def levelnumber(self,scene,x,y,size,item="level",limit=25,color=cream):
        refresh = f"{scene}/refresh number"
        select = f"{scene}/select number"
        self.g.spawn(refresh,select,.02)
        for place,digits,position in (("ones",range(10),x),("tens",range(1,limit//10+1),x-size*.61)):
            shown = f"{scene} {place} shown"
            for digit in digits:
                group = f"art/{scene} {place} {digit}"
                park = f"{scene}/park {place} {digit}"
                show = f"{scene}/show {place} {digit}"
                self.label(scene,str(digit),position,y+statepark,size,size*.70,False,(group,),color=color)
                self.g.toggle("boot/start",group,False)
                self.g.compare(refresh,shown,digit+1,park)
                self.g.move(park,group,0,statepark)
                self.g.toggle(park,group,False)
                self.g.assign(park,shown,0)
                self.g.move(show,group,0,-statepark)
                self.g.toggle(show,group,True)
                self.g.assign(show,shown,digit+1)
        for value in range(limit+1):
            tens,ones = divmod(value,10)
            present = f"{scene}/number {value}"
            self.g.compare(select,item,value,present)
            self.g.spawn(present,f"{scene}/show ones {ones}")
            if tens:
                self.g.spawn(present,f"{scene}/show tens {tens}")

    def score(self,scene,x,y,item):
        refresh = f"{scene}/refresh number"
        self.g.spawn(refresh,refresh+" select",.02)
        for n in range(4):
            group = f"art/{scene} score {n}"
            park = f"{scene}/park score {n}"
            show = f"{scene}/show score {n}"
            self.label(scene,str(n*1000),x,y+statepark,11.5,55,False,(group,),color=ink)
            self.g.toggle("boot/start",group,False)
            self.g.compare(refresh,scene+" score shown",n+1,park)
            self.g.move(park,group,0,statepark)
            self.g.toggle(park,group,False)
            self.g.assign(park,scene+" score shown",0)
            self.g.compare(refresh+" select",item,n,show)
            self.g.move(show,group,0,-statepark)
            self.g.toggle(show,group,True)
            self.g.assign(show,scene+" score shown",n+1)

    def backdrop(self):
        scene = "backdrop"
        center = camera_width/2
        self.sprite(scene,"menu_bgr#0",center,camera_bottom+camera_height/2,camera_width,camera_height,z=-3)
        middle = camera_bottom+camera_height/2
        key = "bgr_01_cover#0"
        frame = self.catalog[key]
        width = camera_height*frame["width"]/frame["height"]
        for side,direction in (("left",-1),("right",1)):
            group = self.g.group("art/cover "+side)
            x = center+direction*width/2
            self.g.rect(x,middle+self.park["covers"],width+.2,camera_height,
                        self.g.tint("de9b5e"),(self.viewgroup("covers"),group),-3,-1000)
            self.sprite("covers",key,x,middle,width,camera_height,(group,),-3,rotation=180 if direction==1 else 0)
            self.g.rect(x,middle+self.park["loading dim"],width+.2,camera_height,
                        self.g.tint(ink,.15),(self.viewgroup("loading dim"),group),-1,-900)
        source = json.loads((root/"content/images/menu_level_ui.json").read_bytes())["frames"]
        scale = camera_height/1440
        for index,side in ((6,"left"),(7,"right")):
            region = source[index]["spriteSourceSize"]
            width,height = region["w"]*scale,region["h"]*scale
            x = center+(region["x"]+region["w"]/2-1280)*scale
            y = camera_bottom+camera_height-80*scale-height/2
            self.sprite("binding",f"menu_level_ui#{index}",x,y,width,height,
                        (self.g.group("art/cover "+side),),1)
        self.placed("ribbons",self.matches("home","menu_bgr#1")[0],-1)
        shadow = self.g.group("art/shadow pivot")
        self.g.rect(center,middle,.1,.1,self.g.tint(ink,0),(self.viewgroup("shadow"),shadow),-1)
        row = self.matches("home","menu_bgr_shadow#0")[0]
        parts = self.g.group("art/rotating shadow")
        self.sprite("shadow",row[0],center,middle,row[3],row[4],(parts,),1,-1500,45)
        self.g.trigger("shadow/turn",1346,{51:parts,71:shadow,69:1,10:75})
        self.g.spawn("boot/start","shadow/turn",.04)
        self.g.spawn("shadow/turn","shadow/turn",75)

    def route(self,source,target,action=None):
        node = action or f"{source}/open {target}"
        if node in self.g.routes:
            assert self.g.routes[node]==(source,target)
            return node
        self.g.routes[node] = (source,target)
        retain = (source,target) in (("home","quit"),("rainbow","pause"))
        resume = (source,target) in (("quit","home"),("pause","rainbow"))
        pages = {"home","box","levels","settings","language","about","reset"}
        fadeout = source in pages and target in pages
        if not retain:
            leave = node
            if fadeout:
                leave = f"transition/park {source}"
                self.g.assign(node,"menu transition",1)
                self.g.trigger(node,1007,{51:self.viewgroup(source),35:0,10:.16})
                self.g.spawn(node,leave,.18)
                if leave not in self.g.pending:
                    self.g.assign(leave,"menu transition",0)
                    self.g.move(leave,"art/"+source,0,self.park[source])
                    self.g.toggle(leave,"art/"+source,False)
            else:
                self.g.move(leave,"art/"+source,0,self.park[source])
                self.g.toggle(leave,"art/"+source,False)
        if source=="pause" and target!="rainbow":
            self.g.move(node,"art/rainbow",0,self.park["rainbow"])
            self.g.toggle(node,"art/rainbow",False)
        self.g.assign(node,"scene",states[target])
        if not resume:
            self.g.toggle(node,"art/"+target,True)
            self.g.move(node,"art/"+target,0,-self.park[target])
        if target not in ("rainbow","loading") and not resume:
            self.g.trigger(node,1007,{51:self.viewgroup(target),35:0,10:0})
            fade = f"transition/reveal {target}"
            if fade not in self.g.pending:
                self.g.trigger(fade,1007,{51:self.viewgroup(target),35:1,10:.17})
            self.g.spawn(node,fade,.02)
        if target in ("box","levels","results","pause"):
            self.g.spawn(node,f"{target}/refresh number",.04)
        if target=="loading":
            self.g.move(node,"art/loading cutter",0,278,.48)
        if source=="loading":
            self.g.move(node,"art/loading cutter",0,-278)
            self.g.assign(node,"box opening",1)
            for side,delta in (("left",-305),("right",305)):
                self.g.edge(node,"art/cover "+side,901,{28:delta,29:0,10:.38,30:6},"open")
                self.g.move("transition/park covers","art/cover "+side,-delta,0)
            self.g.assign("transition/park covers","box opening",0)
            self.g.spawn(node,"transition/park covers",.40)
        if source=="about" or target=="about":
            entering = target=="about"
            axis = self.g.group("art/logo pivot")
            self.g.trigger(node,2067,{51:self.g.group("art/logo ink"),71:axis,
                                      150:.4,151:.4,153:int(not entering),154:int(not entering),10:0})
            self.g.move(node,"art/logo",-2 if entering else 2,22 if entering else -22)
        for layer,scenes in shared_art.items():
            was_visible = source in scenes
            visible = target in scenes
            if was_visible != visible:
                offset = -self.park[layer] if visible else self.park[layer]
                event = "transition/park covers" if source=="loading" and layer in ("covers","binding","loading dim") else node
                if offset:
                    self.g.move(event,"art/"+layer,0,offset)
                self.g.toggle(event,"art/"+layer,visible)
        return node

    def tilestar(self,x,y,group):
        groups = f"{self.viewgroup('levels')}.{group}"
        for row in self.levelstars:
            self.g.objects.append({
                **row, 2:row[2]+x, 3:row[3]+y+self.park["levels"],
                24:7, 25:27, 57:groups, 121:1, 134:1,
            })

    def markedstars(self,index):
        _,x1,y1,x2,_,_ = self.hitboxes["levels"][index-1]
        event = f"results/mark {index:02}"
        self.g.compare("results/mark level","level",index,event)
        best = f"level {index:02} best"
        test = f"pause/check best {index:02}"
        self.g.compare("rainbow/open pause","level",index,test)
        for score in range(4):
            current = f"{test} {score}"
            self.g.compare(test,best,score,current)
            self.g.assign(current,"pause best",score)
        self.g.assign("reset/confirm",best,0)
        for n in range(1,4):
            x = (x1+x2)/2+5.96+(n-2)*8
            group = f"art/level {index:02} star {n}"
            self.tilestar(x,y1+9+statepark,self.g.group(group))
            self.g.toggle("boot/start",group,False)
            update = f"results/mark {index:02} star {n}"
            earned = f"level {index:02} star {n}"
            self.g.compare(event,"stars",n-1,update,1)
            self.g.compare(update,earned,0,update+" set")
            self.g.assign(update+" set",earned,1)
            self.g.trigger(update+" set",1817,{80:self.g.item("total stars"),77:1})
            self.g.trigger(update+" set",1817,{80:self.g.item(best),77:1})
            self.g.move(update+" set",group,0,-statepark)
            self.g.toggle(update+" set",group,True)
            clear = f"reset/clear {index:02} star {n}"
            self.g.compare("reset/confirm",earned,1,clear)
            self.g.assign(clear,earned,0)
            self.g.move(clear,group,0,statepark)
            self.g.toggle(clear,group,False)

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
        self.shade(scene,.68)
        self.label(scene,"quitprompt",284,237,16,290)
        self.button(scene,"yes",226,170,110,39,"quit/end level",art="menu_buttons#3")
        self.button(scene,"no",342,170,110,39,self.route(scene,"home"),art="menu_buttons#3")
        self.g.trigger("quit/end level",3600,{})

    def drawbox(self):
        scene = "box"
        for sprite,z in (("menu_pack_ui#0",1),("char_animations#0",3),
                         ("menu_pack_selection#0",5),("menu_results#13",5)):
            self.placed(scene,self.matches(scene,sprite)[0],z,dx=-23 if sprite=="menu_results#13" else 0)
        _,x,y,w,h,_ = self.matches(scene,"menu_pack_selection#0")[0]
        self.label(scene,"cardboard",x,239,11,w-8,prefix="1. ")
        self.label(scene,"total",501,352,11.5,29,formatvalue="prefix")
        self.levelnumber(scene,520,352,11.5,"total stars",75)
        self.button(scene,"cardboard",x,y,w,h,self.route(scene,"levels"),caption=False)
        self.back(scene,self.route(scene,"home"))

    def drawlevels(self):
        from .menutext import textrows

        self.levelstars = textrows("★",0,0,6,colour=self.g.tint("ffce45"))
        scene = "levels"
        self.placed(scene,self.matches(scene,"menu_pack_ui#3")[0],1,dx=-23)
        tiles = self.matches(scene,"menu_level_ui#0")+self.matches(scene,"menu_level_ui#1")
        tiles.sort(key=lambda row:(round((320-row[2])/57),row[1]))
        for index,row in enumerate(tiles,1):
            action = f"levels/select {index:02}"
            self.g.assign(action,"level",index)
            _,x,y,w,h,_ = row
            self.button(scene,str(index),x,y,w,h,self.route(scene,"loading",action),False,caption=False)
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
                self.g.compare(f"results/mark {index:02}",marked,0,show)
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
            self.sprite(scene,"menu_level_ui#2",x+5.96,y-13.29+offset,30.45,15.56,identities,5)
            self.label(scene,str(index),x+1,y+3+offset,12.2,24,False,groups)
        for i in range(25):
            self.markedstars(i+1)
        self.label(scene,"/75",516,352,11.5,31,False)
        self.levelnumber(scene,503,352,11.5,"total stars",75)
        self.back(scene,self.route(scene,"box"))

    def audiotoggle(self,key):
        off = f"art/{key} off"
        for mode in (0,1):
            update = f"settings/{key} {mode}"
            self.g.compare(f"settings/{key}",key,1-mode,update)
            apply = update+" apply"
            self.g.spawn(update,apply,.01)
            self.g.assign(apply,key,mode)
            self.g.move(apply,off,0,statepark if mode else -statepark)
            self.g.toggle(apply,off,mode==0)

    def audio(self,scene):
        for key,row,icon,mark in zip(("sound","music"),self.matches(scene,"menu_options_packed#0"),
                ("menu_options_packed#2","menu_options_packed#3"),self.matches(scene,"menu_options_packed#4"),strict=True):
            self.control(scene,row,key,f"settings/{key}",False)
            self.placed(scene,self.matches(scene,icon)[0],5)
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
        self.control(scene,("menu_buttons#0",284.5,186.4,165,39,0),"yes",self.route(scene,"home",action))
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
            self.button(scene,name,x,y,w,h,action,False,caption=False)
            self.label(scene,name,x,y+1,15,w-12,False)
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
        for oldcode in self.locales:
            if oldcode==code:
                continue
            event = f"language/{oldcode} to {code}"
            self.g.compare(select,"language",self.locales.index(oldcode),event)
            self.g.move(event,"locale/"+oldcode,0,self.langpark[oldcode])
            self.g.toggle(event,"locale/"+oldcode,False)
            previousdot = f"art/language tick {oldcode}"
            self.g.move(event,previousdot,0,statepark)
            self.g.toggle(event,previousdot,False)
            self.g.assign(event,"language",target)
            self.g.toggle(event,"locale/"+code,True)
            self.g.move(event,"locale/"+code,0,-self.langpark[code])
            self.g.move(event,dot,0,-statepark)
            self.g.toggle(event,dot,True)

    def drawabout(self):
        from .credits import drawcredits

        scene = "about"
        self.back(scene,self.route(scene,"settings"))
        drawcredits(self)

    def drawtest(self):
        self.sprite("loading","menu_level_ui#9",194,123,185.6,175.4,(self.g.group("art/loading cutter"),))
        self.label("loading","loading",284.5,206,17,130)
        from .gameplay import drawgameplay
        drawgameplay(self)
        self.shade("pause",.5,"1a1a1a")
        self.placed("pause",self.matches("pause","menu_pause#0")[0],3)
        self.label("pause","bestscore",499,353,10,66,color=ink,suffix=":")
        self.score("pause",532,353,"pause best")
        resume,skip,levels,home = self.matches("pause","menu_buttons#0")
        self.control("pause",resume,"resume",self.route("pause","rainbow"))
        self.control("pause",levels,"levels",self.route("pause","levels"))
        self.control("pause",home,"mainmenu",self.route("pause","home"))
        self.control("pause",skip,"skip","pause/skip")
        self.g.compare("pause/skip","level",25,self.route("pause","levels"))
        self.g.compare("pause/skip","level",25,"pause/advance",2)
        self.g.trigger("pause/advance",1817,{80:self.g.item("level"),77:1})
        self.route("pause","loading","pause/advance")
        self.audio("pause")

    def drawresults(self):
        scene = "results"
        self.label(scene,"complete",282,297,16.2,210)
        self.label(scene,"finalscore",282,217,11.5,182,color=ink)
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
        self.score(scene,282,193,"stars")
        replay,nextbutton,menu = self.matches(scene,"menu_buttons#3")
        self.control(scene,replay,"restart",self.route(scene,"loading"))
        self.control(scene,nextbutton,"next","results/next")
        self.control(scene,menu,"menu",self.route(scene,"levels"))
        self.g.compare("results/next","level",25,self.route(scene,"levels"))
        self.g.compare("results/next","level",25,"results/advance",2)
        self.g.trigger("results/advance",1817,{80:self.g.item("level"),77:1})
        self.route(scene,"loading","results/advance")
        self.g.spawn("rainbow/open results","results/mark level",.02)
        self.confetti()

    def confetti(self):
        scene = "results"
        rng = random.Random(371)
        controls = ("results/burst","results/park confetti")
        self.g.assign("boot/start","confetti ready",1)
        self.g.compare("rainbow/open results","confetti ready",1,controls[0])
        self.g.assign(controls[0],"confetti ready",0)
        for i in range(70):
            group=f"art/confetti {i+1:02}"
            x = rng.uniform(70,490)
            y = rng.uniform(338,462)
            fall = rng.randint(173,275)
            travel = rng.randint(-59,59)
            index=(9,18,0)[i%3]
            self.sprite(scene,f"confetti_particles#{index}",x,y+1800,rng.randrange(5,12),11,(self.g.group(group),),3,20)
            self.g.toggle(controls[0],group,True)
            self.g.move(controls[0],group,0,-1800)
            self.g.move("results/fall",group,travel,-fall,rng.uniform(.65,1.10))
            self.g.move(controls[1],group,-travel,fall+1800)
            self.g.toggle(controls[1],group,False)
        self.g.spawn(controls[0],"results/fall",.02)
        self.g.spawn(controls[0],controls[1],1.18)
        self.g.assign(controls[1],"confetti ready",1)

    def wirehitboxes(self):
        self.g.compare("input/click","menu transition",0,"input/check cover")
        self.g.compare("input/check cover","box opening",0,"input/ready")
        for scene,targets in self.hitboxes.items():
            self.g.compare("input/ready","scene",states[scene],f"{scene}/hit dispatch")
            for n,(label,left,bottom,right,top,action) in enumerate(targets):
                event=f"{scene}/check {n+1:02}"
                hit=f"{scene}/{n+1:02} {label}"
                edges=((left+pointeroriginx,"mouse x",1),(right+pointeroriginx,"mouse x",2),
                       (bottom+pointeroriginy,"mouse y",1),(top+pointeroriginy,"mouse y",2))
                self.g.spawn(f"{scene}/hit dispatch",event)
                self.g.compare(event,"scene",states[scene],hit)
                contact = hit
                for i,(value,item,mode) in enumerate(edges):
                    link=f"{contact} edge {i+1}"
                    self.g.compare(hit,item,math.floor(value),link,mode)
                    hit=link
                commit = f"{contact} commit"
                self.g.spawn(hit,commit,.01)
                self.g.compare(commit,"scene",states[scene],action)

    def build(self):
        hidden = self.g.tint("142a32",0)
        for x,y in ((-34,105),(34,105),(0,137)):
            self.g.object(1,x,y,{21:hidden,22:hidden,121:1,134:1})
        self.g.object(1268,0,420,{51:self.g.group("boot/start"),63:.01})
        self.g.trigger("boot/start",2899,{161:1,162:1,165:1,195:1,532:1})
        self.g.trigger("boot/start",3605,{417:1,432:0})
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
        for origin in ("levels","pause","results","rainbow"):
            self.g.spawn(f"{origin}/loading timer","loading/open rainbow",.5)
        for node,entries in list(self.g.pending.items()):
            if any(kind==1817 and props.get(80)==self.g.item("scene") and props.get(77)==states["loading"]
                   for kind,props in entries):
                self.g.spawn(node, f"{node.split('/')[0]}/loading timer")
        self.route("loading","rainbow")
        from .shelf import parkcaptions, parkroundsprites
        parkroundsprites(self)
        parkcaptions(self)
        self.wirehitboxes()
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
        self.g.text(f"inf_inp:2 mouseX {self.g.item('mouse x')}",700,1570)
        self.g.text(f"inf_inp:2 mouseY {self.g.item('mouse y')}",700,1545)
        self.g.text(f"inf_inp:1 leftMouse 1 {self.g.group('input/click')}",700,1520)
        self.g.labels(lambda event:event.split("/")[0])
        return self.g


#//////////////////////////////////////////////////////////////////////#


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--data",type=Path,default=defaultdata)
    parser.add_argument("--fixture",action="store_true")
    parser.add_argument("--english-test",action="store_true")
    parser.add_argument("--font6",action="store_true")
    parser.add_argument("--name",help="level name shown in the local level list")
    args = parser.parse_args()
    compiled=demo(args.data,args.english_test,args.font6).build()
    title = "Cardboard font 6" if args.font6 else "Cardboard menus"
    if args.fixture:
        title = "Swipe test"
    export(args.output,args.name or title,compiled.objects,compiled.colors,font=5 if args.font6 else None)
    print(f"{len(compiled.objects)} objects, {len(compiled.groups)} groups")
