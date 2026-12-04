import base64
import gzip
import os
import tempfile
import xml.etree.ElementTree as xml
from pathlib import Path

import win32ts


def encode(document):
    raw = xml.tostring(document, encoding="utf-8", xml_declaration=True)
    return bytes(value ^ 11 for value in base64.urlsafe_b64encode(gzip.compress(raw, mtime=0)))


def decode(data):
    plain = bytes(value ^ 11 for value in data)
    return xml.fromstring(gzip.decompress(base64.urlsafe_b64decode(plain + b"===")))


def field(dictionary, name, kind):
    children = list(dictionary)
    if len(children) % 2:
        raise ValueError("Incomplete game settings dictionary")
    for key, value in zip(children[::2], children[1::2]):
        if key.text == name:
            if value.tag != kind:
                raise ValueError(f"Unexpected type for {name}")
            return value
    xml.SubElement(dictionary, "k").text = name
    return xml.SubElement(dictionary, kind)


#//////////////////////////////////////////////////////////////////////#

def prepare(audio=False):
    appdata = Path(os.environ["LOCALAPPDATA"]).resolve()
    target = appdata / "ctrgeometrydash" / "CCGameManager.dat"
    if target.resolve() != target:
        raise ValueError("The isolated settings path is redirected")
    if any(name.lower() == "ctrgeometrydash.exe"
           for _, _, name, _ in win32ts.WTSEnumerateProcesses() if name):
        raise RuntimeError("Close the isolated game before changing its settings")
    target.parent.mkdir(exist_ok=True)
    original = target.read_bytes() if target.exists() else None
    doc = decode(original) if original is not None else xml.fromstring(
        '<plist version="1.0" gjver="2.0"><dict/></plist>')
    root = doc.find("dict")
    if root is None:
        raise ValueError("Missing game settings dictionary")
    values = field(root, "valueKeeper", "d")
    field(values, "gv_0025", "s").text = "1"
    field(values, "gv_0170", "s").text = "0"
    field(root, "resolution", "i").text = "4"
    for key in ("bgVolume", "sfxVolume"):
        volume = field(root, key, "r")
        if not audio:
            volume.text = "0"
        elif not volume.text or float(volume.text) <= 0:
            volume.text = "0.5"
    data = encode(doc)
    if xml.tostring(decode(data)) != xml.tostring(doc):
        raise ValueError("Settings round trip failed")
    if data != original:
        with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as file:
            file.write(data)
            file.flush()
            os.fsync(file.fileno())
            temp = Path(file.name)
        try:
            if (target.read_bytes() if target.exists() else None) != original:
                raise RuntimeError("Game settings changed during preparation")
            os.replace(temp, target)
        finally:
            temp.unlink(missing_ok=True)
    print(f"Windowed profile ready at {target}")


if __name__ == "__main__":
    prepare()
