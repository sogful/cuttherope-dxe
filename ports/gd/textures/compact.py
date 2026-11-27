import argparse
import base64
import colorsys
import gzip
import math
from pathlib import Path
import xml.etree.ElementTree as xml

import cv2
import numpy as np
from PIL import Image
from shapely import Polygon, make_valid

from art import triangles
from backdrop import apply as compressbackdrop
from build import emit, pack
from edgecleanup import fields


# //////////////////////////////////////////////////////////////////////#


def grayscale(rows, scale):
    bounds = []
    for row in rows:
        parts = fields(row)
        if parts["1"] != "495" or any(parts.get(key, "0") != "0" for key in ("4", "5", "6")):
            raise ValueError("Expected axis-aligned square objects")
        hue, saturation, value, _, _ = map(float, parts["43"].split("a"))
        rgb = colorsys.hsv_to_rgb(hue / 360, saturation, value)
        if max(rgb) - min(rgb) > 1 / 255:
            raise ValueError("Expected grayscale objects")
        x, y = float(parts["2"]) / scale, -float(parts["3"]) / scale
        w, h = (float(parts[key]) * 38.4 / scale for key in ("128", "129"))
        bounds.append((
            x - w / 2, y - h / 2, x + w / 2, y + h / 2, int(parts["21"]), round(value * 255)
        ))
    left = min(tile[0] for tile in bounds)
    top = min(tile[1] for tile in bounds)
    width = round(max(tile[2] for tile in bounds) - left)
    height = round(max(tile[3] for tile in bounds) - top)
    opacity = np.zeros((height, width), "uint8")
    brightness = np.zeros_like(opacity)
    for x, y, u, v, alpha, value in bounds:
        x, u = round(x - left), round(u - left)
        y, v = round(y - top), round(v - top)
        opacity[y:v, x:u] = alpha
        brightness[y:v, x:u] = round(alpha * value / 255)
    return opacity, brightness, left * scale, -top * scale


def contours(values, threshold, tolerance):
    padded = np.pad(values, 1)
    samples = cv2.resize(padded, None, fx=8, fy=8, interpolation=cv2.INTER_LINEAR)
    mask = (samples >= threshold).astype("uint8")
    paths, hierarchy = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return
    for index, path in enumerate(paths):
        if hierarchy[0, index, 3] >= 0 or cv2.contourArea(path) < 32:
            continue
        boundary = (path[:, 0] + 0.5) / 8 - 1
        holes = []
        child = hierarchy[0, index, 2]
        while child >= 0:
            if cv2.contourArea(paths[child]) >= 32:
                holes.append((paths[child][:, 0] + 0.5) / 8 - 1)
            child = hierarchy[0, child, 0]
        polygon = make_valid(Polygon(boundary, holes)).simplify(tolerance)
        yield from triangles(polygon)


def overlap(piece):
    x, y, width, height, angle, shape = piece
    radius = width * height / (width + height + math.hypot(width, height))
    amount = min(0.16, radius * 0.17)
    expand = amount / radius
    dx = amount - width * expand / 2
    dy = amount - height * expand / 2
    radians = math.radians(angle[0])
    x += dx * math.cos(radians) - dy * math.sin(radians)
    y += dx * math.sin(radians) + dy * math.cos(radians)
    return x, y, width * (1 + expand), height * (1 + expand), angle, shape


def icon(rows, group, scale):
    alpha, light, left, top = grayscale(rows, scale)
    parts = []
    layer = 0
    for values, color, levels in ((alpha, 0, (65, 164, 255)), (light, 255, (95, 255))):
        last = 0
        for target in levels:
            opacity = round(255 * (target - last) / (255 - last))
            for piece in contours(values, (target + last + 1) // 2, 0.65):
                if opacity == 255 and color == 255:
                    piece = overlap(piece)
                parts.append((*piece, (color, color, color), opacity, layer))
            last = target
            layer += 1
    image = Image.new("L", alpha.shape[::-1])
    yield from emit(parts, image.size, left, top, image, scale, group, group, {})


# //////////////////////////////////////////////////////////////////////#


def compact(inputpath, outputpath):
    level = xml.fromstring(gzip.decompress(base64.urlsafe_b64decode(inputpath.read_bytes())))
    values = list(level.find("dict"))
    encoded = next(value for key, value in zip(values[::2], values[1::2], strict=True) if key.text == "k4")
    header, *rows = gzip.decompress(base64.urlsafe_b64decode(encoded.text)).decode().split(";")
    rows = list(compressbackdrop(rows))
    for group in (47, 48):
        marker = f",108,{group},"
        members = [row for row in rows if marker in row]
        if len(members) != 1287:
            raise ValueError(f"Group {group} is not the expected square-object layer")
        replacement = [row.removesuffix(";") for row in icon(members, group, 320 / 1440)]
        if not 0 < len(replacement) < len(members):
            raise ValueError(f"Group {group} could not be compacted")
        index = next(i for i, row in enumerate(rows) if marker in row)
        rows = rows[:index] + replacement + [row for row in rows[index:] if marker not in row]
        print(group, len(members), "->", len(replacement))
    encoded.text = pack(";".join((header, *rows)).encode()).decode()
    outputpath.write_bytes(pack(xml.tostring(level, encoding="utf-8", xml_declaration=True)))
    print("Backdrop objects", sum(",108,1," in row for row in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Compact existing gallery geometry")
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    compact(args.input, args.output)
