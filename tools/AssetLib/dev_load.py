"""(Re)load the procgen_assets add-on from AssetLib/addon without installing it.

Run inside Blender (Text Editor > Run Script, or exec over the Blender MCP with
PROCGEN_ROOT set to this folder). Safe to run repeatedly.
"""

import importlib
import os
import sys

HERE = globals().get("PROCGEN_ROOT") or os.path.dirname(os.path.abspath(__file__))
ADDON_DIR = os.path.join(HERE, "addon")
for p in [p for p in sys.path if p.endswith("scratch-2026-11-30-4f601b")]:
    sys.path.remove(p)   # forget the old scratch copy
if ADDON_DIR not in sys.path:
    sys.path.insert(0, ADDON_DIR)

old = sys.modules.get("procgen_assets")
if old is not None and hasattr(old, "unregister"):
    try:
        old.unregister()
    except Exception as exc:
        print("procgen: unregister skipped:", exc)
for name in [k for k in sys.modules if k == "procgen_assets" or k.startswith("procgen_assets.")]:
    del sys.modules[name]

pkg = importlib.import_module("procgen_assets")
pkg.register()
print("procgen_assets loaded from", os.path.dirname(pkg.__file__))
