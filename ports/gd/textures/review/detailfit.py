import math

import cv2
import numpy as np
from shapely import Polygon, constrained_delaunay_triangles, get_coordinates, make_valid

from art import palette
from brushes import brushes


class analysis:
    def __init__(self, pixels):
        pixels = np.asarray(pixels, dtype=np.uint8)
        height, width = pixels.shape[:2]
        self.large = width * height > 400000
        ratio = min(1, (144 if self.large else 224) / max(width, height))
        size = (max(1, round(width * ratio)), max(1, round(height * ratio)))
        if size != (width, height) and pixels[:, :, 3].min() == 255:
            pixels = cv2.resize(pixels, size, interpolation=cv2.INTER_AREA)
        rgba = pixels.astype(np.float32) / 255
        rgb = rgba[:, :, :3] * rgba[:, :, 3:]
        if size != (rgba.shape[1], rgba.shape[0]):
            rgb = cv2.resize(rgb, size, interpolation=cv2.INTER_AREA)
            rgba = cv2.resize(rgba[:, :, 3], size, interpolation=cv2.INTER_AREA)[:, :, None]
        else:
            rgba = rgba[:, :, 3:]
        self.rgb = np.clip(rgb / np.maximum(rgba, 1e-8), 0, 1)
        self.alpha = rgba[:, :, 0]
        self.ratio = (width / size[0], height / size[1])
        self.visible = self.alpha > .04
        self.mono = not np.any((self.rgb.max(2) - self.rgb.min(2) > .018) & self.visible)
        self.planes = {}
        self.masks = {}


def prepare(pixels):
    return analysis(pixels)


def presets(count, rng, source=None):
    large = source is not None and source.large
    mono = source is not None and source.mono
    depths = (2, 3) if large else (2, 3, 4, 5)
    colors = (2,) if mono else (3, 5) if large else (3, 5, 7)
    tolerances = (.48, .68, .87, 1.1) if large else (.24, .38, .52, .71, .94)
    faces = (1, 2) if large else (1, 2, 3)
    combinations = [(bands, inks, tolerance, surface)
                    for bands in depths for inks in colors for tolerance in tolerances for surface in faces]
    rng.shuffle(combinations)
    combinations.insert(0, (3, colors[-1], tolerances[0], 1))
    unique = list(dict.fromkeys(combinations))
    for i in range(count):
        bands, inks, tolerance, surface = unique[i % len(unique)]
        curves = rng.choice((.005, .014))
        yield {"surface": surface, "bands": bands, "colors": inks, "tolerance": tolerance, "curves": curves,
               "label": f"Atlas fit, {bands} shadow levels, {surface} face levels, {tolerance:g} px curves"}


# //////////////////////////////////////////////////////////////////////#


def pigments(source, count):
    rgb = source.rgb
    alpha = source.alpha
    if source.mono:
        bright = rgb.mean(axis=2)
        return [(np.zeros(3), alpha * (1 - bright)), (np.ones(3), alpha * bright)]
    samples = np.rint(rgb[source.visible] * 255).astype(np.uint8)
    colors = palette(samples, count).astype(np.float32) / 255
    if len(colors) == 1:
        return [(colors[0], alpha)]
    colors = colors[np.argsort(colors.sum(1))]
    errors = np.full(alpha.shape, np.inf, np.float32)
    first = np.zeros(alpha.shape, np.uint8)
    second = np.zeros_like(first)
    fraction = np.zeros_like(alpha)
    for i, left in enumerate(colors[:-1]):
        delta = rgb - left
        for j, right in enumerate(colors[i+1:], i+1):
            span = right - left
            weight = np.clip(np.sum(delta * span, axis=2) / max(1e-7, span @ span), 0, 1)
            error = np.sum((delta - weight[:, :, None] * span) ** 2, axis=2)
            take = error < errors
            first[take], second[take] = i, j
            fraction[take] = weight[take]
            errors[take] = error[take]
    return [(color, alpha * ((first == i) * (1 - fraction) + (second == i) * fraction))
            for i, color in enumerate(colors)]


def coverageplanes(source, colors):
    key = 2 if source.mono else colors
    if key in source.planes:
        return source.planes[key]
    planes = []
    transmission = np.ones_like(source.alpha)
    for color, weight in reversed(pigments(source, colors)):
        cover = np.clip(weight / np.maximum(transmission, 1e-8), 0, 1)
        hidden = transmission < .025
        if hidden.any() and not hidden.all():
            _, labels = cv2.distanceTransformWithLabels(hidden.astype(np.uint8), cv2.DIST_L2, 5,
                                                        labelType=cv2.DIST_LABEL_PIXEL)
            cover[hidden] = cover[~hidden][labels[hidden] - 1]
        planes.append((tuple(np.rint(color * 255).astype(int).tolist()), cover, transmission))
        transmission = np.maximum(0, transmission - weight)
    source.planes[key] = planes[::-1]
    return source.planes[key]


def levels(cover, exposed, bands):
    quant = np.rint(cover * 255).astype(np.uint8)
    hist = np.bincount(quant.ravel(), weights=exposed.ravel(), minlength=256)
    hist[:3] = 0
    if not hist.any():
        return []
    centers = [0, int(hist.argmax())]
    active = np.arange(256)
    for _ in range(bands - 1):
        distance = np.min(np.abs(active[:, None] - np.array(centers)), axis=1)
        value = int(np.argmax(hist * distance ** 1.65))
        if distance[value] < 7:
            break
        centers.append(value)
    centers = np.array(sorted(centers), dtype=float)
    for _ in range(4):
        which = np.abs(active[:, None] - centers).argmin(axis=1)
        for i in range(1, len(centers)):
            weights = hist * (which == i)
            if weights.any():
                peak = weights.argmax()
                centers[i] = peak if weights[peak] > .28 * weights.sum() else np.average(active, weights=weights)
    if hist[255] > .1 * hist[which == len(centers)-1].sum():
        centers[-1] = 255
    return np.rint(centers[1:]).astype(int).tolist()


def brushfit(path, holes, scale):
    x, y, width, height = cv2.boundingRect(path)
    if min(width, height) < 2 * scale or width * height < 12 * scale ** 2:
        return None
    templates, objects = brushes()
    area = cv2.contourArea(path) - sum(cv2.contourArea(hole) for hole in holes)
    if area < 6 * scale ** 2:
        return None
    box = cv2.minAreaRect(path)
    (bx, by), (bw, bh), degrees = box
    poses = [(x + (width-1)/2, y + (height-1)/2, width, height, 0)]
    if min(bw, bh) > scale and 5 < degrees % 90 < 85:
        poses.append((bx, by, bw+1, bh+1, degrees))
    best = None
    for cx, cy, w, h, angle in poses:
        a = math.radians(angle)
        cosine, sine = math.cos(a), math.sin(a)
        matrix = np.array([[cosine / w, -sine / h], [sine / w, cosine / h]]) * 48
        outlines = [np.rint(((r[:, 0] - (cx, cy)) @ matrix + 23.5) * 16).astype(np.int32)
                    for r in (path, *holes)]
        stamp = np.zeros((48, 48), dtype=np.uint8)
        cv2.fillPoly(stamp, outlines, 255, shift=4)
        small = cv2.resize(stamp, (24, 24), interpolation=cv2.INTER_AREA).astype(np.float32).ravel()/255
        distance = np.abs(templates-small).mean(axis=1)
        i = int(distance.argmin())
        score = float(distance[i] / max(.14, small.mean()))
        if score >= .13 or (best and score >= best[0]):
            continue
        kind, turns, naturalw, naturalh = objects[i]
        sw, sh = (h, w) if turns % 2 else (w, h)
        best = (score, kind, (cx+.5)/scale-1, (cy+.5)/scale-1,
                sw/(naturalw*scale), sh/(naturalh*scale), angle + turns*90)
    return best


def coveragemasks(source, colors, bands, surface):
    result = []
    planes = coverageplanes(source, colors)
    for index, (color, cover, exposed) in enumerate(planes):
        depth = surface if index == len(planes) - 1 else bands
        key = (2 if source.mono else colors, index, depth)
        if key in source.masks:
            result.extend(source.masks[key])
            continue
        masks = []
        targets = levels(cover, exposed, depth)
        if not targets:
            continue
        height, width = cover.shape
        scale = 3 if max(height, width) <= 128 else 2
        enlarged = cv2.resize(np.pad(cover, 1), None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
        previous = 0
        for target in targets:
            threshold = (previous + target) / 510
            opacity = round(255 * (target - previous) / (255 - previous))
            previous = target
            if opacity < 1:
                continue
            mask = (enlarged >= threshold).astype(np.uint8)
            paths, tree = cv2.findContours(mask, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
            if tree is None:
                continue
            rings = []
            for i, path in enumerate(paths):
                if tree[0, i, 3] >= 0 or len(path) < 3 or cv2.contourArea(path) < scale * scale * .65:
                    continue
                holes = []
                child = tree[0, i, 2]
                while child >= 0:
                    if len(paths[child]) >= 3 and cv2.contourArea(paths[child]) >= scale * scale * .65:
                        holes.append(paths[child])
                    child = tree[0, child, 0]
                rings.append((path, holes, brushfit(path, holes, scale)))
            if rings:
                visible = None if exposed.min() > .13 else exposed
                masks.append((color, opacity, rings, scale, visible))
        source.masks[key] = masks
        result.extend(masks)
    return result


# //////////////////////////////////////////////////////////////////////#


def ellipsefit(path, scale, tolerance):
    if len(path) < 8:
        return None
    (x, y), (width, height), angle = cv2.fitEllipse(path)
    if min(width, height) < 3 * scale or max(width, height) > 800 * scale:
        return None
    a = math.radians(angle)
    dx, dy = (path[:, 0].astype(float) - (x, y)).T
    u = (math.cos(a) * dx + math.sin(a) * dy) / (width / 2)
    v = (-math.sin(a) * dx + math.cos(a) * dy) / (height / 2)
    radial = np.abs(np.hypot(u, v) - 1)
    if radial.mean() > tolerance + .34 / min(width,height) or np.quantile(radial, .96) > .07:
        return None
    return ((x + .5) / scale - 1, (y + .5) / scale - 1, width / scale, height / scale, angle)


def ring(path, tolerance, scale, exposure):
    simplified = cv2.approxPolyDP(path, tolerance * scale, True)[:, 0]
    if exposure is not None and len(simplified) > 5:
        coarser = cv2.approxPolyDP(path, max(tolerance * 3, 3) * scale, True)[:, 0]
        keys = set(map(tuple, coarser))
        fine = (simplified + .5) / scale - 1
        x, y = np.floor(fine).astype(int).T
        visible = exposure[y.clip(0, exposure.shape[0]-1), x.clip(0, exposure.shape[1]-1)] > .13
        keep = visible | np.roll(visible, 1) | np.roll(visible, -1) | [tuple(p) in keys for p in simplified]
        if keep.sum() >= 3:
            simplified = simplified[keep]
    return (simplified.astype(np.float64) + .5) / scale - 1


def pieces(poly, overlap):
    faces = get_coordinates(constrained_delaunay_triangles(poly)).reshape(-1, 4, 2)[:, :3]
    if not len(faces):
        return []
    corners = faces[:, :, 0] + 1j * faces[:, :, 1]
    sides = np.roll(corners, -1, axis=1) - corners
    k = np.abs(sides).argmax(axis=1)
    idx = np.arange(len(k))
    a, b, c = corners[idx, k], corners[idx, (k+1)%3], corners[idx, (k+2)%3]
    direction = (b - a) / np.maximum(1e-8, np.abs(b-a))
    foot = a + direction * ((c-a) * direction.conj()).real
    near = np.abs(((a-c).conj() * (b-c)).real) <= .015 * np.minimum(abs(a-c), abs(b-c))
    origin = np.concatenate((c[near], foot[~near], foot[~near]))
    u = np.concatenate((a[near]-c[near], (a-foot)[~near], (b-foot)[~near]))
    v = np.concatenate((b[near]-c[near], (c-foot)[~near], (c-foot)[~near]))
    valid = np.minimum(abs(u), abs(v)) >= .02
    origin, u, v = origin[valid], u[valid], v[valid]
    swap = (u.conj() * v).imag < 0
    u, v = np.where(swap, v, u), np.where(swap, u, v)
    width, height = abs(u), abs(v)
    rad = width * height / (width + height + np.hypot(width, height))
    margin = np.minimum(overlap, .06 * rad)
    growth = margin / np.maximum(1e-8, rad)
    shift = ((margin - width*growth/2) + 1j*(margin - height*growth/2)) * (-u/width)
    center = origin + (u+v)/2 + shift
    return np.round(np.column_stack((center.real, center.imag, width*(1+growth)/30,
                                     height*(1+growth)/30, np.rad2deg(np.angle(-u)))), 6).tolist()


def geometry(masks, ratio, tolerance, curves, limit):
    rows = []
    rx, ry = ratio
    for rank, (color, opacity, rings, scale, exposure) in enumerate(masks, 1):
        for outer, holes, match in rings:
            if match and match[0] < .055 + curves * 4 and abs(rx - ry) < .005 * max(rx, ry):
                _, kind, x, y, sx, sy, angle = match
                rows.append([kind, round(x*rx, 5), round(y*ry, 5), round(sx*rx, 6),
                             round(sy*ry, 6), round(angle, 4), 0, 0, *color, opacity, 5, rank, len(rows)])
                if len(rows) > limit:
                    return []
                continue
            ellipse = None if holes else ellipsefit(outer, scale, curves)
            if ellipse is not None and abs(rx - ry) < .005 * max(rx, ry):
                x, y, width, height, angle = ellipse
                rows.append([497, round(x*rx, 5), round(y*ry, 5), round(width*rx/50, 6),
                             round(height*ry/50, 6), round(angle, 4), 0, 0, *color, opacity, 5, rank, len(rows)])
            else:
                hull = ring(outer, tolerance, scale, exposure)
                if len(hull) < 3:
                    continue
                holes = [r for hole in holes if len(r := ring(hole, tolerance, scale, exposure)) >= 3]
                poly = Polygon(hull * ratio, [r * ratio for r in holes])
                if not poly.is_valid:
                    poly = make_valid(poly, method="structure", keep_collapsed=False)
                shape = pieces(poly, .11 * min(rx, ry) * (opacity / 255) ** 3)
                if len(rows) + len(shape) > limit:
                    return []
                offset = len(rows)
                rows.extend([693, *item, 0, 0, *color, opacity, 5, rank, offset+i]
                            for i, item in enumerate(shape))
            if len(rows) > limit:
                return []
    return rows


def trace(source, preset, limit):
    if limit < 1 or not source.visible.any():
        return []
    colors, bands, surface = preset["colors"], preset["bands"], preset["surface"]
    tolerance = preset["tolerance"]
    if source.large:
        colors = min(colors, 5)
        bands = min(bands, 3)
        surface = min(surface, 2)
        tolerance = max(.48, tolerance)
    masks = coveragemasks(source, colors, bands, surface)
    for factor in (1, 1.8, 3.5):
        rows = geometry(masks, source.ratio, tolerance * factor, preset["curves"], limit)
        if rows:
            return rows
    return []
