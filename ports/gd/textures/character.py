import cv2
import numpy as np
from shapely import Polygon, make_valid

from brushes import ellipses


def swatches(pixels):
    colors, counts = np.unique(pixels, axis=0, return_counts=True)
    result = []
    for i in np.argsort(-counts):
        color = colors[i].astype(int)
        if counts[i] < max(4, len(pixels) * 0.0015):
            break
        if all(np.linalg.norm(color - other) > 21 for other in result):
            result.append(color)
        if len(result) == 14:
            break
    return np.asarray(result or [colors[counts.argmax()].astype(int)])


def shapes(mask, solid, strict=False, bounded=False):
    binary = np.pad(mask.astype("uint8"), 1)
    scaled = cv2.resize(binary.astype("float32"), None, fx=2, fy=2, interpolation=cv2.INTER_LINEAR)
    paths, tree = cv2.findContours((scaled >= 0.45).astype("uint8"), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if tree is None:
        return
    for i, path in enumerate(paths):
        if tree[0, i, 3] != -1 or cv2.contourArea(path) < 10:
            continue
        contour = (path[:, 0] + 0.5) / 2 - 1
        holes = []
        child = tree[0, i, 2]
        while child >= 0:
            hole = paths[child]
            if len(hole) >= 3 and cv2.contourArea(hole) > 12:
                ring = (hole[:, 0] + 0.5) / 2 - 1
                x, y, w, h = cv2.boundingRect(ring.astype("float32"))
                patch = np.zeros((h, w), "uint8")
                cv2.fillPoly(patch, [np.rint(ring - [x, y]).astype("int32")], 1)
                if strict or np.count_nonzero(patch & ~solid[y : y + h, x : x + w]) > 2:
                    holes.append(ring)
            child = tree[0, child, 0]
        poly = make_valid(Polygon(contour, holes))
        if poly.area > 2:
            brush = []
            if not holes and (not (strict or bounded) or poly.area < 100):
                x, y, w, h = cv2.boundingRect(path)
                patch = np.zeros((h, w), "uint8")
                cv2.drawContours(patch, [path], -1, 1, -1, offset=(-x, -y))
                for cx, cy, bw, bh, angle, shape in ellipses(patch, x, y):
                    brush.append((cx / 2 - 1, cy / 2 - 1, bw / 2, bh / 2, angle, shape))
            yield poly, brush


# //////////////////////////////////////////////////////////////////////#


def character(image, budget, strict=False, bounded=False):
    from art import triangles

    pixels = np.asarray(image)
    solid = pixels[:, :, 3] >= 115
    if not np.any(solid):
        return []
    rgb = pixels[:, :, :3]
    kernel = np.ones((3, 3), "uint8")
    cores = solid & np.all(cv2.dilate(rgb, kernel) == cv2.erode(rgb, kernel), axis=2)
    colors = swatches(rgb[cores] if cores.sum() >= 4 else rgb[solid])
    closest = ((pixels[:, :, :3, None].astype(int) - colors.T) ** 2).sum(axis=2).argmin(axis=2)
    ink = (36, 45, 31)
    pieces = [(poly, brush, ink, True) for poly, brush in shapes(solid, solid, strict, bounded)]
    totalarea = solid.sum()
    for i, color in enumerate(colors):
        if strict and tuple(color) == ink:
            continue
        mask = (closest == i) & solid
        for poly, brush in shapes(mask, solid, strict, bounded and np.max(color) < 95):
            if tuple(color) == ink and poly.area > totalarea * 0.72:
                continue
            pieces.append((poly, brush, tuple(color), False))
    pieces.sort(key=lambda item: (not item[3], -item[0].area))
    for tolerance in (0.65, 0.85, 1.1, 1.45, 1.8, 2.4, 3.2, 4.5, 6, 9):
        result = []
        for z, (poly, brush, color, base) in enumerate(pieces):
            if poly.area < tolerance * 1.2:
                continue
            for triangle in brush or triangles(poly.simplify(tolerance, preserve_topology=False)):
                result.append((*triangle, color, 255, z))
            if len(result) > budget:
                break
        if result and len(result) <= budget:
            return result
    from art import rectangles

    return list(rectangles(image, budget))
