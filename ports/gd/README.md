# Geometry Dash

## Cardboard Box

from the repository root, build either level using the reviewed sprite data in `.claude/gd/textures/review/data`.

```powershell
python -m ports.gd.menus.prototype cardboard-menus.gdlvl
python -m ports.gd.menus.prototype cardboard-font6.gdlvl --font6
```

the first build uses the DX fonts. the comparison uses GD font 6 for supported captions. both use Infinite Inputs for the mouse. the level's triggers handle physics, rope cutting and menu navigation.

## isolated game

Use Python 3.11 or newer on Windows and install 7-Zip. Run these commands in this directory with the paths to your installed game and its Steam depot manifest.

```powershell
python -m pip install -r requirements.txt
python stage.py "H:\Program Files (x86)\Steam\steamapps\common\Geometry Dash" "H:\Program Files (x86)\Steam\depotcache\322171_73633010031412782.manifest" --silent
python runtime.py prepare
```

Install the [fixture probe](testing/README.md) for the 800x450 viewport and test controls. Run `python runtime.py launch` to start the game on a private Windows desktop. Its saves are in `%LOCALAPPDATA%\ctrgeometrydash`. Keep the launcher running during a test. Closing it ends its game process.

Generate a level into an existing output directory with one of these commands.

```powershell
python physics/rope.py rope.gdlvl
python physics/rope.py swipe.gdlvl --mouse
python physics/checkpoint.py checkpoint.gdlvl
```
