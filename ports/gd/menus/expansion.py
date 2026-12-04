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
            demo.catalog[frame["id"]] = frame
