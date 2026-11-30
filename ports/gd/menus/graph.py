import base64
import gzip
import math
from pathlib import Path
import xml.etree.ElementTree as xml


def number(value):
    return f"{value:.6f}".rstrip("0").rstrip(".") if isinstance(value,float) else str(value)


def encode(text):
    return base64.urlsafe_b64encode(text.encode()).decode()


def pack(data):
    return base64.urlsafe_b64encode(gzip.compress(data,compresslevel=6,mtime=0)).decode()


def serialize(fields):
    return ",".join(number(part) for pair in fields.items() for part in pair)


def export(output, name, objects, colors, font=None):
    channels = [f"1_{r}_2_{g}_3_{b}_4_-1_5_0_6_{key}_7_{number(alpha)}_8_1"
                for key,(r,g,b,alpha) in sorted(colors.items())]
    header = {"kA2":0,"kA6":13,"kA22":1,"kS38":"|".join(channels)+"|"}
    if font is not None:
        header["kA18"] = font
    raw = serialize(header)+";"
    raw += ";".join(map(serialize,objects))+";"
    doc = xml.Element("plist",version="1.0",gjver="2.0")
    dictionary = xml.SubElement(doc,"dict")
    for key,kind,value in [
        ("kCEK","i",4),("k2","s",name),("k4","s",pack(raw.encode())),("k13","t",None),
        ("k16","i",1),("k17","i",22),("k21","i",2),("k50","i",51)
    ]:
        xml.SubElement(dictionary,"k").text = key
        if value is not None:
            xml.SubElement(dictionary,kind).text = str(value)
        else:
            xml.SubElement(dictionary,kind)
    Path(output).write_text(pack(xml.tostring(doc,encoding="utf-8",xml_declaration=True)),encoding="ascii")


#//////////////////////////////////////////////////////////////////////#


class graph:
    def __init__(self):
        self.objects = []
        self.groups = {}
        self.items = {}
        self.routes = {}
        self.edges = []
        self.pending = {}
        self.colors = {i:(255,0,0,i/255) for i in range(1,256)}
        self.colors.update({1000:(12,23,31,1),1001:(12,23,31,1),1009:(12,23,31,1)})
        self.tints = {}

    def group(self,name):
        if name not in self.groups:
            value = len(self.groups)+1
            if value>9999:
                raise ValueError("too many editor groups")
            self.groups[name] = value
        return self.groups[name]

    def item(self,name):
        return self.items.setdefault(name,len(self.items)+1)

    def tint(self,value,opacity=1):
        key = (value,opacity)
        if key not in self.tints:
            channel = 350+len(self.tints)
            self.tints[key] = channel
            self.colors[channel] = (*bytes.fromhex(value),opacity)
        return self.tints[key]

    def object(self,kind,x,y,fields=None):
        self.objects.append({1:kind,2:x,3:y,**(fields or {})})

    def rect(self,x,y,width,height,color,groups=(),z=5,order=0,angle=0):
        fields = {6:angle,21:color,22:color,24:z,25:order,64:1,67:1,96:1,
                  121:1,128:width/38.4,129:height/38.4,134:1}
        if groups:
            fields[57] = ".".join(map(str,groups))
        self.object(495,x,y,fields)

    def text(self,text,x,y,scale=.35,color=None,groups=(),order=0,z=5):
        props = {31:encode(text),32:scale,24:z,25:order,121:1,134:1}
        if color is not None:
            props[21] = color
        if groups:
            props[57] = ".".join(map(str,groups))
        self.object(914,x,y,props)

    def trigger(self,node,kind,fields):
        self.group(node)
        self.pending.setdefault(node,[]).append((kind,fields))

    def edge(self,source,target,kind,fields,label):
        self.edges.append((source,target,label))
        self.trigger(source,kind,{51:self.group(target),**fields})

    def spawn(self,source,target,delay=0):
        self.edge(source,target,1268,{63:delay},"spawn")

    def compare(self,node,item,value,target,mode=0):
        self.edge(node,target,1811,{80:self.item(item),77:value,88:mode,56:1},"count")

    def assign(self,node,item,value):
        self.trigger(node,1817,{80:self.item(item),77:value,139:1})

    def toggle(self,node,visual,active):
        self.edge(node,visual,1049,{56:int(active)},"toggle")

    def move(self,node,visual,x,y,duration=0):
        self.edge(node,visual,901,{28:x,29:y,10:duration},"move")

    def labels(self,section):
        order = list(dict.fromkeys(self.pending))
        combined = {}
        for key in order:
            combined.setdefault(section(key),[]).append(key)
        offset = 900
        top = 2150
        occupied = 0

        def nextcolumn():
            nonlocal offset,top,occupied
            offset += max(448,occupied)+30
            if offset>29000:
                offset,top = 900,top+940
            occupied = 0

        for title,nodes in combined.items():
            y = top
            self.text(title,offset+224,top+36,.48,self.tint("c4dcdb"))
            for node in nodes:
                triggers = self.pending[node]
                columns = max(9,math.ceil(len(triggers)/19))
                width = min(116+34*len(triggers),max(448,68+32*columns))
                lines = math.ceil(len(triggers)/columns)
                height = 40 + (lines-1)*34
                if y-height<top-810:
                    nextcolumn()
                    y = top
                    self.text(title,offset+224,top+36,.48,self.tint("c4dcdb"))
                x = offset
                occupied = max(width,occupied)
                self.text(f"{self.group(node)}  {node.split('/')[-1]}",x+width/2,y+24,.22,self.tint("edf6f4"))
                shade = self.tint("416c67")
                for yy in (y+15,y+15-height):
                    self.rect(x+width/2,yy,width,1.4,shade,z=3)
                for xx in (x,x+width):
                    self.rect(xx,y+15-height/2,1.4,height,shade,z=3)
                for i,(kind,fields) in enumerate(triggers):
                    xx = x+30+(i%columns)*32
                    yy = y-(i//columns)*34
                    self.object(kind,xx,yy,{57:self.group(node),62:1,87:1,**fields})
                    if i%columns:
                        self.rect(xx-16,yy,8,1.3,shade,z=3)
                        self.object(2900,xx-12,yy,{6:90,21:shade,32:.3})
                    if "51" in fields:
                        self.text(str(fields["51"]),xx,yy-15,.12,self.tint("c4dcdb"))
                    if "80" in fields:
                        self.text(f"i{fields[80]}",xx,yy+11,.11,shade)
                y -= height+38
            nextcolumn()
