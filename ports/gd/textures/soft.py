from functools import lru_cache
import gzip
import json
import math
import os
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


@lru_cache(maxsize=1)
def textures():
    sibling = Path(__file__).resolve().parents[4] / "cv003.github.io/gd/assets/atlases"
    folder = Path(os.getenv("IMG2GD_ATLAS", sibling))
    with gzip.open(folder / "objectatlas.gz") as file:
        atlas = json.load(file)
    pages = [Image.open(folder / name).convert("RGBA") for name in atlas["atlases"]]
    library = {}
    for row in atlas["objects"]:
        obj = dict(zip(atlas["objectKeys"], row))
        if obj["id"] in (497, 3807, 3827, 3958, 3959, 3961, 3965, 3973):
            x, y, w, h = obj["source"]
            mask = pages[obj["page"]].crop((x, y, x + w, y + h)).getchannel("A")
            l, b, r, t = obj["bounds"]
            library[obj["id"]] = np.asarray(mask, dtype="float32") / 255, r - l, t - b
    return library


def fitsoft(pixels, budget, bubble):
    height, width = pixels.shape[:2]
    side = 54
    pad = 7
    ratio = side / max(width, height)
    w, h = max(3, round(width * ratio)), max(3, round(height * ratio))
    shape = (h + 2 * pad, w + 2 * pad)
    y, x = np.indices(shape, dtype="float32")
    goal = np.zeros((*shape, 4), "float32")
    rgba = pixels.astype("float32") / 255
    rgba[:, :, :3] *= rgba[:, :, 3:]
    goal[pad : pad + h, pad : pad + w] = cv2.resize(rgba, (w, h), interpolation=cv2.INTER_AREA)
    goal = goal.reshape(-1, 4)
    canvas = np.zeros_like(goal)
    library = textures()
    parts = []
    center = (pad + w / 2 - 0.5, pad + h / 2 - 0.5)
    for step in range(min(budget, 36 if bubble else 19)):
        residual = goal - canvas
        contrast = residual[:, :3] - 0.44 * residual[:, 3:]
        power = np.maximum(contrast, 0).max(axis=1).reshape(shape) ** 2
        proposals = []
        if step == 0 and bubble:
            for obj in (3807, 3961, 3965):
                for sx in (0.98, 1.01, 1.04, 1.07):
                    for sy in (0.98, 1.01, 1.04, 1.07):
                        proposals.append((obj, *center, w * sx, h * sy, 0))
        else:
            fields = (
                power,
                contrast[:, 0].reshape(shape),
                contrast[:, 1].reshape(shape),
                contrast[:, 2].reshape(shape),
                residual[:, 3].reshape(shape),
            )
            for field, kernel in zip(fields, (1.5, 2, 2, 2, 4)):
                score = cv2.GaussianBlur(field, (0, 0), kernel)
                py, px = np.unravel_index(score.argmax(), shape)
                for size in (0.10, 0.21, 0.4, 0.72, 1.2, 1.75):
                    for aspect in (0.5, 1, 2):
                        for angle in ((-42, 0, 42) if aspect != 1 else (0,)):
                            for obj in ((3958, 3959, 497) if bubble else (3958, 3959, 3827)):
                                proposals.append(
                                    (obj, px, py, w * size * aspect**0.5, h * size / aspect**0.5, angle)
                                )
            if not bubble:
                for obj in (3958, 3959, 3827, 3973):
                    for sx in (0.42, 0.68, 0.94, 1.22, 1.5, 1.8, 2.1):
                        for sy in (0.20, 0.46, 0.73, 1.0, 1.45, 1.9):
                            proposals.append((obj, *center, w * sx, h * sy, 0))
        best = (-1, None)
        for offset in range(0, len(proposals), 48):
            batch = proposals[offset : offset + 48]
            stamps = []
            for obj, px, py, sw, sh, angle in batch:
                mask, _, _ = library[obj]
                a = math.radians(angle)
                c, s = math.cos(a), math.sin(a)
                dx, dy = x - px, y - py
                mx = ((c * dx + s * dy) / sw + 0.5) * mask.shape[1] - 0.5
                my = ((-s * dx + c * dy) / sh + 0.5) * mask.shape[0] - 0.5
                stamp = cv2.remap(
                    mask,
                    mx.astype(np.float32, copy=False),
                    my.astype(np.float32, copy=False),
                    cv2.INTER_LINEAR,
                    borderMode=cv2.BORDER_CONSTANT,
                )
                stamps.append(stamp.ravel())
            stamps = np.stack(stamps)
            squares = stamps * stamps
            norm = squares.sum(axis=1).clip(1e-8)
            old = squares @ canvas[:, :3] / norm[:, None]
            change = stamps @ residual[:, :3] / norm[:, None]
            remaining = 1 - canvas[:, 3]
            strength = ((stamps @ (residual[:, 3] * remaining)) / (squares @ (remaining**2)).clip(1e-8)).clip(
                0, 1
            )
            feasible = (
                np.maximum(change / (1 - old).clip(1e-5), -change / old.clip(1e-5)).max(axis=1).clip(0, 1)
            )
            for candidate in (strength, np.maximum(strength, feasible)):
                color = np.minimum(candidate[:, None], np.maximum(0, change + old * candidate[:, None]))
                paint = np.column_stack((color, candidate))[:, None, :]
                delta = stamps[:, :, None] * (paint - canvas[None] * candidate[:, None, None])
                gain = (delta * (2 * residual[None] - delta)).sum(axis=(1, 2))
                i = int(gain.argmax())
                if gain[i] > best[0]:
                    best = (float(gain[i]), (batch[i], candidate[i], color[i], delta[i].copy()))
        if best[0] <= 0.008:
            break
        (obj, px, py, sw, sh, angle), strength, color, delta = best[1]
        canvas += delta
        _, uw, uh = library[obj]
        rgb = tuple(np.round(color / max(1e-8, strength) * 255).clip(0, 255).astype(int))
        parts.append(
            (
                (px - pad + 0.5) * width / w,
                (py - pad + 0.5) * height / h,
                sw * width / w * 30 / uw,
                sh * height / h * 30 / uh,
                (angle, angle),
                -obj,
                rgb,
                max(1, round(255 * strength)),
                step,
            )
        )
    return parts
