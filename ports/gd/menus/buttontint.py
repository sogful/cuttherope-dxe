import colorsys
from functools import cache

import cv2
import numpy as np
from PIL import Image


variants = {"menu_buttons#0":"menu_buttons#1","menu_buttons#3":"menu_buttons#2",
            "menu_options_packed#0":"menu_options_packed#1","menu_extra_buttons#0":"menu_extra_buttons#1"}


@cache
def swatches(normal,held):
    with Image.open(normal) as a,Image.open(held) as b:
        src = np.asarray(a.convert("RGBA"))
        dst = cv2.resize(np.asarray(b.convert("RGBA")),a.size,interpolation=cv2.INTER_LINEAR)
    opaque = (src[:,:,3]>200)&(dst[:,:,3]>200)
    rgb = src[:,:,:3][opaque].astype(np.int32)
    goal = dst[:,:,:3][opaque]
    indices = (rgb[:,0]//8)*1024+(rgb[:,1]//8)*32+rgb[:,2]//8
    order = indices.argsort()
    groups = np.split(order,np.flatnonzero(np.diff(indices[order]))+1)
    pairs = np.array([(np.median(rgb[g],axis=0),np.median(goal[g],axis=0)) for g in groups if len(g)>=3])
    return np.ascontiguousarray(pairs[:,0],np.float32),pairs[:,1]


def recolor(demo,key):
    if key not in variants:
        return None
    g = demo.g
    linked = g.objects[-1][108]
    visible = []
    for row in reversed(g.objects):
        if row.get(108)!=linked:
            break
        if row.get(21,0)>=170 and 43 in row:
            visible.append(row)
    samples,dst = swatches(*(demo.data/demo.catalog[k]["source"] for k in (key,variants[key])))
    hsv = np.array([[float(v) for v in row[43].split("a")[:3]] for row in visible])
    rgb = np.array([colorsys.hsv_to_rgb(h/360,s,v) for h,s,v in hsv])*255
    _,nearest = cv2.batchDistance(rgb.astype(np.float32),samples,cv2.CV_32F,normType=cv2.NORM_L2SQR,K=1)
    pairs = np.hstack((rgb,dst[nearest[:,0]]))
    # Each swatch has independently measured normal and held colors. Keep the
    # original gradients as per-object HSV offsets from the nearest swatch.
    palette = [np.median(pairs,axis=0)]
    dist = np.full(len(pairs),np.inf)
    for _ in range(min(15,len(pairs)-1)):
        dist = np.minimum(dist,((pairs-palette[-1])**2).sum(1))
        if dist.max()<36:
            break
        palette.append(pairs[dist.argmax()])
    unique = {}
    down = f"button/hold {linked}"
    up = f"button/restore {linked}"
    for row,(h,s,v),values in zip(visible,hsv,pairs):
        selected = min(range(len(palette)),key=lambda i:np.square(palette[i]-values).sum())
        alpha = row[21]
        key = selected,alpha
        if key not in unique:
            idle,pressed = np.rint(palette[selected]).astype(int).reshape(2,3).tolist()
            channel = g.colorchannel(("button",linked,*key),(*idle,alpha/255))
            for node,col in ((down,pressed),(up,idle)):
                g.trigger(node,899,{23:channel,7:col[0],8:col[1],9:col[2],10:0,35:alpha/255})
            unique[key] = channel,colorsys.rgb_to_hsv(*(c/255 for c in idle))
        channel,(h0,s0,v0) = unique[key]
        hue = (h-360*h0+180)%360-180
        row[21] = channel
        row[43] = f"{hue:.4f}a{s-s0:.6f}a{v-v0:.6f}a1a1"
    g.compare("game/release","input/held button",linked,up)
    return linked
