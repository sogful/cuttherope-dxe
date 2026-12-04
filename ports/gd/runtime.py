import argparse
import hashlib
import os
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path

game = Path(__file__).resolve().parent / "game"
cache = game.parents[2] / ".claude" / "gd"
executable = game / "ctrgeometrydash.exe"
offline = game / "steam_api64.dll"
binaryhash = "4eee06d5c2e2213b4ba2b1f6233dd426bbdd0e9b29d7c375e499516b6f8f69d5"
offlinehash = "70d9826a402d3a78b0c07e9f7ea7c6832468a1113013f31ea570fccaa5445ea9"
geode = "https://github.com/geode-sdk/geode/releases/download/v6.0.0/"
emulator = "https://github.com/Detanup01/gbe_fork/releases/download/release-2026_09_27/"

#//////////////////////////////////////////////////////////////////////#


def verify(path, expected):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError(f"Unexpected file contents in {path}")


def archive(name, url, expected):
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / name
    if not path.exists():
        partial = path.with_suffix(".download")
        urllib.request.urlretrieve(url, partial)
        verify(partial, expected)
        partial.replace(path)
    verify(path, expected)
    return path


def prepare():
    loader = archive("geode-win.zip", geode + "geode-v6.0.0-win.zip",
                     "7efe0db0e53e4c2cee1f78d4f0268de7d220992780566140491f473e35b5a8a6")
    resources = archive("geode-resources.zip", geode + "resources.zip",
                        "e0e43204e9782d8c045ae744df436ebd7c5e91e8703a692bed30af8baaff25c0")
    adapter = archive("offline.7z", emulator + "emu-win-release-vs22.7z",
                      "300186c34f49a9ea75b33ce2af299267cc1dad0225cf45e81a229578d4e11c85")
    sevenzip = shutil.which("7z") or Path(os.environ["ProgramFiles"]) / "7-Zip/7z.exe"
    member = "release/regular/x64/steam_api64.dll"
    subprocess.run([sevenzip, "x", adapter, f"-o{cache / 'offline'}", member, "-y"], check=True)
    library = cache / "offline" / member
    verify(library, offlinehash)
    shutil.copyfile(library, offline)
    with zipfile.ZipFile(loader) as bundle:
        for name in ("Geode.dll", "GeodeUpdater.exe", "XInput1_4.dll"):
            bundle.extract(name, game)
    with zipfile.ZipFile(resources) as bundle:
        bundle.extractall(game / "geode/resources/geode.loader")
    settings = game / "steam_settings"
    settings.mkdir(exist_ok=True)
    (settings / "steam_appid.txt").write_text("322170\n", encoding="ascii")
    (settings / "configs.main.ini").write_text(
        "[main::connectivity]\ndisable_networking=1\noffline=1\n", encoding="ascii")
    (settings / "configs.user.ini").write_text(
        "[user::saves]\nlocal_save_path=./offline\n[user::general]\naccount_name=Player\n",
        encoding="ascii")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "launch"))
    parser.add_argument("--interactive", action="store_true", help="open the isolated game on the current desktop")
    parser.add_argument("--audio", action="store_true", help="enable audio for an interactive playtest")
    args = parser.parse_args()
    if args.audio and (args.action != "launch" or not args.interactive):
        parser.error("--audio requires an interactive launch")
    verify(executable, binaryhash)
    if args.action == "prepare":
        prepare()
    else:
        from background import run
        run(args.interactive, args.audio)
