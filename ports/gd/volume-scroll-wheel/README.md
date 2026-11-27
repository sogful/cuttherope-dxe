# Quick Volume Controls

Quickly change your volume level by holding Alt and using your scroll wheel! Use Shift to change SFX volume & Control for more precise control.

## windows build

use the Geode 6.0.0 sdk, Geode CLI 4.0.1 or newer, and an x64 Visual Studio developer shell with clang-cl and Ninja. set `GEODE_SDK` to the sdk path.

```powershell
cmake -S . -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=clang-cl -DCMAKE_C_COMPILER=clang-cl
cmake --build build
```

copy `build/hjfod.quick-volume-controls.geode` into the `geode/mods` folder of Geometry Dash 2.2091.
