import argparse
import colorsys
import json
import math
from pathlib import Path
import random

from .graph import export, graph


root = Path(__file__).resolve().parents[3]
defaultdata = root / ".claude/gd/textures/review/data"
screens = ("home","box","levels","settings","language","about","loading","rainbow","pause","results")
states = {name:i+1 for i,name in enumerate(screens)}
flags = {"ru":4,"de":5,"fr":6,"en":7,"ja":8,"zh":9,"ko":10,"es":11,"pt_br":12,"it":13,"nl":14,"zh_tw":15}
originx = 15
originy = -136
statepark = 1200
swatches = ("e54456","fd8457","fbd55c","61d781","41b8e1","4e72bf","8a66c8")
english = {
    "play":"play","settings":"settings","language":"language","back":"back","pause":"pause",
    "restart":"restart","resume":"resume","exit":"exit","levels":"select level","complete":"level complete",
    "next":"next","previous":"previous","sound":"sound","music":"music","about":"about",
    "cardboard":"cardboard box","loading":"loading","test":"test","finish":"finish",
    "musicon":"music on","soundoff":"sounds off",
}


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
        if bootstrap:
            self.languages,self.translations,self.textrows = {"en":"English"},{},None
        else:
            self.languages,self.translations,self.textrows = locales()
        self.locales = list(self.languages)
        assert self.locales[0]=="en"
        self.park = {scene:3500+i*640 for i,scene in enumerate(screens)}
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
        group = self.viewgroup(scene)
        for width,height,color,z in ((1800,625,"142a32",1),(w,h,"34676a",3),(w-3,h-3,"193d47",3)):
            self.g.rect(x,y+park,width,height,self.g.tint(color),(group,),z)
        self.g.rect(x,y+h/2-3+park,w-4,4,self.g.tint("63c8b6"),(group,),3,1)

    def line(self,scene,y,x=280,w=426):
        self.g.rect(x,y+self.park[scene],w,1,self.g.tint("38666c"),(self.viewgroup(scene),),3,2)

    def label(self,scene,text,x,y,size=11,width=220,locale=True,extra=()):
        foreground = self.g.tint("f4f8ec")
        level = self.viewgroup(scene)
        marks = tuple(self.g.group(group) for group in extra)
        if not locale or self.textrows is None:
            self.g.text(english.get(text,text),x,y+self.park[scene],size/29,foreground,(level,*marks),90,z=7)
            return
        for code in self.locales:
            word = self.translations[code][text]
            hidden = self.langpark[code] if code!="en" else 0
            group = self.g.group("locale/"+code)
            groups = ".".join(map(str,(level,group,*marks)))
            for row in self.textrows(word,x,y+self.park[scene]+hidden,size,colour=foreground,maxwidth=width):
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
                self.g.object(obj,left+cx*scale,top-cy*scale,{
                    4:fx,5:fy,6:angle,21:alpha,24:z,25:order+rank,41:1,
                    43:f"{hue*360:.5f}a{sat:.6f}a{value:.6f}a0a0",57:groups,64:1,67:1,
                    96:1,108:linked,121:1,128:sx*scale,129:sy*scale,134:1,
                })

    def button(self,scene,text,x,y,w,h,action,localized=True,caption=True):
        self.g.rect(x,y+self.park[scene],w,h,self.g.tint("78c5ae"),(self.viewgroup(scene),),5,1)
        self.g.rect(x,y+self.park[scene],w-2,h-2,self.g.tint("275758"),(self.viewgroup(scene),),5,2)
        if caption:
            self.label(scene,text,x,y,min(11,h*.33),w-7,localized)
        self.hitboxes[scene].append((text,x-w/2,y-h/2,x+w/2,y+h/2,action))

    def heading(self,scene,text,back=None):
        self.label(scene,text,282,321,16,265)
        self.line(scene,300)
        if back:
            self.button(scene,"back",109,320,64,25,back)

    def counter(self,scene,x,y,item,scale=.46):
        self.g.object(1615,x,y+self.park[scene],{
            80:self.g.item(item),21:self.g.tint("f4f8ec"),32:scale,24:7,25:92,57:self.viewgroup(scene),121:1,134:1,
        })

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
        return node

    def star(self,scene,x,y,name,lit,size=19):
        groups = (self.viewgroup(scene),self.g.group(name)) if name else (self.viewgroup(scene),)
        color = self.g.tint("ffd15b" if lit else "426b6e")
        self.g.text("*",x,y+self.park[scene],size/29,color,groups,27 if lit else 26,z=7)

    def markedstars(self,index):
        _,x1,y1,_,_,_ = self.hitboxes["levels"][index-1]
        event = f"results/mark {index:02}"
        self.g.compare("results/mark level","level",index,event)
        for n in range(1,4):
            x = x1+34+(n-1)*9
            self.star("levels",x,y1+9,None,False,13)
            group = f"art/level {index:02} star {n}"
            self.star("levels",x,y1+9+statepark,group,True,13)
            self.g.toggle("boot/start",group,False)
            update = f"results/mark {index:02} star {n}"
            earned = f"level {index:02} star {n}"
            self.g.compare(event,"stars",n-1,update,1)
            self.g.compare(update,earned,0,update+" set")
            self.g.assign(update+" set",earned,1)
            self.g.move(update+" set",group,0,-statepark)
            self.g.toggle(update+" set",group,True)

    def drawhome(self):
        scene = "home"
        self.panel(scene)
        self.label(scene,"cardboard",280,311,30,390)
        self.line(scene,277)
        self.button(scene,"play",280,249,190,38,self.route(scene,"box"))
        for label,x,target in (("settings",222,"settings"),("about",338,"about")):
            action = f"home/{label}"
            if target=="settings":
                self.g.assign(action,"settings origin",states["home"])
            self.button(scene,label,x,195,105,31,self.route(scene,target,action))

    def drawbox(self):
        scene = "box"
        self.panel(scene)
        self.heading(scene,"cardboard",self.route(scene,"home"))
        self.button(scene,"cardboard",280,220,232,137,self.route(scene,"levels"),caption=False)
        self.sprite(scene,"bgr_01_cover#0",280,233,210,90)
        self.label(scene,"levels",280,171,11,205)

    def drawlevels(self):
        scene = "levels"
        self.panel(scene)
        for index in range(1,26):
            y,x = divmod(index-1,5)
            action = f"levels/select {index:02}"
            self.g.assign(action,"level",index)
            xx,yy = 137+x*72,276-y*32
            self.button(scene,str(index),xx,yy,60,26,self.route(scene,"loading",action),False,caption=False)
            self.label(scene,str(index),xx-17,yy,9,22,False)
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
        self.label("settings",{"music":"musicon","sound":"sound"}[key],x,y+statepark,10,99,extra=(on,))
        self.label("settings",{"music":"music","sound":"soundoff"}[key],x,y,10,99,extra=(off,))

    def drawsettings(self):
        scene = "settings"
        self.panel(scene)
        self.heading(scene,"settings","settings/return")
        for source in ("home","pause"):
            self.g.compare("settings/return","settings origin",states[source],self.route(scene,source))
        self.button(scene,"language",280,255,240,37,self.route(scene,"language"))
        for key,x in (("music",217),("sound",343)):
            self.button(scene,key,x,190,106,33,f"settings/{key}",caption=False)
            self.audiotoggle(key,x,190)

    def drawlanguage(self):
        scene = "language"
        self.panel(scene)
        self.heading(scene,"language",self.route(scene,"settings"))
        for i,(code,name) in enumerate(self.languages.items()):
            row,col = divmod(i,2)
            x,y = 178+col*203,279-row*24
            action=f"language/select {code}"
            self.button(scene,name,x,y,185,20,action,False,caption=False)
            icon=flags.get(code)
            if icon is not None:
                self.sprite(scene,f"menu_extra_buttons#{icon}",x-70,y,19,14)
            self.label(scene,name,x+9,y,8,138,False)
            if len(self.locales)>1:
                self.changelanguage(code,action,x+83,y)

    def changelanguage(self,code,select,x,y):
        target = self.locales.index(code)
        dot = f"art/language tick {code}"
        tickoffset = 0 if code=="en" else statepark
        self.g.rect(x,y+self.park["language"]+tickoffset,5,5,self.g.tint("ffd15b"),
                    (self.viewgroup("language"),self.g.group(dot)),7,140)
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
        self.panel(scene)
        self.heading(scene,"about",self.route(scene,"home"))
        self.label(scene,"cardboard",280,241,19)
        self.label(scene,"test",280,201,12)
        self.label(scene,"Geometry Dash",280,165,10,180,False)

    def drawtest(self):
        self.panel("loading")
        self.label("loading","loading",280,232,24)
        self.panel("rainbow")
        for i,color in enumerate(swatches):
            self.g.rect(280,342-i*46+self.park["rainbow"],1800,47,
                        self.g.tint(color),(self.viewgroup("rainbow"),),2)
        self.g.rect(280,219+self.park["rainbow"],314,126,self.g.tint("193d47"),
                    (self.viewgroup("rainbow"),),3,6)
        self.label("rainbow","test",267,250,19)
        self.counter("rainbow",328,248,"level")
        for n in range(4):
            event = f"rainbow/stars {n}"
            self.g.assign(event,"stars",n)
            self.button("rainbow",str(n),238+n*28,221,23,19,event,False)
        self.button("rainbow","pause",213,192,104,29,self.route("rainbow","pause"))
        self.button("rainbow","finish",347,192,104,29,self.route("rainbow","results"))
        self.panel("pause")
        self.heading("pause","pause",self.route("pause","rainbow"))
        self.button("pause","resume",280,253,190,34,self.route("pause","rainbow"))
        self.button("pause","restart",215,203,101,31,self.route("pause","loading"))
        action = "pause/settings"
        self.g.assign(action,"settings origin",states["pause"])
        self.button("pause","settings",345,203,101,31,self.route("pause","settings",action))
        self.button("pause","exit",280,155,105,27,self.route("pause","levels"))

    def drawresults(self):
        scene = "results"
        self.panel(scene)
        self.heading(scene,"complete",self.route(scene,"levels"))
        for n in range(1,4):
            x = 280-24+(n-1)*24
            self.star(scene,x,200,None,False,28)
            group = f"art/results star {n}"
            self.star(scene,x,200+statepark,group,True,28)
            self.g.toggle("boot/start",group,False)
            shown = f"results star {n}"
            reset = f"results/park star {n}"
            self.g.compare("rainbow/open results",shown,1,reset)
            self.g.assign(reset,shown,0)
            self.g.move(reset,group,0,statepark)
            self.g.toggle(reset,group,False)
            show = f"results/show star {n}"
            self.g.compare("results/mark level","stars",n-1,show,1)
            self.g.assign(show,shown,1)
            self.g.move(show,group,0,-statepark)
            self.g.toggle(show,group,True)
        self.counter(scene,280,238,"level",.86)
        self.button(scene,"restart",210,154,105,31,self.route(scene,"loading"))
        self.button(scene,"next",350,154,105,31,"results/next")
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
        self.drawhome()
        self.drawbox()
        self.drawlevels()
        self.drawsettings()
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
        scenery = {self.viewgroup(scene):i+1 for i,scene in enumerate(screens)}
        for row in self.g.objects:
            primary = int(str(row.get(57, "0")).split(".")[0])
            if primary in scenery:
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
