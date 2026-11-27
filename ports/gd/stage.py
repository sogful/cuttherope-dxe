import argparse
import hashlib
import os
import shutil
from pathlib import Path

os.environ.setdefault("PROTOCOL_BUFFERS_PYTHON_IMPLEMENTATION", "python")
from steam.core.manifest import DepotManifest

#//////////////////////////////////////////////////////////////////////#


def matches(path, item):
    if not path.is_file() or path.stat().st_size != item.size:
        return False
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha1").digest() == item.sha_content


def stage(source, manifest, fallback, silent):
    destination = Path(__file__).resolve().parent / "game"
    source = source.resolve(strict=True)
    depot = DepotManifest(manifest.read_bytes())
    if depot.metadata.depot_id != 322171 or depot.metadata.filenames_encrypted:
        raise ValueError("Expected a readable Geometry Dash Windows depot manifest")
    entries = []
    for item in depot.payload.mappings:
        if item.flags & 64:
            continue
        path = (source / item.filename).resolve()
        relative = path.relative_to(source)
        if silent and relative.suffix.lower() in {".mp3", ".ogg"}:
            continue
        if not matches(path, item):
            if fallback is None or not matches(fallback / relative, item):
                raise ValueError(f"Missing matching depot file: {relative}")
            path = fallback / relative
        entries.append((path, relative))
    for path, relative in entries:
        target = (destination / relative).resolve()
        target.relative_to(destination)
        if relative.name == "GeometryDash.exe":
            target = target.with_name("ctrgeometrydash.exe")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    print(f"Staged {len(entries)} depot files in {destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--fallback", type=Path)
    parser.add_argument("--silent", action="store_true", help="omit music and Ogg audio")
    args = parser.parse_args()
    stage(args.source, args.manifest, args.fallback, args.silent)
