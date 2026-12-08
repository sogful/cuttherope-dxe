import math


def piece(g,kind,x,y,layer,tag,color,sx=1,sy=1,rotation=0,flipx=False,flipy=False):
    g.object(kind,x,y,{4:int(flipx),5:int(flipy),6:rotation,20:layer,21:color,22:color,
                       24:3,57:tag,64:1,67:1,96:1,121:1,128:sx,129:sy,134:1})


def line(g,x,y,length,vertical,layer,tag,color):
    if length<=0:
        return
    count = math.ceil(length/180)
    step = length/count
    for i in range(count):
        offset = (i+.5)*step
        piece(g,468,x if vertical else x+offset,y+offset if vertical else y,
              layer,tag,color,step/30,rotation=90 if vertical else 0)


#//////////////////////////////////////////////////////////////////////#


def cornerlength(dimension):
    if dimension<=60:
        return dimension/2
    return min(30,(dimension-30)/2)


def frame(g,left,top,width,height,layer,tag):
    color = g.tint("ffffff")
    right,bottom = left+width,top-height
    cw,ch = cornerlength(width),cornerlength(height)
    for flipx,x in ((False,left+cw/2),(True,right-cw/2)):
        for flipy,y in ((False,top-ch/2),(True,bottom+ch/2)):
            piece(g,469,x,y,layer,tag,color,cw/30,ch/30,flipx=flipx,flipy=flipy)
    for y in (top-ch/30,bottom+ch/30):
        line(g,left+cw,y,width-2*cw,False,layer,tag,color)
    for x in (left+cw/30,right-cw/30):
        line(g,x,bottom+ch,height-2*ch,True,layer,tag,color)
