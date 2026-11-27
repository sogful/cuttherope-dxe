import math
from functools import lru_cache

import cv2
import numpy as np
from shapely import Polygon, constrained_delaunay_triangles, get_coordinates, make_valid

from art import palette


def presets(count, rng, source=None):
    colorsets = (2,) if source is not None and source.grayscale else (4, 7, 11)
    choices = [(colors, shades, detail, reverse, strips)
               for colors in colorsets for shades in (2, 3, 4, 5)
               for detail in (.27, .43, .54, .68, .82, 1.05) for reverse in (False, True)
               for strips in (True, False)]
    rng.shuffle(choices)
    first, second = (2, 2) if colorsets == (2,) else (7, 4)
    choices[:0] = [(first, 5, .43, False, False), (second, 2, .43, True, False),
                   (second, 2, .43, False, True)]
    names = ("Dark ink first", "Light ink first")
    for colors, shades, detail, reverse, strips in dict.fromkeys(choices):
        fill = "Curve strips" if strips else "Contour mesh"
        yield {"colors": colors, "shades": shades, "detail": detail, "reverse": reverse, "strips": strips,
               "label": f"{fill} · {names[reverse].lower()} · up to {shades} opacity bands · {detail:g} px"}
        count -= 1
        if count <= 0:
            break


def prepare(pixels):
    return sourceplan(np.asarray(pixels, dtype=np.uint8))


def trace(prepared, preset, limit):
    if not prepared.visible or limit <= 0:
        return []
    if prepared.solid:
        w, h, rgba = prepared.solid
        return [[495, w / 2, h / 2, round(w/38.4, 6), round(h/38.4, 6), 0, 0, 0, *rgba, 5, 1, 0]]
    colors = 2 if prepared.grayscale else -preset["colors"]
    detail = preset["detail"]
    attempts = [(colors, multiplier, preset["shades"]) for multiplier in (1, 1.85, 3.6)]
    if not prepared.grayscale:
        attempts = [(colors, 1, preset["shades"]), (colors, 1.85, 2), (colors, 3.6, 1),
                    (-min(4, abs(colors)), 2.8, 1), (-3, 4, 1), (-3, 7, 1)]
    else:
        attempts.append((colors, 4.4, min(preset["shades"], 2)))
    for colors, multiplier, bands in attempts:
        fields = prepared.fields(colors, preset["reverse"])
        rows = []
        rank = 0
        for i, (rgb, field) in enumerate(fields):
            shades = bands
            if colors < 0 and i > 0:
                shades = 1
            elif i == len(fields) - 1 and np.mean((field < 12) | (field > 242)) > .85:
                shades = max(1, shades - 2)
            levels = prepared.levels(colors, preset["reverse"], i, shades)
            previous = 0
            for target in levels:
                rank += 1
                opacity = round(255 * (target - previous) / (255 - previous))
                threshold = (previous + target + 1) // 2
                paths = prepared.paths(colors, preset["reverse"], i, threshold)
                parts = outlines(paths, detail * multiplier, prepared.resolution, opacity, preset["strips"])
                for obj, x, y, w, h, angle in parts:
                    scale = prepared.scale
                    rows.append([obj, round(float(x) * scale, 4), round(float(y) * scale, 4),
                                 round(float(w) * scale, 6), round(float(h) * scale, 6), round(float(angle), 3),
                                 0, 0, *rgb, opacity, 5, rank, len(rows)])
                previous = target
                if len(rows) > limit:
                    break
            if len(rows) > limit:
                break
        if len(rows) <= limit:
            return rows
    return []


#//////////////////////////////////////////////////////////////////////#


class sourceplan:
    def __init__(self, pixels):
        height, width = pixels.shape[:2]
        first = pixels[0, 0]
        self.solid = (width, height, list(map(int, first))) if np.all(pixels == first) else None
        self.scale = max(1, math.ceil(max(height, width) / 240))
        if min(height, width) < 8 and max(height, width) <= 2048:
            self.scale = 1
        rgba = pixels.astype(np.float32) / 255
        if self.scale > 1:
            rgba[:, :, :3] *= rgba[:, :, 3:]
            rgba = np.pad(rgba, ((0, -height % self.scale), (0, -width % self.scale), (0, 0)))
            rgba = cv2.resize(rgba, None, fx=1/self.scale, fy=1/self.scale, interpolation=cv2.INTER_AREA)
            rgba[:, :, :3] /= np.maximum(rgba[:, :, 3:], 1e-6)
        self.alpha = rgba[:, :, 3]
        self.rgb = np.clip(rgba[:, :, :3] * 255, 0, 255)
        self.mask = self.alpha > min(.02, float(self.alpha.max()) / 2)
        visible = self.rgb[self.mask]
        self.visible = bool(visible.size)
        self.grayscale = self.visible and np.percentile(np.ptp(visible, axis=1), 99.5) <= 3
        self.resolution = 4 if max(self.alpha.shape) < 150 else 2
        self.fields = lru_cache(6)(self.fields)
        self.levels = lru_cache(100)(self.levels)
        self.paths = lru_cache(140)(self.paths)

    def fields(self, colors, reverse):
        visible = self.mask
        if self.grayscale:
            bounds = np.percentile(self.rgb[visible].mean(axis=1), (.25, 99.75)).round()
            centers = np.unique(bounds)[:, None].repeat(3, axis=1)
        else:
            centers = palette(self.rgb[visible].round().astype("uint8"), abs(colors))
        centers = centers.astype(np.float32)
        order = np.argsort(centers @ np.array([.2126, .7152, .0722]))
        centers = centers[order[::-1] if reverse else order]
        if len(centers) == 1:
            return [(tuple(map(int, centers[0])), np.uint8(self.alpha * 255 + .5))]
        flat = self.rgb.reshape(-1, 3)
        distance = np.sum((flat[:, None, :] - centers[None, :, :]) ** 2, axis=2)
        first, second = np.argsort(distance, axis=1)[:, :2].T
        line = centers[second] - centers[first]
        fraction = np.clip(np.sum((flat - centers[first]) * line, axis=1) /
                           np.maximum(1, np.sum(line * line, axis=1)), 0, 1)
        alpha = self.alpha.ravel()
        if colors < 0:
            result = [(tuple(map(int, centers[0])), np.uint8(self.alpha * 255 + .5))]
            for i in range(1, len(centers)):
                union = (first >= i) * (1 - fraction) + (second >= i) * fraction
                field = np.minimum(alpha, union).reshape(self.alpha.shape)
                result.append((tuple(map(int, centers[i])), np.uint8(field * 255 + .5)))
            return result
        available = np.ones_like(alpha)
        result = []
        for i in reversed(range(len(centers))):
            amount = alpha * (np.where(first == i, 1 - fraction, 0) + np.where(second == i, fraction, 0))
            plane = np.clip(amount / np.maximum(available, 1e-6), 0, 1)
            hidden = available < .065
            observed = (available > .5) & (plane > .04)
            if np.any(hidden) and np.any(observed):
                histogram = np.bincount(np.uint8(255 * plane[observed] + .5), minlength=256)
                plane[hidden] = histogram.argmax() / 255
            result.append((tuple(map(int, centers[i])), np.uint8(plane.reshape(self.alpha.shape) * 255 + .5)))
            available -= amount
        return result[::-1]

    def levels(self, colors, reverse, ink, count):
        field = self.fields(colors, reverse)[ink][1]
        hist = np.bincount(field.ravel(), minlength=256)
        peak = int(np.flatnonzero(hist)[-1])
        if peak == 0:
            return []
        if count == 1:
            return [peak]
        axis = np.arange(256)
        centers = [0, peak]
        for _ in range(count - 1):
            error = np.min((axis[:, None] - centers) ** 2, axis=1)
            gain = error * hist
            if gain.max() < 25:
                break
            centers.append(int(gain.argmax()))
        centers.sort()
        for _ in range(3):
            labels = np.argmin(np.abs(axis[:, None] - centers), axis=1)
            for j in range(1, len(centers) - 1):
                weights = hist * (labels == j)
                if weights.sum():
                    centers[j] = round(float(weights @ axis) / weights.sum())
        return sorted(set(centers) - {0})

    def paths(self, colors, reverse, ink, threshold):
        field = self.fields(colors, reverse)[ink][1]
        factor = self.resolution
        padded = np.pad(field, 1)
        smooth = cv2.resize(padded, None, fx=factor, fy=factor, interpolation=cv2.INTER_LINEAR)
        mask = np.uint8(smooth >= threshold)
        paths, tree = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
        if tree is None:
            return []
        result = []
        for i, path in enumerate(paths):
            if tree[0, i, 3] >= 0 or cv2.contourArea(path) < .6 * factor ** 2:
                continue
            children = []
            child = tree[0, i, 2]
            while child >= 0:
                if cv2.contourArea(paths[child]) >= .7 * factor ** 2:
                    children.append(paths[child])
                child = tree[0, child, 0]
            result.append((path, children))
        return result


#//////////////////////////////////////////////////////////////////////#


def fitellipse(path, factor, tolerance):
    if len(path) < 8:
        return None
    (x, y), (width, height), angle = cv2.fitEllipse(path)
    if not (2 * factor <= min(width, height) <= max(width, height) <= 500 * factor):
        return None
    if abs(cv2.contourArea(path)/(math.pi * width * height / 4) - 1) > .055:
        return None
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    u, v = (path[:, 0] - (x, y)).T
    radius = np.hypot((u*c + v*s) * 2/width, (v*c - u*s) * 2/height)
    deviation = np.abs(radius - 1) * min(width, height) / (2*factor)
    if deviation.mean() > max(.19, tolerance*.48) or deviation.max() > max(.59, tolerance*1.65):
        return None
    return (497, (x+.5)/factor-1, (y+.5)/factor-1, width/(50*factor), height/(50*factor), angle)


def points(path, tolerance, factor):
    simple = cv2.approxPolyDP(path, tolerance * factor, True)[:, 0]
    return (simple + .5) / factor - 1


def outlines(paths, tolerance, factor, opacity, strips):
    polygons = []
    for path, holes in paths:
        if not holes:
            ellipse = fitellipse(path, factor, tolerance)
            if ellipse is not None:
                yield ellipse
                continue
        shell = points(path, tolerance, factor)
        if len(shell) < 3:
            continue
        rings = [ring for hole in holes if len(ring := points(hole, tolerance, factor)) >= 3]
        if not rings and len(shell) == 4:
            x, y = shell.min(axis=0)
            w, h = shell.max(axis=0) - (x, y)
            if cv2.contourArea(shell.astype("float32")) >= w * h * .997:
                yield 495, x+w/2, y+h/2, w/38.4, h/38.4, 0
                continue
        if strips:
            yield from scanfill([shell, *rings], opacity)
            continue
        polygon = Polygon(shell, rings)
        polygons.append(polygon if polygon.is_valid else make_valid(polygon))
    if polygons:
        mesh = constrained_delaunay_triangles(polygons)
        coords = get_coordinates(mesh)
        if len(coords):
            yield from triangles(coords.reshape(-1, 4, 2)[:, :3], opacity)


def triangles(coords, opacity):
    corners = coords[:, :, 0] + coords[:, :, 1] * 1j
    opposite = np.argmax(np.abs(corners - np.roll(corners, -1, axis=1)), axis=1)
    i = np.arange(len(corners))
    a, b, c = (corners[i, (opposite + step) % 3] for step in range(3))
    direction = (b-a) / np.maximum(.00001, abs(b-a))
    foot = a + direction * ((c-a)*direction.conj()).real
    for end in (a, b):
        u, v = end-foot, c-foot
        swap = (u.conj()*v).imag < 0
        u, v = np.where(swap, v, u), np.where(swap, u, v)
        w, h = abs(u), abs(v)
        keep = np.minimum(w, h) >= .018
        center = foot + (u+v)/2
        angle = np.angle(-u)
        radius = w*h / np.maximum(.00001, w+h+np.hypot(w,h))
        extra = np.minimum(.23 if opacity == 255 else .10, radius * .095)
        grow = np.minimum(extra / np.maximum(.00001, radius), .52 / np.maximum(w,h).clip(.01))
        extra = grow * radius
        center += ((extra - w*grow/2) + (extra - h*grow/2)*1j) * np.exp(angle*1j)
        for x, y, width, height, theta in zip(center.real[keep], center.imag[keep], w[keep]*(1+grow[keep])/30,
                                              h[keep]*(1+grow[keep])/30, np.degrees(angle[keep]), strict=True):
            yield 693, float(x), float(y), float(width), float(height), float(theta)


#//////////////////////////////////////////////////////////////////////#


def scanfill(rings, opacity):
    edges = np.concatenate([np.stack((ring, np.roll(ring, -1, axis=0)), axis=1) for ring in rings])
    edges = edges[edges[:, 0, 1] != edges[:, 1, 1]]
    if not edges.size:
        return
    (x, y), (xx, yy) = edges.transpose(1, 2, 0)
    levels = np.unique(y.tolist() + yy.tolist())
    ymin, ymax = np.minimum(y, yy), np.maximum(y, yy)
    slopes = (xx - x) / (yy - y)
    for top, bottom in zip(levels[:-1], levels[1:], strict=True):
        inside = (ymin < bottom) & (ymax > top)
        a = x[inside] + (top-y[inside])*slopes[inside]
        b = x[inside] + (bottom-y[inside])*slopes[inside]
        sort = np.argsort(a+b)
        for li, ri in zip(sort[::2], sort[1::2]):
            left, endleft = a[li], b[li]
            right, endright = a[ri], b[ri]
            if max(right-left, endright-endleft) <= .025:
                continue
            middleleft, middleright = max(left, endleft), min(right, endright)
            if middleleft > middleright+.002:
                ring = np.array([(left,top), (right,top), (endright,bottom), (endleft,bottom)])
                yield from triangles(ring[[[0,1,2],[0,2,3]]], opacity)
                continue
            height = bottom-top
            cy = (top+bottom)/2
            if middleright-middleleft > .01:
                yield 495, (middleleft+middleright)/2, cy, (middleright-middleleft)/38.4, height/38.4, 0
            if abs(endleft-left) > .01:
                width = abs(endleft-left)
                angle = -90 if left < endleft else 0
                sw, sh = (height, width) if angle else (width, height)
                yield 693, (left+endleft)/2, cy, sw/30, sh/30, angle
            if abs(endright-right) > .01:
                width = abs(endright-right)
                angle = 180 if right > endright else 90
                sw, sh = (height, width) if angle == 90 else (width, height)
                yield 693, (right+endright)/2, cy, sw/30, sh/30, angle
