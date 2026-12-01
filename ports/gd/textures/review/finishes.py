from functools import cache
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


def proposals(key,rows):
    entry = library().get(key)
    if entry is None:
        return
    original = sorted(join(rows),key=lambda r:(r[12],r[13],r[14]))
    if signature(original) != entry["signature"]:
        return
    for name,patches in entry["choices"]:
        parts = original.copy()
        for start,end,paint in reversed(patches):
            parts[start:end] = paint
        yield name,parts
