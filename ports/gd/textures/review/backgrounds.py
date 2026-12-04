import argparse
from concurrent.futures import ThreadPoolExecutor
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import cv2
import numpy as np
from PIL import Image

here = Path(__file__).resolve().parent
repo = here.parents[3]
sys.path[:0] = [str(repo),str(here.parent)]
from ports.gd.menus.materialfit import shape
from variants import atomic, encoded, finishlevel, layerchanges, parselevel


def budgets(review):
    catalog = {f["id"]:f for f in json.loads((review/"data/index.json").read_bytes())["frames"]}
    paper = json.loads((repo/"ports/gd/menus/flaps.json").read_bytes())
    shading = json.loads(gzip.decompress((repo/"ports/gd/menus/cardboard-shading.json.gz").read_bytes()))
    return {"p1":len(shading["rows"]),"p2":catalog["backgrounds/bgr_01_p2#image"]["objects"],
            "cover#0":len(paper["bgr_01_cover#0"]),"cover#1":catalog["bgr_01_cover#1"]["objects"]}


def render(rows,image,width):
    scale = min(width/image.width,450/image.height)
    size = tuple(max(1,round(axis*scale)) for axis in image.size)
    source = np.asarray(image.convert("RGB").resize(size,Image.Resampling.LANCZOS),np.float32)
    canvas = np.full_like(source,112)
    for row in sorted(rows,key=lambda row:row[12:15]):
        region = shape(row,scale,size)
        if region:
            bounds,mask = region
            canvas[bounds] += (np.asarray(row[8:11])-canvas[bounds])*(mask.astype(np.float32)*row[11]/65025)[:,:,None]
    return source,canvas


def quality(rows,image):
    source,canvas = render(rows,image,800)
    difference = source-canvas
    smooth = cv2.GaussianBlur(difference,(0,0),1.6)
    return float(np.sqrt(np.mean(difference**2))+.5*np.sqrt(np.mean(smooth**2)))


def candidate(exe,file,image,limit,seed):
    scale = min(720/image.width,450/image.height)
    width,height = (max(1,round(v*scale)) for v in image.size)
    file.write_bytes(image.convert("RGB").resize((width,height),Image.Resampling.LANCZOS).tobytes())
    lines = subprocess.check_output([str(exe),str(width),str(height),str(limit),str(seed),str(file)]).splitlines()
    rows = []
    for rank,line in enumerate(lines):
        kind,x,y,w,h,rotation,r,g,b,alpha = map(float,line.split())
        basis = 38.4 if kind==495 else 50
        rows.append([int(kind),round(x/scale,5),round(y/scale,5),round(w/(scale*basis),6),
                     round(h/(scale*basis),6),round(rotation,4),0,0,int(r),int(g),int(b),int(alpha),5,rank,0])
    return rows


#//////////////////////////////////////////////////////////////////////#


def generate(review,exe):
    folder = review/"expansion"
    root = folder/"data"
    index = json.loads((root/"index.json").read_bytes())
    cache = folder/"backgrounds"
    cache.mkdir(exist_ok=True)
    limits = budgets(review)
    def fit(frame):
        key = frame["id"]
        code = key.split("_")[-1].split("#image")[0]
        limit = limits[code]
        source = root/frame["source"]
        identity = hashlib.sha256(source.read_bytes()+exe.read_bytes()).hexdigest()[:12]
        output = cache/f"{frame['station']}-{limit}-{identity}.json.gz"
        if output.is_file():
            return key,json.loads(gzip.decompress(output.read_bytes()))
        with Image.open(source) as image:
            if image.convert("RGBA").getchannel("A").getextrema()!=(255,255):
                raise ValueError(f"{key} requires transparency")
            fits = []
            raw = cache/f"source-{frame['station']}.rgb"
            try:
                for seed in (4301,7313):
                    rows = candidate(exe,raw,image,limit,seed)
                    fits.append((quality(rows,image),rows))
            finally:
                if raw.exists():
                    raw.unlink()
            loss,rows = min(fits,key=lambda t:t[0])
            previous = json.loads((root/frame["geometry"]).read_bytes())["layers"][str(frame["station"])]
            result = {"rows":rows,"loss":loss,"oldloss":quality(previous,image)}
            atomic(output,gzip.compress(encoded(result),mtime=0))
            print(key,len(rows),round(result["oldloss"],2),round(loss,2),flush=True)
            return key,result
    targets = [f for f in index["frames"] if f["feature"] in ("gameplay background","box cover")]
    with ThreadPoolExecutor(max_workers=2) as pool:
        return dict(pool.map(fit,targets))


def publish(review,solutions):
    root = review/"expansion/data"
    folder = root.parent
    indexfile,levelfile,issuefile = root/"index.json",folder/"expansion.gdlvl",folder/"issues.json"
    oldindex = indexfile.read_bytes()
    oldlevel = levelfile.read_bytes()
    oldissues = issuefile.read_bytes() if issuefile.exists() else b"{}"
    issues = json.loads(oldissues)
    index = json.loads(oldindex)
    if hashlib.sha256(oldlevel).hexdigest()!=index["revision"]:
        raise ValueError("expansion level and index have different revisions")
    doc,data,header,world,groups = parselevel(oldlevel)
    changes,updated = {},[]
    for frame in index["frames"]:
        key = frame["id"]
        if key not in solutions:
            continue
        issue = issues.get(key,{"revision":0,"tags":[],"note":""})
        solution = solutions[key]
        if "Perfect" in issue["tags"] or solution["loss"]>=solution["oldloss"]:
            continue
        rows = solution["rows"]
        layer = str(frame["station"])
        station = json.loads((root/frame["geometry"]).read_bytes())["layers"]
        if rows==station[layer]:
            continue
        changes.update(layerchanges(frame,station,{layer:rows},world,groups,list(groups)))
        updated.append((frame,{layer:rows}))
        issues[key] = {**issue,"revision":issue["revision"]+1,
                       "tags":list(dict.fromkeys([*issue["tags"],"Needs rechecking"]))}
    if not updated:
        return
    level,count,_ = finishlevel(doc,data,header,world,changes)
    revision = hashlib.sha256(level).hexdigest()
    for frame,layers in updated:
        geometry = f"{revision}/stations/{frame['station']}.json"
        atomic(root/geometry,encoded({"layers":layers}))
        frame.update(geometry=geometry,objects=len(layers[str(frame["station"])]))
    backup = folder/"backgrounds/previous"/index["revision"]
    for filename,contents in ((levelfile,oldlevel),(indexfile,oldindex),(issuefile,oldissues)):
        atomic(backup/filename.name,contents)
        if filename.exists() and filename.read_bytes()!=contents:
            raise ValueError("the gallery changed during the update")
    index.update(revision=revision,objectcount=count)
    try:
        atomic(levelfile,level)
        atomic(indexfile,encoded(index))
        atomic(issuefile,encoded(issues))
    except OSError:
        atomic(levelfile,oldlevel)
        atomic(indexfile,oldindex)
        atomic(issuefile,oldissues)
        raise
    print("updated",len(updated),"frames",flush=True)


if __name__=="__main__":
    args = argparse.ArgumentParser()
    args.add_argument("executable",type=Path)
    args.add_argument("--review",type=Path,default=repo/".claude/gd/textures/review")
    args.add_argument("--publish",action="store_true")
    options = args.parse_args()
    results = generate(options.review,options.executable.resolve())
    if options.publish:
        publish(options.review,results)
