from functools import lru_cache
import json
import math
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from shapely import LineString,Polygon,make_valid

from .trace import objects
from .tutorials import splitcaption


root = Path(__file__).resolve().parents[3]

soundprompts = {
    "en": "These sound effects aren't great. Are you sure you want to enable them?",
    "ru": "Эти звуковые эффекты не очень удачные. Вы точно хотите их включить?",
    "de": "Diese Soundeffekte sind nicht besonders gut. Möchtest du sie wirklich einschalten?",
    "fr": "Ces effets sonores ne sont pas terribles. Veux-tu vraiment les activer ?",
    "es": "Estos efectos de sonido no son muy buenos. ¿Seguro que quieres activarlos?",
    "it": "Questi effetti sonori non sono un granché. Vuoi davvero attivarli?",
    "nl": "Deze geluidseffecten zijn niet zo goed. Wil je ze echt inschakelen?",
    "pt_br": "Estes efeitos sonoros não são muito bons. Tem certeza de que quer ativá-los?",
    "ja": "この効果音の出来はあまりよくありません。本当に有効にしますか？",
    "ko": "이 효과음은 품질이 썩 좋지 않습니다. 그래도 켜시겠습니까?",
    "zh": "这些音效的效果不太好。你确定要开启吗？",
    "zh_tw": "這些音效的效果不太好。你確定要開啟嗎？",
    "ca": "Aquests efectes de so no són gaire bons. Segur que els vols activar?",
}



@lru_cache(maxsize=1)
def paper():
    meta = json.loads((root/"content/images/menu_popup.json").read_bytes())["frames"][0]
    frame = meta["frame"]
    x,y,w,h = (frame[key] for key in ("x","y","w","h"))
    with Image.open(root/"content/images/menu_popup.png") as sheet:
        image = sheet.crop((x,y,x+w,y+h)).convert("RGBA").resize((w//2,h//2),Image.Resampling.LANCZOS)
    rgba = np.asarray(image)
    rgb = cv2.bilateralFilter(rgba[:,:,:3].copy(),5,8,3)
    gray = cv2.cvtColor(rgb,cv2.COLOR_RGB2GRAY)
    alpha = rgba[:,:,3]
    face = ((gray>99)&(alpha>160)).astype("float32")
    weight = cv2.GaussianBlur(face,(0,0),6,sigmaY=4.5)
    smooth = cv2.GaussianBlur(gray*face,(0,0),6,sigmaY=4.5)/np.maximum(.01,weight)
    light = np.where(face,smooth,gray).round().astype("uint8")
    levels = (0,36,62,84,99,113,125,134,142,151,166,180,201)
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
            simplified.append(cv2.approxPolyDP(contour,3.3 if low>80 else 1.11,True).reshape(-1,2))
        for k,(_,_,child,parent) in enumerate(tree[0]):
            if parent>=0 or len(simplified[k])<3 or cv2.contourArea(contours[k])<190:
                continue
            holes = []
            while child>=0:
                if len(simplified[child])>=3 and cv2.contourArea(contours[child])>=190:
                    holes.append(simplified[child])
                child=tree[0,child,0]
            shape = make_valid(Polygon(simplified[k]))
            for hole in holes:
                shape = shape.difference(make_valid(Polygon(hole)))
            if not shape.is_empty:
                shapes.append((i,color,shape))
    stripes = []
    signal = gray.astype("float32")-cv2.GaussianBlur(gray.astype("float32"),(0,0),3)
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
            path = LineString(points).simplify(.8).coords
            for a,b in zip(path,path[1:]):
                stripes.append((a,b,color))

    return meta["spriteSourceSize"],shapes,stripes


def drawpopup(demo):
    g=demo.g
    scene="quit"
    source,shapes,stripes=paper()
    scale = 320/1440
    origin = complex(source["x"]*scale,366-source["y"]*scale+demo.park[scene])
    for depth,color,shape in shapes:
        tint = g.tint(color)
        for data in objects(shape,scale*2,origin,tint):
            values = data.rstrip(";").split(",")
            row = {int(k):float(v) if "." in v else int(v) for k,v in zip(values[::2],values[1::2],strict=True)}
            row.update({57:demo.viewgroup(scene),24:9,25:-910+depth,64:1,67:1,96:1,121:1,134:1})
            g.objects.append(row)
    for (ax,ay),(bx,by),color in stripes:
        dx,dy = bx-ax,by-ay
        g.rect(origin.real+(ax+bx)*scale,origin.imag-(ay+by)*scale,
               math.hypot(dx,dy)*2*scale,1.34*2*scale,g.tint(color),
               (demo.viewgroup(scene),),9,-890,math.degrees(math.atan2(dy,dx)))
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
    for code in demo.locales:
        lines = splitcaption(soundprompts[code],153,13.5,code)
        for i,line in enumerate(lines):
            y = 248 + (len(lines)-1)*10 - i*20
            demo.label(scene,line,286.2,y,13.5,153,extra=("art/sound question",),codes=(code,),literal=True)
    for label,y,action in (("yes",178.8,"quit/yes"),("no",139.6,"quit/no")):
        demo.button(scene,label,286.2,y,164.9,39,action,caption=False,art="menu_buttons#0")
        demo.label(scene,label,286.2,y-.65,17.5,150)


#//////////////////////////////////////////////////////////////////////#


def bankcaptions(demo):
    g = demo.g
    scene = demo.viewgroup("quit")
    content = g.group("art/popup content")
    languages = {str(g.group("locale/"+code)):code for code in demo.locales}
    questions = {str(g.group("art/"+name+" question")):name for name in ("quit","sound")}
    banks = {}
    prefix = str(scene)+"."
    for row in g.objects:
        groups = str(row.get(57,""))
        if not groups.startswith(prefix):
            continue
        ids = groups.split(".")
        code = next((languages[i] for i in ids if i in languages),None)
        if code is None:
            continue
        kind = next((questions[i] for i in ids if i in questions),"buttons")
        key = kind,code
        if key not in banks:
            banks[key] = g.group(f"popup/{kind} {code}")
        row[57] = ".".join([str(banks[key]),*(i for i in ids[1:] if i!=str(content) and i not in questions)])

    dispatched = {}
    for node,triggers in list(g.pending.items()):
        actions = [(kind,fields) for kind,fields in triggers
                   if kind in (901,1007,1049,2067) and fields.get(51) in (scene,content)]
        if not actions:
            continue
        if node=="boot/start":
            for kind,fields in actions:
                for bank in banks.values():
                    g.trigger(node,kind,{**fields,51:bank})
            continue
        prompt = "sound" if "settings" in node else "quit"
        key = prompt,tuple((kind,tuple(sorted((k,v) for k,v in fields.items() if k!=51))) for kind,fields in actions)
        if key not in dispatched:
            event = f"popup/motion {len(dispatched)+1}"
            dispatched[key] = event
            for code in demo.locales:
                enabled = g.group("captions/enabled "+code)
                membership = f"{g.group(event)}.{enabled}"
                for kind,fields in actions:
                    for part in ("buttons",prompt):
                        if (part,code) in banks:
                            g.trigger(event,kind,{**fields,51:banks[part,code],57:membership})
        g.spawn(node,dispatched[key])

