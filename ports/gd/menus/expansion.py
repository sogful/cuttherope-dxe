import json
from pathlib import Path
import subprocess
import sys



rooms = range(26,29)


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
            demo.catalog[frame["id"]] = frame


def previews(demo):
    for index,x in zip(rooms,(180,285,390)):
        box = index-24
        action = f"box/preview {box}"
        key = f"menu_pack_selection#{box-1}"
        demo.sprite("box",key,x,99,51,55,z=5)
        demo.label("box",f"{box}-1",x,68,9,48,False)
        demo.button("box",str(box),x,94,66,73,action,caption=False)
        demo.g.assign(action,"level",index)
        demo.g.spawn(action,demo.route("box","loading"))
