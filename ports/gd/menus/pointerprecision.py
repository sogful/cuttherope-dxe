import math
from types import SimpleNamespace

from .gameplay import roundbuilder
from .prototype import camera_height, camera_width, originy, pointeroriginy


def build(g,mouse,cx,cy):
    builder=SimpleNamespace(g=g)
    node="cursor/read physical pointer"
    surface="cursor/precision surface"
    for event in ("game/ready","pause/open rainbow"):
        g.compare(event,"rail/desktop",1,"cursor/enable precision surface")
    g.toggle("cursor/enable precision surface",surface,True)
    for event,(source,target) in g.routes.items():
        if source=="rainbow" and target!="rainbow":
            g.toggle(event,surface,False)
    sample="cursor/check physical input"
    g.assign("cursor/mouse press","cursor/mouse down",1)
    g.assign("cursor/mouse release","cursor/mouse down",0)
    g.assign("game/prepare","cursor/mouse down",0)
    g.compare("game/before physics","cursor/source",0,sample)
    g.pending["game/before physics"].insert(0,g.pending["game/before physics"].pop())
    roundbuilder.calc(builder,sample,"cursor/sample needed","cursor/mouse down",1,"game/press pending")
    g.compare(sample,"cursor/sample needed",0,node,1)
    ymin=math.floor(cy-camera_height/2)-2
    ymax=math.ceil(cy+camera_height/2)+2
    xmin=math.floor(cx-camera_width/2)-2
    xmax=math.ceil(cx+camera_width/2)+2
    for step in range(-24,25):
        sensor=7910+step+24
        offset=-step/16
        g.object(1816,600+offset,1440+offset,{57:f"{g.group(mouse)}.{g.group(surface)}",80:sensor,94:1,128:.001,129:.001,155:1})
    for column,axis in enumerate("xy"):
        horizontal=axis=="x"
        start,end,crossstart,crossend=(xmin,xmax,ymin,ymax) if horizontal else (ymin,ymax,xmin,xmax)
        stripe=7900+4*column
        shelf="cursor/precision shelf "+axis
        shift=-2700-500*column
        g.move("boot/start",shelf,0,-shift)
        for position in range(start,end+1):
            for edge in range(crossstart,crossend,64):
                length=min(64,crossend-edge)
                center=edge+length/2
                x,y=(position,center) if horizontal else (center,position)
                w,h=(.035,length+.0625) if horizontal else (length+.0625,.035)
                g.object(1816,x,y+originy-pointeroriginy+shift,{57:f"{g.group(shelf)}.{g.group(surface)}",80:stripe+position%4,128:w/30,129:h/30,155:1})
        calc=roundbuilder.calc
        calc(builder,node,"cursor/stripe quotient","mouse "+axis,factor=4,divide=True,rounding=2)
        calc(builder,node,"cursor/stripe multiple","cursor/stripe quotient",factor=4)
        calc(builder,node,"cursor/stripe phase","mouse "+axis,2,"cursor/stripe multiple")
        for phase in range(4):
            read=f"cursor/read stripe {axis} {phase}"
            g.compare(node,"cursor/stripe phase",phase,read)
            for step in range(-24,25):
                hit=f"cursor/fraction {axis} {step}"
                sensor=7910+step+24
                g.trigger(read,3609,{80:sensor,95:stripe+phase,51:g.group(hit)})
                if hit not in g.pending:
                    g.assign(hit,"cursor/residual "+axis,step)
    g.toggle("boot/start",surface,False)
