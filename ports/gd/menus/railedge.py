import math

from .prototype import camera_bottom, camera_height, camera_width, originx, originy, pointeroriginy


def build(g):
    cells="rail/press strips"
    down="rail/strip down"
    left="rail/strip exit"
    reset="rail/strip reset"
    moved="rail/strip moved"
    state="rail/press edge"
    block=8120
    leftedge=math.floor(originx)-1
    rightedge=math.ceil(originx+camera_width)+1
    bottom=math.floor(pointeroriginy+camera_bottom)-1
    top=math.ceil(pointeroriginy+camera_bottom+camera_height)+1
    for axis in "xy":
        horizontal=axis=="x"
        shelf="rail/strip shelf "+axis
        shift=-4700 if horizontal else -5200
        g.move("boot/start",shelf,0,-shift)
        start,end=(leftedge,rightedge) if horizontal else (bottom,top)
        for coordinate in range(start,end):
            x,y=(coordinate+.5,(bottom+top)/2) if horizontal else ((leftedge+rightedge)/2,coordinate+.5)
            width,height=(1.02,top-bottom) if horizontal else (rightedge-leftedge,1.02)
            g.object(1816,x,y+originy-pointeroriginy+shift,{57:f"{g.group(cells)}.{g.group(shelf)}",80:block,128:width/30,129:height/30,155:1})
    quiet=g.group("rail/strip enter")
    g.text(f"inf_inp:3 {block} {quiet} {g.group(left)} {g.group(down)} {g.group(reset)} 0 0",700,1340)
    desktop="rail/desktop ready"
    g.text(f"inf_inp:2 modLoadedPC {g.group(desktop)}",700,1315)
    g.assign(desktop,"rail/desktop",1)
    g.toggle("boot/start",cells,False)
    g.toggle("rail/enable press strips",cells,True)
    g.assign(down,state,1)
    g.compare(left,state,1,moved)
    g.assign(moved,state,2)
    for event in (reset,"game/release","game/prepare","game/step"):
        g.assign(event,state,0)

