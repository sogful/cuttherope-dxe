import hashlib
import itertools
import json
import math
from dataclasses import dataclass, replace

import cv2
import numpy as np
from PIL import Image

ranges = {
    "char_animations": [(0, 18), (19, 27), (28, 31), (32, 40), (43, 67), (68, 83)],
    "char_animations2": [(0, 19), (20, 46), (47, 76)],
    "char_animations3": [(0, 12)],
    "candies/obj_candy_fx": [(0, 9)],
    "obj_bubble": [(4, 16), (18, 29)],
    "obj_star_idle": [(1, 18)],
    "obj_star_disappear": [(0, 12)],
    "confetti_particles": [(0, 8), (9, 17), (18, 26)],
}


holds = {"char_animations": {1: 0, 3: 2, 5: 4, 7: 8, 9: 10, 11: 10, 13: 12, 15: 16, 17: 18, 25: 24, 26: 27}}


@dataclass
class layer:
    index: int | None
    x: int
    y: int
    image: Image.Image


@dataclass
class station:
    name: str
    indices: tuple
    width: int
    height: int
    layers: list
    states: list


# //////////////////////////////////////////////////////////////////////#


def decompose(name, entries, atlas):
    boxes = []
    for index, image in entries:
        x, y = 0, 0
        if atlas:
            trim = atlas[index]["spriteSourceSize"]
            x, y = trim["x"], trim["y"]
        left, top, right, bottom = image.getchannel("A").getbbox() or (0, 0, 1, 1)
        boxes.append((x + left, y + top, x + right, y + bottom))
    left, top = map(min, zip(*(box[:2] for box in boxes)))
    right, bottom = map(max, zip(*(box[2:] for box in boxes)))
    width, height = right - left, bottom - top
    indices = tuple(index for index, _ in entries)
    result = station(name, indices, width, height, [], [])
    if len(entries) == 1:
        index, image = entries[0]
        bounds = image.getchannel("A").getbbox()
        if bounds:
            result.layers.append(layer(index, 0, 0, image.crop(bounds)))
        result.states.append(tuple(range(len(result.layers))))
        return result

    unique = []
    lookup = {}
    order = []
    for i, ((index, image), box) in enumerate(zip(entries, boxes)):
        canvas = np.zeros((height, width, 4), dtype=np.uint8)
        bounds = image.getchannel("A").getbbox()
        if bounds:
            pixels = np.array(image.crop(bounds))
            pixels[pixels[:, :, 3] == 0] = 0
            x, y = box[0] - left, box[1] - top
            canvas[y : y + pixels.shape[0], x : x + pixels.shape[1]] = pixels
        key = canvas.tobytes()
        if key not in lookup:
            lookup[key] = len(unique)
            unique.append((i, canvas))
        order.append(lookup[key])
    states = [[] for _ in entries]

    def store(pixels, records):
        bounds = cv2.boundingRect(np.ascontiguousarray(pixels[:, :, 3]))
        x, y, w, h = bounds
        if w and h:
            number = len(result.layers)
            image = Image.fromarray(pixels[y : y + h, x : x + w].copy())
            result.layers.append(layer(indices[records[0][0]], x, y, image))
            for i, _ in records:
                states[i].append(number)

    def split(records):
        i, base = records[0]
        if len(records) == 1:
            store(base, records)
            return
        common = np.ones(base.shape[:2], dtype=bool)
        for _, pixels in records[1:]:
            common &= (pixels == base).all(axis=2)
        dx, dy, dw, dh = cv2.boundingRect(np.ascontiguousarray(~common, dtype=np.uint8))
        if dw and dh:
            regions = [
                (slice(0, dy), slice(None)),
                (slice(dy + dh, None), slice(None)),
                (slice(None), slice(0, dx)),
                (slice(None), slice(dx + dw, None)),
            ]
            alpha = base[:, :, 3]
            counts = [np.count_nonzero(alpha[region]) for region in regions]
            best = max(range(len(counts)), key=counts.__getitem__)
            if counts[best] >= max(100, np.count_nonzero(alpha) * 0.15):
                region = regions[best]
                pixels = np.zeros_like(base)
                pixels[region] = base[region]
                store(pixels, records)
                for _, frame in records:
                    frame[region] = 0
        middle = len(records) // 2
        split(records[:middle])
        split(records[middle:])

    split(unique)
    result.states = [tuple(states[unique[k][0]]) for k in order]
    return result


def stations(frames, images):
    for name, sprites in itertools.groupby(frames, key=lambda entry: entry[0]):
        ranges_by_frame = {i: start for start, end in ranges.get(name, ()) for i in range(start, end + 1)}
        atlas = []
        if name in ranges:
            atlas = json.loads((images / (name + ".json")).read_text(encoding="utf-8-sig"))["frames"]
            if isinstance(atlas, dict):
                atlas = sorted(atlas.values(), key=lambda frame: frame["index"])
        batches = []
        static = {}
        for _, run in itertools.groupby(sprites, key=lambda entry: ranges_by_frame.get(entry[1], entry[1])):
            entries = [(idx, image) for _, idx, image in run]
            item = decompose(name, entries, atlas)
            if len(entries) == 1 and item.layers:
                pixels = np.array(item.layers[0].image)
                pixels[pixels[:, :, 3] == 0] = 0
                key = pixels.shape, hashlib.sha256(pixels).digest()
                if key in static:
                    static[key].indices += item.indices
                    continue
                static[key] = item
            batches.append(item)
        yield from batches


# //////////////////////////////////////////////////////////////////////#


def playbackstation(sprite):
    aliases = holds.get(sprite.name, {})
    if len(sprite.states) == 1 or not any(i in aliases for i in sprite.indices):
        return sprite
    states = dict(zip(sprite.indices, sprite.states, strict=True))
    return replace(sprite, states=[states[aliases.get(i, i)] for i in sprite.indices])


def placement(sprite, scale):
    stride = max(30, math.ceil(sprite.height * scale / 30 + 1) * 30)
    next_row = itertools.count(1)
    visible = set(sprite.states[0])
    return [0 if i in visible else stride * next(next_row) for i in range(len(sprite.layers))]


def triggers(sprite, offsets, layer_groups, step_groups, x=0, y=420, delay=0.17):
    if len(sprite.states) == 1:
        return []
    result = []

    def emit(kind, *pairs, step=None):
        fields = [1, kind, 2, x, 3, y, *pairs]
        if step is not None:
            fields.extend([57, step, 62, 1, 87, 1])
        result.append(",".join(map(str, fields)) + ";")

    active_layers = {i for state in sprite.states for i in state}
    for i, (offset, group) in enumerate(zip(offsets, layer_groups, strict=True)):
        if offset and i in active_layers:
            emit(901, 51, group, 29, -offset, 10, 0)
            emit(1049, 51, group, 56, 0)
    delays = [delay]*len(sprite.states) if isinstance(delay,(int,float)) else delay
    emit(1268, 51, step_groups[1], 63, delays[0])
    for i, state in enumerate(sprite.states):
        old, new = set(sprite.states[i - 1]), set(state)
        for active, changed in [(0, old - new), (1, new - old)]:
            for item in sorted(changed):
                emit(1049, 51, layer_groups[item], 56, active, step=step_groups[i])
        emit(1268, 51, step_groups[(i + 1) % len(step_groups)], 63, delays[i], step=step_groups[i])
    return result
