import hashlib
import json
from functools import cache
from pathlib import Path


@cache
def artwork():
    return json.loads(Path(__file__).with_suffix(".json").read_bytes())


originals = {
    "bgr_01_cover#0": {
        "18261ee9c7a18c1d0c31d14fe83ed4545caa51a04ce08665549ad9acba85676d",
        "6fcf2b1410c5803ca9649ea35d689e78b2a65b972b8285b17a7a63038774b707",
    },
    "menu_level_ui#6": {
        "946a1ad58bc490dea868f208b7b610b3b7f707c7f178cba979c0b8b59138c656",
        "fe2e1a53f5ed6916199fba4ae1f870c17aba4f0619e0b0ec826c953e47e93f44",
    },
    "menu_level_ui#7": {
        "376f729e5e87ec134c393b5cbdf68814d89ab188291c2ce74b9a5b7804ebf241",
        "5e32a5b6567b3c062db45ba6e8faaed2bf8c9dfea28b35fc3185fb31d8d44794",
    },
}


def reviewed(folder,frame):
    key = frame["id"]
    layers = json.loads((folder/frame["geometry"]).read_bytes())["layers"]
    compact = artwork()[key]
    if len(frame["layers"])==1:
        rows = layers[str(frame["layers"][0])]
        digest = hashlib.sha256(json.dumps(rows,separators=(",",":")).encode()).hexdigest()
        if rows==compact or digest in originals[key]:
            return compact
    return None
