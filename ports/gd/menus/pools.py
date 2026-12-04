import argparse
import base64
from collections import defaultdict
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import re
import sys

repository = Path(__file__).resolve().parents[3]
reviewersource = repository / "ports/gd/textures/review"
sys.path.insert(0, str(reviewersource))
from variants import atomic, pack, pairs, parselevel, xml


def optional(frame):
    name, index = frame["name"], frame["index"]
    if name in ("obj_star_disappear", "candies/obj_candy_fx", "fx_bubbles", "menu_extra_buttons_en"):
        return True
    if name == "menu_extra_buttons":
        return index in (2,3)
    if name == "obj_star_idle":
        return index in (19,20,21,22,23)
    return name == "char_animations" and index >= 43


def capacity(frame):
    name, index = frame["name"], frame["index"]
    if name == "backgrounds/bgr_01_p1":
        return 1
    if name == "confetti_particles":
        return (23,24,23)[index//9]
    if name == "candies/obj_candy_01_new" and 3 <= index <= 7:
        return 1
    if name == "menu_level_ui" and 2 <= index <= 5:
        return 1
    if name == "obj_hook" and index < 4:
        return 3
    if name == "obj_bubble" and 1 <= index <= 3:
        return 1
    return frame["copies"]


#//////////////////////////////////////////////////////////////////////#


def stationframes(index):
    stations = defaultdict(list)
    for frame in index["frames"]:
        stations[frame["station"]].append(frame)
    return stations


def stationmarkers(stations, rows, artindices):
    markers = {}
    remaining = iter(stations)
    pending = []
    for i,row in enumerate(rows):
        if i in artindices:
            continue
        fields = pairs(row,",")
        pending.append(i)
        if fields["1"] == "914":
            station = next(remaining)
            name = stations[station][0]["name"].rsplit("/",1)[-1].replace("_"," ")
            label = base64.urlsafe_b64decode(fields["31"]).decode()
            if not label.startswith(name):
                raise ValueError(f"unexpected marker for {station}: {label}")
            markers[station] = (pending,fields,label)
            pending = []
        elif fields["1"] not in ("901","1049","1268"):
            raise ValueError(f"unexpected control object {fields['1']}")
    if pending or next(remaining,None) is not None:
        raise ValueError("gallery station labels are incomplete")
    return markers


def split(index,rows,groups):
    stations = stationframes(index)
    artindices = {i for indices in groups.values() for i in indices}
    markers = stationmarkers(stations,rows,artindices)
    order = list(groups)
    offsets = {group:i for i,group in enumerate(order)}
    outputs = ({},{})
    owned = {}
    discarded = set()
    report = defaultdict(int)
    for station,frames in stations.items():
        tiers = {optional(frame) for frame in frames}
        if len(tiers) != 1:
            raise ValueError(f"station {station} spans more than one level")
        tier = tiers.pop()
        output = outputs[tier]
        capacities = {capacity(frame) for frame in frames}
        if len(capacities) != 1:
            raise ValueError(f"animation {station} has inconsistent pool capacities")
        keep = capacities.pop()
        keptgroups = set()
        for frame in frames:
            if keep > frame["copies"]:
                raise ValueError(f"gallery lacks copies of {frame['id']}")
            for group in frame["layers"]:
                offset = offsets[group]
                copies = order[offset:offset+frame["copies"]]
                for i,copy in enumerate(copies):
                    if owned.setdefault(copy,station) != station:
                        raise ValueError(f"gallery group {copy} is shared by stations")
                    indices = groups[copy]
                    if i >= keep:
                        if copy not in discarded:
                            report[frame["name"]] += len(indices)
                            discarded.add(copy)
                        continue
                    output.update((row,rows[row]) for row in indices)
                    keptgroups.update(pairs(rows[indices[0]],",")["57"].split("."))
        controls,marker,label = markers[station]
        for position in controls[:-1]:
            row = rows[position]
            trigger = pairs(row,",")
            if trigger["1"] != "1268" and trigger["51"] not in keptgroups:
                raise ValueError(f"station {station} has a control for discarded artwork")
            output[position] = row
        label = re.sub(r" x\d+$","",label)
        if keep > 1:
            label += f" x{keep}"
        marker["31"] = base64.urlsafe_b64encode(label.encode()).decode()
        output[controls[-1]] = ",".join(value for pair in marker.items() for value in pair)
    if owned.keys() != groups.keys():
        raise ValueError("gallery contains artwork outside the catalog")
    return [[output[i] for i in sorted(output)] for output in outputs], dict(report)


#//////////////////////////////////////////////////////////////////////#


def field(doc,key):
    nodes = list(doc.find("dict"))
    return next(value for name,value in zip(nodes[::2],nodes[1::2],strict=True) if name.text == key)


def writelevel(doc,header,rows,title):
    doc = deepcopy(doc)
    field(doc,"k2").text = title
    field(doc,"k4").text = pack((";".join([header,*rows])+";").encode(),compression=3).decode()
    payload = pack(xml.tostring(doc,encoding="utf-8",xml_declaration=True),compression=1)
    read,_,readheader,readrows,_ = parselevel(payload)
    if field(read,"k2").text != title or readheader != header or readrows != rows:
        raise ValueError(f"failed to read back {title}")
    return payload


def main():
    parser = argparse.ArgumentParser(description="build cardboard artwork galleries")
    parser.add_argument("output",type=Path)
    parser.add_argument("--level",type=Path,default=reviewersource.parent/"cardboard.gdlvl")
    parser.add_argument("--index",type=Path,default=repository/".claude/gd/textures/review/data/index.json")
    args = parser.parse_args()
    index = json.loads(args.index.read_bytes())
    source = args.level.read_bytes()
    if hashlib.sha256(source).hexdigest() != index["revision"]:
        raise ValueError("the gallery level and index disagree")
    doc,_,header,rows,groups = parselevel(source)
    outputs,removed = split(index,rows,groups)
    for name,section in zip(("main","optional"),outputs,strict=True):
        output = args.output / f"cardboard-{name}.gdlvl"
        atomic(output,writelevel(doc,header,section,f"Cardboard {name}"))
        print(f"{len(section):,} objects in {output}")
    print(f"{sum(removed.values()):,} excess copies removed")


if __name__ == "__main__":
    main()
