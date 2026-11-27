import argparse
import os
from pathlib import Path
import subprocess


#//////////////////////////////////////////////////////////////////////#


def main():
    parser = argparse.ArgumentParser(description="Build the Windows editor and IME mods in an x64 developer shell.")
    parser.add_argument("--sdk", type=Path, default=os.environ.get("GEODE_SDK"), help="Geode 6.0.0 SDK directory")
    parser.add_argument("--cli", type=Path, required=True, help="Geode CLI executable")
    parser.add_argument("--cmake", default="cmake", help="CMake executable")
    parser.add_argument("--jobs", type=int, default=2)
    here = Path(__file__).resolve().parent
    parser.add_argument("--work", type=Path, default=here.parents[2] / ".claude/gd/allium/native")
    args = parser.parse_args()
    if not args.sdk or not (args.sdk / "VERSION").is_file() or (args.sdk / "VERSION").read_text().strip() != "6.0.0":
        parser.error("Choose a Geode 6.0.0 SDK directory.")
    if args.jobs < 1 or not args.cli.is_file():
        parser.error("Choose a Geode CLI executable and a positive job count.")
    work = args.work.resolve()
    ime = here / "ime"
    source = here / "source"
    build = work / "build"
    env = dict(os.environ, GEODE_SDK=str(args.sdk.resolve()))
    subprocess.run([args.cmake, "-S", ime, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
                    "-DCMAKE_C_COMPILER=clang-cl", "-DCMAKE_CXX_COMPILER=clang-cl", "-DFMT_MODULE=OFF",
                    "-DCMAKE_CXX_SCAN_FOR_MODULES=OFF", "-DGEODE_DONT_USE_CCACHE=ON", "-DGEODE_DISABLE_PRECOMPILED_HEADERS=ON", "-DGEODE_DONT_INSTALL_MODS=ON",
                    f"-DGEODE_CLI={args.cli.resolve().as_posix()}", f"-Dallium_source={source.as_posix()}"],
                   env=env, check=True)
    subprocess.run([args.cmake, "--build", build, "--parallel", str(args.jobs), "--target",
                    "IMEInput_PACKAGE", "Allium_PACKAGE"], env=env, check=True)
    print(build / "alk.ime-input.geode")
    print(build / "allium/alk.allium.geode")


if __name__ == "__main__":
    main()
