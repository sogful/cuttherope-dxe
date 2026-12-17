import argparse
import base64
import gzip
import json
import os
from pathlib import Path
from xml.etree import ElementTree

from .graph import export
from .prototype import defaultdata, demo
from .backgroundhsv import backgroundoptimizer


def description(bytecount):
    project = Path(__file__).resolve().parents[3]/"src/CutTheRopeDX.Desktop/CutTheRopeDX.Desktop.csproj"
    version = ElementTree.parse(project).findtext(".//VersionPrefix")
    return f"v{version} (port v0.4.122) - {bytecount/1_000_000:.1f}mb uncompressed"


def survivesave(row):
    if row[1] not in (693,694):
        return True
    return all(abs(float(row.get(axis,row.get(32,1))))>=.0005 for axis in (128,129))


def build(output,report,data=defaultdata,width=1280,*,name="Cut the Rope DX Test",font6=True,english=False):
    game = demo(data,english,font6)
    game.halfrate = True
    game.variantfilter = backgroundoptimizer(width,report.with_suffix(".cache.json"))
    graph = game.build()
    graph.objects[:] = [row for row in graph.objects if survivesave(row)]
    game.variantfilter.save()
    pending = output.with_suffix(".work.gdlvl")
    export(pending,name,graph.objects,graph.colors,5 if font6 else None,description=description,song=597704)
    document = ElementTree.fromstring(gzip.decompress(base64.urlsafe_b64decode(pending.read_bytes()))).find("dict")
    entries = {k.text:v.text for k,v in zip(document[::2],document[1::2])}
    raw = gzip.decompress(base64.urlsafe_b64decode(entries["k4"]))
    assert entries["k2"]==name and entries["k45"]=="597704"
    assert base64.urlsafe_b64decode(entries["k3"]).decode()==description(len(raw))
    assert raw.count(b";")==len(graph.objects)+1
    assert graph.groupcount<=9999
    with pending.open("rb+") as file:
        os.fsync(file.fileno())
    os.replace(pending,output)
    if font6 and not english and data==defaultdata:
        from ..textures.review.costs import publish
        publish(graph)
    rows = game.variantfilter.report
    report.write_text(json.dumps(dict(objects=len(graph.objects),groups=graph.groupcount,width=width,
                                      saved=sum(r["before"]-r["after"] for r in rows),sprites=rows),indent=2))
    print(len(graph.objects),graph.groupcount,output,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("report",type=Path)
    parser.add_argument("--width",type=int,default=1280)
    args = parser.parse_args()
    build(args.output,args.report,width=args.width)
