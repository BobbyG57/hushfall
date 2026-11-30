"""ProcGen Assets: seeded rock and ancient-tree generators for game assets.

Install: zip this folder and use Preferences > Get Extensions > Install from Disk,
or load it for development with dev_load.py.
"""

bl_info = {
    "name": "ProcGen Assets",
    "author": "ProcGen Assets",
    "version": (0, 1, 0),
    "blender": (4, 2, 0),
    "location": "View3D > Sidebar > ProcGen, and Add > Mesh",
    "description": "Seeded rock and ancient tree generators for game assets",
    "category": "Add Mesh",
}

from . import props, ops, ui  # noqa: E402

_modules = (props, ops, ui)


def register():
    for m in _modules:
        m.register()


def unregister():
    for m in reversed(_modules):
        m.unregister()
