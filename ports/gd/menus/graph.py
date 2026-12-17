import base64
import gzip
import io
import os
import re
from pathlib import Path
import xml.etree.ElementTree as xml


def number(value):
    return f"{value:.6f}".rstrip("0").rstrip(".") if isinstance(value,float) else str(value)


def encode(text):
    return base64.urlsafe_b64encode(text.encode()).decode()


def pack(data):
    return base64.urlsafe_b64encode(gzip.compress(data,compresslevel=6,mtime=0)).decode()


def serialize(fields):
    if fields.get(1) in (495,497):
        fields = {**fields,372:1}
    return ",".join(number(part) for pair in fields.items() for part in pair)


def export(output, name, objects, colors, font=None, description=None, song=None):
    channels = [f"1_{r}_2_{g}_3_{b}_4_-1_5_0_6_{key}_7_{number(alpha)}_8_1"
                for key,(r,g,b,alpha) in sorted(colors.items())]
    header = {"kA2":0,"kA6":13,"kA22":1,"kS38":"|".join(channels)+"|"}
    from .shelf import bounds
    top = bounds(objects)[3]
    if top>90+1000*30:
        raise ValueError(f"editor geometry reaches y={top:.1f} above the dynamic height limit")
    if top>90+80*30:
        header["kA37"] = 1
    if any(row[1]==3604 and row.get(525)==2 for row in objects):
        header["kA10"] = 1
    if font is not None:
        header["kA18"] = font
    compressed = io.BytesIO()
    with gzip.GzipFile(fileobj=compressed,mode="wb",compresslevel=6,mtime=0) as stream:
        stream.write((serialize(header)+";").encode())
        for offset in range(0,len(objects),4096):
            batch = objects[offset:offset+4096]
            stream.write((";".join(map(serialize,batch))+";").encode())
        if callable(description):
            description = description(stream.tell())
    payload = base64.urlsafe_b64encode(compressed.getbuffer()).decode()
    doc = xml.Element("plist",version="1.0",gjver="2.0")
    dictionary = xml.SubElement(doc,"dict")
    if song is not None:
        xml.SubElement(dictionary,"k").text = "k45"
        xml.SubElement(dictionary,"i").text = str(song)
    songs = sorted({int(obj[392]) for obj in objects if obj[1]==1934 and obj.get(392)})
    if songs:
        xml.SubElement(dictionary,"k").text = "k104"
        xml.SubElement(dictionary,"s").text = ",".join(map(str,songs))
    sounds = sorted({int(obj[392]) for obj in objects if obj[1]==3602 and 392 in obj})
    if sounds:
        xml.SubElement(dictionary,"k").text = "k105"
        xml.SubElement(dictionary,"s").text = ",".join(map(str,sounds))
    if any(obj.get(103) for obj in objects):
        xml.SubElement(dictionary,"k").text = "k72"
        xml.SubElement(dictionary,"t")
    if any(obj[1]==2063 for obj in objects):
        xml.SubElement(dictionary,"k").text = "k129"
        xml.SubElement(dictionary,"t")
    if description is not None:
        xml.SubElement(dictionary,"k").text = "k3"
        xml.SubElement(dictionary,"s").text = encode(description)
    for key,kind,value in [
        ("kCEK","i",4),("k2","s",name),("k4","s",payload),("k13","t",None),
        ("k16","i",1),("k17","i",22),("k21","i",2),("k50","i",51)
    ]:
        xml.SubElement(dictionary,"k").text = key
        if value is not None:
            xml.SubElement(dictionary,kind).text = str(value)
        else:
            xml.SubElement(dictionary,kind)
    from tempfile import NamedTemporaryFile

    output = Path(output)
    with NamedTemporaryFile(dir=output.parent,prefix=output.name+".",suffix=".partial",delete=False) as staged:
        staged.write(pack(xml.tostring(doc,encoding="utf-8",xml_declaration=True)).encode("ascii"))
        staged.flush()
        os.fsync(staged.fileno())
    os.replace(staged.name,output)


#//////////////////////////////////////////////////////////////////////#


class graph:
    def __init__(self):
        self.objects = []
        self.groups = {}
        self.groupcount = 0
        self.roomslots = {}
        self.sharedslots = []
        self.roomgates = {}
        self.items = {}
        self.repeatkey = None
        self.routes = {}
        self.edges = []
        self.pending = {}
        self.colors = {i:(255,0,0,i/255) for i in range(1,256)}
        self.colors.update({1000:(12,23,31,1),1001:(12,23,31,1),1009:(12,23,31,1)})
        self.tints = {}

    def group(self,name):
        if name not in self.groups:
            match = re.fullmatch(r"(?:markers/room |rope opening/room |movement/(?:turn )?|tutorial/(?:show|hide) |sling/(?:release|step) )(\d+)(?:[. ].*)?",name)
            if match:
                room = int(match[1])
                gate = self.group(f"level data/enabled {room}")
                self.roomgates[name] = gate
                slot = self.roomslots.get(room,0)
                self.roomslots[room] = slot+1
                if slot==len(self.sharedslots):
                    self.sharedslots.append(self.allocate())
                value = self.sharedslots[slot]
            else:
                value = self.allocate()
            self.groups[name] = value
        return self.groups[name]

    def allocate(self):
        self.groupcount += 1
        if self.groupcount>(9999 if self.repeatkey is None else self.repeatkey-1):
            raise ValueError("too many editor groups")
        return self.groupcount

    def item(self,name):
        if name not in self.items:
            index = len(self.items)+1
            if self.repeatkey is not None and index>=self.repeatkey:
                raise ValueError("too many counter items")
            self.items[name] = index
        return self.items[name]

    def colorchannel(self,key,rgba):
        if key not in self.tints:
            channel = 256+len(self.tints)
            if channel>=1000:
                channel += 15
            self.tints[key] = channel
            self.colors[channel] = rgba
        return self.tints[key]

    def tint(self,value,opacity=1):
        return self.colorchannel((value,opacity),(*bytes.fromhex(value),opacity))

    def object(self,kind,x,y,fields=None):
        self.objects.append({1:kind,2:x,3:y,**(fields or {})})

    def rect(self,x,y,width,height,color,groups=(),z=5,order=0,angle=0,unit=38.4):
        fields = {6:angle,21:color,22:color,24:z,25:order,64:1,67:1,96:1,
                  121:1,128:width/unit,129:height/unit,134:1}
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

    def repeat(self,source,target,instance,gate=None):
        # a distinct remap lets the same spawn run synchronously again within one gd step.
        # the source id is shared by groups and items and must stay unused in both.
        if self.repeatkey is None:
            self.repeatkey = 9999
            if self.groupcount>=self.repeatkey or len(self.items)>=self.repeatkey:
                raise ValueError("no unused id for repeated spawns")
        fields = {51:self.group(target),442:f"{self.repeatkey}.{instance}"}
        if gate is not None:
            fields[57] = f"{self.group(source)}.{self.group(gate)}"
        self.trigger(source,1268,fields)

    def compare(self,node,item,value,target,mode=0):
        self.edge(node,target,1811,{80:self.item(item),77:value,88:mode,56:1},"count")

    def assign(self,node,item,value):
        self.trigger(node,1817,{80:self.item(item),77:value,139:1})

    def toggle(self,node,visual,active):
        self.edge(node,visual,1049,{56:int(active)},"toggle")

    def move(self,node,visual,x,y,duration=0):
        self.edge(node,visual,901,{28:x,29:y,10:duration},"move")

    def labels(self,section):
        for room in self.roomslots:
            gate = f"level data/enabled {room}"
            self.toggle("boot/start",gate,False)
            init = f"level data/load {room}"
            self.toggle(init,gate,True)
            self.pending[init].insert(0,self.pending[init].pop())
            self.toggle(f"level data/clear {room}",gate,False)
        for name,gate in self.roomgates.items():
            for _,fields in self.pending.get(name,()):
                fields[57] = f"{fields.get(57,self.groups[name])}.{gate}"
        from .editorgraph import draw
        draw(self,section)
        from .palette import compact
        compact(self)
