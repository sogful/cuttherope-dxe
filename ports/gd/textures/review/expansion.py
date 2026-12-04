import hashlib
import io
import json
import random
from xml.etree import ElementTree as xml

import numpy as np
from PIL import Image

from build import channel, fields, images
from rectangles import join
from variants import atomic, encoded, pack, scale, worldrow
import tracing


def assets():
    packs = json.loads((images.parent / "ctroriginal_packs.json").read_bytes())
    for number in range(2, 5):
        entry = packs[number - 1]
        boxes = str(number)
        yield "menu_pack_selection", [entry["packQuadIndex"]], boxes, "box selection"
        yield "char_supports", [entry["sittingPlatform"]], boxes, "Om Nom platform"
        for name in entry["boxCover"]:
            yield name, None, boxes, "box cover"
        for name in entry["boxBackground"]:
            yield "backgrounds/" + name, [None], boxes, "gameplay background"
    yield "obj_pump", None, "2, 3, 4", "air cushion"
    yield "obj_spider", None, "2, 3", "rope spider"
    yield "obj_hook", range(6, 11), "3, 4", "sliding rope anchor"
    yield "obj_electrodes", None, "3, 4", "electric hazard"
    yield "obj_hat", None, "4", "magic hat"


def seed(image):
    small = image.copy()
    small.thumbnail((360, 360), Image.Resampling.LANCZOS)
    prep = tracing.prepare(np.asarray(small))
    for preset in tracing.presets(12, random.Random(42), prep):
        rows = join(tracing.trace(prep, preset, 1600))
        if rows:
            factor = image.width / small.width
            return [[row[0], row[1]*factor, row[2]*factor, row[3]*factor, row[4]*factor, *row[5:]] for row in rows]
    raise ValueError("could not trace expansion frame")


#//////////////////////////////////////////////////////////////////////#


def expansiongallery(private):
    folder = private / "expansion"
    root = folder / "data"
    index = root / "index.json"
    level = folder / "expansion.gdlvl"
    if index.exists():
        return root, level, json.loads(index.read_bytes())
    frames, world = [], []
    for name, indices, boxes, feature in assets():
        with Image.open(images / (name + ".png")) as file:
            sheet = file.convert("RGBA")
        atlas = None
        if indices != [None]:
            atlas = json.loads((images / (name + ".json")).read_bytes())["frames"]
            if isinstance(atlas, dict):
                atlas = sorted(atlas.values(), key=lambda frame: frame["index"])
        for n in range(len(atlas)) if indices is None else indices:
            image = sheet
            if atlas is not None:
                x,y,w,h = (atlas[n]["frame"][key] for key in ("x","y","w","h"))
                image = sheet.crop((x,y,x+w,y+h))
                if atlas[n]["rotated"]:
                    image = image.transpose(Image.Transpose.ROTATE_90)
            group = len(frames) + 1
            rows = seed(image)
            source = f"source/{group}.png"
            path = f"stations/{group}.json"
            stream = io.BytesIO()
            image.save(stream, format="PNG")
            atomic(root / source, stream.getvalue())
            atomic(root / path, encoded({"layers": {str(group): rows}}))
            key = f"{name}#{n if n is not None else 'image'}"
            visible = sum(image.getchannel("A").histogram()[1:])
            frames.append(dict(id=key, name=name, index=n, station=group, width=image.width,
                               height=image.height, source=source, delta=source, previous=None,
                               reusedfrom=None, animated=False, layers=[group], shared=[], added=[group],
                               removed=[], copies=1, objects=len(rows), visiblepixels=visible,
                               changedpixels=visible, removedpixels=0, redundantpixels=0, geometry=path,
                               boxes=boxes, feature=feature))
            template = {"57":str(group),"108":str(group),"41":"1","64":"1","67":"1","96":"1","121":"1"}
            world.extend(worldrow(template,row,200+(group%8)*800,200+(group//8)*600,scale(name,n)) for row in rows)
    colors = [channel(255,0,0,i,i) for i in range(1,256)]
    colors.extend(channel(112,112,112,i) for i in (1000,1001,1009))
    raw = fields("kA2",0,"kA6",13,"kA22",1,"kS38","|".join(colors)+"|")+";".join(world)+";"
    doc = xml.Element("plist",version="1.0",gjver="2.0")
    body = xml.SubElement(doc,"dict")
    title = "Boxes 2 to 4"
    for key,tag,value in (("kCEK","i","4"),("k2","s",title),("k4","s",pack(raw.encode(),3).decode()),
                          ("k13","t",None),("k16","i","1"),("k17","i","22"),("k21","i","2"),("k50","i","51")):
        xml.SubElement(body,"k").text = key
        xml.SubElement(body,tag).text = value
    content = pack(xml.tostring(doc,encoding="utf-8"),1)
    result = dict(level=title, revision=hashlib.sha256(content).hexdigest(), frames=frames, objectcount=len(world))
    atomic(level,content)
    atomic(index,encoded(result))
    return root, level, result
