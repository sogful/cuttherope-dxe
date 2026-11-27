import cv2
import numpy as np
from shapely import Polygon, box
from shapely.affinity import rotate, scale, translate
from shapely.geometry import Point

from art import rectangles, triangles


def clusters(values, gap):
    values = np.sort(values)
    return [np.median(group) for group in np.split(values, np.flatnonzero(np.diff(values) > gap) + 1)]


def dots(green, channel):
    blurred = cv2.GaussianBlur(channel, (0, 0), 2)
    detected = cv2.HoughCircles(
        blurred, cv2.HOUGH_GRADIENT, 1.2, 46, param1=8, param2=25, minRadius=26, maxRadius=46
    )[0]
    detected = np.array([(x, y, r) for x, y, r in detected if green[int(y), int(x)]])
    rows = [y for y in clusters(detected[:, 1], 13) if np.count_nonzero(abs(detected[:, 1] - y) < 8) >= 2]
    rows = sorted(rows)
    pitch = np.median(np.diff(rows))
    ys = [rows[0] - pitch, *rows, rows[-1] + pitch]
    angles = np.linspace(0, 2 * np.pi, 100, endpoint=False)
    direction = np.stack([np.cos(angles), np.sin(angles)], axis=1)
    radii = np.arange(25, 48)
    height, width = green.shape
    for parity in (0, 1):
        aligned = np.any(np.abs(detected[:, 1, None] - ys[parity::2]) < 9, axis=1)
        columns = clusters(detected[aligned, 0], 20)
        step = np.median(np.diff(columns))
        for y in ys[parity::2]:
            for x in [columns[0] - step, *columns, columns[-1] + step]:
                samples = [x, y] + direction[:, None, :] * radii[None, :, None]
                xx = np.clip(np.rint(samples[:, :, 0]).astype(int), 0, width - 1)
                yy = np.clip(np.rint(samples[:, :, 1]).astype(int), 0, height - 1)
                rough = blurred[yy, xx].astype(float)
                edge = rough[:, 4:] - rough[:, :-4]
                valid = green[yy[:, 4:], xx[:, 4:]] & green[yy[:, :-4], xx[:, :-4]]
                edge[~valid] = -100
                strongest = edge.argmax(axis=1)
                good = edge.max(axis=1) > 5
                if np.count_nonzero(good) < 8:
                    continue
                points = samples[np.arange(len(angles)), strongest + 2]
                cx, cy, w, h, angle = x, y, 76, 76, 0
                if np.count_nonzero(good) >= 40:
                    (fx, fy), (fw, fh), fa = cv2.fitEllipse(points[good].astype("float32"))
                    if abs(fx - x) < 9 and abs(fy - y) < 9 and 56 < fw < 100 and 56 < fh < 100:
                        cx, cy, w, h, angle = fx, fy, fw, fh, fa
                yield cx, cy, w, h, angle


def fabric(source, budget):
    pixels = np.asarray(source)
    r, g, b, a = pixels.astype("int16").transpose(2, 0, 1)
    green = (g - b > 48) & (r - b > 48) & (a >= 128)
    top = green.argmax(axis=0)
    bottom = len(green) - green[::-1].argmax(axis=0)
    xs = np.arange(source.width)
    outline = Polygon([*zip(xs + 0.5, top), *zip((xs + 0.5)[::-1], bottom[::-1])]).simplify(1.2)
    ellipses = list(dots(green, pixels[:, :, 1]))
    masked = np.zeros(green.shape, "uint8")
    for cx, cy, w, h, angle in ellipses:
        cv2.ellipse(masked, ((cx, cy), (w + 6, h + 6), angle), 1, -1)
    base = green & (masked == 0)
    parts = [p for p in rectangles(source, 4751) if not (p[6][1] - p[6][2] > 48 and p[6][0] - p[6][2] > 48)]
    for x in range(0, source.width, 72):
        for y in range(0, source.height, 72):
            tile = np.s_[y : y + 72, x : x + 72]
            values = pixels[tile][:, :, :3][base[tile]]
            if not np.any(green[tile]):
                continue
            color = tuple(map(int, np.median(values, axis=0))) if len(values) > 10 else (160, 183, 2)
            clipped = outline.intersection(box(x, y, x + 72, y + 72))
            for shape in triangles(clipped):
                parts.append((*shape, color, 255, 1))
    for cx, cy, w, h, angle in ellipses:
        dot = translate(rotate(scale(Point(0, 0).buffer(1, quad_segs=8), w / 2, h / 2), angle), cx, cy)
        clipped = outline.intersection(dot)
        if clipped.area < 20:
            continue
        x0, y0, x1, y1 = clipped.bounds
        x0, y0, x1, y1 = (
            max(0, int(x0)),
            max(0, int(y0)),
            min(source.width, int(x1) + 1),
            min(source.height, int(y1) + 1),
        )
        yy, xx = np.mgrid[y0:y1, x0:x1]
        inner = green[y0:y1, x0:x1] & ((xx - cx) ** 2 + (yy - cy) ** 2 < (min(w, h) * 0.43) ** 2)
        sample = pixels[y0:y1, x0:x1, :3][inner]
        color = tuple(map(int, np.median(sample, axis=0))) if len(sample) > 6 else (129, 153, 0)
        if clipped.area > dot.area * 0.997:
            parts.append((cx + 0.5, cy + 0.5, w * 0.6, h * 0.6, (angle, angle), -497, color, 255, 2))
        else:
            parts.extend((*shape, color, 255, 2) for shape in triangles(clipped.simplify(1.4)))
    if len(parts) > budget:
        raise ValueError(f"Cloth requires {len(parts)} objects")
    return parts
