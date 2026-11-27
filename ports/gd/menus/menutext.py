import base64
from functools import lru_cache
import math
import os
from pathlib import Path
import re
import sys
import unicodedata


repository = Path(__file__).resolve().parents[3]
native_font = repository / "ports/gd/game/Resources/bigFont.fnt"
outline_fonts = (
    "PlaypenSans-SemiBold.ttf",
    "MPLUSRounded1c-Medium.ttf",
    "KNMaiyuan-Regular.ttf",
    "Cafe24DongdongRegular.otf",
)


#//////////////////////////////////////////////////////////////////////#


@lru_cache(maxsize=1)
def nativemetrics():
    if not native_font.is_file():
        return {chr(code): (21, 28) for code in range(32, 127)}

    return {
        chr(int(code)): (int(advance), int(height))
        for code, height, advance in re.findall(
            r"^char\s+id=(\d+).*?\bheight=(\d+).*?\bxadvance=(\d+)",
            native_font.read_text(encoding="utf-8-sig"),
            flags=re.MULTILINE,
        )
        if 32 <= int(code) <= 126
    }


@lru_cache(maxsize=1)
def vectorbackend():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication, QRawFont

    if str(repository) not in sys.path:
        sys.path.insert(0, str(repository))
    from ports.gd.allium.trace import objects, outline

    app = QGuiApplication.instance() or QGuiApplication([])
    faces = []
    for filename in outline_fonts:
        path = repository / "content/fonts" / filename
        face = QRawFont(str(path), 256)
        if not face.isValid():
            raise ValueError(f"could not read menu font {path}")
        faces.append((path, face))
    return app, tuple(faces), outline, objects


@lru_cache(maxsize=256)
def outlineshape(text):
    _, faces, outline, _ = vectorbackend()
    characters = {ord(character) for character in text if not character.isspace()}
    for path, face in faces:
        if all(face.supportsCharacter(character) for character in characters):
            shape = outline(path, text)
            if shape.is_empty:
                raise ValueError(f"these menu characters have an empty outline: {text!r}")
            return shape
    raise ValueError(f"no menu font covers {text!r}")


#//////////////////////////////////////////////////////////////////////#


def textrows(text, x, y, size, colour=255, maxwidth=math.inf):
    text = unicodedata.normalize("NFC", text.strip())
    if not text:
        return []
    if not all(math.isfinite(value) for value in (x, y, size)) or size <= 0 or not maxwidth > 0:
        raise ValueError("menu text requires a finite position and positive dimensions")
    if "\n" in text or "\r" in text:
        raise ValueError("menu text must fit on a single line")

    decoration = {64: 1, 67: 1, 96: 1}
    metrics = nativemetrics()
    if all(character in metrics for character in text):
        width = sum(metrics[character][0] for character in text)
        scale = min(size / metrics["H"][1], maxwidth / width)
        encoded = base64.urlsafe_b64encode(text.encode("ascii")).decode("ascii")
        return [{1: 914, 2: x, 3: y, 21: colour, 31: encoded, 32: scale, **decoration}]

    shape = outlineshape(text)
    xmin, ymin, xmax, ymax = shape.bounds
    scale = min(size / (ymax - ymin), maxwidth / (xmax - xmin))
    origin = complex(x - (xmin + xmax) * scale / 2, y + (ymin + ymax) * scale / 2)
    shape = shape.simplify(0.15 / scale, preserve_topology=True)

    _, _, _, objects = vectorbackend()
    rows = []
    for line in objects(shape, scale, origin, colour):
        fields = line.rstrip(";").split(",")
        keys = map(int, fields[::2])
        values = (float(value) if "." in value else int(value) for value in fields[1::2])
        rows.append({**dict(zip(keys, values, strict=True)), **decoration})
    return rows
