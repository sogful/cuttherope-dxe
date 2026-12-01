import json
import re
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import xml.etree.ElementTree as xml
import zlib

from variants import conflict, pack, scale, worldrow
from rectangles import join

from animation import placement, triggers
from build import channel, fields


def snapshot(service, request):
    with service.lock:
        index, frame = service.frame(request)
        layers = json.loads((service.root / frame["geometry"]).read_bytes())["layers"]
        token = request.get("batch")
        choice = request.get("variation")
        if token is not None or choice is not None:
            if not isinstance(token, str) or not isinstance(choice, str):
                raise ValueError("invalid variation selection")
            batch = service.batches.get(token)
            if not batch or batch[:2] != (index["revision"], frame["id"]):
                raise conflict("generate a new batch for this sprite")
            if choice not in batch[2]:
                raise ValueError("unknown variation")
            layers.update(json.loads(zlib.decompress(batch[2][choice])))
    return index, frame, layers


#//////////////////////////////////////////////////////////////////////#


def assetlevel(service, request):
    if not isinstance(request, dict):
        raise ValueError("send a frame or animation selection")
    mode = request.get("mode")
    if mode not in ("frame", "animation"):
        raise ValueError("choose a frame or an animation")
    index, frame, layers = snapshot(service, request)
    if mode == "animation" and frame["name"] == "ZeptoLab logo" and not service.installlevel:
        repo = Path(__file__).resolve().parents[4]
        selection = (frame["id"],{str(k):layers[str(k)] for k in frame["layers"]}) if request.get("batch") else None
        with tempfile.TemporaryDirectory() as folder:
            name = "zeptolab-logo"
            target = Path(folder)/(name+".gdlvl")
            try:
                subprocess.run([sys.executable,"-m","ports.gd.menus.splash",str(service.root),str(target)],
                               cwd=repo,input=json.dumps((index,selection)).encode(),check=True,timeout=60)
            except (subprocess.CalledProcessError,subprocess.TimeoutExpired) as error:
                raise OSError("could not export the opening") from error
            return target.name,target.read_bytes()
    frames = [frame]
    if mode == "animation":
        frames = [row for row in index["frames"] if row["station"] == frame["station"]]
        if len(frames) < 2 or not frame["animated"]:
            raise ValueError("this sprite has one frame")

    first = frames[0]
    factor = scale(first["name"], first["index"])
    groups = list(dict.fromkeys(group for entry in frames for group in entry["layers"]))
    grouppositions = {group: pos for pos, group in enumerate(groups)}
    states = [tuple(grouppositions[group] for group in entry["layers"]) for entry in frames]
    sprite = SimpleNamespace(height=frame["height"], layers=groups, states=states)
    offsets = placement(sprite, factor)
    steps = range(max(groups, default=0)+1, max(groups, default=0)+1+len(states))
    control = triggers(sprite, offsets, groups, steps, delay=[f["duration"] for f in frames]
                       if all("duration" in f for f in frames) else .17)
    top = 75 + frame["height"] * factor
    rows = []
    for group, offset in zip(groups, offsets, strict=True):
        template = {"41":"1", "57":str(group), "108":str(group),
                    "64":"1", "67":"1", "96":"1", "121":"1"}
        for row in join(layers[str(group)]):
            rows.append((row[14], worldrow(template, row, 120, top+offset, factor)))
    rows.sort(key=lambda item: item[0])
    channels = [channel(255,0,0,alpha,alpha) for alpha in range(1,256)]
    channels.extend(channel(112,112,112,i) for i in (1000,1001,1009))
    header = fields("kA2",0,"kA6",13,"kA22",1,"kS38","|".join(channels)+"|")
    raw = header + "".join(control) + "".join(row+";" for _, row in rows)
    basename = re.sub(r"[^a-z0-9]+", "-", frame["name"].rsplit("/",1)[-1].lower()).strip("-")
    suffix = f"-{first['index']}" if first["index"] is not None else ""
    if mode == "animation":
        suffix += f"-{frames[-1]['index']}"
    title = basename + suffix

    doc = xml.Element("plist", version="1.0", gjver="2.0")
    root = xml.SubElement(doc, "dict")
    for key, tag, value in (
        ("kCEK","i","4"), ("k2","s",title), ("k4","s",pack(raw.encode(),compression=3).decode()),
        ("k13","t",None), ("k16","i","1"), ("k17","i","22"), ("k21","i","2"), ("k50","i","51")
    ):
        xml.SubElement(root, "k").text = key
        xml.SubElement(root, tag).text = value
    return title + ".gdlvl", pack(xml.tostring(doc,encoding="utf-8",xml_declaration=True),compression=1)
