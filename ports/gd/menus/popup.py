from functools import lru_cache
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from shapely import LineString,Polygon,make_valid

from .trace import objects
from .tutorials import splitcaption


root = Path(__file__).resolve().parents[3]


@lru_cache(maxsize=1)
def paper():
    meta = json.loads((root/"content/images/menu_popup.json").read_bytes())["frames"][0]
    frame = meta["frame"]
    x,y,w,h = (frame[key] for key in ("x","y","w","h"))
    with Image.open(root/"content/images/menu_popup.png") as sheet:
        image = sheet.crop((x,y,x+w,y+h)).convert("RGBA").resize((w//2,h//2),Image.Resampling.LANCZOS)
    rgba = np.asarray(image)
    rgb = cv2.bilateralFilter(rgba[:,:,:3].copy(),5,8,3)
    light = cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    alpha = rgba[:,:,3]
    levels = (0,32,58,80,99,112,120,125,130,135,140,145,150,156,164,174,186,204)
    shapes = []
    for i,low in enumerate(levels):
        high = levels[i+1] if i+1<len(levels) else 256
        swatch = rgb[(light>=low)&(light<high)&(alpha>180)]
        if not len(swatch):
            continue
        color = bytes(np.median(swatch,axis=0).astype("uint8")).hex()
        mask = ((alpha>100)&(light>=low)).astype("uint8")
        contours,tree = cv2.findContours(mask,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
        if tree is None:
            continue
        simplified = []
        for contour in contours:
            simplified.append(cv2.approxPolyDP(contour,.65 if low<80 else .85,True).reshape(-1,2))
        for k,(_,_,child,parent) in enumerate(tree[0]):
            if parent>=0 or len(simplified[k])<3 or cv2.contourArea(contours[k])<7:
                continue
            holes = []
            while child>=0:
                if len(simplified[child])>=3 and cv2.contourArea(contours[child])>=7:
                    holes.append(simplified[child])
                child=tree[0,child,0]
            shape = make_valid(Polygon(simplified[k]))
            for hole in holes:
                shape = shape.difference(make_valid(Polygon(hole)))
            if not shape.is_empty:
                shapes.append((i,color,shape))
    signal = light.astype("float32")-cv2.GaussianBlur(light.astype("float32"),(0,0),3)
    sample = signal[22:29].mean(axis=0)
    starts = [x for x in range(15,382) if sample[x]>5 and sample[x]==max(sample[x-4:x+5])]
    for start in starts:
        previous = start
        line = []
        for y in range(19,377,4):
            section = signal[y-1:y+2,previous-3:previous+4].mean(axis=0)
            previous += int(np.argmax(section))-3
            line.append((previous+.5,y+.5))
        for j in range(0,len(line)-1,12):
            points = line[j:j+13]
            if len(points)<2:
                continue
            pixels = [rgba[int(y),int(x),:3] for x,y in points]
            color = bytes(np.median(pixels,axis=0).astype("uint8")).hex()
            stroke = LineString(points).simplify(.45).buffer(.67,cap_style="flat",join_style="mitre")
            shapes.append((18,color,stroke))

    return meta["spriteSourceSize"],shapes


def drawpopup(demo):
    g=demo.g
    scene="quit"
    source,shapes=paper()
    scale = 320/1440
    origin = complex(source["x"]*scale,366-source["y"]*scale+demo.park[scene])
    for depth,color,shape in shapes:
        tint = g.tint(color)
        for data in objects(shape,scale*2,origin,tint):
            values = data.rstrip(";").split(",")
            row = {int(k):float(v) if "." in v else int(v) for k,v in zip(values[::2],values[1::2],strict=True)}
            row.update({57:demo.viewgroup(scene),24:9,25:-910+depth,64:1,67:1,96:1,121:1,134:1})
            g.objects.append(row)
    for code in demo.locales:
        question = demo.translations[code]["quitprompt"]
        lines = splitcaption(question,153,17.3,code)
        if code=="en":
            lines = ["Are you sure you want","to quit?"]
        hidden = demo.langpark[code] if code!="en" else 0
        groups = f"{demo.viewgroup(scene)}.{g.group('locale/'+code)}.{g.group('art/quit question')}"
        for i,line in enumerate(lines):
            y=245.4+(len(lines)-1)*12.3-i*24.6
            for row in demo.textrows(line,286.2,y+demo.park[scene]+hidden,17.3,g.tint("ffffff"),155,code,g.tint("000000")):
                g.objects.append({**row,57:groups,24:9,121:1,134:1})
    lines = ("These sound effects","aren't great. Are you sure","you want to enable them?")
    for i,line in enumerate(lines):
        demo.label(scene,line,286.2,268-i*20,13.5,153,False,("art/sound question",))
    for label,y,action in (("yes",178.8,"quit/yes"),("no",139.6,"quit/no")):
        demo.button(scene,label,286.2,y,164.9,39,action,caption=False,art="menu_buttons#0")
        demo.label(scene,label,286.2,y-.65,17.5,150)

