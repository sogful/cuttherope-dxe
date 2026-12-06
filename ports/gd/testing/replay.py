import argparse
import json
import math
from pathlib import Path


def command(route, items, hz=30, extra=()):
    room = route["room"]
    if type(room) != int or not 1 <= room <= 100:
        raise ValueError("room must be in the range 1 to 100")
    if (route["hz"], route["width"], route["height"]) != (60, 2560, 1440):
        raise ValueError("expected a 60 Hz DX recording at 2560 by 1440")

    if hz not in (30,60):
        raise ValueError("the replay clock must be 30 or 60 Hz")
    names = ("stars", "x", "y", "grab0state", "game/failed", "animation/winning", *extra)
    fields = [items[name] for name in names]
    clock = items["game/frame"] if hz==60 else items["results/played"]
    values = [room, clock, items["game/active"], len(fields), *fields]
    fractional = route.get("coordinate_format") == "float"
    events = route["events"]
    if len(events) > 4096:
        raise ValueError("recording exceeds the probe event limit")
    values.append(len(events))
    previous = -1
    held = False
    for frame, action, x, y in events:
        if type(frame) != int or type(action) != int:
            raise ValueError("pointer events require integer timestamps and actions")
        if fractional:
            if any(type(n) not in (int,float) or not math.isfinite(n) for n in (x,y)):
                raise ValueError("pointer coordinates must be finite")
        elif any(type(n) != int for n in (x,y)):
            raise ValueError("pointer coordinates must be integers")
        if not previous <= frame <= 36000 or frame < 0 or not (0 <= x <= 2560 and 0 <= y <= 1440):
            raise ValueError("pointer event is outside the recording")
        if action not in (-1, 0, 1) or (action != -1 and bool(action) == held):
            raise ValueError("invalid pointer sequence")
        if action != -1:
            held = bool(action)
        previous = frame
        values.extend(((frame*hz+59)//60, action, x, y))
    if held:
        raise ValueError("recording ends with a held button")
    prefix = "replay-screen-float " if fractional else "replay-screen "
    if fractional and route.get("dispatch") == "cocos":
        prefix = "replay-screen-cocos "
    return prefix + " ".join(map(str, values))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("route", type=Path)
    parser.add_argument("names", type=Path)
    parser.add_argument("--arm", action="store_true")
    parser.add_argument("--hz",type=int,choices=(30,60),default=30)
    args = parser.parse_args()
    data = command(json.loads(args.route.read_bytes()), json.loads(args.names.read_bytes())["items"],args.hz)
    if args.arm:
        from control import send
        send(data)
    else:
        print(data)
