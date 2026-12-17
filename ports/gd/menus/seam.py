import colorsys

import numpy as np
from PIL import Image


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


def feather(g,source,box,brush,y,unit):
    with Image.open(source) as image:
        width,height = image.size
        for side in (1,-1):
            start = 0 if side>0 else height-6
            strip = image.crop((0,start,width,start+6)).convert("RGB")
            colors = np.array(strip.resize((width//4,1),Image.Resampling.BOX),float)[0]
            if box==1:
                colors = colors*(1.05,1.065,1.09) if side>0 else colors*(1.04,1.05,1.066)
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
