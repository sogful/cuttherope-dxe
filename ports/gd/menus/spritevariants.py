from functools import cache
import gzip
import hashlib
import json
import math
import os
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


class atlas:
    def __init__(self):
        folder = Path(os.getenv("IMG2GD_ATLAS", Path(__file__).resolve().parents[4]/"cv003.github.io/gd/assets/atlases"))
        metadata = folder/"objectatlas.gz"
        with gzip.open(metadata) as file:
            data = json.load(file)
        digest = hashlib.sha256(Path(__file__).read_bytes())
        for path in [metadata,*(folder/name for name in data["atlases"])]:
            digest.update(hashlib.sha256(path.read_bytes()).digest())
        self.signature = digest.hexdigest()
        self.objects = {row[0]:dict(zip(data["objectKeys"],row)) for row in data["objects"]}
        self.pages = [Image.open(folder/name).convert("RGBA") for name in data["atlases"]]

    @cache
    def brush(self, kind):
        obj = self.objects[kind]
        x,y,w,h = obj["source"]
        rgba = np.array(self.pages[obj["page"]].crop((x,y,x+w,y+h)),np.float32)/255
        rgba[:,:,:3] *= rgba[:,:,3:4]
        return rgba,obj["bounds"]

    def stamp(self,row,factor,offset):
        kind,x,y,sx,sy,angle,fx,fy,r,g,b,a = row[:12]
        image,(l,bottom,right,t) = self.brush(kind)
        h,w = image.shape[:2]
        if kind == 495:
            sx,sy = sx*.96,sy*.96
        c,s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        scale = np.array(([c,-s],[s,c]))*factor
        scale[:,0] *= sx*(-1 if fx else 1)
        scale[:,1] *= sy*(-1 if fy else 1)
        center = np.array((x*factor,y*factor)) + offset + scale@np.array(((l+right)/2,-(bottom+t)/2))
        matrix = scale*np.array(((right-l)/w,(t-bottom)/h))
        radius = abs(matrix)@np.array(((w+1)/2,(h+1)/2))
        left,top = np.floor(center-radius-1).astype(int)
        stop,end = np.ceil(center+radius+1).astype(int)
        offset = center-(left+.5,top+.5)-matrix@np.array(((w-1)/2,(h-1)/2))
        image = cv2.warpAffine(image,np.column_stack((matrix,offset)),(stop-left,end-top))
        image *= np.array((r/255,g/255,b/255,1),np.float32)*(a/255)
        return left,top,image


#//////////////////////////////////////////////////////////////////////#


def difference(first,second):
    delta = first-second
    black = np.abs(delta[:,:,:3])
    white = np.abs(delta[:,:,:3]-delta[:,:,3:4])
    error = np.maximum(black,white).max(axis=2)*255
    local = cv2.blur(error,(5,5))
    return float(error.max()),float(local.max()),float(error.mean())


def candidates(costs):
    for limit in (0.025,0.009,0.001,0.000001):
        yield frozenset(index for index,cost in enumerate(costs) if cost<=limit)


class optimizer:
    def __init__(self,width=1280,cachepath=None):
        self.atlas = atlas()
        self.width = width
        self.cache = {}
        self.cachepath = cachepath
        if cachepath and cachepath.exists():
            saved = json.loads(cachepath.read_bytes())
            if saved.get("atlas")==self.atlas.signature:
                self.cache = saved["entries"]
        self.report = []

    def save(self):
        if self.cachepath:
            pending = self.cachepath.with_suffix(".work")
            pending.write_text(json.dumps(dict(atlas=self.atlas.signature,entries=self.cache),separators=(",",":")))
            os.replace(pending,self.cachepath)

    def __call__(self,key,paints,scale,rotation=0):
        rows = [row for paint in paints for row in paint]
        factor = scale*self.width/569
        signature = hashlib.sha256(np.asarray(rows,dtype="<f8").tobytes()).hexdigest()+f"/{factor:.8f}/{rotation:.6f}"
        if signature not in self.cache:
            testrows = rows
            if rotation:
                c,s = math.cos(math.radians(rotation)),math.sin(math.radians(rotation))
                testrows = [(r[0],r[1]*c-r[2]*s,r[1]*s+r[2]*c,r[3],r[4],r[5]+rotation,*r[6:]) for r in rows]
            removed,metrics,reason = self.reduce(testrows,factor)
            self.cache[signature] = sorted(removed),metrics,reason
        removed,metrics,reason = self.cache[signature]
        removed = set(removed)
        self.report.append(dict(sprite=key,before=len(rows),after=len(rows)-len(removed),scale=factor,
                                peak=metrics[0],local=metrics[1],mean=metrics[2],result=reason))
        return [[row for i,row in enumerate(rows) if i not in removed]]

    def reduce(self,rows,factor):
        original = frozenset(),(0,0,0)
        if len(rows)<2:
            return *original,"single"
        if any(row[0] not in self.atlas.objects for row in rows):
            return *original,"missing atlas"
        def normalbrush(kind):
            return all(mesh[3:5]==[1,771] and mesh[7]=="base" for mesh in self.atlas.objects[kind]["mesh"])
        if not all(normalbrush(kind) for kind in {r[0] for r in rows}):
            return *original,"custom blend"
        def order(i):
            return rows[i][13],self.atlas.objects[rows[i][0]]["mesh"][0][6]
        ordered = sorted(range(len(rows)),key=order)
        passes = []
        for offset in (0,.5):
            patches = [self.atlas.stamp(rows[i],factor,offset) for i in ordered]
            passes.append(raster(patches))
        costs = np.maximum(passes[0].costs(),passes[1].costs())
        baselines = [view.render(()) for view in passes]
        seen = set()
        for excluded in candidates(costs):
            if not excluded or excluded in seen or len(excluded)==len(rows):
                continue
            seen.add(excluded)
            metrics = np.max([difference(reference,view.render(excluded))
                              for reference,view in zip(baselines,passes)],axis=0).tolist()
            if all(value<=limit for value,limit in zip(metrics,(4,.8,.08))):
                return frozenset(ordered[i] for i in excluded),metrics,"accepted"
        return *original,"retained"


class raster:
    def __init__(self,patches):
        x0 = min(x for x,y,p in patches)
        y0 = min(y for x,y,p in patches)
        w = max(x+p.shape[1] for x,y,p in patches)-x0
        h = max(y+p.shape[0] for x,y,p in patches)-y0
        self.size = h,w
        self.regions = [((slice(y-y0,y-y0+p.shape[0]),slice(x-x0,x-x0+p.shape[1])),p) for x,y,p in patches]

    def render(self,excluded):
        canvas = np.zeros((*self.size,4),np.float32)
        for i,(area,p) in enumerate(self.regions):
            if i not in excluded:
                canvas[area] *= 1-p[:,:,3:4]
                canvas[area] += p
        return canvas

    def costs(self):
        visible = np.ones(self.size,np.float32)
        costs = np.zeros(len(self.regions))
        for i in reversed(range(len(self.regions))):
            area,p = self.regions[i]
            alpha = p[:,:,3]
            costs[i] = (visible[area]*alpha).max()
            interior = cv2.erode(alpha,None,borderType=cv2.BORDER_CONSTANT,borderValue=0)
            visible[area] *= 1-interior
        return costs
