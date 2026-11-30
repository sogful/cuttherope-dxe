from functools import lru_cache
import math
import os
from pathlib import Path
import re
import sys
import unicodedata


repository = Path(__file__).resolve().parents[3]
outline_fonts = (
    "gooddog_new-webfont.ttf",
    "PlaypenSans-SemiBold.ttf",
    "MPLUSRounded1c-Medium.ttf",
    "KNMaiyuan-Regular.ttf",
    "Cafe24DongdongRegular.otf",
)
locale_fonts = {"ru": 1, "ja": 2, "zh": 3, "zh_tw": 3, "ko": 4}
font_samples = {"ru": "Ду", "ja": "国語", "zh": "国语", "zh_tw": "國語", "ko": "한글"}


#//////////////////////////////////////////////////////////////////////#


@lru_cache(maxsize=1)
def vectorbackend():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QFont, QGuiApplication, QRawFont
    if str(repository) not in sys.path:
        sys.path.insert(0, str(repository))
    from ports.gd.allium.trace import objects, outline

    app = QGuiApplication.instance() or QGuiApplication([])
    faces = []
    for filename in outline_fonts:
        path = repository / "content/fonts" / filename
        face = QRawFont(str(path), 256, QFont.HintingPreference.PreferNoHinting)
        if not face.isValid():
            raise ValueError(f"could not read menu font {path}")
        faces.append((path, face))
    return app, tuple(faces), outline, objects


@lru_cache(maxsize=512)
def outlineshape(text, language, tracking=0):
    _, faces, outline, _ = vectorbackend()
    preferred = locale_fonts.get(language, 0)
    faces = faces[preferred:preferred + 1] + faces[:preferred] + faces[preferred + 1:]
    characters = {ord(character) for character in text if not character.isspace()}
    for path, face in faces:
        if all(face.supportsCharacter(character) for character in characters):
            return outline(path, text, tracking if path.name == outline_fonts[0] else 0)

    from itertools import groupby
    from shapely.affinity import translate
    from shapely.ops import unary_union

    def fontindex(character):
        for index, (_, face) in enumerate(faces):
            if face.supportsCharacter(ord(character)):
                return index
        raise ValueError(f"no menu font covers {character!r} in {text!r}")

    shapes = []
    offset = 0
    for index, character_group in groupby(text, key=fontindex):
        run = "".join(character_group)
        path, face = faces[index]
        shape = outline(path, run)
        if not shape.is_empty:
            shapes.append(translate(shape, xoff=offset))
        glyphs = face.glyphIndexesForString(run)
        offset += sum(point.x() for point in face.advancesForGlyphIndexes(glyphs))
    return unary_union(shapes)


#//////////////////////////////////////////////////////////////////////#


@lru_cache(maxsize=1024)
def meshrows(text, size, maxwidth, language, styled):
    from shapely.affinity import translate

    shape = outlineshape(text, language, -2 if styled else 0)
    if shape.is_empty:
        raise ValueError(f"these menu characters have an empty outline: {text!r}")
    xmin, ymin, xmax, ymax = shape.bounds
    height = ymax - ymin
    if text != "★":
        sample = "0123456789" if text.isdecimal() else font_samples.get(language, "Ag")
        _, sample_bottom, _, sample_top = outlineshape(sample, language).bounds
        reference_height = max(height, sample_top - sample_bottom)
    else:
        reference_height = height
    weight = reference_height * 0.009 if styled else 0
    stroke = reference_height * 0.032 if styled else 0
    shadow_x = reference_height * 0.022 if styled else 0
    shadow_y = reference_height * 0.043 if styled else 0
    if styled:
        size *= 1.042
    scale = min(size / reference_height, maxwidth / (xmax - xmin + 2 * (stroke + weight) + shadow_x))
    origin = complex(-(xmin + xmax + shadow_x) * scale / 2, (ymin + ymax + shadow_y) * scale / 2)
    if styled:
        origin += complex(size * .033, -size * .049)
    tolerance = min(0.24, size * 0.014) if styled else min(0.23, size * 0.02)
    face = shape.buffer(weight, quad_segs=2) if styled else shape
    face = face.simplify(tolerance / scale, preserve_topology=True)
    layers = [(False, face)]
    if styled:
        outline = face.buffer(stroke, quad_segs=2)
        silhouette = outline.union(translate(outline, xoff=shadow_x, yoff=shadow_y))
        tolerance = min(0.31, size * 0.021)
        silhouette = silhouette.simplify(tolerance / scale, preserve_topology=True)
        layers.insert(0, (True, silhouette))

    _, _, _, objects = vectorbackend()
    rows = []
    for backing, layer in layers:
        for line in objects(layer, scale, origin, 1):
            fields = line.rstrip(";").split(",")
            keys = map(int, fields[::2])
            values = (float(value) if "." in value else int(value) for value in fields[1::2])
            row = dict(zip(keys, values, strict=True))
            angle = round(row[6], 2)
            if angle:
                row[6] = angle
            else:
                del row[6]
            for key in (128, 129):
                if styled and not backing:
                    row[key] += min(row[key] * .045, .003)
                row[key] = round(row[key], 5) or row[key]
            if styled:
                row[25] = 89 if backing else 90
            rows.append((backing, row))
    return tuple(rows)


def textrows(text, x, y, size, colour=255, maxwidth=math.inf, language=None, outline_colour=None):
    text = unicodedata.normalize("NFC", text.strip())
    if not text:
        return []
    if not all(math.isfinite(value) for value in (x, y, size)) or size <= 0 or not maxwidth > 0:
        raise ValueError("menu text requires a finite position and positive dimensions")
    if "\n" in text or "\r" in text:
        raise ValueError("menu text must fit on a single line")

    return [
        {
            **row, 2: round(x + row[2], 3), 3: round(y + row[3], 3),
            21: outline_colour if backing else colour, 22: outline_colour if backing else colour,
            64: 1, 67: 1, 96: 1,
        }
        for backing, row in meshrows(text, size, maxwidth, language, outline_colour is not None)
    ]


#//////////////////////////////////////////////////////////////////////#


@lru_cache(maxsize=1)
def nativeglyphs():
    descriptor = repository / "ports/gd/game/Resources/gjFont05.fnt"
    glyphs = {}
    for line in descriptor.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("char id="):
            fields = dict((key, int(value)) for key, value in re.findall(r"(\w+)=(-?\d+)", line))
            glyphs[chr(fields["id"])] = fields
    return glyphs


def nativefontrows(text, x, y, size, colour=255, maxwidth=math.inf, language=None, outline_colour=None):
    from .graph import encode

    text = unicodedata.normalize("NFC", text.strip())
    if not text:
        return []
    glyphs = nativeglyphs()
    if any(char not in glyphs for char in text):
        return textrows(text, x, y, size, colour, maxwidth, language, outline_colour)
    advances = sum(glyphs[char]["xadvance"] for char in text)
    scale = min(size / 28, maxwidth / max(1, advances))
    return [{1:914, 2:x+3*scale, 3:y-1.6*scale, 21:colour, 25:90,
             31:encode(text), 32:scale, 64:1, 67:1, 96:1}]
