import argparse
import hashlib
import io
from pathlib import Path
import zipfile
from xml.etree import ElementTree as xml

import cv2
import numpy as np
from PIL import Image

from variants import encoded, pack, scale, worldrow
from build import channel, fields
from tracing import outlines


def contours(field,color,rank,threshold,tolerance):
    factor = 2
    smooth = cv2.resize(np.pad(field.astype(np.float32),1),None,fx=factor,fy=factor)
    paths,tree = cv2.findContours((smooth>=threshold).astype("uint8"),cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    if tree is None:
        return []
    shell = []
    for i,path in enumerate(paths):
        if tree[0,i,3]>=0 or cv2.contourArea(path)<2:
            continue
        holes = []
        child = tree[0,i,2]
        while child>=0:
            holes.append(paths[child])
            child = tree[0,child,0]
        shell.append((path,holes))
    return [[kind,round(x,4),round(y,4),round(w,6),round(h,6),round(a,3),0,0,*color,255,5,rank,0]
            for kind,x,y,w,h,a in outlines(shell,tolerance,factor,255,False)]


def artwork(image,caption):
    h,w = image.shape[:2]
    rows = [[495,w/2,h/2,round(w/38.4,6),round(h/38.4,6),0,0,0,255,255,255,255,5,0,0]]
    r,g,b = image.astype(np.float32).transpose(2,0,1)
    if caption:
        rows.extend(contours(255-g,(68,68,68),1,82,.27))
    else:
        for rank,gray in enumerate((247,237,226),1):
            rows.extend(contours(np.minimum(255-r,(b-r)*4),
                                 (gray,gray+2,gray+4),rank,255-gray-3,1.15))
        chroma = np.maximum(0,g-b)
        green = chroma>35
        hull = np.maximum.accumulate(green,axis=1) & np.maximum.accumulate(green[:,::-1],axis=1)[:,::-1]
        shade = np.uint8(np.clip(255*chroma/np.maximum(1,255-b),0,255))
        shade = cv2.inpaint(shade,np.uint8(~green),5,cv2.INPAINT_TELEA)
        shape = np.where(hull,1,np.clip(chroma/70,0,1))
        palette = [(255,(161,223,1)),(216,(148,211,0)),(201,(130,194,0)),
                   (184,(108,176,0)),(168,(93,161,0)),(155,(79,148,0))]
        for i,(upper,color) in enumerate(palette):
            field = np.minimum(shape,(upper+1-shade.astype(np.float32))/3+.5)
            rows.extend(contours(field,color,i+4,.5,1.05))
        for i,(threshold,color) in enumerate(((103,(215,235,169)),(195,(255,255,255)))):
            rows.extend(contours(np.where(hull,b,0),color,10+i,threshold,.57))
    for i,row in enumerate(rows):
        row[14] = i
    return rows


def gallery(video,output,first):
    capture = cv2.VideoCapture(str(video))
    frames,layers,sources = [],{},{}
    world = []
    def add(image,name,station,frame,tick,duration,crop):
        count = len(frames)+1
        h,w = image.shape[:2]
        path = f"source/{station}/{frame}.png"
        source = io.BytesIO()
        Image.fromarray(image).save(source,format="PNG")
        sources[path] = source.getvalue()
        rows = artwork(image,station==1)
        layers.setdefault(station,{})[str(count)] = rows
        key = f"{name}#{frame}"
        record = dict(id=key,name=name,index=frame,station=station,width=w,height=h,source=path,
                      delta=path,previous=None,reusedfrom=None,animated=station==0,layers=[count],
                      shared=[],added=[count],removed=[],copies=1,objects=len(rows),changedpixels=w*h,
                      removedpixels=0,redundantpixels=0,visiblepixels=w*h,geometry=f"stations/{station}.json",
                      tick=tick,duration=duration,crop=crop)
        frames.append(record)
        factor = scale(name,frame)
        template = {"57":str(count),"108":str(count),"41":"1","64":"1","67":"1","96":"1","121":"1"}
        world.extend(worldrow(template,row,120+station*800,160+count*150,factor) for row in rows)
        print(name,frame,tick,len(rows),flush=True)

    shots = []
    #//////////////////////////////////////////////////////////////////////#
    for tick in range(first+181):
        ok,raw = capture.read()
        if not ok:
            raise ValueError("the capture ends before the final logo hold")
        if tick<first or (tick-first)%8:
            continue
        rgb = cv2.cvtColor(raw,cv2.COLOR_BGR2RGB)
        if rgb.shape!=(540,960,3):
            raise ValueError("the capture must use the Windows 960x540 viewport")
        image = rgb[91:409,327:633].copy()
        if shots and np.abs(image.astype(np.int16)-shots[-1][1]).mean()<.075:
            continue
        shots.append((tick-first,image))
    capture.release()
    end = 201
    for i,(tick,image) in enumerate(shots):
        stop = shots[i+1][0] if i+1<len(shots) else end
        add(image,"ZeptoLab logo",0,i,tick,(stop-tick)/60,(327,91))
    add(rgb[453:515,250:710],"ZeptoLab disclaimer",1,0,0,end/60,(250,453))
    swatches = [channel(255,0,0,i,i) for i in range(1,256)]
    swatches.extend(channel(255,255,255,i) for i in (1000,1001,1009))
    raw = fields("kA2",0,"kA6",13,"kA22",1,"kS38","|".join(swatches)+"|")+";".join(world)+";"
    doc = xml.Element("plist",version="1.0",gjver="2.0")
    dictionary = xml.SubElement(doc,"dict")
    for key,tag,value in (("kCEK","i","4"),("k2","s","ZeptoLab intro"),("k4","s",pack(raw.encode(),3).decode()),
                          ("k13","t",None),("k16","i","1"),("k17","i","22"),("k21","i","2"),("k50","i","51")):
        xml.SubElement(dictionary,"k").text=key
        xml.SubElement(dictionary,tag).text=value
    level = pack(xml.tostring(doc,encoding="utf-8"),1)
    index = dict(level="ZeptoLab intro",revision=hashlib.sha256(level).hexdigest(),frames=frames,objectcount=len(world))
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        archive.writestr("splash.gdlvl",level)
        archive.writestr("data/index.json",encoded(index))
        for station,groups in layers.items():
            archive.writestr(f"data/stations/{station}.json",encoded({"layers":groups}))
        for path,blob in sources.items():
            archive.writestr("data/"+path,blob)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("video",type=Path)
    parser.add_argument("first",type=int)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    gallery(args.video,args.output,args.first)
