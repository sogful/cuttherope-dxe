import math
from functools import lru_cache

from PIL import Image


def different(left,right,tolerance):
    return max(abs(a-b) for a,b in zip(left,right))>tolerance


def box(left,top,right,bottom,color,order,size=40):
    return (495,(left+right)/2,(top+bottom)/2,(right-left)/size,(bottom-top)/size,
            0,0,0,*color,255,5,order,0)


#//////////////////////////////////////////////////////////////////////#


@lru_cache(maxsize=768)
def underpaint(source,scale,backdrop=False):
    if scale<=0:
        return ()
    try:
        with Image.open(source) as file:
            image = file.convert("RGBA")
    except FileNotFoundError:
        return ()
    width,height = image.size
    alpha = image.getchannel("A")
    low,high = alpha.getextrema()
    if high<255:
        return ()
    opaque = low==255
    cell = 54 if opaque else 3.5
    columns = min(36,max(1,math.ceil(width*scale/cell)))
    rows = min(28,max(1,math.ceil(height*scale/cell)))
    rgb = image.convert("RGB")
    colors = rgb.resize((columns,rows),Image.Resampling.BOX)
    average = rgb.resize((1,1),Image.Resampling.BOX).getpixel((0,0))
    result = [box(0,0,width,height,average,-2,38.4 if backdrop else 40)] if opaque else []
    margin = max(1,math.ceil(.6/scale))
    xs = [round(i*width/columns) for i in range(columns+1)]
    ys = [round(i*height/rows) for i in range(rows+1)]
    active = {}
    for j,(top,bottom) in enumerate(zip(ys,ys[1:])):
        runs = []
        for i,(left,right) in enumerate(zip(xs,xs[1:])):
            color = colors.getpixel((i,j))
            if opaque:
                if not different(color,average,6):
                    continue
            else:
                guarded = (max(0,left-margin),max(0,top-margin),min(width,right+margin),min(height,bottom+margin))
                if alpha.crop(guarded).getextrema()[0]!=255:
                    continue
            if runs and runs[-1][1]==left and not different(runs[-1][2],color,10):
                runs[-1][1] = right
            else:
                runs.append([left,right,color])
        nextrow = {}
        for left,right,color in runs:
            key = left,right
            if key in active and not different(active[key][1],color,10):
                nextrow[key] = active.pop(key)
            else:
                nextrow[key] = top,color
        for (left,right),(start,color) in active.items():
            result.append(box(left,start,right,top,color,-1))
        active = nextrow
    for (left,right),(start,color) in active.items():
        result.append(box(left,start,right,height,color,-1))
    return tuple(result)
