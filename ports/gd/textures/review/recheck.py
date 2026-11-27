import argparse
import json
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def read(url):
    with urlopen(url, timeout=15) as response:
        return json.load(response)


def mark(ids, port=4178):
    base = f"http://127.0.0.1:{port}"
    valid = {frame["id"] for frame in read(base + "/data/index.json")["frames"]}
    ids = list(dict.fromkeys(ids))
    unknown = set(ids) - valid
    if unknown:
        raise ValueError("Unknown frames: " + ", ".join(sorted(unknown)))
    endpoint = base + "/api/issues"
    records = read(endpoint)["issues"]
    for key in ids:
        entry = records.get(key, {"tags": [], "note": "", "revision": 0})
        tags = [tag for tag in entry["tags"] if tag not in ("Perfect", "Needs rechecking")]
        payload = {**entry, "id": key, "tags": [*tags, "Needs rechecking"]}
        request = Request(
            endpoint,
            method="PUT",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            confirmed = read(request)
        except HTTPError as error:
            if error.code == 409:
                raise RuntimeError(f"Review changed while marking {key}") from error
            raise
        if confirmed["tags"] != payload["tags"] or confirmed["note"] != entry["note"]:
            raise RuntimeError(f"Could not confirm review for {key}")
        print(key)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mark repaired sprite frames for review.")
    parser.add_argument("frames", nargs="+")
    parser.add_argument("--port", type=int, default=4178)
    args = parser.parse_args()
    mark(args.frames, args.port)
