import json
from pathlib import Path

from .spritevariants import optimizer


settingsfile = Path(__file__).with_name("backgroundhsv.json")
keys = {f"backgrounds/bgr_{box:02}_p{part}#image" for box in range(1,5) for part in (1,2)}
identity = [0,1,1,False,False]


def validate(settings):
    if not isinstance(settings,dict) or not settings.keys() <= keys:
        raise ValueError("unknown background")
    for values in settings.values():
        if not isinstance(values,list) or len(values)!=5:
            raise ValueError("invalid HSV settings")
        h,s,v,sa,va = values
        if type(sa)!=bool or type(va)!=bool:
            raise ValueError("invalid HSV mode")
        for value,low,high in ((h,-180,180),(s,-1 if sa else 0,1 if sa else 2),(v,-1 if va else 0,1 if va else 2)):
            if type(value) not in (int,float) or not low<=value<=high:
                raise ValueError("HSV value outside its range")
    return {key:value for key,value in settings.items() if value!=identity}


def read():
    return validate(json.loads(settingsfile.read_bytes()))


def apply(rows,key,optimizer):
    values = getattr(optimizer,"tints",{}).get(key)
    if not values:
        return
    dh,ds,dv,sa,va = values
    for row in rows:
        h,s,v,*_ = map(float,row[43].split("a"))
        s = max(0,min(1,s+ds if sa else s*ds))
        v = max(0,min(1,v+dv if va else v*dv))
        row[43] = f"{(h+dh)%360:.4f}a{s:.5f}a{v:.5f}a0a0"


class backgroundoptimizer(optimizer):
    def __init__(self,width,cachepath):
        super().__init__(width,cachepath)
        self.tints = read()
