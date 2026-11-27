import cv2
import numpy as np
from shapely import Polygon

from art import triangles


def outlines(alpha, threshold):
    padded = np.pad(alpha, 1)
    enlarged = cv2.resize(padded, None, fx=4, fy=4, interpolation=cv2.INTER_LINEAR)
    paths, tree = cv2.findContours(
        (enlarged >= threshold).astype("uint8"), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE
    )
    rings = [(path[:, 0] + 0.5) / 4 - 1 for path in paths]
    shapes = []
    for i, outer in enumerate(rings):
        if tree[0, i, 3] >= 0 or len(outer) < 3:
            continue
        holes = []
        inner = tree[0, i, 2]
        while inner >= 0:
            if len(rings[inner]) >= 3:
                holes.append(rings[inner])
            inner = tree[0, inner, 0]
        poly = Polygon(outer, holes)
        if poly.area > 1:
            shapes.append(poly)
    return shapes


def followtext(source, budget):
    pixels = np.asarray(source)
    alpha = pixels[:, :, 3]
    color = tuple(map(int, np.median(pixels[alpha >= 192, :3], axis=0)))
    paths = outlines(alpha, 128)
    for tolerance in (0.24, 0.34, 0.45, 0.56, 0.72, 0.9, 1.15, 1.45, 1.85, 2.5, 3.5, 5):
        parts = []
        for path in paths:
            poly = path.simplify(tolerance, preserve_topology=True)
            parts.extend((*piece, color, 255, 0) for piece in triangles(poly))
        if len(parts) <= budget:
            return parts
    raise ValueError("Insufficient object budget for the Follow Us lettering")
