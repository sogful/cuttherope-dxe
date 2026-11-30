import argparse
import math
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF
from PySide6.QtGui import QFont, QFontDatabase, QGuiApplication, QPainterPath, QRawFont
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString
from shapely.ops import polygonize, unary_union


#//////////////////////////////////////////////////////////////////////#


def outline(fontpath, text, tracking=0):
    fontid = QFontDatabase.addApplicationFont(str(fontpath.resolve()))
    families = QFontDatabase.applicationFontFamilies(fontid)
    if not families:
        raise ValueError(f"Could not read font {fontpath}")
    font = QFont(families[0])
    face = QRawFont(str(fontpath.resolve()), 256, QFont.HintingPreference.PreferNoHinting)
    font.setStyleName(face.styleName())
    font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
    font.setPixelSize(256)
    if tracking:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, tracking)
    path = QPainterPath()
    path.addText(0, 0, font, text)
    rings = [LineString([(p.x(), p.y()) for p in ring]) for ring in path.toSubpathPolygons() if len(ring) >= 4]
    faces = polygonize(unary_union(rings))
    return unary_union([face for face in faces if path.contains(QPointF(*face.representative_point().coords[0]))])


def rightobject(foot, first, second, color):
    if (first.conjugate() * second).imag > 0:
        first, second = second, first
    center = foot + (first + second) / 2
    angle = -math.degrees(math.atan2(-first.imag, -first.real))
    return f"1,693,2,{center.real:.6f},3,{center.imag:.6f},6,{angle:.6f},128,{abs(first)/30:.8f},129,{abs(second)/30:.8f},21,{color},22,{color};"


def fitright(points, tolerance):
    best = None
    for i, start in enumerate(points):
        for direction in (-1, 1):
            end = points[(i + direction) % 3]
            tip = points[(i - direction) % 3]
            axis = end - start
            local = (tip - start) / axis
            if not -1 < local.real < 1:
                continue
            corner = min(0, local.real)
            height = local.imag / (1 - max(0, local.real))
            foot = start + corner * axis
            second = 1j * height * axis
            error = max(abs(foot-start), abs(foot+second-tip))
            if error <= tolerance:
                best = foot, end-foot, second
                tolerance = error
    return best


def objects(shape, scale, origin, color, corner_tolerance=0):
    for triangle in constrained_delaunay_triangles(shape).geoms:
        points = [complex(x, -y) * scale + origin for x, y in list(triangle.exterior.coords)[:3]]
        if corner_tolerance:
            fitted = fitright(points, corner_tolerance * scale)
            if fitted is not None:
                yield rightobject(*fitted, color)
                continue
        index = max(range(3), key=lambda i: abs(points[(i + 1) % 3] - points[i]))
        a, b, tip = [points[(index + i) % 3] for i in range(3)]
        edge = b - a
        foot = a + edge * (((tip - a) / edge).real)
        for end in (a, b):
            first, second = end - foot, tip - foot
            if min(abs(first), abs(second)) < 0.00001:
                continue
            yield rightobject(foot, first, second, color)


#//////////////////////////////////////////////////////////////////////#


def main():
    parser = argparse.ArgumentParser(description="Trace one line of text into Geometry Dash level objects.")
    parser.add_argument("font", type=Path)
    parser.add_argument("text")
    parser.add_argument("output", type=Path)
    parser.add_argument("--size", type=float, default=24, help="Font size in level units")
    parser.add_argument("--detail", type=float, default=0.1, help="Contour tolerance in level units")
    parser.add_argument("--x", type=float, default=0)
    parser.add_argument("--y", type=float, default=0)
    parser.add_argument("--color", type=int, default=1)
    args = parser.parse_args()
    if args.size <= 0 or not math.isfinite(args.size):
        parser.error("Choose a positive finite font size.")
    if args.detail < 0 or not math.isfinite(args.detail):
        parser.error("Choose a nonnegative finite detail tolerance.")
    app = QGuiApplication([])
    shape = outline(args.font, args.text).simplify(args.detail * 256 / args.size)
    parts = list(objects(shape, args.size / 256, complex(args.x, args.y), args.color))
    args.output.write_text("".join(parts), encoding="ascii")
    print(f"{len(parts)} objects")


if __name__ == "__main__":
    main()
