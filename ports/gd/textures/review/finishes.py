from functools import cache
import gzip
import hashlib
import json
from pathlib import Path

from rectangles import join


@cache
def library():
    return json.loads(Path(__file__).with_name("finishes.json").read_bytes())


def signature(rows):
    digest = hashlib.sha256()
    for row in sorted(rows,key=lambda r:(r[12],r[13],r[14])):
        fields = [row[0],*(round(float(n)*100) for n in row[1:6]),*row[6:14]]
        digest.update((",".join(map(str,fields))+"\n").encode())
    return digest.hexdigest()


@cache
def flapart():
    return json.loads((Path(__file__).resolve().parents[2]/"menus/flaps.json").read_bytes())


def proposals(key,rows,prepared=None):
    if prepared is not None and prepared.is_file():
        original = signature(rows)
        for label,parts in json.loads(gzip.decompress(prepared.read_bytes())):
            if signature(parts)!=original:
                yield label,parts
    entry = library().get(key)
    flap = flapart().get(key)
    if entry is None and flap is None:
        return
    original = sorted(join(rows),key=lambda r:(r[12],r[13],r[14]))
    current = signature(original)
    if flap is not None and current!=signature(join(flap)):
        yield "Folding cover" if key=="bgr_01_cover#0" else "Folding tape",flap
    if entry is None or current!=entry["signature"]:
        return
    for name,patches in entry["choices"]:
        parts = original.copy()
        for start,end,paint in reversed(patches):
            parts[start:end] = paint
        yield name,parts
