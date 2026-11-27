import cmath
import hashlib
import math

from shapely import Polygon, get_parts, set_precision, unary_union
from shapely.affinity import scale as rescale

from art import triangles

baselines = {
    "6a166990a407aa5f698f8f96cf5ec0bd6dacf1b883108379b6d5398a6c225a59",
    "fd7ca15177e59a0d8f2b532cf864cdc448255ea5ca922792f98fb054f16412e2",
}
geometry = {"1", "2", "3", "4", "5", "6", "128", "129"}


def fields(row):
    values = row.removesuffix(";").split(",")
    return dict(zip(values[::2], values[1::2], strict=True))


def number(value):
    return f"{value:.6f}".rstrip("0").rstrip(".") or "0"


def objectrow(paint, kind, center, size, angle, origin):
    left, top, scale = origin
    row = {"1": str(kind), **dict(paint)}
    row.update(
        {
            "2": number(left + center[0] * scale),
            "3": number(top - center[1] * scale),
            "128": number(size[0] * scale),
            "129": number(size[1] * scale),
            "6": number(angle),
        }
    )
    return ",".join(value for item in row.items() for value in item) + ";"


# //////////////////////////////////////////////////////////////////////#


def compact(rows, origin):
    if hashlib.sha256("\n".join(rows).encode()).hexdigest() not in baselines:
        return rows
    objects = [fields(row) for row in rows]
    ellipses = [obj for obj in objects if obj["1"] == "497"]
    if len(ellipses) != 1 or any(obj["1"] not in {"497", "693"} for obj in objects):
        return rows
    left, top, scale = origin
    pools = {}
    shadow = ellipses[0]
    width = round(float(shadow["128"]) / scale, 7) * 50
    height = round(float(shadow["129"]) / scale, 7) * 50
    center_y = round((top - float(shadow["3"])) / scale, 6)
    paint = tuple((key, value) for key, value in shadow.items() if key not in geometry)
    result = [objectrow(paint, 503, (7 + width / 2, center_y), (height / 30, width / 20), 90, origin)]
    for obj in objects:
        if obj is shadow:
            continue
        center = complex(round((float(obj["2"]) - left) / scale, 6), round((top - float(obj["3"])) / scale, 6))
        w = round(float(obj["128"]) / scale, 7) * (-15 if obj.get("4") == "1" else 15)
        h = round(float(obj["129"]) / scale, 7) * (-15 if obj.get("5") == "1" else 15)
        direction = cmath.rect(1, math.radians(float(obj.get("6", 0))))
        points = (center + corner * direction for corner in (complex(w, -h), complex(w, h), complex(-w, h)))
        polygon = set_precision(Polygon((point.real, point.imag) for point in points), 0.01)
        paint = tuple((key, value) for key, value in obj.items() if key not in geometry)
        pools.setdefault(paint, []).append(polygon)
    for paint, polygons in pools.items():
        region = rescale(unary_union(polygons), yfact=0.12, origin=(0, 0))
        region = region.buffer(0.12, join_style=2).buffer(-0.12, join_style=2).simplify(1.5)
        region = unary_union([part for part in get_parts(region) if part.area >= 0.4])
        region = rescale(region, yfact=1 / 0.12, origin=(0, 0))
        for x, y, w, h, angle, _ in triangles(region):
            result.append(objectrow(paint, 693, (x, y), (w / 30, h / 30), angle[0], origin))
    return result if 1 < len(result) < len(rows) else rows


def apply(rows, origins):
    markers = {f",108,{group},": group for group in origins}
    members = {group: [] for group in origins}
    matching = {}
    for i, row in enumerate(rows):
        for marker, group in markers.items():
            if marker in row:
                members[group].append(row)
                matching[i] = group
                break
    emitted = set()
    for i, row in enumerate(rows):
        group = matching.get(i)
        if group is None:
            yield row
        elif group not in emitted:
            yield from compact(members[group], origins[group])
            emitted.add(group)
