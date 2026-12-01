# Geometry Dash

## Cardboard Box

from the repository root, build either level using the reviewed sprite data in `.claude/gd/textures/review/data`.

```powershell
python -m ports.gd.menus.prototype cardboard-box.gdlvl
python -m ports.gd.menus.prototype cardboard-dx-font.gdlvl --dx-font
```

the main build uses Geometry Dash font 6 (GoodDog Old) for white captions. accented Latin letters use the same font with separate marks. dark captions use editable shapes traced from the same font's ink. the generator reads `gjFont05.fnt`, `gjFont05-uhd.fnt` and `gjFont05-uhd.png` from the isolated game's Resources folder. captions in scripts such as Cyrillic and Japanese use the shipped DX fonts. the comparison uses the outlined DX fonts throughout.

both builds read the 25 Cardboard Box rooms from `content/maps/1_*.xml`. Infinite Inputs supplies the mouse position and button events. the level's triggers move the candy, attach and cut ropes, collect stars, float bubbles and check spikes and Om Nom. drag across a rope to cut it, or select click-to-cut in options. click a floating candy to pop its bubble.

room ratings, best scores and menu settings use Geometry Dash's platformer save. exit through the GD pause menu. the next time you open the level, choose Load Save to continue. use Reset in the Cut the Rope options to clear room records.

in the level editor, open View and turn off Hide Invisible to read the direction signs at the player start and above the stage. follow the signs to the trigger index. it lists each category's editor layer and horizontal position. select All to see every category.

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
