import base64
import colorsys
from collections import OrderedDict, defaultdict
from functools import lru_cache
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import random
import secrets
import threading
import xml.etree.ElementTree as xml

from shapely import MultiPolygon, Polygon, unary_union

from export import pairs, unpack
from art import triangles
from build import number, pack
from layout import scale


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


def parselevel(contents):
    doc = xml.fromstring(unpack(contents))
    children = list(doc.find("dict"))
    data = next(v for k, v in zip(children[::2], children[1::2], strict=True) if k.text == "k4")
    header, *rows = unpack(data.text).decode().rstrip(";").split(";")
    groups = defaultdict(list)
    for i, row in enumerate(rows):
        if ",108," in row:
            group = pairs(row, ",").get("108")
            if group is not None:
                groups[int(group)].append(i)
    return doc, data, header, rows, groups


# //////////////////////////////////////////////////////////////////////#


def polygon(row):
    kind, x, y, sx, sy, angle, flipx, flipy = row[:8]
    unit = 15 if kind == 693 else 19.2
    w, h = sx * unit, sy * unit
    theta = math.radians(angle)
    c, s = math.cos(theta), math.sin(theta)
    w *= -1 if flipx else 1
    h *= -1 if flipy else 1
    corners = [(w, -h), (w, h), (-w, h)]
    if kind == 495:
        corners.append((-w, -h))
    return Polygon((x + u*c - v*s, y + u*s + v*c) for u, v in corners)


def rebuild(rows):
    planes = defaultdict(list)
    for row in rows:
        planes[tuple(row[12:14])].append(row)
    meshes = []
    for plane in planes.values():
        sample = plane[0]
        if len(plane) < 6 or any(row[0] not in (495, 693) or row[11] != 255 or
                                row[8:11] != sample[8:11] for row in plane):
            meshes.append((plane, None))
            continue
        shapes = [polygon(row) for row in plane if min(row[3:5]) > 0]
        region = unary_union(shapes).buffer(.13).buffer(-.13)
        meshes.append((plane, region))
    return meshes


def simplified(meshes, tolerance):
    result = []
    for plane, region in meshes:
        if region is None or region.is_empty:
            result.extend(plane)
            continue
        smooth = region.simplify(tolerance)
        if not isinstance(smooth, (Polygon, MultiPolygon)):
            result.extend(plane)
            continue
        sample = plane[0]
        replacement = [
            [693, x, y, w/30, h/30, angle[0], 0, 0, *sample[8:14], sample[14]+i]
            for i, (x, y, w, h, angle, _) in enumerate(triangles(smooth))
        ]
        result.extend(replacement if 1 <= len(replacement) < len(plane) else plane)
    return result


@lru_cache(maxsize=8)
def meshplans(root, geometry, layerids):
    station = json.loads((root / geometry).read_bytes())["layers"]
    plans = {}
    for layer in layerids:
        rows = station[str(layer)]
        meshes = rebuild(rows)
        plans[str(layer)] = (rows, *(simplified(meshes, tolerance) for tolerance in (.35, .72, 1.3)))
    return plans


def adjust(rows, opacity, contrast, floor, fringe):
    tint = [max(0, min(255, round(128 + (value-128)*contrast))) for value in range(256)]
    strength = [max(1, min(255, round(value*opacity))) for value in range(255)] + [255]
    result = []
    for row in rows:
        alpha = row[11]
        if alpha < floor:
            continue
        if row[0] == 693 and min(row[3:5]) < fringe / 30 and max(row[3:5]) > 18 * min(row[3:5]):
            continue
        result.append([*row[:8], tint[row[8]], tint[row[9]], tint[row[10]], strength[alpha], *row[12:]])
    return result or rows


def settings(count, rng):
    mesh = ["Original mesh", "Fine contour", "Smooth contour", "Simplified contour"]
    for i, combo in enumerate(rng.sample(range(60 * 24 * 20), count)):
        opacity = (.67 + (combo % 60) / 100)
        contrast = (.91 + ((combo // 60) % 24) / 100)
        floor = (0, 3, 8, 16, 24)[(combo // (60 * 24)) % 5]
        fringe = (0, .13, .27, .4)[combo // (60 * 24 * 5)]
        index = i % len(mesh)
        label = f"{mesh[index]} · opacity {opacity:.0%} · contrast {contrast:.0%} · cutoff {floor} · edge {fringe:g}"
        yield index, opacity, contrast, floor, fringe, label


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


def replacelevel(old, frame, station, variant):
    doc, data, header, rows, groups = parselevel(old)
    order = list(groups)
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
    output = [header]
    for i, row in enumerate(rows):
        output.extend(replacements.get(i, (row,)))
    if len(output)-1 > 222000:
        raise ValueError("This variation exceeds the 222,000 object limit")
    data.text = pack((";".join(output)+";").encode()).decode()
    return pack(xml.tostring(doc, encoding="utf-8", xml_declaration=True)), len(output)-1, doc.find("dict")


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
    saved = xml.fromstring(unpack(bytes(value ^ 11 for value in contents) + b"==="))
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
                updated = pack(xml.tostring(saved, encoding="utf-8", xml_declaration=True))
                if path.read_bytes() != contents:
                    return False
                atomic(path, bytes(value ^ 11 for value in updated))
                return True
    return False


# //////////////////////////////////////////////////////////////////////#


class variations:
    def __init__(self, root, level):
        self.root = root
        self.level = level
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
        if type(count) is not int or not 12 <= count <= 48:
            raise ValueError("Choose 12 to 48 variations")
        shared = {layer for other in index["frames"] if other["id"] != frame["id"] for layer in other["layers"]}
        layerids = tuple(layer for layer in frame["layers"] if layer not in shared)
        if not layerids:
            raise ValueError("This frame shares all its objects with other frames")
        seed = request.get("seed", secrets.randbits(32))
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError("Invalid seed")
        plans = meshplans(self.root, frame["geometry"], layerids)
        fixed = frame["objects"] - sum(len(options[0]) for options in plans.values())
        candidates = [
            self.candidate(plans, fixed, i, preset)
            for i, preset in enumerate(settings(count, random.Random(seed)), 1)
        ]
        candidates = [v for v in candidates if
                      index["objectcount"] + (v["objects"]-frame["objects"])*frame["copies"] <= 222000]
        batch = secrets.token_hex(12)
        with self.lock:
            self.frame(request)
            self.batches[batch] = (index["revision"], frame["id"], seed, count, {v["id"] for v in candidates}, layerids)
            while len(self.batches) > 5:
                self.batches.popitem(last=False)
        return {"batch": batch, "variants": candidates, "seed": seed}

    def candidate(self, plans, fixed, i, preset):
        mesh, opacity, contrast, floor, fringe, label = preset
        layers = {layer: adjust(options[mesh], opacity, contrast, floor, fringe)
                  for layer, options in plans.items()}
        return {"id": str(i), "label": label, "objects": fixed + sum(map(len, layers.values())), "layers": layers}

    def select(self, request, records):
        with self.lock, records.lock:
            index, frame = self.frame(request)
            batch = self.batches.get(request["batch"])
            if not batch or batch[:2] != (index["revision"], frame["id"]):
                raise conflict("Generate a new batch for this sprite")
            choice = request["variation"]
            if choice not in batch[4]:
                raise ValueError("Unknown variation")
            plans = meshplans(self.root, frame["geometry"], batch[5])
            fixed = frame["objects"] - sum(len(options[0]) for options in plans.values())
            preset = list(settings(batch[3], random.Random(batch[2])))[int(choice)-1]
            variant = self.candidate(plans, fixed, int(choice), preset)
            old = self.level.read_bytes()
            if hashlib.sha256(old).hexdigest() != index["revision"]:
                raise conflict("The gallery file changed. Reload its previews")
            station = json.loads((self.root / frame["geometry"]).read_bytes())
            content, count, level = replacelevel(old, frame, station["layers"], variant["layers"])
            revision = hashlib.sha256(content).hexdigest()
            geometry = f"{revision}/stations/{frame['station']}.json"
            oldindex = encoded(index)
            atomic(self.root / geometry, encoded({"layers": {**station["layers"], **variant["layers"]}}))
            for item in index["frames"]:
                if item["station"] == frame["station"]:
                    item["geometry"] = geometry
            frame["objects"] = variant["objects"]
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
                installed = install(level)
            except (ImportError, OSError, ValueError, StopIteration, xml.ParseError):
                installed = False
            return {"revision": revision, "issue": {"id": frame["id"], **issue}, "installed": installed}
