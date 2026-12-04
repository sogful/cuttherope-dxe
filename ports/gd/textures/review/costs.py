from collections import Counter, defaultdict
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile


default = Path(__file__).resolve().parents[4] / ".claude/gd/textures/review/object-costs.json"


def category(row,names):
    parts = [names.get(int(item),"") for item in str(row.get(57,0)).split(".")]
    if str(row.get(62,0)) == "1":
        return "game and menu triggers"
    if parts[0].startswith("editor/"):
        return "editor labels and dividers"
    if any(name.startswith("tutorial/") for name in parts):
        return "tutorial artwork and lettering"
    if any(name.startswith(("locale/","caption scene/")) for name in parts):
        return "localized menu lettering"
    if parts[0].startswith("art/"):
        return "other scene artwork"
    return "other objects"


def summarize(groups, objects):
    names = {value:name for name,value in groups.items()}
    usage = Counter()
    other = Counter()
    for row in objects:
        linked = int(row.get(108, 0))
        if linked:
            usage[linked] += 1
        else:
            other[category(row,names)] += 1
    total = sum(usage.values()) + sum(other.values())
    frames = defaultdict(lambda: dict(total=0,copies=0,scenes=Counter()))
    for linked, count in usage.items():
        name = names.get(linked, "")
        parts = name.split("/")
        if len(parts) < 4 or parts[0] != "object" or "#" not in name or not parts[-1].isdigit():
            other["other linked artwork"] += count
            continue
        record = frames["/".join(parts[2:-1])]
        record["total"] += count
        record["copies"] += 1
        record["scenes"][parts[1]] += count
    return {"frames":frames, "other":dict(other.most_common()), "total":total}


def publish(graph, path=default):
    report = summarize(graph.groups, graph.objects)
    path.parent.mkdir(parents=True,exist_ok=True)
    with NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as file:
        json.dump(report,file,separators=(",",":"))
        file.flush()
        os.fsync(file.fileno())
    os.replace(file.name,path)
    return report
