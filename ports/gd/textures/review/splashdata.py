import json
import os
from pathlib import Path
import tempfile
import zipfile


def splashgallery(private):
    folder = private / "splash"
    root = folder / "data"
    index = root / "index.json"
    if not index.is_file():
        folder.mkdir(parents=True,exist_ok=True)
        with (folder/"initialize.lock").open("a+b") as lock:
            if os.name=="nt":
                import msvcrt
                lock.seek(0)
                msvcrt.locking(lock.fileno(),msvcrt.LK_LOCK,1)
            else:
                import fcntl
                fcntl.flock(lock,fcntl.LOCK_EX)
            if not index.is_file():
                unpack(folder)
    return root,logoindex(index)


def logoindex(path):
    index = json.loads(path.read_bytes())
    index["frames"] = [f for f in index["frames"] if f["name"]=="ZeptoLab logo"]
    return index


def unpack(folder):
    with zipfile.ZipFile(Path(__file__).with_name("zeptolab.zip")) as source:
        for name in sorted(source.namelist(),key=lambda n:n=="data/index.json"):
            target = folder / name
            if not target.resolve().is_relative_to(folder.resolve()):
                raise ValueError("invalid intro gallery path")
            target.parent.mkdir(parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as stream:
                stream.write(source.read(name))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(stream.name,target)
