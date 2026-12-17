import colorsys

import cv2
import numpy as np
from PIL import Image

from .materialfit import pixels, shape


def runs(pixels):
    left = 0
    while left<len(pixels):
        right = left+1
        low = high = pixels[left]
        while right<min(left+80,len(pixels)):
            low = np.minimum(low,pixels[right])
            high = np.maximum(high,pixels[right])
            if (high-low).max()>7:
                break
            right += 1
        yield left,right,pixels[left:right].mean(axis=0)
        left = right


def feather(g,source,brush,y,unit):
    with Image.open(source) as image:
        width,height = image.size
        for side in (1,-1):
            start = 0 if side>0 else height-6
            strip = image.crop((0,start,width,start+6)).convert("RGB")
            colors = np.array(strip.resize((width//4,1),Image.Resampling.BOX),float)[0]
            edge = 0 if side>0 else height-32
            nearby = image.crop((0,edge,width,edge+32)).convert("RGB")
            profile = np.array(nearby.resize((len(colors),4),Image.Resampling.BOX),float)
            detail = np.ptp(profile,axis=0).max(axis=1)
            middle = y+side*height*unit/2
            for left,right,rgb in runs(colors):
                h,s,v = colorsys.rgb_to_hsv(*np.clip(rgb/255,0,1))
                x = 284.5+((left+right)/len(colors)-1)*width*unit/2
                span = (right-left)*width*unit/len(colors)
                reach = unit*(16 if detail[left:right].max()>24 else 32)
                for flip in (1,-1):
                    g.object(1011,x,middle+flip*reach*14/32,{
                        6:0 if flip>0 else 180,21:255,24:-8,25:20000,41:1,
                        43:f"{h*360:.4f}a{s:.5f}a{v:.5f}a0a0",57:brush[57],64:1,67:1,
                        96:1,108:brush[108],121:1,128:(span+.28)/30,129:reach/28,372:1,134:1,
                    })


#//////////////////////////////////////////////////////////////////////#


def match(rows,source,center,unit,lift):
    scale,raw = pixels(source,768)
    height,width = raw.shape[:2]
    goal = raw[:,:,:3]
    visible = np.ones((height,width),np.float32)
    canvas = np.zeros_like(goal)
    brushes = []
    for row in sorted(rows,key=lambda r:r[25],reverse=True):
        x = (row[2]-284.5)/unit+width/(2*scale)
        y = (center-row[3])/unit+height/(2*scale)
        brush = (row[1],x,y,row[128]/unit,row[129]/unit,row.get(6,0),row.get(4,0),row.get(5,0))
        region = shape(brush,scale,(width,height))
        if not region:
            continue
        bounds,mask = region
        weight = visible[bounds]*mask*(row[21]/65025)
        visible[bounds] -= weight
        h,s,v,*_ = map(float,row[43].split("a"))
        color = np.array(colorsys.hsv_to_rgb(h/360,s,v),np.float32)*255
        canvas[bounds] += weight[:,:,None]*color
        if weight.sum()>=.05:
            brushes.append((row,bounds,weight[:,:,None],color))
    error = goal*(1-visible[:,:,None])-canvas
    for radius in (21,9,5):
        residual = cv2.blur(error,(radius,radius))
        for row,bounds,weight,color in brushes:
            change = (residual[bounds]*weight).sum((0,1))/weight.sum()
            fitted = np.clip(color+change,0,255)
            error[bounds] -= weight*(fitted-color)
            color[:] = fitted
    fitted = {id(row):color for row,_,_,color in brushes}
    for row in rows:
        color = fitted.get(id(row))
        if color is None:
            h,s,v,*_ = map(float,row[43].split("a"))
            color = np.array(colorsys.hsv_to_rgb(h/360,s,v))*255
        h,s,v = colorsys.rgb_to_hsv(*(np.minimum(255,color+lift)/255))
        row[43] = f"{h*360:.4f}a{s:.5f}a{v:.5f}a0a0"
