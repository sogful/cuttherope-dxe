import math

import cv2
import numpy as np
from PIL import Image
from shapely import Polygon, constrained_delaunay_triangles, make_valid

from brushes import ellipses, match
from fit import fit
from soft import fitsoft


def rectangles(image, budget):
    w, h = image.size
    for x, y, right, bottom, shape, rgb, alpha in fit(image, budget):
        yield (x + right) * w / 2, (y + bottom) * h / 2, (right - x) * w, (
            bottom - y
        ) * h, 0, shape, rgb, alpha, 0


def triangles(poly):
    for face in constrained_delaunay_triangles(poly).geoms:
        points = [complex(x, y) for x, y in list(face.exterior.coords)[:3]]
        yield from triangles_for_face(points)


def right_triangle(origin, u, v):
    if (u.conjugate() * v).imag < 0:
        u, v = v, u
    center = origin + (u + v) / 2
    angle = math.degrees(math.atan2(-u.imag, -u.real))
    return center.real, center.imag, abs(u), abs(v), (angle, angle), 4


def triangles_for_face(points):
    a, b, c = max(
        ((points[i], points[(i + 1) % 3], points[(i + 2) % 3]) for i in range(3)),
        key=lambda face: abs(face[0] - face[1]),
    )
    if abs(a - b) < 0.01:
        return
    if abs(((a - c).conjugate() * (b - c)).real) <= abs(a - c) * abs(b - c) * 0.001:
        yield right_triangle(c, a - c, b - c)
        return
    direction = (b - a) / abs(b - a)
    foot = a + direction * ((c - a) * direction.conjugate()).real
    for end in (a, b):
        if min(abs(end - foot), abs(c - foot)) >= 0.02:
            yield right_triangle(foot, end - foot, c - foot)


# //////////////////////////////////////////////////////////////////////#


def regions(mask):
    padded = cv2.copyMakeBorder(mask.astype("uint8") * 255, 1, 1, 1, 1, cv2.BORDER_CONSTANT)
    smooth = cv2.resize(padded, None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR) >= 127
    paths, hierarchy = cv2.findContours(smooth.astype("uint8"), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return []
    result = []
    for i, path in enumerate(paths):
        if hierarchy[0, i, 3] != -1 or len(path) < 3 or cv2.contourArea(path) < 4:
            continue
        x, y, w, h = cv2.boundingRect(path)
        patch = np.zeros((h, w), dtype="uint8")
        cv2.drawContours(patch, [path], -1, 1, -1, offset=(-x, -y))
        holepaths = []
        child = hierarchy[0, i, 2]
        while child >= 0:
            hole = paths[child]
            if len(hole) >= 3 and cv2.contourArea(hole) > 4:
                holepaths.append((hole[:, 0] + 0.5) / 2 - 1)
                cv2.drawContours(patch, [hole], -1, 0, -1, offset=(-x, -y))
            child = hierarchy[0, child, 0]
        brush = match(patch, x, y)
        matched = [brush] if brush is not None else ellipses(patch, x, y)
        if matched:
            for bx, by, bw, bh, angle, shape in matched:
                result.append((None, (bx / 2 - 1, by / 2 - 1, bw / 2, bh / 2, angle, shape)))
        else:
            poly = make_valid(Polygon((path[:, 0] + 0.5) / 2 - 1, holepaths))
            result.append((poly, None))
    return result


def palette(pixels, count):
    rgb = pixels.astype("uint32")
    codes = ((rgb[:, 0] >> 3) << 10) | ((rgb[:, 1] >> 3) << 5) | (rgb[:, 2] >> 3)
    values, inverse, freq = np.unique(codes, return_inverse=True, return_counts=True)
    bins = np.array(
        [np.bincount(inverse, weights=channel, minlength=len(values)) / freq for channel in rgb.T]
    ).T
    centers = [bins[freq.argmax()]]
    errors = np.full(len(freq), np.inf)
    for _ in range(count - 1):
        errors = np.minimum(errors, ((bins - centers[-1]) ** 2).sum(axis=1))
        gain = freq * errors
        best = int(gain.argmax())
        if gain[best] < len(pixels) * 0.7 or errors[best] < 230:
            break
        centers.append(bins[best])
    centers = np.array(centers)
    for _ in range(3):
        labels = np.argmin(((bins[:, None] - centers) ** 2).sum(axis=2), axis=1)
        for i in range(len(centers)):
            selected = labels == i
            if selected.any():
                centers[i] = np.average(bins[selected], axis=0, weights=freq[selected])
    return centers.round().astype("uint8")


def simplified(poly, tolerance):
    simple = poly.simplify(tolerance, preserve_topology=False)
    return list(triangles(simple))


def coarse(layers, budget):
    choices = []
    for z, (components, color, alpha) in enumerate(layers):
        for poly, brush in components:
            if brush is not None:
                area = brush[2] * brush[3]
                parts = [brush]
            else:
                area = poly.area
                parts = simplified(poly, 2)
                if not parts:
                    continue
            choices.append((area * alpha / max(1, len(parts)) ** 0.65, z, parts, color, alpha))
    out = []
    for _, z, parts, color, alpha in sorted(choices, key=lambda value: -value[0]):
        if len(parts) <= budget - len(out):
            out.extend((*piece, color, alpha, z) for piece in parts)
    return sorted(out, key=lambda piece: piece[-1])


def traced(layers, budget):
    for tolerance in (0.48, 0.75, 1, 1.4, 1.9, 2.6, 3.6, 5, 7, 10):
        parts = []
        for layer, (components, rgb, alpha) in enumerate(layers):
            for poly, brush in components:
                if brush is not None and brush[2] * brush[3] < tolerance**1.5:
                    continue
                if brush is not None:
                    parts.append((*brush, rgb, alpha, layer))
                elif poly.area > max(1, tolerance**1.5):
                    simple = poly.simplify(tolerance, preserve_topology=False)
                    parts.extend((*piece, rgb, alpha, layer) for piece in triangles(simple))
            if len(parts) > budget:
                break
        if len(parts) <= budget:
            return parts
    return coarse(layers, budget)


def flag(image, budget):
    pixels = np.array(image)
    rgb = pixels[:, :, :3].astype(int)
    r, g, b = rgb.transpose(2, 0, 1)
    navy = (b > r + 35) & (b > g + 40)
    points = cv2.findNonZero(navy.astype("uint8"))
    hull = cv2.convexHull(points)
    (cx, cy), (w, h), angle = cv2.fitEllipse(hull)
    w, h = w + 1, h + 1
    field = np.zeros(navy.shape, "uint8")
    cv2.ellipse(field, ((cx, cy), (w + 4, h + 4), angle), 1, -1)
    yellow = np.median(rgb[(r > 240) & (g > 205) & (b < 24)], axis=0).astype(int)
    base = pixels.copy()
    base[field != 0, :3] = yellow
    color = tuple(np.median(rgb[navy], axis=0).astype(int))
    overlay = [(cx + 0.5, cy + 0.5, w * 0.6, h * 0.6, (angle, angle), -497, color, 255, 0)]
    y, x = np.indices(navy.shape)
    a = math.radians(angle)
    dx, dy = x - cx, y - cy
    localx = np.cos(a) * dx + np.sin(a) * dy
    localy = -np.sin(a) * dx + np.cos(a) * dy
    inside = (localx / (w / 2)) ** 2 + (localy / (h / 2)) ** 2 <= 1.015
    luminous = inside & (b > 109) & (b >= r - 25) & (g > 43) & (r > 55)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(luminous.astype("uint8"))
    ribbon = 1 + stats[1:, cv2.CC_STAT_AREA].argmax()
    band = labels == ribbon
    levels = np.clip((g - color[1]) / (244 - color[1]), 0, 1)
    ys, xs = np.nonzero(band)
    samples = []
    for col in range(xs.min(), xs.max() + 1):
        occupied = np.flatnonzero(band[:, col])
        if not len(occupied):
            continue
        values = levels[occupied, col]
        middle = np.average(occupied + 0.5, weights=values)
        radius = max(0.23, values.sum() / 2)
        samples.append((col + 0.5, middle, radius))
    samples = [samples[0], *samples[1:-1:2], samples[-1]]
    for (u, uy, ur), (v, vy, vr) in zip(samples, samples[1:]):
        corners = [complex(u, uy - ur), complex(v, vy - vr), complex(v, vy + vr), complex(u, uy + ur)]
        for face in ((corners[0], corners[1], corners[2]), (corners[0], corners[2], corners[3])):
            overlay.extend((*piece, (232, 244, 235), 255, 1) for piece in triangles_for_face(face))
    star = luminous & ~band
    star &= (localx / (w / 2)) ** 2 + (localy / (h / 2)) ** 2 < 0.9
    for yy, xx in zip(*np.nonzero(star)):
        overlay.append((xx + 0.5, yy + 0.5, 0.73, 0.73, 0, -497, tuple(rgb[yy, xx]), 255, 2))
    if len(overlay) > budget // 2:
        overlay = [overlay[0], *overlay[1 : budget // 2]]

    def curve(values, threshold):
        field = cv2.copyMakeBorder(values.astype("float32"), 2, 2, 2, 2, cv2.BORDER_CONSTANT)
        field = cv2.resize(field, None, fx=3, fy=3, interpolation=cv2.INTER_CUBIC)
        field = cv2.GaussianBlur(field, (0, 0), 2.1)
        paths, _ = cv2.findContours(
            (field >= threshold).astype("uint8"), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )
        path = max(paths, key=cv2.contourArea)
        points = cv2.approxPolyDP(path, 1.7, True)[:, 0]
        return [(Polygon((points + 0.5) / 3 - 2), None)]

    previous = 0
    layers = []
    for target in (40, 96, 155, 212, 255):
        opacity = round((target - previous) * 255 / (255 - previous))
        layers.append((curve(pixels[:, :, 3], (target + previous) / 2), (0, 0, 0), opacity))
        previous = target
    face = base[:, :, 1].astype(float)
    green = tuple(np.median(rgb[(g > 128) & (r < 20)], axis=0).astype(int))
    layers.append((curve(face, 81), green, 255))
    layers.append((curve(base[:, :, 0], 125), tuple(yellow), 255))
    parts = traced(layers, budget - len(overlay))
    return [*parts, *((*part[:-1], part[-1] + len(layers)) for part in overlay)], image.size


def artwork(source, budget, name, index):
    if name == "menu_bgr" and index == 0:
        from cardboard import pieces

        return list(pieces(source, min(budget, 8000))), source.size
    if name == "menu_bgr" and index == 1 and budget >= 4144:
        from fabric import fabric

        return fabric(source, budget), source.size
    if name == "hud_ui" and index in (1, 2, 3, 5, 6, 7, 8, 9, 10, 11):
        from hudart import star

        return star(source, budget), source.size

    if name == "obj_bubble" and (index == 0 or 4 <= index <= 16) and budget >= 40:
        from gradient import bubble

        return bubble(source, budget)
    if name == "menu_level_ui" and index == 0 and budget >= 40:
        from gradient import tile

        return tile(source, budget)

    if (name == "char_animations" and (index == 12 or 19 <= index <= 31 or 43 <= index <= 62)) or (
        name == "char_animations2" and index in (7, 8, 31, 50, 51)
    ):
        from character import character

        strict = name == "char_animations" and (index == 31 or 53 <= index <= 61)
        bounded = name == "char_animations" and (20 <= index <= 25 or 28 <= index <= 30)
        return character(source, budget, strict, bounded), source.size
    if (name, index) in {("menu_bgr_shadow", 0), ("obj_hook", 1)}:
        from menuart import menuart

        return menuart(source, name), source.size
    if name == "menu_extra_buttons_en" and index == 0:
        from followtext import followtext

        return followtext(source, budget), source.size
    if name == "menu_buttons" or (name == "menu_options_packed" and index == 4):
        from buttons import button

        return button(source, budget)

    image = source.copy()
    image.thumbnail((384, 384), Image.Resampling.LANCZOS)
    pixels = np.array(image)
    alpha = pixels[:, :, 3]
    solid = alpha >= 196
    visible = alpha >= 10
    if not visible.any():
        return [], image.size
    if name == "menu_extra_buttons" and index == 12 and budget >= 100:
        return flag(image, budget)
    if name == "obj_star_idle" and index == 0:
        return fitsoft(pixels, budget, False), image.size
    if name == "obj_bubble" and index is not None and index <= 16:
        white = (alpha > 178) & (np.min(pixels[:, :, :3], axis=2) > 217)
        mask = white.astype("uint8")
        diffuse = pixels.copy()
        for c in range(4):
            diffuse[:, :, c] = cv2.inpaint(pixels[:, :, c], mask, 4, cv2.INPAINT_TELEA)
        parts = fitsoft(diffuse, max(1, min(budget // 2, 32)), True)
        highlights = traced([(regions(white), (255, 255, 255), 255)], budget - len(parts))
        return parts + [(*part[:-1], len(parts)) for part in highlights], image.size
    if not solid.any() or name.startswith(("backgrounds/", "bgr_01_cover", "menu_bgr")):
        return list(rectangles(source, budget)), source.size
    rgb = pixels[:, :, :3]
    partial = visible & ~solid
    shadow = []
    fringe = cv2.dilate(solid.astype("uint8"), np.ones((5, 5), "uint8")) != 0
    if partial.sum() < solid.sum() * 0.07 and np.count_nonzero(partial & ~fringe) < 5:
        return layered(source, budget, image, pixels, alpha >= 128, [], [])
    if partial.any():
        sample = rgb[partial]
        median = np.median(sample, axis=0).astype(int)
        if np.mean(np.abs(sample.astype(int) - median)) < 18:
            previous = 0
            for target in (60, 154, 207):
                mask = alpha >= (previous + target) / 2
                opacity = round((target - previous) * 255 / (255 - previous))
                shadow.append((regions(mask), tuple(median), opacity))
                previous = target
        else:
            under = pixels.copy()
            under[solid, 3] = 0
            left = min(budget // 3, max(8, round(budget * partial.sum() / visible.sum())))
            pieces = list(rectangles(Image.fromarray(under), left))
            return layered(source, budget, image, pixels, solid, shadow, pieces)
    return layered(source, budget, image, pixels, solid, shadow, [])


def layered(source, budget, image, pixels, solid, shadow, under):
    if budget <= len(under):
        return list(rectangles(source, budget)), source.size
    rgb = pixels[:, :, :3]
    samples = rgb[solid]
    colors = palette(samples, min(24, max(6, round(budget**0.47))))
    quantized = (samples.astype("int32") // 16) @ np.array([256, 16, 1])
    concentration = np.sort(np.bincount(quantized))[-6:].sum() / len(samples)
    if concentration > 0.66:
        packed = (rgb.astype("int32") @ np.array([65536, 256, 1]))[solid]
        keys, freq = np.unique(packed, return_counts=True)
        majors = keys[freq >= max(3, len(samples) * 0.008)]
        clean = np.array([(majors >> 16) & 255, (majors >> 8) & 255, majors & 255]).T
        if 2 <= len(clean) <= 12 and freq[freq >= max(3, len(samples) * 0.008)].sum() > 0.67 * len(samples):
            colors = clean.astype("uint8")
            light = samples[np.argmax(samples.astype(int).sum(axis=1))]
            if np.min(((colors.astype(int) - light) ** 2).sum(axis=1)) > 65**2:
                colors = np.vstack((colors, light))
        else:
            colors = palette(samples, min(len(colors), 7))
    distances = np.sum((rgb[:, :, None].astype("float32") - colors) ** 2, axis=3)
    indices = distances.argmin(axis=2)
    edge = solid & (cv2.erode(solid.astype("uint8"), np.ones((3, 3), "uint8")) == 0)
    counts = np.bincount(indices[solid], minlength=len(colors))
    base = (
        int(np.argmax(np.bincount(indices[edge], minlength=len(colors))))
        if edge.any()
        else int(counts.argmax())
    )
    order = [base, *(int(i) for i in np.argsort(-counts) if i != base)]
    layers = list(shadow)
    layers.append((regions(solid), tuple(colors[base]), 255))
    left = solid & (indices != base)
    for i in order[1:]:
        mask = solid & (indices == i)
        left &= ~mask
        if np.count_nonzero(mask) < 2:
            continue
        binary = mask.astype("uint8")
        expansion = cv2.dilate(binary, np.ones((3, 3), "uint8"))
        reach = max(3, min(19, (min(mask.shape) // 10) | 1))
        closed = cv2.morphologyEx(
            binary, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (reach, reach))
        )
        paths, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(expansion, paths, -1, 1, -1)
        expansion = (expansion | closed) != 0
        layers.append((regions(mask | (left & expansion)), tuple(colors[i]), 255))
    if solid.sum() < solid.size * 0.5 and not shadow and not under:
        layers = [(regions(solid & (indices == i)), tuple(colors[i]), 255) for i in order]
    parts = traced(layers, budget - len(under))
    if parts:
        if under:
            parts = [(*p[:-1], p[-1] + 1) for p in parts]
        return [*under, *parts], image.size
    return list(rectangles(source, budget)), source.size
