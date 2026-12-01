import argparse
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from splashimport import contours


def vectorize(image,index):
    h,w=image.shape[:2]
    a=image[:,:,3]
    rows=[]
    def mask(field,color,cut,rank,alpha=255,tolerance=1.1):
        for row in contours(field,color,rank,cut,tolerance):
            row[11]=alpha
            rows.append(row[:14])
    def oval(color):
        return [[497,w/2,h/2,w/50,h/50,0,0,0,*color,255,5,0]]
    if index in (4,5):
        return oval((150,218,0) if index==4 else (120,187,0))
    if index==1:
        yy,xx=np.ogrid[:h,:w]
        distance=np.hypot((xx+.5-w/2)/(w/2),(yy+.5-h/2)/(h/2))
        for i,radius in enumerate(np.linspace(.98,.045,24)):
            ring=np.abs(distance-radius+.019)<.015
            alpha=np.mean(a[ring])/255
            color=[round(255-(255-c)*alpha) for c in (197,207,218)]
            rows.append([497,w/2,h/2,radius*w/50,radius*h/50,0,0,0,*color,255,5,i//2])
        return rows
    if index==2:
        rgb=image[:,:,:3].astype(float)
        rgb=cv2.GaussianBlur(rgb,(0,0),2.4)
        green=rgb[:,:,1]-rgb[:,:,2]
        mask(a,(255,255,255),122,0,tolerance=1.2)
        mask(np.minimum(green,a),(71,139,0),88,1)
        for rank,cut in enumerate(range(77,151,7),2):
            mask(np.minimum(green,rgb[:,:,0]),(cut+3,min(218,cut+69),0),cut,rank,tolerance=2.5)
    elif index==3:
        mask(a,(255,255,255),120,0,tolerance=.78)
    else:
        color=(150,218,0)
        if index==6:
            mask(a,color,94,0,179,tolerance=.48)
        else:
            last=0
            for rank,target in enumerate((64,132,204,255)):
                mask(a,color,(last+target)/2,rank,round((target-last)*255/(255-last)),1.0)
                last=target
    return rows


def build(root,output):
    sheet=Image.open(root/"zeptolab_logo_anim.png").convert("RGBA")
    frames=json.loads((root/"zeptolab_logo_anim.json").read_bytes())["frames"]
    data=[]
    for i,f in enumerate(frames):
        x,y,w,h=(f["frame"][k] for k in ("x","y","w","h"))
        parts=vectorize(np.asarray(sheet.crop((x,y,x+w,y+h))),i)
        data.append({"size":[w,h],"rows":parts})
        print(i,len(parts),flush=True)
    output.write_text(json.dumps(data,separators=(",",":")),encoding="utf-8")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("source",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    build(args.source,args.output)


