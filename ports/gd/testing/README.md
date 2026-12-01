# Fixture probe

Use the Windows Geode 6.0.0 SDK and the 2.2091 bindings. Build from this directory in an x64 Visual Studio developer shell with the Geode CLI on PATH.

```powershell
cmake -S . -B ..\game\probe-build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build ..\game\probe-build
Copy-Item ..\game\probe-build\local.ctrprobe.geode ..\game\geode\mods\
```

Import the generated fixture levels into the isolated profile. Launch the private runner and use these commands after its main menu appears.

```powershell
python control.py status
python control.py play "Two rope test"
python control.py trace
python control.py screen
python control.py play "Checkpoint test"
python control.py right
python control.py left
python control.py pause
```

The screenshot and sampled item counts are saved to `../game/probe`. Use `tree` to list visible nodes and `click` with a button path to activate it. In Swipe test, `mouse-down 60 230` and `mouse-up 160 230` cut the left rope. The probe sends these controlled world coordinates through Geode's mouse input event. Use `update path/to/swipe.gdlvl` followed by `play "Swipe test"` to test a regenerated fixture in the same session.

use `edit "Cardboard menus"` to open the fixture in the level editor. `editor-view x y zoom` centers the editor on a world coordinate. use `screen` to capture the editor there.
