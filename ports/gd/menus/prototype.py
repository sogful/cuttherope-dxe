import argparse
import colorsys
import json
import math
from pathlib import Path
import random

from .graph import export, graph


root = Path(__file__).resolve().parents[3]
defaultdata = root / ".claude/gd/textures/review/data"
screens = ("home","box","levels","settings","language","about","loading","rainbow","pause","results","reset")
states = {name:i+1 for i,name in enumerate(screens)}
navigation_screens = {"box","levels","settings","language","about","pause","results","reset"}
flags = {"ru":4,"de":5,"fr":6,"en":7,"ja":8,"zh":9,"ko":10,"es":11,"pt_br":12,"it":13,"nl":14,"zh_tw":15}
originx = 15
originy = -136
statepark = 1200
camera_width = 569
camera_height = 320
camera_bottom = 46
windows_art_scale = camera_width / 2560
ink = "34231b"
paper = "efd2a4"
edge = "9b623e"
cream = "fff4da"
swatches = ("e54456","fd8457","fbd55c","61d781","41b8e1","4e72bf","8a66c8")


def locales():
    from .languages import languageoptions, menulabels
    from .menutext import textrows
    return languageoptions(),menulabels(),textrows


#//////////////////////////////////////////////////////////////////////#


class demo:
    def __init__(self,data,bootstrap=False):
        self.g = graph()
        self.data = data
        catalog = json.loads((data/"index.json").read_bytes())
        self.catalog = {frame["id"]:frame for frame in catalog["frames"]}
        self.stationcache = {}
        self.languages,self.translations,self.textrows = locales()
        if bootstrap:
            self.languages = {"en":self.languages["en"]}
        self.locales = list(self.languages)
        assert self.locales[0]=="en"
        self.park = {scene:3500+i*640 for i,scene in enumerate(screens)}
        self.park.update(backdrop=10400,navigation=11100)
        self.langpark = {code:12000+i*690 for i,code in enumerate(self.locales)}
        self.hitboxes = {scene:[] for scene in screens}
        self.g.item("scene")
        self.g.item("level")
        self.g.item("language")
        self.g.item("mouse x")
        self.g.item("mouse y")

    def viewgroup(self,scene):
        return self.g.group("art/"+scene)

    def panel(self,scene,x=280,y=232,w=480,h=225):
        park = self.park[scene]
        groups = (self.viewgroup(scene),)
        self.g.rect(x+2,y-4+park,w+2,h+2,self.g.tint("4c291d",.28),groups,1)
        self.g.rect(x,y+park,w,h,self.g.tint(edge),groups,1,1)
        self.g.rect(x,y+park,w-3,h-3,self.g.tint(paper,.94),groups,1,2)
        self.g.rect(x,y+h/2-3+park,w-4,2,self.g.tint("fcdfb2"),groups,1,3)

    def line(self,scene,y,x=280,w=426):
        self.g.rect(x,y+self.park[scene],w,1,self.g.tint(edge,.62),(self.viewgroup(scene),),3,2)

    def label(self,scene,text,x,y,size=11,width=220,locale=True,extra=(),color=ink):
        foreground = self.g.tint(color)
        level = self.viewgroup(scene)
        marks = tuple(self.g.group(group) for group in extra)
        for code in self.locales if locale else (None,):
            word = self.translations[code][text] if code else text
            hidden = self.langpark[code] if code and code!="en" else 0
            language = (self.g.group("locale/"+code),) if code else ()
            groups = ".".join(map(str,(level,*language,*marks)))
            for row in self.textrows(word,x,y+self.park[scene]+hidden,size,
                                     colour=foreground,maxwidth=width,language=code):
                self.g.objects.append({**row,57:groups,24:7,25:90,121:1,134:1})

    def sprite(self,scene,key,x,y,width,height,extra=(),z=5,order=4):
        frame = self.catalog[key]
        if frame["geometry"] not in self.stationcache:
            self.stationcache[frame["geometry"]] = json.loads((self.data/frame["geometry"]).read_bytes())["layers"]
        layers = self.stationcache[frame["geometry"]]
        scale = min(width/frame["width"],height/frame["height"])
        left = x-frame["width"]*scale/2
        top = y+frame["height"]*scale/2+self.park[scene]
        linked = self.g.group("object/"+scene+"/"+key+"/"+str(len(self.g.objects)))
        groups = ".".join(map(str,(self.viewgroup(scene),*extra)))
        for layer in frame["layers"]:
            base = sorted(layers[str(layer)],key=lambda row:(row[12],row[13],row[14]))
            for row in base:
                obj,cx,cy,sx,sy,angle,fx,fy,r,g,b,alpha,_,rank,_ = row
                hue,sat,value = colorsys.rgb_to_hsv(r/255,g/255,b/255)
                orientation = {key:value for key,value in ((4,fx),(5,fy),(6,angle)) if value}
                self.g.object(obj,left+cx*scale,top-cy*scale,{
                    **orientation,21:alpha,24:z,25:order+rank,41:1,
                    43:f"{hue*360:.4f}a{sat:.5f}a{value:.5f}a0a0",57:groups,64:1,67:1,
                    96:1,108:linked,121:1,128:sx*scale,129:sy*scale,134:1,
                })

    def button(self,scene,text,x,y,w,h,action,localized=True,caption=True,art=None):
        color = ink
        area = w-10
        if art:
            frame = self.catalog[art]
            scale = min(w/frame["width"],h/frame["height"])
            w = frame["width"]*scale
            h = frame["height"]*scale
            area = w-14
            color = cream
            self.sprite(scene,art,x,y,w,h)
        else:
            groups = (self.viewgroup(scene),)
            self.g.rect(x,y+self.park[scene],w,h,self.g.tint(edge),groups,3,4)
            self.g.rect(x,y+self.park[scene],w-2,h-2,self.g.tint("fae2bb"),groups,3,5)
        if caption:
            size = min(16.5,h*.43) if art else min(13,h*.38)
            self.label(scene,text,x,y,size,area,localized,color=color)
        self.hitboxes[scene].append((text,x-w/2,y-h/2,x+w/2,y+h/2,action))

    def heading(self,scene,text,back=None):
        self.panel(scene,y=321,w=480,h=38)
        self.label(scene,text,282,321,18,265)
        if back:
            self.hitboxes[scene].append(("back",77,307.5,141,332.5,back))

    def navigation(self):
        self.sprite("navigation","menu_extra_buttons#0",90,320,24,24)
        self.label("navigation","back",119,320,9,36)
        self.g.toggle("boot/start","art/navigation",False)

    def levelnumber(self,scene,x,y,size):
        refresh = f"{scene}/refresh number"
        select = f"{scene}/select number"
        self.g.spawn(refresh,select,.02)
        for place,digits,position in (("ones",range(10),x),("tens",(1,2),x-size*.71)):
            shown = f"{scene} {place} shown"
            for digit in digits:
                group = f"art/{scene} {place} {digit}"
                park = f"{scene}/park {place} {digit}"
                show = f"{scene}/show {place} {digit}"
                self.label(scene,str(digit),position,y+statepark,size,size*.70,False,(group,))
                self.g.toggle("boot/start",group,False)
                self.g.compare(refresh,shown,digit+1,park)
                self.g.move(park,group,0,statepark)
                self.g.toggle(park,group,False)
                self.g.assign(park,shown,0)
                self.g.move(show,group,0,-statepark)
                self.g.toggle(show,group,True)
                self.g.assign(show,shown,digit+1)
        for value in range(1,26):
            tens,ones = divmod(value,10)
            present = f"{scene}/number {value}"
            self.g.compare(select,"level",value,present)
            self.g.spawn(present,f"{scene}/show ones {ones}")
            if tens:
                self.g.spawn(present,f"{scene}/show tens {tens}")

    def backdrop(self):
        scene = "backdrop"
        center = camera_width/2
        self.sprite(scene,"menu_bgr#0",center,camera_bottom+camera_height/2,camera_width,camera_height,z=-3)
        footer = self.catalog["menu_bgr#1"]
        height = camera_width*footer["height"]/footer["width"]
        self.sprite(scene,"menu_bgr#1",center,camera_bottom+height/2,camera_width,height,z=-1)

    def route(self,source,target,action=None):
        node = action or f"{source}/open {target}"
        if node in self.g.routes:
            assert self.g.routes[node]==(source,target)
            return node
        self.g.routes[node] = (source,target)
        self.g.move(node,"art/"+source,0,self.park[source])
        self.g.toggle(node,"art/"+source,False)
        self.g.assign(node,"scene",states[target])
        self.g.toggle(node,"art/"+target,True)
        self.g.move(node,"art/"+target,0,-self.park[target])
        if target in ("rainbow","results"):
            self.g.spawn(node,f"{target}/refresh number",.02)
        source_nav = source in navigation_screens
        target_nav = target in navigation_screens
        if source_nav != target_nav:
            offset = -self.park["navigation"] if target_nav else self.park["navigation"]
            self.g.move(node,"art/navigation",0,offset)
            self.g.toggle(node,"art/navigation",target_nav)
        backdrop = "art/backdrop"
        if target == "rainbow":
            self.g.move(node,backdrop,0,self.park["backdrop"])
            self.g.toggle(node,backdrop,False)
        elif source == "rainbow":
            self.g.toggle(node,backdrop,True)
            self.g.move(node,backdrop,0,-self.park["backdrop"])
        return node

    def tilestar(self,x,y,lit,group=None):
        identities = (self.viewgroup("levels"),) if group is None else (self.viewgroup("levels"),group)
        groups = ".".join(map(str,identities))
        for row in self.levelstars[lit]:
            self.g.objects.append({
                **row, 2:row[2]+x, 3:row[3]+y+self.park["levels"],
                24:7, 25:27, 57:groups, 121:1, 134:1,
            })

    def markedstars(self,index):
        _,x1,y1,_,_,_ = self.hitboxes["levels"][index-1]
        event = f"results/mark {index:02}"
        self.g.compare("results/mark level","level",index,event)
        for n in range(1,4):
            x = x1+34+(n-1)*9
            self.tilestar(x,y1+12,False)
            group = f"art/level {index:02} star {n}"
            self.tilestar(x,y1+12+statepark,True,self.g.group(group))
            self.g.toggle("boot/start",group,False)
            update = f"results/mark {index:02} star {n}"
            earned = f"level {index:02} star {n}"
            self.g.compare(event,"stars",n-1,update,1)
            self.g.compare(update,earned,0,update+" set")
            self.g.assign(update+" set",earned,1)
            self.g.move(update+" set",group,0,-statepark)
            self.g.toggle(update+" set",group,True)
            clear = f"reset/clear {index:02} star {n}"
            self.g.compare("reset/confirm",earned,1,clear)
            self.g.assign(clear,earned,0)
            self.g.move(clear,group,0,statepark)
            self.g.toggle(clear,group,False)

    def sleeve(self,scene,x,y,height):
        sleeve = "menu_pack_selection#0"
        scale = height/self.catalog[sleeve]["height"]
        candy = 125*scale
        self.sprite(scene,"menu_logo_new#0",x+2*scale,y-100.5*scale,candy,candy,z=3)
        self.sprite(scene,sleeve,x,y,height,height)

    def drawhome(self):
        scene = "home"
        self.panel(scene,x=202,y=232,w=310,h=194)
        self.label(scene,"cardboard",202,293,24,243)
        self.line(scene,273,x=202,w=198)
        play = self.catalog["menu_buttons#0"]
        self.button(scene,"play",202,243,play["width"]*windows_art_scale,play["height"]*windows_art_scale,
                    self.route(scene,"box"),art="menu_buttons#0")
        for label,x,target in (("settings",151,"settings"),("about",253,"about")):
            action = f"home/{label}"
            if target=="settings":
                self.g.assign(action,"settings origin",states["home"])
            else:
                self.g.assign(action,"credits origin",states["home"])
            self.button(scene,label,x,185,98,35,self.route(scene,target,action),art="menu_buttons#3")
        self.sleeve(scene,426,235,157)

    def drawbox(self):
        scene = "box"
        self.heading(scene,"cardboard",self.route(scene,"home"))
        self.button(scene,"cardboard",280,222,232,149,self.route(scene,"levels"),caption=False)
        height = self.catalog["menu_pack_selection#0"]["height"] * windows_art_scale
        self.sleeve(scene,280,236,height)
        self.sprite(scene,"menu_buttons#0",280,166,160,34)
        self.label(scene,"levels",280,166,10,125,color=cream)

    def drawlevels(self):
        from .menutext import textrows

        self.levelstars = {
            lit:textrows("★",0,0,6,colour=self.g.tint(color))
            for lit,color in ((False,"a36f4b"),(True,"e59518"))
        }
        scene = "levels"
        self.panel(scene,y=212,w=404,h=172)
        for index in range(1,26):
            y,x = divmod(index-1,5)
            action = f"levels/select {index:02}"
            self.g.assign(action,"level",index)
            xx,yy = 137+x*72,276-y*32
            self.button(scene,str(index),xx,yy,60,26,self.route(scene,"loading",action),False,caption=False)
            self.sprite(scene,"menu_level_ui#0",xx-17,yy,25,25)
            self.label(scene,str(index),xx-17,yy,9,22,False,color=cream)
        for i in range(25):
            self.markedstars(i+1)
        self.heading(scene,"levels",self.route(scene,"box"))

    def audiotoggle(self,key,x,y):
        on,off = f"art/{key} on",f"art/{key} off"
        for show,hide,mode in ((on,off,1),(off,on,0)):
            event = f"settings/{key} {mode}"
            apply = event+" apply"
            self.g.compare(f"settings/{key}",key,1-mode,event)
            self.g.spawn(event,apply,.01)
            self.g.assign(apply,key,mode)
            self.g.move(apply,show,0,-statepark)
            self.g.move(apply,hide,0,statepark)
            self.g.toggle(apply,show,True)
            self.g.toggle(apply,hide,False)
        self.g.toggle("boot/start",on,False)
        icon = "menu_options_packed#3" if key=="music" else "menu_options_packed#2"
        self.sprite("settings",icon,x-35,y,18,20)
        self.sprite("settings","menu_options_packed#4",x-29,y-5,9,9,
                    (self.g.group(off),),7,16)
        self.label("settings",{"music":"musicon","sound":"sound"}[key],x+10,y+statepark,9,69,extra=(on,))
        self.label("settings",{"music":"music","sound":"soundoff"}[key],x+10,y,9,69,extra=(off,))

    def drawsettings(self):
        scene = "settings"
        self.panel(scene,y=204,w=342,h=172)
        self.heading(scene,"settings","settings/return")
        for source in ("home","pause"):
            self.g.compare("settings/return","settings origin",states[source],self.route(scene,source))
        self.button(scene,"language",280,255,240,37,self.route(scene,"language"),art="menu_buttons#0")
        for key,x in (("music",217),("sound",343)):
            self.button(scene,key,x,190,106,33,f"settings/{key}",caption=False)
            self.audiotoggle(key,x,190)
        self.button(scene,"reset",217,151,119,34,self.route(scene,"reset"),art="menu_buttons#3")
        credits = "settings/credits"
        self.g.assign(credits,"credits origin",states[scene])
        self.button(scene,"about",343,151,119,34,self.route(scene,"about",credits),art="menu_buttons#3")

    def drawreset(self):
        scene = "reset"
        self.panel(scene,y=226,w=446,h=104)
        cancel = self.route(scene,"settings")
        self.heading(scene,"reset",cancel)
        self.label(scene,"reset_prompt",280,252,14,402)
        action = "reset/confirm"
        self.g.assign(action,"level",1)
        self.g.assign(action,"stars",3)
        self.button(scene,"yes",218,199,112,34,self.route(scene,"home",action),art="menu_buttons#3")
        self.button(scene,"no",342,199,112,34,cancel,art="menu_buttons#3")

    def drawlanguage(self):
        scene = "language"
        self.panel(scene,y=220,w=418,h=157)
        self.heading(scene,"language",self.route(scene,"settings"))
        for i,(code,name) in enumerate(self.languages.items()):
            row,col = divmod(i,2)
            x,y = 178+col*203,279-row*24
            action=f"language/select {code}"
            self.button(scene,name,x,y,185,20,action,False,caption=False)
            icon=flags.get(code)
            if icon is not None:
                self.sprite(scene,f"menu_extra_buttons#{icon}",x-70,y,24,17)
            self.label(scene,name,x+9,y,10,138,False)
            if len(self.locales)>1:
                self.changelanguage(code,action,x+83,y)

    def changelanguage(self,code,select,x,y):
        target = self.locales.index(code)
        dot = f"art/language tick {code}"
        tickoffset = 0 if code=="en" else statepark
        self.sprite("language","menu_options_packed#7",x,y+tickoffset,13,13,
                    (self.g.group(dot),),7,14)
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
        scene = "about"
        self.panel(scene,y=222,w=294,h=155)
        self.heading(scene,"about","about/return")
        for origin in ("home","settings"):
            self.g.compare("about/return","credits origin",states[origin],self.route(scene,origin))
        self.sprite(scene,"menu_pack_ui#9",280,245,145,74)
        self.label(scene,"cardboard",280,239,17,235,color=cream)
        self.label(scene,"Geometry Dash",280,171,12,180,False)

    def drawtest(self):
        self.panel("loading",y=233,w=235,h=110)
        self.sprite("loading","menu_pack_ui#3",280,256,29,29)
        self.label("loading","loading",280,209,18)
        band = camera_height/len(swatches)
        for i,color in enumerate(swatches):
            center = camera_bottom+camera_height-band*(i+.5)
            self.g.rect(camera_width/2,center+self.park["rainbow"],camera_width,band,
                        self.g.tint(color),(self.viewgroup("rainbow"),),2)
        self.label("rainbow","test",267,250,19)
        self.levelnumber("rainbow",331,248,18)
        for n in range(4):
            event = f"rainbow/stars {n}"
            self.g.assign(event,"stars",n)
            self.button("rainbow",str(n),238+n*28,221,23,19,event,False)
        self.button("rainbow","pause",213,192,104,29,self.route("rainbow","pause"))
        self.button("rainbow","finish",347,192,104,29,self.route("rainbow","results"))
        self.panel("pause",y=212,w=408,h=167)
        self.sprite("pause","menu_pause#0",280,326,480,62,z=3)
        self.heading("pause","pause",self.route("pause","rainbow"))
        self.button("pause","resume",280,253,190,34,self.route("pause","rainbow"),art="menu_buttons#0")
        self.button("pause","restart",215,203,110,38,self.route("pause","loading"),art="menu_buttons#3")
        action = "pause/settings"
        self.g.assign(action,"settings origin",states["pause"])
        self.button("pause","settings",345,203,110,38,self.route("pause","settings",action),art="menu_buttons#3")
        self.button("pause","exit",280,155,105,27,self.route("pause","levels"))

    def drawresults(self):
        scene = "results"
        self.panel(scene,y=208,w=404,h=172)
        self.heading(scene,"complete",self.route(scene,"levels"))
        self.sprite(scene,"menu_results#15",280,177,254,5)
        for n in range(1,4):
            x = 280+(n-2)*54
            group = f"art/results star {n}"
            empty = f"art/results shadow {n}"
            self.sprite(scene,"menu_results#14",x,214,210*windows_art_scale,203*windows_art_scale,(self.g.group(empty),),5)
            self.sprite(scene,"menu_results#13",x,214+statepark,228*windows_art_scale,218*windows_art_scale,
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
        self.levelnumber(scene,286,266,28)
        self.button(scene,"restart",210,154,108,33,self.route(scene,"loading"),art="menu_buttons#3")
        self.button(scene,"next",350,154,108,33,"results/next",art="menu_buttons#3")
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
            self.sprite(scene,f"confetti_particles#{index}",x,y+1800,rng.randrange(5,12),11,(self.g.group(group),),6,20)
            self.g.toggle(controls[0],group,True)
            self.g.move(controls[0],group,0,-1800)
            self.g.move("results/fall",group,travel,-fall,rng.uniform(.65,1.10))
            self.g.move(controls[1],group,-travel,fall+1800)
            self.g.toggle(controls[1],group,False)
        self.g.spawn(controls[0],"results/fall",.02)
        self.g.spawn(controls[0],controls[1],1.18)
        self.g.assign(controls[1],"confetti ready",1)

    def wirehitboxes(self):
        for scene,targets in self.hitboxes.items():
            self.g.compare("input/click","scene",states[scene],f"{scene}/hit dispatch")
            for n,(label,left,bottom,right,top,action) in enumerate(targets):
                event=f"{scene}/check {n+1:02}"
                hit=f"{scene}/{n+1:02} {label}"
                edges=((left+originx,"mouse x",1),(right+originx,"mouse x",2),
                       (bottom+originy,"mouse y",1),(top+originy,"mouse y",2))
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
        self.g.toggle("boot/start","art/backdrop",True)
        self.g.move("boot/start","art/backdrop",0,-self.park["backdrop"])
        self.drawhome()
        self.drawbox()
        self.drawlevels()
        self.drawsettings()
        self.drawreset()
        self.drawlanguage()
        self.drawabout()
        self.drawtest()
        self.drawresults()
        for origin in ("levels","pause","results"):
            self.g.spawn(f"{origin}/loading timer","loading/open rainbow",.5)
        for node,entries in list(self.g.pending.items()):
            if any(kind==1817 and props.get(80)==self.g.item("scene") and props.get(77)==states["loading"]
                   for kind,props in entries):
                self.g.spawn(node, f"{node.split('/')[0]}/loading timer")
        self.route("loading","rainbow")
        self.wirehitboxes()
        scenery = {self.viewgroup(scene):i+1 for i,scene in enumerate((*screens,"backdrop","navigation"))}
        for row in self.g.objects:
            primary = int(str(row.get(57, "0")).split(".")[0])
            if primary in scenery:
                if row[1] in (914,1615):
                    raise ValueError("native GD text cannot be part of playable menu artwork")
                row[2] += originx
                row[3] += originy
                row[20] = scenery[primary]
        self.g.text(f"inf_inp:2 worldMouseX {self.g.item('mouse x')}",700,1570)
        self.g.text(f"inf_inp:2 worldMouseY {self.g.item('mouse y')}",700,1545)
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
    args = parser.parse_args()
    compiled=demo(args.data,args.english_test).build()
    export(args.output,"Swipe test" if args.fixture else "Cardboard menus",compiled.objects,compiled.colors)
    print(f"{len(compiled.objects)} objects, {len(compiled.groups)} groups")
