from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


root = Path(__file__).resolve().parents[3]
source = root/"ports/gd/allium/trace.py"
if not source.is_file():
    source = root/".claude/gd/mods/allium/trace.py"
spec = spec_from_file_location("gd_allium_trace",source)
module = module_from_spec(spec)
spec.loader.exec_module(module)
objects = module.objects
outline = module.outline
