import cv2
import numpy as np
from shapely import Polygon, constrained_delaunay_triangles, make_valid, unary_union


def outlines(field):
    scale = 4
    padded = np.pad(field.astype("float32"), 1, constant_values=-255)
    samples = cv2.resize(padded, None, fx=scale, fy=scale, interpolation=cv2.INTER_LINEAR)
    paths, hierarchy = cv2.findContours((samples >= 0).astype("uint8"), cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hierarchy is None:
        return Polygon()
    rings = [(path[:, 0] + 0.5) / scale - 1 for path in paths]
    polygons = []
    for i, ring in enumerate(rings):
        if hierarchy[0, i, 3] >= 0 or len(ring) < 3:
            continue
        holes = []
        child = hierarchy[0, i, 2]
        while child >= 0:
            if len(rings[child]) >= 3:
                holes.append(rings[child])
            child = hierarchy[0, child, 0]
        polygon = make_valid(Polygon(ring, holes))
        if polygon.area >= 1:
            polygons.append(polygon)
    return unary_union(polygons)


def tessellate(polygon):
    from art import right_triangle, triangles_for_face

    for face in constrained_delaunay_triangles(polygon).geoms:
        points = [complex(x, y) for x, y in list(face.exterior.coords)[:3]]
        origin, u, v = min(
            (
                (point, points[(i + 1) % 3] - point, points[(i + 2) % 3] - point)
                for i, point in enumerate(points)
            ),
            key=lambda corner: abs((corner[1].conjugate() * corner[2]).real)
            / max(abs(corner[1]), abs(corner[2])),
        )
        if abs(u) < abs(v):
            u, v = v, u
        direction = u / abs(u)
        offset = (v * direction.conjugate()).real
        if abs(offset) <= 0.65 and abs(v - direction * offset) > 0.02:
            yield right_triangle(origin, u, v - direction * offset)
        else:
            yield from triangles_for_face(points)


def star(image, budget):

    pixels = np.asarray(image, dtype="float32")
    alpha = pixels[:, :, 3]
    luminance = pixels[:, :, 0] * alpha / 255
    silhouette = outlines(alpha - 50)
    light = outlines(luminance - 82)
    for tolerance in (0.5, 0.7, 0.9, 1.2, 1.5, 1.9, 2.4, 3, 4, 5, 7):
        outside = silhouette.simplify(tolerance)
        face = light.simplify(tolerance).intersection(outside)
        ink = outside.difference(face).simplify(0.2)
        pieces = []
        for z, (poly, color, opacity) in enumerate(
            (
                (ink, 0, 112),
                (face, 255, 166),
            )
        ):
            for part in tessellate(poly):
                pieces.append((*part, (color, color, color), opacity, z))
        if pieces and len(pieces) <= budget:
            return pieces
    from art import rectangles

    return list(rectangles(image, budget))
