import argparse
import base64
import ctypes
import gzip
import json
import msvcrt
import os
import time
import xml.etree.ElementTree as xml
from pathlib import Path


def processpath(pid):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        name = ctypes.create_unicode_buffer(32768)
        size = ctypes.c_uint(len(name))
        if not kernel.QueryFullProcessImageNameW(ctypes.c_void_p(handle), 0, name, ctypes.byref(size)):
            raise ctypes.WinError(ctypes.get_last_error())
        return Path(name.value)
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


#//////////////////////////////////////////////////////////////////////#

def send(command):
    port = Path(__file__).resolve().parents[1]
    game = port / "game"
    probe = game / "probe"
    owner = json.loads((port.parents[1] / ".claude/gd/background.json").read_text())
    pid = int((probe / "ready.txt").read_text())
    if owner["pid"] != pid or owner.get("desktop") not in {"ctrgeometrydash", "default"}:
        raise RuntimeError("The fixture probe belongs to a different session")
    if not processpath(pid).samefile(game / "ctrgeometrydash.exe"):
        raise RuntimeError("The fixture probe belongs to a different executable")
    with (probe / "control.lock").open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        marker = probe / "command.txt"
        result = probe / "result.txt"
        if marker.exists():
            raise RuntimeError("A fixture command is pending")
        if command.startswith("update "):
            source = Path(command[7:]).read_bytes()
            doc = xml.fromstring(gzip.decompress(base64.urlsafe_b64decode(source + b"===")))
            dictionary = list(doc.find("dict"))
            fields = {key.text: value.text for key, value in zip(dictionary[::2], dictionary[1::2])}
            name = fields["k2"]
            if name not in {"One rope test", "Two rope test", "Swipe test", "Checkpoint test",
                            "Cardboard menus", "Cardboard font 6", "Cardboard DX font", "Cut the Rope DX", "Cut the Rope DX Test"}:
                raise ValueError("Unknown fixture name")
            encoded = fields["k4"].encode("ascii")
            gzip.decompress(base64.urlsafe_b64decode(encoded + b"==="))
            (probe / (name + ".k4")).write_bytes(encoded)
            flags = dict(zip((key.text for key in dictionary[::2]),dictionary[1::2]))
            enabled = "k129" in flags and flags["k129"].tag=="t"
            (probe / (name + ".save")).write_text("1" if enabled else "0",encoding="ascii")
            command = "update " + name
        clear_deadline = time.monotonic() + 3
        while True:
            try:
                result.unlink(missing_ok=True)
                break
            except PermissionError:
                if time.monotonic() >= clear_deadline:
                    raise
                time.sleep(0.05)
        temp = probe / "command.tmp"
        temp.write_text(command, encoding="utf-8")
        os.replace(temp, marker)
        deadline = time.monotonic() + (300 if command.startswith(("play Cardboard ","edit Cardboard ","play Cut the Rope DX","edit Cut the Rope DX")) else 20)
        while time.monotonic() < deadline:
            try:
                reply = result.read_text(encoding="utf-8", errors="replace")
            except (FileNotFoundError, PermissionError):
                time.sleep(0.05)
                continue
            if reply:
                print(reply)
                return
            time.sleep(0.05)
        raise TimeoutError("The fixture probe did not answer")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=[
        "status", "tree", "screen", "click", "play", "update", "loadsave", "pause", "trace", "left", "right", "resize",
        "mouse-down", "mouse-up", "mouse-move", "screen-down", "screen-up", "screen-move",
        "restart", "group", "fontsample", "film", "navigate", "test-clock", "replay", "replay-screen", "edit", "editor-view",
    ])
    parser.add_argument("argument", nargs="*")
    args = parser.parse_args()
    send(" ".join([args.command, *args.argument]))
