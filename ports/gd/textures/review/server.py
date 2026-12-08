import argparse
import gzip
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
from urllib.parse import unquote, urlsplit

from variants import atomic, conflict, encoded, variations
from assetexport import assetlevel
from audiogallery import audiogallery

here = Path(__file__).resolve().parent
textures = here.parent
repo = textures.parents[2]
private = repo / ".claude/gd/textures/review"
data = private / "data"
references = repo / ".claude/gd/menus"
captures = {"reference-windows-" + name + ".png" for name in (
    "home", "boxes", "levels", "options", "language", "pause", "results", "gameplay"
)}
site = repo.parent / "cv003.github.io/gd"
atlas = Path(os.environ.get("IMG2GD_ATLAS", site / "assets/atlases"))
img2gd = site / "img2gd/src"
scripts = {"atlas.js", "render/canvas.js", "render/webgl.js"}


def themeasset(name):
    path = Path(name)
    folders = {"assets/fonts": ".woff2", "assets/svgs": ".svg", "assets/cursors": ".cur"}
    return name in {"src/global.css", "src/theme.css", "src/controls.css", "src/lettering.css", "src/lettering.js",
                    "src/options.css", "src/options.js"} or (
        path.parent.as_posix() in folders and path.suffix == folders[path.parent.as_posix()]
    )


def prepare():
    index = data / "index.json"
    level = textures / "cardboard.gdlvl"
    if not index.is_file() or json.loads(index.read_bytes())["revision"] != hashlib.sha256(level.read_bytes()).hexdigest():
        subprocess.run([sys.executable, str(here / "export.py"), "--output", str(data)], check=True)
    return {frame["id"] for frame in json.loads(index.read_bytes())["frames"]}


# //////////////////////////////////////////////////////////////////////#


class store:
    def __init__(self, filename, ids):
        self.filename = filename
        self.ids = ids
        self.lock = threading.Lock()
        self.issues = json.loads(filename.read_bytes()) if filename.exists() else {}

    def update(self, payload):
        key = payload["id"]
        tags = payload["tags"]
        note = payload["note"]
        revision = payload.get("revision", 0)
        if not isinstance(key, str) or key not in self.ids:
            raise ValueError("Unknown frame")
        if type(revision) is not int or revision < 0:
            raise ValueError("Invalid revision")
        if not isinstance(note, str) or len(note) > 16000:
            raise ValueError("The note must be at most 16000 characters")
        if not isinstance(tags, list) or len(tags) > 32 or any(
            not isinstance(tag, str) or not tag.strip() or len(tag) > 80 for tag in tags
        ):
            raise ValueError("Invalid issue tags")
        tags = list(dict.fromkeys(tags))
        with self.lock:
            current = self.issues.get(key, {"revision": 0, "tags": [], "note": ""})
            if current["revision"] != revision:
                return 409, {"id": key, **current}
            if tags == current["tags"] and note == current["note"]:
                return 200, {"id": key, **current}
            record = {"revision": revision + 1, "tags": tags, "note": note}
            updates = {**self.issues, key: record}
            self.write(updates)
            return 200, {"id": key, **record}

    def write(self, issues):
        atomic(self.filename, encoded(issues))
        self.issues = issues


# //////////////////////////////////////////////////////////////////////#


class handler(BaseHTTPRequestHandler):
    def collection(self):
        path = unquote(urlsplit(self.path).path)
        prefix = path.split("/",2)
        name = prefix[1] if len(prefix)>2 and prefix[1] in self.server.collections else ""
        records, service = self.server.collections[name]
        return path.removeprefix("/"+name) if name else path, records, service

    def local(self):
        port = self.server.server_port
        hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}
        host = self.headers.get("Host", "").lower()
        origin = self.headers.get("Origin")
        if host not in hosts or origin and origin != "http://" + host:
            self.reply(403, {"error": "Open the review on localhost"})
            return False
        return True

    def reply(self, status, body):
        payload = encoded(body)
        compress = len(payload) > 65536 and any(
            entry.strip() == "gzip" for entry in self.headers.get("Accept-Encoding", "").split(",")
        )
        if compress:
            payload = gzip.compress(payload, compresslevel=1, mtime=0)
        self.send_response(status)
        self.send_header("Vary", "Accept-Encoding")
        if compress:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if self.command != "HEAD":
            try:
                self.wfile.write(payload)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                pass

    def do_PUT(self):
        if not self.local():
            return
        path, records, _ = self.collection()
        if path == "/api/background-hsv":
            from seams import settings
            records = settings
        elif path == "/api/cost-notes":
            records = self.server.costnotes
        elif path != "/api/issues":
            return self.reply(404, {"error": "Unknown route"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Send a JSON issue record"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > 100000:
                return self.reply(413, {"error": "Invalid request size"})
            payload = json.loads(self.rfile.read(length))
            status, result = records.update(payload)
        except (ValueError, KeyError, TypeError) as error:
            return self.reply(400, {"error": str(error)})
        except OSError:
            return self.reply(500, {"error": "Could not write the issue file"})
        self.reply(status, result)

    def do_POST(self):
        if not self.local():
            return
        route, records, service = self.collection()
        if isinstance(service,audiogallery) or route not in {"/api/variations", "/api/variations/select", "/api/export"}:
            return self.reply(404, {"error": "Unknown route"})
        if self.headers.get_content_type() != "application/json":
            return self.reply(415, {"error": "Send a JSON request"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                return self.reply(413, {"error": "Invalid request size"})
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload,dict) or payload.get("id") not in records.ids:
                raise ValueError("Unknown frame")
            if route == "/api/variations":
                result = service.generate(payload)
            elif route == "/api/export":
                filename, contents = assetlevel(service, payload)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
                self.send_header("Content-Length", str(len(contents)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    self.wfile.write(contents)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                return
            else:
                result = service.select(payload, records)
        except conflict as error:
            return self.reply(409, {"error": str(error)})
        except (ValueError, KeyError, TypeError) as error:
            return self.reply(422, {"error": str(error)})
        except OSError:
            if route == "/api/export":
                return self.reply(500, {"error": "could not export the sprite"})
            return self.reply(500, {"error": "The variation could not be saved"})
        self.reply(200, result)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        if not self.local():
            return
        path, records, service = self.collection()
        path = path.strip("/")
        if path == "api/background-hsv":
            from seams import backgroundhsv
            return self.reply(200, {"settings":backgroundhsv.read()})
        if path in {f"api/background-preview/{box}" for box in range(1,5)}:
            from seams import preview
            return self.reply(200,preview(int(path[-1])))
        if path == "api/cost-notes":
            return self.reply(200, {"issues":self.server.costnotes.issues})
        if path == "api/issues":
            return self.reply(200, {"issues": records.issues})
        if isinstance(service,audiogallery):
            if not path:
                return self.sendfile(here/"audio.html")
            if path=="api/catalog":
                return self.reply(200, {"cues":service.catalog()})
            file = service.media(path)
            if file and file.is_file():
                return self.sendfile(file)
            return self.reply(404, {"error":"Audio unavailable"})
        if path=="api/costs":
            costs = private / "object-costs.json"
            return self.reply(200,json.loads(costs.read_bytes()) if costs.is_file() else {})
        if path in ("audio","expansion","splash"):
            self.send_response(308)
            self.send_header("Location", "/" + path + "/")
            self.end_headers()
            return
        if path == "data/index.json" and service.root == private/"splash/data":
            from splashdata import logoindex
            return self.reply(200,logoindex(service.root/"index.json"))
        if not path:
            path = "index.html"
        prefix, _, name = path.partition("/")
        if prefix == "data":
            base = service.root
        elif prefix == "references" and name in captures:
            base = references
        elif prefix == "atlas":
            base = atlas
        elif prefix == "gd" and themeasset(name):
            base = site
        elif prefix == "img2gd" and name in scripts:
            base = img2gd
        elif Path(path).suffix in {".html", ".js", ".css", ".svg", ".png", ".woff2", ".ico"}:
            base, name = here, path
        else:
            return self.reply(404, {"error": "File unavailable"})
        file = (base / name).resolve()
        if not file.is_relative_to(base.resolve()) or not file.is_file():
            return self.reply(404, {"error": "File unavailable"})
        self.sendfile(file)

    def sendfile(self,file):
        with file.open("rb") as source:
            self.send_response(200)
            mime = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(os.fstat(source.fileno()).st_size))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            if self.command != "HEAD":
                try:
                    shutil.copyfileobj(source, self.wfile)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=4178)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), handler) as server:
        from splashdata import splashgallery
        from expansion import expansiongallery
        extra, index = splashgallery(private)
        future, level, additions = expansiongallery(private)
        audio = audiogallery(repo)
        server.costnotes = store(private/"cost-notes.json",{"tutorial artwork and lettering",
            "localized menu lettering","editor labels and dividers","game and menu triggers",
            "other objects","other scene artwork","other linked artwork","other sprite objects"})
        server.collections = {
            "": (store(private / "issues.json", prepare()), variations(data, textures / "cardboard.gdlvl")),
            "audio": (store(private/"audio-issues.json", audio.cues()), audio),
            "expansion": (store(future.parent/"issues.json",{f["id"] for f in additions["frames"]}),
                          variations(future,level,installlevel=False)),
            "splash": (store(extra.parent / "issues.json", {f["id"] for f in index["frames"]}),
                       variations(extra, extra.parent / "splash.gdlvl", installlevel=False)),
        }
        print(f"Texture review at http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()
