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

## DX pointer replays

a room tape records pointer events at 60 Hz in a 2560 by 1440 playfield, with the origin at the top left. each event contains a frame, action, x and y. use 1 for press, -1 for motion and 0 for release. use the clock rate of the level build. the 60 Hz port consumes the original DX frame numbers through its gameplay frame counter. for older 30 Hz builds, use `--hz 30` to schedule odd frames on the next tick.

set `"coordinate_format": "float"` in a route to replay fractional screen coordinates. record hover as motion with action -1, including moves before a press. add `"dispatch": "cocos"` to exercise the Windows touch path that follows a propagated mouse button event in the private probe.

open the matching box's grid in the isolated game with swipe controls enabled. use the item map from the same level build. arm the probe and select the room.

```powershell
python ports/gd/testing/replay.py route.json names.json --hz 60 --arm
```

the fixture writes delivered events and gameplay samples to `game/probe/replay.txt`. the six sample columns after the tick give collected stars, candy x and y in sixteenths of a GD unit, rope 0 state, loss and win. the final row also includes the scene, room and clock. each time row reports the corresponding native level time. a missed input tick invalidates the comparison.

use `test-clock 4` in the isolated fixture to advance four native scheduler steps of 1/120 second per render. this gives the installed input mod a regular opportunity to sample the mouse between gameplay frames. use `test-clock 0` for ordinary real-time capture. `navigate scene group` invokes a menu action in its specified scene, so separate room tapes can run in one session.
