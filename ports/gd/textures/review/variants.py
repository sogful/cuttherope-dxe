import base64
import colorsys
from collections import OrderedDict, defaultdict
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import gzip
import hashlib
from itertools import islice, zip_longest
import json
import math
import os
from pathlib import Path
import random
import secrets
import threading
import xml.etree.ElementTree as xml
import zlib

import numpy as np
from PIL import Image

from export import pairs, unpack
from animation import decompose, playbackstation
from build import number
from layout import scale
from rectangles import join
import detailfit
import spikefit
import tracing


savecipher = bytes(value ^ 11 for value in range(256))


class conflict(ValueError):
    pass


def atomic(path, contents):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + "." + secrets.token_hex(5))
    with temporary.open("xb") as file:
        file.write(contents)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


def encoded(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode()


def pack(data, compression):
    return base64.urlsafe_b64encode(gzip.compress(data, compresslevel=compression, mtime=0))


def parselevel(contents):
    doc = xml.fromstring(unpack(contents))
    children = list(doc.find("dict"))
    data = next(v for k, v in zip(children[::2], children[1::2], strict=True) if k.text == "k4")
    header, *rows = unpack(data.text).decode().rstrip(";").split(";")
    groups = defaultdict(list)
    for i, row in enumerate(rows):
        if ",108," not in row:
            continue
        fields = row.split(",")
        for field in range(0, len(fields), 2):
            if fields[field] == "108":
                groups[int(fields[field+1])].append(i)
                break
    return doc, data, header, rows, groups


# //////////////////////////////////////////////////////////////////////#


def sourcelayer(root, frame, group, neighbors):
    def image(item):
        with Image.open(root / item["source"]) as picture:
            return picture.convert("RGBA")

    if len(frame["layers"]) == 1:
        return image(frame), 0, 0
    entries = [(item["index"], image(item)) for item in neighbors]
    sprite = decompose(frame["name"], entries, [])
    if any(item["reusedfrom"] is not None for item in neighbors):
        sprite = playbackstation(sprite)
    mapping = {}
    for item, state in zip(neighbors, sprite.states, strict=True):
        if len(state) != len(item["layers"]):
            raise ValueError("Could not match this animation's source layers")
        for local, linked in zip(state, item["layers"], strict=True):
            if mapping.setdefault(linked, local) != local:
                raise ValueError("Could not match this animation's source layers")
    part = sprite.layers[mapping[group]]
    return part.image, part.x, part.y


@lru_cache(maxsize=3)
def sourceplans(root, source, group):
    index = json.loads((root / "index.json").read_bytes())
    frame = next(item for item in index["frames"] if item["source"] == source)
    neighbors = [item for item in index["frames"] if item["station"] == frame["station"]]
    picture, x, y = sourcelayer(root, frame, group, neighbors)
    pixels = np.asarray(picture)
    if frame["name"] == "obj_spikes" and frame["index"] in (8, 9, 10, 11):
        return (traceplan(spikefit, pixels, group, x, y),)
    contour = traceplan(tracing, pixels, group, x, y)
    if contour.source.solid or not contour.source.visible:
        return (contour,)
    return contour, traceplan(detailfit, pixels, group, x, y)


class traceplan:
    def __init__(self, module, pixels, group, x, y):
        self.module = module
        self.source = module.prepare(pixels)
        self.group = str(group)
        self.x, self.y = x, y
        self.cache = OrderedDict()
        self.lock = threading.Lock()

    def batch(self, presets, limit):
        output = []
        with self.lock:
            for preset in presets:
                key = (tuple(sorted(preset.items())), limit)
                if key in self.cache:
                    snapshot = self.cache[key]
                    self.cache.move_to_end(key)
                else:
                    rows = join(self.module.trace(self.source, preset, limit))
                    if self.x or self.y:
                        rows = [[r[0], r[1]+self.x, r[2]+self.y, *r[3:]] for r in rows]
                    snapshot = zlib.compress(encoded({self.group: rows}), 1) if 0 < len(rows) <= limit else b""
                    self.cache[key] = snapshot
                    while len(self.cache) > 64 or sum(map(len, self.cache.values())) > 6*1024**2:
                        self.cache.popitem(last=False)
                output.append((preset["label"], snapshot))
        return output


def candidates(root, frame, group, count, limit, rng, exclude=(), ceiling=None):
    if count<=0:
        return
    plans = sourceplans(root, frame["source"], group)
    seen = set(exclude)
    found = 0
    perplan = math.ceil(count/len(plans))
    single = len(plans) == 1 and plans[0].module is tracing
    attempts = 1 if single else perplan*5
    streams = [iter(plan.module.presets(attempts, random.Random(rng.getrandbits(64)), plan.source)) for plan in plans]
    reserve = min(limit*2,ceiling) if ceiling is not None else limit*2
    with ThreadPoolExecutor(max_workers=len(plans)) as pool:
        tried = 0
        while found < count and tried < attempts:
            size = min(attempts-tried, max(4, math.ceil((count-found)/len(plans))))
            settings = [list(islice(stream, size)) for stream in streams]
            used = max(map(len, settings))
            if not used:
                break
            jobs = [pool.submit(plan.batch, presets, limit) for plan, presets in zip(plans, settings)]
            for pair in zip_longest(*(job.result() for job in jobs)):
                for entry in pair:
                    if entry is None:
                        continue
                    label, snapshot = entry
                    if not snapshot or snapshot in seen:
                        continue
                    seen.add(snapshot)
                    found += 1
                    yield str(found), label, json.loads(zlib.decompress(snapshot)), snapshot
                    if found == count:
                        return
            tried += used
            if tried >= perplan:
                limit = reserve


# //////////////////////////////////////////////////////////////////////#


def worldrow(template, row, left, top, factor):
    kind, x, y, sx, sy, angle, fx, fy, red, green, blue, alpha, layer, rank, _ = row
    hue, sat, val = colorsys.rgb_to_hsv(red/255, green/255, blue/255)
    obj = dict(template)
    obj.update({"1": str(kind), "2": number(left+x*factor), "3": number(top-y*factor),
                "128": number(sx*factor), "129": number(sy*factor), "21": str(alpha),
                "24": str(layer), "25": str(rank),
                "43": f"{number(hue*360)}a{number(sat)}a{number(val)}a0a0"})
    for key, value in (("4", fx), ("5", fy), ("6", angle)):
        if value:
            obj[key] = number(value)
        else:
            obj.pop(key, None)
    return ",".join(value for pair in obj.items() for value in pair)


def layerchanges(frame, station, variant, rows, groups, order):
    factor = scale(frame["name"], frame["index"])
    replacements = {}
    for layer, updated in variant.items():
        group = int(layer)
        base = station[layer]
        position = order.index(group)
        for other in order[position:position+frame["copies"]]:
            indexes = groups[other]
            props = [pairs(rows[i], ",") for i in indexes]
            if len(props) != len(base) or len({p["57"] for p in props}) != 1:
                raise conflict("This sprite has different copies")
            anchor = props[0]
            left = float(anchor["2"]) - base[0][1]*factor
            top = float(anchor["3"]) + base[0][2]*factor
            if any(abs(float(p["2"])-left-r[1]*factor) > .001 or
                   abs(float(p["3"])-top+r[2]*factor) > .001 for p, r in zip(props, base, strict=True)):
                raise conflict("This sprite has different copies")
            replacements[indexes[0]] = [worldrow(anchor, row, left, top, factor) for row in updated]
            for index in indexes[1:]:
                replacements[index] = []
    return replacements


def finishlevel(doc, data, header, rows, replacements):
    output = [header]
    for i, row in enumerate(rows):
        output.extend(replacements.get(i, (row,)))
    data.text = pack((";".join(output)+";").encode(), compression=3).decode()
    return pack(xml.tostring(doc, encoding="utf-8", xml_declaration=True), compression=1), len(output)-1, doc.find("dict")


def replacelevel(old, frame, station, variant):
    doc, data, header, rows, groups = parselevel(old)
    changes = layerchanges(frame,station,variant,rows,groups,list(groups))
    return finishlevel(doc,data,header,rows,changes)


def install(level):
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        return False
    import psutil

    path = Path(local) / "ctrgeometrydash" / "CCLocalLevels.dat"
    if not path.is_file() or any((p.info["name"] or "").lower() == "ctrgeometrydash.exe"
                                for p in psutil.process_iter(["name"])):
        return False
    contents = path.read_bytes()
    saved = xml.fromstring(unpack(contents.translate(savecipher) + b"==="))
    children = list(saved.find("dict"))
    levels = next(v for k, v in zip(children[::2], children[1::2], strict=True) if k.text == "LLM_01")
    for entry in levels:
        children = list(entry)
        for k, v in zip(children[::2], children[1::2], strict=True):
            if k.text == "k2" and v.text == "Cardboard textures":
                replacement = list(level)
                nextvalue = next(value for key, value in zip(replacement[::2], replacement[1::2], strict=True) if key.text == "k4")
                current = next(value for key, value in zip(children[::2], children[1::2], strict=True) if key.text == "k4")
                current.text = nextvalue.text
                updated = pack(xml.tostring(saved, encoding="utf-8", xml_declaration=True), compression=1)
                if path.read_bytes() != contents:
                    return False
                atomic(path, updated.translate(savecipher))
                return True
    return False


# //////////////////////////////////////////////////////////////////////#


class variations:
    def __init__(self, root, level, installlevel=True):
        self.root = root
        self.level = level
        self.installlevel = installlevel
        self.batches = OrderedDict()
        self.lock = threading.Lock()

    def frame(self, request):
        index = json.loads((self.root / "index.json").read_bytes())
        if request["revision"] != index["revision"]:
            raise conflict("The gallery changed. Reload and generate again")
        frame = next((f for f in index["frames"] if f["id"] == request["id"]), None)
        if frame is None:
            raise ValueError("Unknown frame")
        return index, frame

    def generate(self, request):
        index, frame = self.frame(request)
        count = request.get("count", 24)
        token = request.get("batch")
        prior = None
        if token is not None:
            with self.lock:
                prior = self.batches.get(token)
            if not prior or prior[:2] != (index["revision"], frame["id"]):
                raise conflict("Generate a new batch for this sprite")
        if type(count) is not int or not (1 if prior else 12) <= count <= 48:
            raise ValueError("Choose 12 to 48 variations")
        if prior and (prior[5] >= 2 or count > prior[4]):
            raise ValueError("This batch has finished searching")
        shared = {layer for other in index["frames"] if other["id"] != frame["id"] for layer in other["layers"]}
        layerids = tuple(layer for layer in frame["layers"] if layer not in shared)
        if not layerids:
            raise ValueError("This frame shares all its objects with other frames")
        seed = request.get("seed", secrets.randbits(32))
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError("Invalid seed")
        if len(layerids) != 1:
            raise ValueError("Could not isolate the source artwork for this frame")
        group = layerids[0]
        station = json.loads((self.root / frame["geometry"]).read_bytes())["layers"]
        original = len(station[str(group)])
        fixed = frame["objects"] - original
        limit = max(256, 2*original, round(2*math.sqrt(frame["visiblepixels"])))
        maximum = request.get("maximum")
        if maximum is not None and (type(maximum) is not int or maximum <= fixed):
            raise ValueError(f"Choose a limit above the {fixed} objects shared with other frames")
        ceiling = maximum-fixed if maximum is not None else None
        if ceiling is not None:
            limit = min(limit,ceiling)
        results = []
        snapshots = prior[2].copy() if prior else {}
        if not prior:
            from finishes import proposals
            prepared = self.root.parent/"background-choices"/f"{group}.json.gz"
            for label,parts in proposals(frame["id"],station[str(group)],prepared):
                if len(results)>=count:
                    break
                if ceiling is not None and len(parts)>ceiling:
                    continue
                choice = str(len(snapshots)+1)
                layers = {str(group):parts}
                snapshots[choice] = zlib.compress(encoded(layers),1)
                results.append({"id":choice,"label":label,"objects":fixed+len(parts),"layers":layers,"prepared":True})
        for _, label, layers, snapshot in candidates(self.root, frame, group, count-len(results), limit, random.Random(seed),
                                                      snapshots.values(),ceiling):
            choice = str(len(snapshots)+1)
            objects = fixed + len(layers[str(group)])
            results.append({"id": choice, "label": label, "objects": objects, "layers": layers})
            snapshots[choice] = snapshot
        batch = token or secrets.token_hex(12)
        size = sum(map(len, snapshots.values()))
        with self.lock:
            self.frame(request)
            if prior and self.batches.get(batch) is not prior:
                raise conflict("The batch changed. Generate it again")
            self.batches[batch] = (index["revision"], frame["id"], snapshots, size,
                                   prior[4] if prior else count, prior[5]+1 if prior else 0)
            self.batches.move_to_end(batch)
            while len(self.batches) > 1 and (len(self.batches) > 8 or
                                             sum(item[3] for item in self.batches.values()) > 32*1024**2):
                self.batches.popitem(last=False)
        return {"batch": batch, "variants": results, "seed": seed, "exhausted": len(results) < count}

    def select(self, request, records):
        with self.lock, records.lock:
            index, frame = self.frame(request)
            batch = self.batches.get(request["batch"])
            if not batch or batch[:2] != (index["revision"], frame["id"]):
                raise conflict("Generate a new batch for this sprite")
            choice = request["variation"]
            if choice not in batch[2]:
                raise ValueError("Unknown variation")
            layers = json.loads(zlib.decompress(batch[2][choice]))
            old = self.level.read_bytes()
            if hashlib.sha256(old).hexdigest() != index["revision"]:
                raise conflict("The gallery file changed. Reload its previews")
            station = json.loads((self.root / frame["geometry"]).read_bytes())
            content, count, level = replacelevel(old, frame, station["layers"], layers)
            revision = hashlib.sha256(content).hexdigest()
            geometry = f"{revision}/stations/{frame['station']}.json"
            oldindex = encoded(index)
            updated = {**station["layers"], **layers}
            atomic(self.root / geometry, encoded({"layers": updated}))
            for item in index["frames"]:
                if item["station"] == frame["station"]:
                    item["geometry"] = geometry
            frame["objects"] = sum(len(updated[str(group)]) for group in frame["layers"])
            index.update({"revision": revision, "objectcount": count})
            current = records.issues.get(frame["id"], {"revision": 0, "tags": [], "note": ""})
            tags = [tag for tag in current["tags"] if tag not in {"Needs rechecking", "Perfect"}]
            issue = {**current, "tags": [*tags, "Perfect"], "revision": current["revision"]+1}
            try:
                atomic(self.root.parent / "variation-previous.gdlvl", old)
                atomic(self.level, content)
                atomic(self.root / "index.json", encoded(index))
                records.write({**records.issues, frame["id"]: issue})
            except OSError:
                atomic(self.level, old)
                atomic(self.root / "index.json", oldindex)
                raise
            self.batches.clear()
            try:
                installed = install(level) if self.installlevel else None
            except (ImportError, OSError, ValueError, StopIteration, xml.ParseError):
                installed = False
            return {"revision": revision, "station": geometry, "objects": frame["objects"], "objectcount": count,
                    "issue": {"id": frame["id"], **issue}, "installed": installed}
