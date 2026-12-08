from functools import cache
from math import ceil

from .editoroutline import frame
from .gameplay import mapdoc


types = {
    "target": (2,"72be29"), "star": (3,"ffcd31"), "candy": (52,"ec583e"),
    "bubble": (54,"7cd9fa"), "pump": (55,"db7334"), "sock": (56,"7755bb"),
    "spike1": (59,"9eb1ba"), "spike2": (58,"92a8b4"), "spike3": (80,"a2aebf"),
    "spike4": (60,"a5acb5"), "electro": (80,"55baff"), "grab": (100,"43abce"),
    "tutorialtext": (4,"faf4df"),
}
types.update({f"tutorial{n:02}": (4+n,"e2ca9c") for n in range(1,15)})
markerlayer = 43
propertylayer = 44


#//////////////////////////////////////////////////////////////////////#


@cache
def markers(index):
    root = mapdoc(index)
    entries = [entry for layer in root.findall("./layer") for entry in layer
               if "x" in entry.attrib and "y" in entry.attrib]
    original = {(float(entry.get("x")), float(entry.get("y"))) for entry in entries}
    occupied = set()
    result = []
    for entry in entries:
        x,y = float(entry.get("x")),float(entry.get("y"))
        pos = x,y
        radius = 0
        while pos in occupied:
            radius += 1
            offsets = [(a,b) for a in range(-radius,radius+1) for b in range(-radius,radius+1)
                       if max(abs(a),abs(b))==radius]
            for a,b in sorted(offsets,key=lambda pair:pair[0]**2+pair[1]**2):
                candidate = x+6*a,y+6*b
                if candidate not in occupied and candidate not in original:
                    pos = candidate
                    break
        occupied.add(pos)
        result.append((entry,*pos,types[entry.tag.lower()][0]))
    return tuple(result)


def rooms(left,top):
    sizes = []
    for index in range(1,101):
        size = mapdoc(index).find("./layer/map")
        sizes.append(tuple(int(size.get(key)) for key in ("width","height")))
    x = left
    for col in range(10):
        y = top
        for row in range(10):
            index = 1+(row//5*2+col//5)*25+row%5*5+col%5
            width,height = sizes[index-1]
            yield index,x,y,width,height
            y -= height+65
        x += max(sizes[(r//5*2+col//5)*25+r%5*5+col%5][0] for r in range(10))+50


#//////////////////////////////////////////////////////////////////////#


def draw(g,left,top,tag):
    from . import livedata
    occupied = {row[108] for row in g.objects if 108 in row}
    links = (n for n in range(1,10000) if n not in occupied)
    white = g.tint("ffffff")
    g.roommarkers = {}
    right = left
    for index,x,y,width,height in rooms(left,top):
        g.roommarkers[index] = x,y,width,height
        right = max(right,x+width)
        frame(g,x,y,width,height,markerlayer,tag)
        livedata.sensors(g,index,x,y,width,height)
        box,room = divmod(index-1,25)
        g.text(f"{box+1}-{room+1}",x+width/2,y+15,.62,white,(tag,))
        g.objects[-1][20] = markerlayer
        for entry,dx,dy,kind in markers(index):
            color = g.tint(types[entry.tag.lower()][1])
            attrs = {k:v for k,v in entry.attrib.items() if k not in ("x","y","angle")}
            linked = next(links)
            angle = entry.get("angle","0")
            rotation = 0 if angle=="-" else float(angle)
            livedata.probe(g,index,entry,x+dx,y-dy,linked)
            g.object(1816,x+dx,y-dy,{80:kind,6:rotation,21:color,
                                     20:markerlayer,32:.22,108:linked})
            g.rect(x+dx,y-dy,7.5,7.5,color,(tag,),z=-1,angle=rotation)
            g.objects[-1].update({20:markerlayer,108:linked})
            if attrs:
                fields = [f"{key}={value}" for key,value in attrs.items()]
                text = "\n".join(" ".join(fields[i:i+2]) for i in range(0,len(fields),2))
                g.text(text,x+dx,y-dy,.16,white,(tag,))
                g.objects[-1].update({20:propertylayer,108:linked})
    return ceil(right)
