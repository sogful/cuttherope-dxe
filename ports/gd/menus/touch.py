def mobile(g,art,left,bottom,width,height,yoffset):
    area = "cursor/touch surface"
    down = "cursor/touch press"
    release = "cursor/touch release"
    visit = "cursor/touch cell"
    ready = "cursor/enable touch"
    g.toggle("boot/start",area,False)
    g.toggle(ready,area,True)
    g.spawn("cursor/mobile ready",ready)
    g.compare("intro/show home","cursor/mobile",1,ready)
    g.assign(down,"cursor/source",2)
    for axis in "xy":
        g.assign(down,"cursor/residual "+axis,0)
    g.assign(down,"cursor/touch held",1)
    g.spawn(down,"input/click")
    g.compare(visit,"cursor/touch held",0,down)
    guard = "cursor/control edge"
    guarded = "cursor/check control touch"
    g.assign(guard,"cursor/control recent",1)
    g.spawn(guard,"cursor/clear control edge",.08)
    g.assign("cursor/clear control edge","cursor/control recent",0)
    for player in (1,2):
        for code in (69,71,73):
            g.object(3604,0,1310+code-69,{430:code,525:player,51:g.group(guard),155:1})
    g.compare("cursor/visit control area","cursor/touch held",0,"cursor/queue control touch")
    g.assign("cursor/queue control touch","cursor/touch held",2)
    g.spawn("cursor/queue control touch",guarded,.04)
    g.compare(guarded,"cursor/touch held",2,"cursor/resolve control touch")
    g.compare("cursor/resolve control touch","cursor/control recent",0,down)
    finish = "cursor/finish touch"
    g.spawn(release,finish,.06)
    g.compare(finish,"cursor/touch held",1,"game/release")
    g.assign(finish,"cursor/touch held",0)
    surface = g.group(area)
    up = g.group(release)
    quiet = g.group("cursor/touch leave cell")
    columns,rows = 32,18
    for col in range(columns):
        x = left+(col+.5)*width/columns
        for row in range(rows):
            y = bottom+(row+.5)*height/rows
            zone = f"touch/cell {col+1} {row+1}"
            index = columns*row+col
            block = 4000+index
            group = g.group(zone)
            g.object(1816,x,y,{57:f"{surface}.{group}",274:group,80:block,
                               128:width/columns/30,129:height/rows/30,155:1})
            g.text(f"inf_inp:3 {block} {group} {quiet} {group} {up} 1 1",
                   -2100+col*8,-550-row*8,.1)
            g.assign(zone,"mouse x",round(x))
            g.assign(zone,"mouse y",round(y+yoffset))
            g.trigger(zone,901,{51:g.group(art),71:group,100:1,10:0})
            controlarea = row<5 and (col<8 or col>=columns-8)
            g.spawn(zone,"cursor/visit control area" if controlarea else visit)
    for i,(x,y,w,h) in enumerate(((left-300,bottom+height/2,600,height+600),
                                    (left+width+300,bottom+height/2,600,height+600),
                                    (left+width/2,bottom-150,width,300),
                                    (left+width/2,bottom+height+150,width,300))):
        block = 4000+columns*rows+i
        g.object(1816,x,y,{57:surface,80:block,128:w/30,129:h/30,155:1})
        g.text(f"inf_inp:3 {block} {quiet} {quiet} {quiet} {up} 1 1",-2100+i*8,-710,.1)
