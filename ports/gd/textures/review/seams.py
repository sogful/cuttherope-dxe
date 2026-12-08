import colorsys
from functools import lru_cache
import json
from pathlib import Path
import sys
import threading
from types import SimpleNamespace

from variants import atomic

repo = Path(__file__).resolve().parents[4]
sys.path.append(str(repo))

from ports.gd.menus import backgroundhsv, presentation
from ports.gd.menus.expansion import loadart
from ports.gd.menus.graph import graph
from ports.gd.menus.prototype import defaultdata, demo
from ports.gd.menus.spritevariants import optimizer


class settings:
    lock = threading.Lock()

    @classmethod
    def update(cls,payload):
        proposed = backgroundhsv.validate(payload["settings"])
        with cls.lock:
            if payload["previous"]!=backgroundhsv.read():
                return 409,{"error":"background settings have changed. reload before applying"}
            atomic(backgroundhsv.settingsfile,(json.dumps(proposed,indent=2,sort_keys=True)+"\n").encode())
        return 200,{"settings":proposed}


#//////////////////////////////////////////////////////////////////////#


@lru_cache(4)
def preview(box):
    if box not in range(1,5):
        raise ValueError("unknown box")
    game = demo.__new__(demo)
    game.data = defaultdata
    game.catalog = {f["id"]:f for f in json.loads((defaultdata/"index.json").read_bytes())["frames"]}
    loadart(game)
    game.g = graph()
    game.park = {"rainbow":0}
    game.stationcache = {}
    game.variantfilter = optimizer(1280,repo/".claude/gd/menus/sprite-experiment/report.cache.json")
    def sprite(key,x,y,w,h,groups,z):
        game.sprite("rainbow",key,x,y,w,h,[game.g.group(g) for g in groups],z)
    presentation.backdrop(SimpleNamespace(demo=game,g=game.g,sprite=sprite),box)
    tile = game.catalog[f"backgrounds/bgr_{box:02}_p1#image"]["height"]*presentation.unit
    upper = str(game.g.group(f"viewport/upper box {box}"))
    lower = str(game.g.group(f"viewport/bottom box {box}"))
    rows = []
    for row in game.g.objects:
        if 43 not in row:
            continue
        groups = str(row[57]).split(".")
        y = row[3]+(tile/2 if upper in groups else -tile/2 if lower in groups else 0)
        h,s,v,*_ = map(float,row[43].split("a"))
        rgb = [round(c*255) for c in colorsys.hsv_to_rgb(h/360,s,v)]
        rows.append([row[1],row[2],206+tile-y,row[128],row[129],row.get(6,0),row.get(4,0),row.get(5,0),
                     *rgb,row[21],row[24],row[25],len(rows)])
    packs = json.loads((repo/"content/ctroriginal_packs.json").read_bytes())
    top = packs[box-1]["boxBackgroundP2Y"]*presentation.unit
    loopheight = game.catalog[f"backgrounds/bgr_{box:02}_p2#image"]["height"]*presentation.unit
    return {"width":569,"height":2*tile,"seams":[top,top+loopheight],"rows":rows}
