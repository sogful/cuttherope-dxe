import argparse
import base64
from collections import defaultdict
import colorsys
import gzip
import hashlib
import itertools
import json
from pathlib import Path
import sys
import xml.etree.ElementTree as xml

import numpy as np
from PIL import Image

textures = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(textures))

from animation import holds, playbackstation, stations
from build import frames, images
from layout import copies, retired, scale


def pairs(raw, separator):
    values = raw.split(separator)
    return dict(zip(values[::2], values[1::2], strict=True))


def unpack(data):
    return gzip.decompress(base64.urlsafe_b64decode(data))


def readlevel(path):
    content = path.read_bytes()
    dictionary = list(xml.fromstring(unpack(content)).find("dict"))
    fields = {key.text: value.text for key, value in zip(dictionary[::2], dictionary[1::2], strict=True)}
    header, raw = unpack(fields["k4"]).decode().split(";", 1)
    colors = {}
    for entry in pairs(header, ",")["kS38"].strip("|").split("|"):
        channel = pairs(entry, "_")
        colors[int(channel["6"])] = round(255 * float(channel.get("7", 1)))
    groups = defaultdict(list)
    labels = []
    moves = {}
    rows = raw.rstrip(";").split(";")
    for serial, row in enumerate(rows):
        obj = pairs(row, ",")
        if "108" in obj:
            groups[int(obj["108"])].append((serial, row))
        elif obj["1"] == "914":
            labels.append((base64.urlsafe_b64decode(obj["31"]).decode(), float(obj["2"]), float(obj["3"])))
        elif obj["1"] == "901":
            moves[int(obj["51"])] = float(obj["29"])
    info = {"level": fields["k2"], "objectcount": len(rows), "revision": hashlib.sha256(content).hexdigest()}
    return info, colors, labels, moves, groups


def packedobject(serial, row, colors, moves, left, top, factor):
    obj = pairs(row, ",")
    hue, sat, value, _, _ = map(float, obj["43"].split("a"))
    rgb = [round(255 * v) for v in colorsys.hsv_to_rgb(hue / 360, sat, value)]
    offset = sum(moves.get(int(group), 0) for group in obj["57"].split("."))
    return [
        int(obj["1"]),
        round((float(obj["2"]) - left) / factor, 6),
        round((top - float(obj["3"]) - offset) / factor, 6),
        round(float(obj["128"]) / factor, 7),
        round(float(obj["129"]) / factor, 7),
        float(obj.get("6", 0)),
        int(obj.get("4", 0)),
        int(obj.get("5", 0)),
        *rgb,
        colors[int(obj["21"])],
        int(obj.get("24", 0)),
        int(obj.get("25", 0)),
        serial,
    ]


# //////////////////////////////////////////////////////////////////////#


def jsonfile(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def png(path, pixels):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    Image.fromarray(pixels).save(temp, format="PNG", compress_level=3)
    temp.replace(path)


def origins(sprite, entries, atlas):
    offsets = []
    for index in sprite.indices:
        bounds = entries[index].getchannel("A").getbbox() or (0, 0, 1, 1)
        if len(sprite.states) > 1:
            trim = atlas[index]["spriteSourceSize"]
            offsets.append((trim["x"] + bounds[0], trim["y"] + bounds[1]))
        else:
            offsets.append((0, 0))
    left = min(x for x, _ in offsets)
    top = min(y for _, y in offsets)
    return [(x - left, y - top) for x, y in offsets]


def sources(sprite, entries, atlas, slot, layers, count, layerobjects, output, reuses):
    states = sprite.states if len(sprite.states) > 1 else sprite.states * len(sprite.indices)
    prev = None
    previousid = None
    old = []
    for i, (index, state, (x, y)) in enumerate(
        zip(sprite.indices, states, origins(sprite, entries, atlas), strict=True)
    ):
        image = entries[index]
        current = np.zeros((sprite.height, sprite.width, 4), dtype=np.uint8)
        bounds = image.getchannel("A").getbbox()
        if bounds:
            pixels = np.array(image.crop(bounds))
            pixels[pixels[:, :, 3] == 0] = 0
            h, w = pixels.shape[:2]
            current[y : y + h, x : x + w] = pixels
        active = [layers[k] for k in state]
        added = [g for g in active if g not in old]
        visible = current[:, :, 3] != 0
        changed = np.any(current != prev, axis=2) if prev is not None else visible
        removedpixels = np.count_nonzero(changed & ~visible)
        redundant = 0
        if prev is not None:
            for k in state:
                if layers[k] not in added:
                    continue
                part = sprite.layers[k]
                a = np.asarray(part.image)[:, :, 3] != 0
                h, w = a.shape
                redundant += np.count_nonzero(a & ~changed[part.y : part.y + h, part.x : part.x + w])
        filename = f"source/{slot}/{i}.png"
        delta = f"delta/{slot}/{i}.png" if prev is not None else filename
        png(output / filename, current)
        if prev is not None:
            png(output / delta, np.where(changed[:, :, None], current, 0))
        frameid = f"{sprite.name}#{index if index is not None else 'image'}"
        yield {
            "id": frameid,
            "name": sprite.name,
            "index": index,
            "station": slot,
            "width": sprite.width,
            "height": sprite.height,
            "source": filename,
            "delta": delta,
            "previous": previousid,
            "reusedfrom": reuses.get(index),
            "animated": len(sprite.states) > 1,
            "layers": active,
            "shared": [g for g in active if g in old],
            "added": added,
            "removed": [g for g in old if g not in active],
            "copies": count,
            "objects": sum(len(layerobjects[g]) for g in active),
            "changedpixels": int(changed.sum()),
            "removedpixels": int(removedpixels),
            "redundantpixels": int(redundant),
            "visiblepixels": int(visible.sum()),
        }
        old, prev, previousid = active, current, frameid


# //////////////////////////////////////////////////////////////////////#


def export(level, output):
    info, colors, labels, moves, groups = readlevel(level)
    root = output
    version = info["revision"]
    output = root / version
    grouporder = list(groups)
    cursor = labelpos = 0
    (output / "stations").mkdir(parents=True, exist_ok=True)
    catalog = []
    slot = 0
    for name, sheet in itertools.groupby(frames(), key=lambda entry: entry[0]):
        entries = list(sheet)
        originals = {idx: image for _, idx, image in entries}
        atlas = []
        if (images / (name + ".json")).is_file():
            atlas = json.loads((images / (name + ".json")).read_text(encoding="utf-8-sig"))["frames"]
            if isinstance(atlas, dict):
                atlas = sorted(atlas.values(), key=lambda f: f["index"])
        for sprite in stations(entries, images):
            prefix = name.rsplit("/", 1)[-1].replace("_", " ")
            label = labels[labelpos] if labelpos < len(labels) else None
            if label is None or not label[0].startswith(prefix):
                if name in retired:
                    continue
                raise ValueError(f"Missing gallery label for {prefix}")
            _, cx, cy = label
            labelpos += 1
            factor = scale(name, sprite.indices[0])
            count = max(copies(name, i) for i in sprite.indices)
            left, top = cx - sprite.width * factor / 2, cy + 12 + sprite.height * factor
            playback = playbackstation(sprite)
            reuses = {}
            if playback is not sprite:
                first = grouporder[cursor]
                used = {i for state in playback.states for i in state}
                expected = {
                    first + copy * len(sprite.layers) + i
                    for copy in range(count)
                    for i in range(len(sprite.layers))
                }
                removed = {
                    first + copy * len(sprite.layers) + i
                    for copy in range(count)
                    for i in range(len(sprite.layers))
                    if i not in used
                }
                present = expected.intersection(groups)
                if present == expected - removed:
                    sprite = playback
                    reuses = holds[sprite.name]
                elif present != expected:
                    raise ValueError(f"Incomplete artwork groups for {label[0]}")
            used = {i for state in sprite.states for i in state}
            layerobjects = {}
            layergroups = {}
            for i in range(len(sprite.layers)):
                if i not in used:
                    continue
                group = grouporder[cursor]
                cursor += 1
                layergroups[i] = group
                layerobjects[group] = [
                    packedobject(serial, row, colors, moves, left, top, factor) for serial, row in groups[group]
                ]
                for _ in range(count - 1):
                    other = grouporder[cursor]
                    cursor += 1
                    if len(groups[other]) != len(groups[group]):
                        raise ValueError(f"Unequal object count in copies of {label[0]}")
            catalog.extend(
                sources(sprite, originals, atlas, slot, layergroups, count, layerobjects, output, reuses)
            )
            jsonfile(output / "stations" / f"{slot}.json", {"layers": layerobjects})
            slot += 1
    if labelpos != len(labels) or cursor != len(grouporder):
        raise ValueError("Gallery contains unassigned stations or object groups")
    for frame in catalog:
        frame["source"] = version + "/" + frame["source"]
        frame["delta"] = version + "/" + frame["delta"]
        frame["geometry"] = f"{version}/stations/{frame['station']}.json"
    jsonfile(root / "index.json", {**info, "frames": catalog})
    print(f"Exported {len(catalog)} frames across {slot} stations to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--level", type=Path, default=textures / "cardboard.gdlvl")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    export(args.level, args.output)
