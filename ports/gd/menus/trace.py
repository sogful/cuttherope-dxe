from functools import lru_cache
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


root = Path(__file__).resolve().parents[3]
source = root/"ports/gd/allium/trace.py"
if not source.is_file():
    source = root/".claude/gd/mods/allium/trace.py"
spec = spec_from_file_location("gd_allium_trace",source)
module = module_from_spec(spec)
spec.loader.exec_module(module)
objects = module.objects


#//////////////////////////////////////////////////////////////////////#


@lru_cache(maxsize=16)
def outlinefont(fontpath, tracking):
    from PySide6.QtGui import QFont, QFontDatabase, QRawFont

    fontid = QFontDatabase.addApplicationFont(str(fontpath))
    families = QFontDatabase.applicationFontFamilies(fontid)
    if not families:
        raise ValueError(f"could not read font {fontpath}")
    hinting = QFont.HintingPreference.PreferNoHinting
    font = QFont(families[0])
    font.setStyleName(QRawFont(str(fontpath), 256, hinting).styleName())
    font.setHintingPreference(hinting)
    font.setPixelSize(256)
    if tracking:
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, tracking)
    return font


def outline(fontpath, text, tracking=0):
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QPainterPath
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union

    path = QPainterPath()
    path.setFillRule(Qt.FillRule.WindingFill)
    path.addText(0, 0, outlinefont(fontpath, tracking), text)
    rings = [LineString([(p.x(), p.y()) for p in ring]) for ring in path.toSubpathPolygons() if len(ring) >= 4]
    cells = polygonize(unary_union(rings))
    return unary_union([cell for cell in cells if path.contains(QPointF(*cell.representative_point().coords[0]))])


#//////////////////////////////////////////////////////////////////////#


def lighter(shape, inset):
    from shapely import get_parts
    from shapely.ops import unary_union

    faces = []
    for part in get_parts(shape):
        distance = min(inset,.075*part.area/max(part.length,.001))
        faces.append(part.buffer(-distance,quad_segs=2,join_style="mitre"))
    return unary_union(faces)


def glyphobjects(shape, scale, origin, color, corner):
    from shapely import constrained_delaunay_triangles, prepare
    from shapely.geometry import Polygon

    envelope = shape.buffer(corner / scale, quad_segs=2)
    prepare(envelope)
    for tri in constrained_delaunay_triangles(shape).geoms:
        points = [complex(x, y) for x, y in list(tri.exterior.coords)[:3]]
        candidates = []
        for i, tip in enumerate(points):
            start, end = points[(i+1)%3], points[(i+2)%3]
            edge = end-start
            position = (tip-start)/edge
            if position.real > .5:
                start, end, edge = end, start, -edge
                position = 1-position
            foot = start + min(0, position.real)*edge
            leg = 1j*edge*position.imag/(1-max(0, position.real))
            height = foot+leg
            error = max(abs(foot-start), abs(height-tip))
            candidates.append((error, foot, end, height))
        for error, foot, end, height in sorted(candidates,key=lambda c:c[0]):
            if error > corner/scale:
                triangle = Polygon([(p.real,p.imag) for p in (foot,end,height)])
                if not envelope.covers(triangle):
                    continue
            yield module.rightobject(foot.conjugate()*scale+origin,(end-foot).conjugate()*scale,
                                     (height-foot).conjugate()*scale,color)
            break
        else:
            i = max(range(3), key=lambda j: abs(points[(j+1)%3]-points[j]))
            start, end, tip = points[i:] + points[:i]
            edge = end-start
            foot = start+edge*((tip-start)/edge).real
            for base in (start,end):
                first = (base-foot).conjugate()*scale
                second = (tip-foot).conjugate()*scale
                if min(abs(first), abs(second)) >= .00001:
                    yield module.rightobject(foot.conjugate()*scale+origin,first,second,color)
