import argparse
import base64
import colorsys
import gzip
import json
import math
from pathlib import Path
import xml.etree.ElementTree as xml

from PIL import Image

from art import artwork
from animation import placement, playbackstation, stations, triggers
from backdrop import apply as cleanbackdrop
from edgecleanup import apply as cleanedges
from layout import copies, retired, scale
from overlaycleanup import apply as cleanoverlays

here = Path(__file__).resolve().parent
images = here.parents[2] / "content/images"


def frames():
    for name, selection in json.loads((here / "assets.json").read_text()).items():
        with Image.open(images / (name + ".png")) as file:
            sheet = file.convert("RGBA")
        if selection == "image":
            yield name, None, sheet
            continue
        atlas = json.loads((images / (name + ".json")).read_text(encoding="utf-8-sig"))["frames"]
        if isinstance(atlas, dict):
            atlas = sorted(atlas.values(), key=lambda frame: frame["index"])
        for index in range(len(atlas)) if selection == "all" else selection:
            frame = atlas[index]
            x, y, w, h = (frame["frame"][key] for key in ("x", "y", "w", "h"))
            if frame["rotated"]:
                raise ValueError(f"Rotated frame in {name}")
            yield name, index, sheet.crop((x, y, x + w, y + h))


def pack(data):
    return base64.urlsafe_b64encode(gzip.compress(data, compresslevel=6, mtime=0))


def number(value):
    return f"{value:.6f}".rstrip("0").rstrip(".") or "0"


def fields(*values):
    return ",".join(map(str, values)) + ";"


def channel(red, green, blue, index, alpha=255):
    return f"1_{red}_2_{green}_3_{blue}_4_-1_5_0_6_{index}_7_{number(alpha/255)}_8_1"


# //////////////////////////////////////////////////////////////////////#


def emit(pieces, size, left, top, image, factor, group, linked, colors):
    unitx = image.width * factor / size[0]
    unity = image.height * factor / size[1]
    for x, y, w, h, angle, shape, rgb, alpha, layer in pieces:
        if rgb not in colors:
            hue, sat, val = colorsys.rgb_to_hsv(*(v / 255 for v in rgb))
            colors[rgb] = f"{number(hue*360)}a{number(sat)}a{number(val)}a0a0"
        unit = 30 if shape else 38.4
        cx, cy = left + x * unitx, top - y * unity
        width, height = w * unitx, h * unity
        if 1 <= shape <= 4 and alpha == 255 and min(width, height) > 0:
            radius = width * height / (width + height + math.hypot(width, height))
            overlap = min(0.075, radius * 0.035)
            expansion = overlap / radius
            dx = (overlap - width * expansion / 2) * (-1 if shape in (1, 3) else 1)
            dy = (overlap - height * expansion / 2) * (-1 if shape in (1, 2) else 1)
            radians = math.radians(angle[0]) if angle else 0
            cx += dx * math.cos(radians) - dy * math.sin(radians)
            cy -= dx * math.sin(radians) + dy * math.cos(radians)
            width *= 1 + expansion
            height *= 1 + expansion
        parts = [
            1,
            -shape if shape < 0 else 693 if shape else 495,
            2,
            number(cx),
            3,
            number(cy),
            128,
            number(width / unit),
            129,
            number(height / unit),
            21,
            alpha,
            41,
            1,
            43,
            colors[rgb],
            57,
            group,
            108,
            linked,
            24,
            5,
            25,
            layer + 1,
            64,
            1,
            67,
            1,
            96,
            1,
            121,
            1,
        ]
        if angle:
            ax, ay = angle
            if abs(ax - ay) >= 0.00001:
                raise ValueError("Unsupported skewed triangle")
            parts.extend((6, number(ax)))
        if shape in (1, 3):
            parts.extend((4, 1))
        if shape in (1, 2):
            parts.extend((5, 1))
        yield fields(*parts)


def priority(image, factor):
    occupied = sum(image.getchannel("A").histogram()[1:])
    return max(12, occupied**0.59 * factor**0.55)


# //////////////////////////////////////////////////////////////////////#


def build(output, base=None, selected=(), extra=0, multiplier=1):
    catalog = list(stations(frames(), images))
    orders = []
    originalcontrols = []
    inactivegroups = set()
    retiredgroups = set()
    retiredlabels = set()
    objects = []
    left = 24
    serial = 0
    colors = {}
    instances = 0
    aliases = {}
    edges = {}

    def allocate(count):
        nonlocal serial
        start = serial + 1
        serial += count
        if serial > 9999:
            raise ValueError("Gallery exceeds the available group IDs")
        return list(range(start, serial + 1))

    for station in catalog:
        index = station.indices[0]
        factor = scale(station.name, index)
        count = max(copies(station.name, i) for i in station.indices)
        offsets = placement(station, factor)
        width = station.width * factor
        height = station.height * factor
        top = 40 + height
        slots = []
        label = station.name.rsplit("/", 1)[-1].replace("_", " ")
        if index is not None:
            label += f" {index}"
            if len(station.indices) > 1:
                label += (
                    f"-{station.indices[-1]}"
                    if len(station.states) > 1
                    else "," + ",".join(map(str, station.indices[1:]))
                )
        if count > 1:
            label += f" x{count}"
        stride = max(width + 8, 15)
        playback = allocate(len(station.layers)) if len(station.states) > 1 else []
        steps = allocate(len(station.states)) if playback else []
        rendered = playbackstation(station)
        active_layers = {i for state in rendered.states for i in state}
        remove = station.name in retired
        if remove and playback:
            raise ValueError(f"Retired animation cannot reserve a static slot: {station.name}")
        if playback:
            objects.extend(triggers(rendered, offsets, playback, steps))
            if base:
                originalcontrols.extend(triggers(station, offsets, playback, steps))
        for copy in range(count):
            groups = allocate(len(station.layers)) if count > 1 or not playback else playback
            slots.append((left + copy * stride, groups))
            if station.name == "menu_pack_ui" and index == 4:
                edges[groups[0]] = left + copy * stride, top, factor
        text = base64.urlsafe_b64encode(label.encode()).decode()
        row = fields(1, 914, 2, number(left + width / 2), 3, 28, 31, text, 32, 0.25, 24, 5)
        left += max(width + (count - 1) * stride, len(label) * 2.8) + 24
        if remove:
            retiredlabels.add(row)
            retiredgroups.update(g for _, groups in slots for g in groups)
            continue
        objects.append(row)
        if base:
            originalcontrols.append(row)
        for i, layer in enumerate(station.layers):
            if i not in active_layers:
                inactivegroups.update(groups[i] for _, groups in slots)
                continue
            states = rendered.states if len(rendered.states) > 1 else rendered.states * len(station.indices)
            aliases[id(layer)] = {
                f"{station.name}#{j if j is not None else 'image'}"
                for j, state in zip(station.indices, states)
                if i in state
            }
            origins = []
            for x, groups in slots:
                linked = groups[i]
                membership = f"{linked}.{playback[i]}" if playback and groups != playback else linked
                origins.append((x + layer.x * factor, top - layer.y * factor + offsets[i], linked, membership))
            score = priority(layer.image, factor) / count**0.45
            if station.name == "menu_extra_buttons" and 4 <= index <= 15:
                score *= 3
            orders.append((station.name, layer, factor, origins, score))
        instances += count

    retained = {}
    if base:
        doc = list(xml.fromstring(gzip.decompress(base64.urlsafe_b64decode(base.read_bytes()))).find("dict"))
        encoded = next(v.text for k, v in zip(doc[::2], doc[1::2]) if k.text == "k4")
        rows = gzip.decompress(base64.urlsafe_b64decode(encoded)).decode().rstrip(";").split(";")[1:]
        controls = []
        for row in rows:
            tokens = row.split(",")
            props = dict(zip(tokens[::2], tokens[1::2]))
            if "108" in props:
                group = int(props["108"])
                if group not in retiredgroups:
                    retained.setdefault(group, []).append(row + ";")
            elif row + ";" not in retiredlabels:
                controls.append(row + ";")
        activegroups = {group for _, _, _, origins, _ in orders for _, _, group, _ in origins}
        optimized = controls == objects and set(retained) == activegroups
        original = controls == originalcontrols and set(retained) == activegroups | inactivegroups
        if not (optimized or original):
            raise ValueError("The base level does not match this gallery layout")
    changed = set()
    budget = 222000 - len(objects)
    remaining = sum(len(origins) * score for _, _, _, origins, score in orders)
    for name, layer, factor, origins, score in orders:
        limit = max(1, int(budget * score / remaining))
        matches = aliases[id(layer)].intersection(selected)
        if base and not matches:
            for _, _, linked, _ in origins:
                objects.extend(retained[linked])
            continue
        if base:
            limit = max(1, len(retained[origins[0][2]]) * multiplier + extra)
            changed.update(matches)
        pieces, size = artwork(layer.image, limit, name, layer.index)
        for x, y, linked, groups in origins:
            objects.extend(emit(pieces, size, x, y, layer.image, factor, groups, linked, colors))
        budget -= len(origins) * len(pieces)
        remaining -= len(origins) * score
    if base and changed != set(selected):
        raise ValueError(f"Unknown layer selections: {set(selected) - changed}")
    objects = list(cleanoverlays(objects))
    objects = list(cleanedges(objects, edges))
    objects = list(cleanbackdrop(objects))
    if len(objects) > 222000:
        raise ValueError(f"Object count exceeds the limit: {len(objects)}")
    channels = [channel(255, 0, 0, i, i) for i in range(1, 256)]
    channels.extend(channel(112, 112, 112, i) for i in (1000, 1001, 1009))
    raw = fields("kA2", 0, "kA6", 13, "kA22", 1, "kS38", "|".join(channels) + "|") + "".join(objects)
    plist = xml.Element("plist", version="1.0", gjver="2.0")
    root = xml.SubElement(plist, "dict")
    for key, tag, val in [
        ("kCEK", "i", "4"),
        ("k2", "s", "Cardboard textures"),
        ("k4", "s", pack(raw.encode()).decode()),
        ("k13", "t", None),
        ("k16", "i", "1"),
        ("k17", "i", "22"),
        ("k21", "i", "2"),
        ("k50", "i", "51"),
    ]:
        xml.SubElement(root, "k").text = key
        xml.SubElement(root, tag).text = val
    output.write_bytes(pack(xml.tostring(plist, encoding="utf-8", xml_declaration=True)))
    stationcount = sum(station.name not in retired for station in catalog)
    print(f"{stationcount} stations, {instances} copies including originals, {len(objects)} objects")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path, nargs="?", default=here / "cardboard.gdlvl")
    parser.add_argument("--base", type=Path)
    parser.add_argument("--frame", action="append", default=[])
    parser.add_argument(
        "--extra", type=int, default=0, help="Additional objects available per repaired layer and copy"
    )
    parser.add_argument(
        "--multiplier", type=int, default=1, help="Scale each repaired layer's previous allowance"
    )
    args = parser.parse_args()
    if args.frame and not args.base:
        parser.error("--frame requires --base")
    build(args.output, args.base, args.frame, args.extra, args.multiplier)
