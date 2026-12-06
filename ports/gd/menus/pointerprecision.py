import math
from types import SimpleNamespace

from .gameplay import roundbuilder
from .prototype import camera_height, camera_width, originy, pointeroriginy


def build(g,mouse,cx,cy):
    builder=SimpleNamespace(g=g)
    node="cursor/read physical pointer"
    g.compare("game/before physics","cursor/source",0,node)
    g.pending["game/before physics"].insert(0,g.pending["game/before physics"].pop())
    ymin=math.floor(cy-camera_height/2)-2
    ymax=math.ceil(cy+camera_height/2)+2
    xmin=math.floor(cx-camera_width/2)-2
    xmax=math.ceil(cx+camera_width/2)+2
    for column,axis in enumerate("xy"):
        horizontal=axis=="x"
        start,end,crossstart,crossend=(xmin,xmax,ymin,ymax) if horizontal else (ymin,ymax,xmin,xmax)
        stripe=7900+4*column
        for position in range(start,end+1):
            for edge in range(crossstart,crossend,64):
                length=min(64,crossend-edge)
                center=edge+length/2
                x,y=(position,center) if horizontal else (center,position)
                w,h=(.035,length+.0625) if horizontal else (length+.0625,.035)
                g.object(1816,x,y+originy-pointeroriginy,{80:stripe+position%4,128:w/30,129:h/30,155:1})
        for step in range(-24,25):
            sensor=7910+column*49+step+24
            dx,dy=(-step/16,0) if horizontal else (0,-step/16)
            g.object(1816,600+dx,1440+dy,{57:g.group(mouse),80:sensor,94:1,128:.001,129:.001,155:1})
        calc=roundbuilder.calc
        calc(builder,node,"cursor/stripe quotient","mouse "+axis,factor=4,divide=True,rounding=2)
        calc(builder,node,"cursor/stripe multiple","cursor/stripe quotient",factor=4)
        calc(builder,node,"cursor/stripe phase","mouse "+axis,2,"cursor/stripe multiple")
        for phase in range(4):
            read=f"cursor/read stripe {axis} {phase}"
            g.compare(node,"cursor/stripe phase",phase,read)
            for step in range(-24,25):
                hit=f"cursor/fraction {axis} {step}"
                sensor=7910+column*49+step+24
                g.trigger(read,3609,{80:sensor,95:stripe+phase,51:g.group(hit)})
                if hit not in g.pending:
                    g.assign(hit,"cursor/residual "+axis,step)
