import gzip
import json
import math
import os
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


@lru_cache(maxsize=1)
def brushes():
    sibling = Path(__file__).resolve().parents[4] / "cv003.github.io/gd/assets/atlases"
    folder = Path(os.getenv("IMG2GD_ATLAS", sibling))
    with gzip.open(folder / "objectatlas.gz") as file:
        atlas = json.load(file)
    pages = [Image.open(folder / name).convert("RGBA") for name in atlas["atlases"]]
    ids = {497, 496, 693, 694, 1192, 1199, 1837, 2943, 2851, 2952, 3598, 3599}
    shapes = []
    templates = []
    for entry in atlas["objects"]:
        obj = dict(zip(atlas["objectKeys"], entry))
        if obj["id"] not in ids:
            continue
        left, top, width, height = obj["source"]
        crop = pages[obj["page"]].crop((left, top, left + width, top + height))
        alpha = np.array(crop.getchannel("A"))
        l, b, r, t = obj["bounds"]
        for turns in range(4):
            rotated = np.rot90(alpha, -turns)
            template = cv2.resize(rotated, (24, 24), interpolation=cv2.INTER_AREA)
            if any(np.abs(template.astype(int) - prev.astype(int)).mean() < 1 for prev in templates):
                continue
            templates.append(template)
            shapes.append((obj["id"], turns, r - l, t - b))
    return (np.asarray(templates, dtype=np.float32).reshape(-1, 576) / 255, shapes)


def match(patch, x, y):
    h, w = patch.shape
    if min(h, w) < 2:
        return None
    coverage = patch.mean()
    if coverage > 0.988:
        return x + w / 2, y + h / 2, w, h, 0, 0
    templates, shapes = brushes()
    small = cv2.resize(patch.astype("float32"), (24, 24), interpolation=cv2.INTER_AREA).ravel()
    error = np.abs(templates - small).mean(axis=1)
    best = int(error.argmin())
    if error[best] > min(0.065, 0.11 * coverage):
        return None
    objectid, turns, width, height = shapes[best]
    if turns % 2:
        h, w = w, h
    return (
        x + patch.shape[1] / 2,
        y + patch.shape[0] / 2,
        w * 30 / width,
        h * 30 / height,
        (turns * 90,) * 2,
        -objectid,
    )


def ellipses(patch, x, y):
    if min(patch.shape) < 8 or patch.size < 120:
        return []
    paths, _ = cv2.findContours(patch, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    if len(paths) != 1 or len(paths[0]) < 6:
        return []
    path = paths[0]
    outlines = [[path]]
    hull = cv2.convexHull(path, returnPoints=False)
    defects = cv2.convexityDefects(path, hull) if len(hull) >= 3 else None
    if defects is not None:
        indent = sorted(defects.reshape(-1, 4), key=lambda point: -point[3])
        if len(indent) >= 2 and indent[1][3] > 256 * min(patch.shape) * 0.025:
            a, b = sorted((indent[0][2], indent[1][2]))
            outlines.append([path[a:b], np.vstack((path[b:], path[:a]))])
    height, width = patch.shape
    limit = max(patch.shape) * 1.6
    for arcs in outlines:
        if min(map(len, arcs)) < 6:
            continue
        fits = []
        left, top, right, bottom = 0, 0, width, height
        for arc in arcs:
            ellipse = cv2.fitEllipse(arc)
            (cx, cy), (w, h), angle = ellipse
            if not (1 <= min(w, h) <= max(w, h) <= limit and math.isfinite(angle)):
                break
            theta = math.radians(angle)
            rx = math.hypot(w * math.cos(theta), h * math.sin(theta)) / 2
            ry = math.hypot(w * math.sin(theta), h * math.cos(theta)) / 2
            if not (-rx <= cx <= width - 1 + rx and -ry <= cy <= height - 1 + ry):
                break
            left = min(left, math.floor(cx - rx) - 1)
            top = min(top, math.floor(cy - ry) - 1)
            right = max(right, math.ceil(cx + rx) + 2)
            bottom = max(bottom, math.ceil(cy + ry) + 2)
            fits.append(ellipse)
        else:
            mask = np.zeros((bottom - top, right - left), dtype=patch.dtype)
            for (cx, cy), size, angle in fits:
                cv2.ellipse(mask, ((cx - left, cy - top), size, angle), 1, -1)
            inside = mask[-top : height - top, -left : width - left]
            outside = np.count_nonzero(mask) - np.count_nonzero(inside)
            if np.count_nonzero(inside ^ patch) + outside < 0.065 * patch.sum():
                return [
                    (x + cx + 0.5, y + cy + 0.5, w * 0.6, h * 0.6, (angle, angle), -497)
                    for (cx, cy), (w, h), angle in fits
                ]
    return []
