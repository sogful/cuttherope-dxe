import argparse
import base64
import gzip
import json
import os
from pathlib import Path
from xml.etree import ElementTree

from .graph import export
from .prototype import defaultdata, demo
from .spritevariants import optimizer


def build(output,report,data=defaultdata,width=1280):
    game = demo(data)
    game.halfrate = True
    game.variantfilter = optimizer(width,report.with_suffix(".cache.json"))
    graph = game.build()
    game.variantfilter.save()
    pending = output.with_suffix(".work.gdlvl")
    export(pending,"Cut the Rope DX",graph.objects,graph.colors,5,description="meow")
    document = ElementTree.fromstring(gzip.decompress(base64.urlsafe_b64decode(pending.read_bytes()))).find("dict")
    entries = {k.text:v.text for k,v in zip(document[::2],document[1::2])}
    raw = gzip.decompress(base64.urlsafe_b64decode(entries["k4"]))
    assert raw.count(b";")==len(graph.objects)+1
    assert len(graph.groups)<=9999
    with pending.open("rb+") as file:
        os.fsync(file.fileno())
    os.replace(pending,output)
    rows = game.variantfilter.report
    report.write_text(json.dumps(dict(objects=len(graph.objects),groups=len(graph.groups),width=width,
                                      saved=sum(r["before"]-r["after"] for r in rows),sprites=rows),indent=2))
    print(len(graph.objects),len(graph.groups),output,flush=True)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("report",type=Path)
    parser.add_argument("--width",type=int,default=1280)
    args = parser.parse_args()
    build(args.output,args.report,width=args.width)
