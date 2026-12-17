import json
from pathlib import Path
import subprocess
import sys

def loadart(demo):
    directory = demo.data.parent / "expansion" / "data"
    if not (directory / "index.json").is_file():
        from .prototype import defaultdata
        directory = defaultdata.parent / "expansion/data"
    if not (directory / "index.json").is_file():
        reviewer = Path(__file__).resolve().parents[1] / "textures/review"
        prepare = "from pathlib import Path; import sys, export; from expansion import expansiongallery; expansiongallery(Path(sys.argv[1]))"
        subprocess.run([sys.executable,"-c",prepare,str(directory.parents[1])],cwd=reviewer,check=True)
    frames = json.loads((directory / "index.json").read_bytes())["frames"]
    for frame in frames:
        if frame["id"] not in demo.catalog:
            frame = dict(frame)
            for field in ("source","geometry"):
                frame[field] = str(directory.resolve() / frame[field])
            selected = directory.parent/"selected"/f"{frame['station']}.json"
            if selected.is_file():
                choice = json.loads(selected.read_bytes())
                if choice["id"]==frame["id"] and choice.get("layers"):
                    frame["geometry"] = str(selected.resolve())
                    frame["objects"] = sum(len(rows) for rows in choice["layers"].values())
            demo.catalog[frame["id"]] = frame



#//////////////////////////////////////////////////////////////////////#


def backgroundbrushes(key,frame,paints):
    if not key.startswith(("backgrounds/bgr_02_p","backgrounds/bgr_03_p","backgrounds/bgr_04_p")):
        return paints
    if not paints or not paints[0]:
        return paints
    first=paints[0][0]
    width,height=frame["width"],frame["height"]
    if first[0]!=495 or abs(first[3]*38.4-width)>4 or abs(first[4]*38.4-height)>4:
        return paints
    adjusted=[]
    for layer in paints:
        strokes=[]
        for row in layer:
            if row is first:
                row=(495,width/2,height/2,width/40,height/40,*row[5:])
            elif row[0]==495:
                row=(*row[:3],row[3]*.96,row[4]*.96,*row[5:])
            strokes.append(row)
        adjusted.append(strokes)
    return adjusted
