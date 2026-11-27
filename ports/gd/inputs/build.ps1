param(
    [Parameter(Mandatory)] [string]$build,
    [string]$cmake = "cmake",
    [string]$cli = "geode",
    [int]$jobs = 2
)

$ErrorActionPreference = "Stop"
#//////////////////////////////////////////////////////////////////////#

function run([string]$command, [string[]]$arguments) {
    & $command @arguments
    if ($LASTEXITCODE) { throw "$command exited with $LASTEXITCODE" }
}

#//////////////////////////////////////////////////////////////////////#

$source = Join-Path $PSScriptRoot "source"
$geodecli = (Get-Command $cli -ErrorAction Stop).Source
run $cmake @("-S", $source, "-B", $build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release", "-DCMAKE_C_COMPILER=clang-cl", "-DCMAKE_CXX_COMPILER=clang-cl", "-DFMT_MODULE=OFF", "-DCMAKE_CXX_SCAN_FOR_MODULES=OFF", "-DGEODE_DONT_USE_CCACHE=ON", "-DGEODE_DONT_INSTALL_MODS=ON", "-DGEODE_CLI=$geodecli")
run $cmake @("--build", $build, "--parallel", $jobs.ToString())
