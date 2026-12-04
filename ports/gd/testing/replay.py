import argparse
import json
from pathlib import Path


def command(route, items):
    room = route["room"]
    if type(room) != int or not 1 <= room <= 100:
        raise ValueError("room must be in the range 1 to 100")
    if (route["hz"], route["width"], route["height"]) != (60, 2560, 1440):
        raise ValueError("expected a 60 Hz DX recording at 2560 by 1440")

    names = ("stars", "x", "y", "grab0state", "game/failed", "animation/winning")
    fields = [items[name] for name in names]
    values = [room, items["results/played"], items["game/active"], len(fields), *fields]
    events = route["events"]
    if len(events) > 4096:
        raise ValueError("recording exceeds the probe event limit")
    values.append(len(events))
    previous = -1
    held = False
    for frame, action, x, y in events:
        if any(type(n) != int for n in (frame, action, x, y)):
            raise ValueError("pointer events require integer coordinates and timestamps")
        if not previous <= frame <= 36000 or frame < 0 or not (0 <= x <= 2560 and 0 <= y <= 1440):
            raise ValueError("pointer event is outside the recording")
        if action not in (-1, 0, 1) or (action != -1 and bool(action) == held):
            raise ValueError("invalid pointer sequence")
        if action != -1:
            held = bool(action)
        previous = frame
        values.extend(((frame + 1) // 2, action, x, y))
    if held:
        raise ValueError("recording ends with a held button")
    return "replay-screen " + " ".join(map(str, values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("route", type=Path)
    parser.add_argument("names", type=Path)
    parser.add_argument("--arm", action="store_true")
    args = parser.parse_args()
    data = command(json.loads(args.route.read_bytes()), json.loads(args.names.read_bytes())["items"])
    if args.arm:
        from control import send
        send(data)
    else:
        print(data)
