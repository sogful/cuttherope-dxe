import argparse
import base64
from pathlib import Path

from rope import export


def fixture():
    objects = []

    def obj(kind, x, y, fields=None):
        objects.append({1: kind, 2: x, 3: y, **(fields or {})})

    def trigger(kind, group, fields):
        obj(kind, 450 + len(objects), 360, {57: group, 62: 1, 87: 1, **fields})

    def label(x, y, text):
        obj(914, x, y, {31: base64.urlsafe_b64encode(text.encode()).decode(), 32: 0.45})

    earn, retry, collect, activated, respawned = range(1, 6)
    stars, attempt, hits, loads = range(1, 5)
    obj(1612, 0, 360)
    spawn_y = 15
    obj(1, -30, spawn_y)
    obj(1, 30, spawn_y)
    obj(1, 0, spawn_y + 30)
    for item in (stars, hits, loads):
        obj(3641, 0, 360, {80: item, 491: 1})
    obj(3604, 0, 360, {430: 73, 51: earn})
    obj(3604, 0, 360, {430: 71, 51: retry})
    trigger(1811, earn, {80: stars, 77: 2, 88: 2, 56: 1, 51: collect})
    trigger(1817, collect, {80: stars, 77: 1})
    trigger(1817, collect, {80: attempt, 77: 1, 139: 1})
    trigger(1817, retry, {80: attempt, 77: 0, 139: 1})
    trigger(1817, activated, {80: hits, 77: 1})
    trigger(1817, respawned, {80: loads, 77: 1})
    trigger(1817, respawned, {80: attempt, 77: 0, 139: 1})
    for index in range(2):
        move, point = 10 + index, 20 + index
        x = 600 + index * 30
        obj(2063, x, spawn_y, {57: point, 155: activated, 156: respawned, 11: 1, 36: 1})
        trigger(1811, collect, {80: stars, 77: index + 1, 56: 1, 51: move})
        trigger(901, move, {51: point, 28: -x, 10: 0})
    label(140, 190, "Right to earn a star")
    label(140, 166, "Left to retry")
    for row, (text, item) in enumerate([
        ("Stars", stars), ("Attempt", attempt), ("Checkpoints", hits), ("Respawns", loads),
    ]):
        y = 132 - row * 22
        label(100, y, text)
        obj(1615, 190, y, {80: item, 32: 0.65})
    return objects


#//////////////////////////////////////////////////////////////////////#

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    export(fixture(), "Checkpoint test", parser.parse_args().output, save_progress=True)
