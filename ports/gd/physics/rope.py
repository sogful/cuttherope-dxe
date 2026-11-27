import argparse
import base64
import gzip
import xml.etree.ElementTree as xml
from pathlib import Path

from swipe import swipe

#//////////////////////////////////////////////////////////////////////#
def pack(data):
    return base64.urlsafe_b64encode(gzip.compress(data, mtime=0))


def fixture(ropes, mouse=False):
    objects = []
    items = {}
    mass = 10
    tick = 1
    init = 2
    cut = [3, 4]
    scale = 16
    anchors = [(105, 180), (225, 180)][:ropes]
    start = (165, 100)

    def obj(kind, x, y, fields):
        objects.append({1: kind, 2: x, 3: y, **fields})

    def trigger(kind, group, fields):
        obj(kind, 450 + len(objects), 330, {57: group, 62: 1, 87: 1, **fields})

    def item(name):
        return items.setdefault(name, len(items) + 1)

    def assign(name, value, group=init):
        trigger(1817, group, {80: item(name), 77: value, 139: 1})

    def calc(out, a, op=1, b=None, factor=1, absolute=False, rounding=1, group=tick, divide=False):
        trigger(3619, group, {
            80: item(a), 476: 1, 95: item(b) if b else 0, 477: int(bool(b)),
            51: item(out), 478: 1, 480: 0, 481: op, 482: 4 if divide else 3, 479: factor,
            578: int(absolute), 485: rounding,
        })

    for axis, value in zip("xy", start):
        assign(axis, value * scale)
        assign("last" + axis, value * scale)
        assign("draw" + axis, value)
    assign("gravity", -6)
    assign("radius", 100 * scale)
    assign("bias", 64)
    obj(1, *start, {57: mass, 32: 0.32, 121: 1, 134: 1})
    for index, (ax, ay) in enumerate(anchors):
        tag = str(index)
        assign("ax" + tag, ax * scale)
        assign("ay" + tag, ay * scale)
        assign("attached" + tag, 1)
        assign("attached" + tag, 0, cut[index])
        obj(1, ax, ay, {32: 0.24, 121: 1, 134: 1})
        for segment in range(1, 12):
            weight = segment / 12
            dot = 100 + 12 * index + segment
            obj(1, ax + weight * (start[0] - ax), ay + weight * (start[1] - ay),
                {57: f"{dot}.{30 + index}", 32: 0.09, 121: 1, 134: 1})
            trigger(1347, init, {51: dot, 71: mass, 72: weight, 73: weight, 10: 9999})
        trigger(1049, cut[index], {51: 30 + index, 56: 0})

    for axis in "xy":
        calc("v", axis, 2, "last" + axis)
        calc("last" + axis, axis)
        calc(axis, axis, 1, "v")
    calc("y", "y", 1, "gravity")

    for index in range(ropes):
        tag = str(index)
        calc("dx", "x", 2, "ax" + tag)
        calc("dy", "y", 2, "ay" + tag)
        calc("xx", "dx", 3, "dx")
        calc("yy", "dy", 3, "dy")
        calc("square", "xx", 1, "yy")
        calc("length", "radius")
        for _ in range(4):
            calc("quotient", "square", 4, "length")
            calc("length", "length", 1, "quotient", 0.5)
        calc("excess", "length", 2, "radius")
        calc("absolute", "excess", absolute=True)
        calc("excess", "excess", 1, "absolute", 0.5)
        calc("excess", "excess", 3, "attached" + tag)
        for axis in "xy":
            calc("delta", "d" + axis, 3, "excess")
            calc("delta", "delta", 4, "length")
            calc(axis, axis, 2, "delta")

    for direction, axis in enumerate("xy"):
        prop = 28 + direction
        calc("pixel", axis, factor=scale, divide=True)
        calc("change", "pixel", 2, "draw" + axis)
        calc("draw" + axis, "pixel")
        calc("bits", "bias", 1, "change")
        trigger(901, tick, {51: mass, prop: -64, 10: 0})
        for bit in range(7):
            step = 1 << bit
            move = 50 + direction * 7 + bit
            calc("half", "bits", factor=0.5, rounding=2)
            calc("even", "half", factor=2)
            calc("bit", "bits", 2, "even")
            trigger(1811, tick, {80: item("bit"), 77: 1, 56: 1, 51: move})
            trigger(901, move, {51: mass, prop: step, 10: 0})
            calc("bits", "half")

    def launch(group, delay):
        obj(1268, 0, 330, {51: group, 63: round(delay, 4)})

    launch(init, 0)
    if mouse:
        swipe(anchors, obj, trigger, item, assign, calc, cut, tick)
        launch(tick, 1 / 30)
        trigger(1811, tick, {80: item("drawy"), 77: -30, 88: 1, 56: 1, 51: 9})
        trigger(1268, 9, {51: tick, 63: 1 / 30})
    else:
        for i in range(1, 91):
            launch(tick, i / 30)
        for index in range(ropes):
            launch(cut[index], (1.015, 2.415)[index] if ropes == 2 else 2.415)
    return objects


def export(objects, name, output, save_progress=False):
    raw = "kA2,0,kA22,1;" + "".join(
        ",".join(str(v) for pair in obj.items() for v in pair) + ";" for obj in objects)
    doc = xml.Element("plist", version="1.0", gjver="2.0")
    fields = xml.SubElement(doc, "dict")
    for key, kind, value in [
        ("kCEK", "i", "4"), ("k2", "s", name), ("k4", "s", pack(raw.encode()).decode()),
        ("k13", "t", None), ("k16", "i", "1"), ("k17", "i", "22"),
        ("k21", "i", "2"), ("k50", "i", "51"),
    ]:
        xml.SubElement(fields, "k").text = key
        xml.SubElement(fields, kind).text = value
    if save_progress:
        xml.SubElement(fields, "k").text = "k129"
        xml.SubElement(fields, "t")
    output.write_bytes(pack(xml.tostring(doc, encoding="utf-8", xml_declaration=True)))
    print(f"{output} ({len(objects)} objects)")


#//////////////////////////////////////////////////////////////////////#

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--ropes", type=int, choices=[1, 2], default=2)
    parser.add_argument("--mouse", action="store_true")
    args = parser.parse_args()
    name = "Swipe test" if args.mouse else ("One rope test" if args.ropes == 1 else "Two rope test")
    export(fixture(args.ropes, args.mouse), name, args.output)


if __name__ == "__main__":
    main()
