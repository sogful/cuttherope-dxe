def build(g,mouse,cx,cy):
    from .gameplay import roundbuilder
    from .prototype import originy, pointeroriginy
    from types import SimpleNamespace
    builder = SimpleNamespace(g=g)
    calc = lambda *args,**kwargs: roundbuilder.calc(builder,*args,**kwargs)
    node = "cursor/read physical pointer"
    board = "cursor/precision grid"
    g.compare("game/before physics","cursor/source",0,node)
    g.pending["game/before physics"].insert(0,g.pending["game/before physics"].pop())
    sensor = 7900
    g.object(1816,600,1440,{57:g.group(mouse),80:sensor,94:1,128:.001,129:.001,155:1})
    for axis,center in (("x",cx),("y",cy)):
        last = "cursor/grid "+axis
        shift = "cursor/shift grid "+axis
        g.assign("boot/start",last,round(center))
        calc(node,"cursor/grid delta","mouse "+axis,2,last)
        calc(node,last,"mouse "+axis)
        calc(node,"cursor/grid travel","cursor/grid delta",absolute=True)
        g.compare(node,"cursor/grid travel",0,shift,1)
        g.trigger(shift,1817,{80:g.item("cursor/grid delta"),77:1024})
        def move(event,units):
            g.move(event,board,units if axis=="x" else 0,units if axis=="y" else 0)
        move(shift,-1024)
        for bit in reversed(range(11)):
            amount = 1<<bit
            event = shift+" "+str(bit)
            g.compare(shift,"cursor/grid delta",amount-1,event,1)
            g.trigger(event,1817,{80:g.item("cursor/grid delta"),77:-amount})
            move(event,amount)
    for column,axis in enumerate("xy"):
        for step in range(-24,25):
            slot = sensor+1+column*49+step+24
            event = f"cursor/fraction {axis} {step}"
            dx,dy = (step/16,0) if axis=="x" else (0,step/16)
            w,h = (1/16,4) if axis=="x" else (4,1/16)
            g.object(1816,cx+dx,cy+dy+originy-pointeroriginy,{57:g.group(board),80:slot,128:w/30,129:h/30,155:1})
            g.trigger(node,3609,{80:sensor,95:slot,51:g.group(event)})
            g.assign(event,"cursor/residual "+axis,step)
