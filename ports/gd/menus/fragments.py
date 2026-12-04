import math

from . import presentation, roundlayers


def build(builder,mass):
    g = builder.g
    group = "candy/fragments"
    age = "candy/fragment age"
    tick = "candy/fragment tick"
    reset = "candy/clear fragments"
    visible = "candy/fragments visible"
    framecount = 27
    interval = .05
    scale = presentation.unit
    trajectories = ((3,-136,156,-344),(4,-113,214,470),(5,-82,184,-259),
                    (6,-55,121,538),(7,-42,165,-184))
    pieces = []
    for i,(frame,angle,speed,turn) in enumerate(trajectories):
        move = f"candy/piece {i}"
        pivot = move+" pivot"
        ink = move+" ink"
        presentation.quad(builder,"candies/obj_candy_01_new",frame,(mass,group,move,ink),
                          roundlayers.pickupeffect,restore=False)
        groups = [builder.demo.viewgroup("rainbow"),*(g.group(k) for k in (mass,group,move,pivot,"viewport/world"))]
        g.rect(284,206+builder.demo.park["rainbow"],.1,.1,g.tint("000000",0),groups)
        dx = math.cos(math.radians(angle))*speed*scale*interval
        dy = -math.sin(math.radians(angle))*speed*scale*interval
        pieces.append((move,pivot,ink,dx,dy,turn*interval))

    def travel(node,count):
        for move,pivot,ink,x,y,turn in pieces:
            g.move(node,move,x*count,y*count)
            g.trigger(node,1346,{51:g.group(ink),71:g.group(pivot),68:turn*count,10:0})

    def restorebits(source,amount,reverse):
        builder.calc(reset,"candy/rewind bits",source)
        for bit in range(amount):
            weight = 1<<bit
            node = f"{source} rewind {weight}"
            builder.calc(reset,"candy/half","candy/rewind bits",factor=.5,rounding=2)
            builder.calc(reset,"candy/even","candy/half",factor=2)
            builder.calc(reset,"candy/odd","candy/rewind bits",2,"candy/even")
            g.compare(reset,"candy/odd",1,node)
            reverse(node,weight)
            builder.calc(reset,"candy/rewind bits","candy/half")

    fall = [round(.5*500*scale*(i*interval)**2) for i in range(framecount+1)]
    travel(tick,1)
    g.trigger(tick,1817,{80:g.item(age),77:1})
    for i in range(1,len(fall)):
        amount = fall[i]-fall[i-1]
        if amount:
            node = f"candy/fall {amount}"
            g.compare(tick,age,i,node)
            if node not in g.pending:
                g.move(node,group,0,-amount)
                g.trigger(node,1817,{80:g.item("candy/drop"),77:amount})
    g.compare(tick,age,framecount,reset)
    restorebits(age,framecount.bit_length(),lambda node,n:travel(node,-n))
    restorebits("candy/drop",fall[-1].bit_length(),lambda node,n:g.move(node,group,0,n))
    g.assign(reset,age,0)
    g.assign(reset,"candy/drop",0)
    g.assign(reset,visible,0)
    g.trigger(reset,1007,{51:g.group(group),35:0,10:0})
    g.trigger("boot/start",1007,{51:g.group(group),35:0,10:0})
    g.compare("game/prepare",visible,1,reset)
    g.assign("game/popped commit",visible,1)
    g.trigger("game/popped commit",1007,{51:g.group(group),35:1,10:0})
    g.trigger("game/popped commit",1007,{51:g.group(group),35:0,10:3})
    g.compare("animation/in game",visible,1,tick)
