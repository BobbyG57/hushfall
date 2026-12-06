"""Blender property groups, built from each generator's PARAMS list."""

import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty, FloatVectorProperty,
                       IntProperty, PointerProperty, StringProperty)

from . import cliff, crystal, foliage, fx, geode, mushroom, pillar, rock, rug, structure, tree
from .core import Params, defaults, to_rgb

GENERATORS = {rock.KIND: rock, tree.KIND: tree, cliff.KIND: cliff, foliage.KIND: foliage, rug.KIND: rug,
              mushroom.KIND: mushroom, crystal.KIND: crystal, geode.KIND: geode, structure.KIND: structure, fx.KIND: fx, pillar.KIND: pillar}
PROP_NAME = {rock.KIND: "pg_rock", tree.KIND: "pg_tree", cliff.KIND: "pg_cliff", foliage.KIND: "pg_foliage", rug.KIND: "pg_rug",
             mushroom.KIND: "pg_mushroom", crystal.KIND: "pg_crystal", geode.KIND: "pg_geode",
             structure.KIND: "pg_build", fx.KIND: "pg_fx", pillar.KIND: "pg_pillar"}

_suspend = [0]


class suspended:
    """Silence live updates while setting many properties at once."""

    def __enter__(self):
        _suspend[0] += 1

    def __exit__(self, *_):
        _suspend[0] -= 1


def _on_change(self, context):
    if _suspend[0]:
        return
    obj = self.id_data
    if not isinstance(obj, bpy.types.Object) or obj.pg_kind != self.KIND:
        return
    scene = getattr(context, "scene", None) or bpy.context.scene
    if scene is not None and not scene.pg_live:
        return
    from .ops import regenerate
    regenerate(obj)


def _make_prop(p):
    kw = dict(name=p.label, description=p.desc, update=_on_change)
    if p.kind == "INT":
        return IntProperty(default=int(p.default), min=int(p.min), max=int(p.max), **kw)
    if p.kind == "FLOAT":
        return FloatProperty(default=float(p.default), min=float(p.min), max=float(p.max),
                             precision=3, step=1, **kw)
    if p.kind == "BOOL":
        return BoolProperty(default=bool(p.default), **kw)
    if p.kind == "COLOR":
        return FloatVectorProperty(default=tuple(float(c) for c in to_rgb(p.default)),
                                   subtype="COLOR_GAMMA", size=3, min=0.0, max=1.0, **kw)
    if p.kind == "ENUM":
        return EnumProperty(items=list(p.items), default=p.default, **kw)
    raise ValueError(p.kind)


def _build_group(gen):
    ann = {"seed": IntProperty(name="Seed", default=1, min=0, description="Same seed, same asset",
                               update=_on_change)}
    for _group, items in gen.PARAMS:
        for p in items:
            ann[p.key] = _make_prop(p)
    name = "PG_%sParams" % gen.KIND.title()
    return type(name, (bpy.types.PropertyGroup,), {"__annotations__": ann, "KIND": gen.KIND})


RockParams = _build_group(rock)
TreeParams = _build_group(tree)
CliffParams = _build_group(cliff)
FoliageParams = _build_group(foliage)
RugParams = _build_group(rug)
MushroomParams = _build_group(mushroom)
CrystalParams = _build_group(crystal)
GeodeParams = _build_group(geode)
BuildParams = _build_group(structure)
FxParams = _build_group(fx)
PillarParams = _build_group(pillar)


def param_keys(gen):
    return ["seed"] + [p.key for _g, items in gen.PARAMS for p in items]


def read_params(pg, gen):
    vals = {}
    for _g, items in gen.PARAMS:
        for p in items:
            v = getattr(pg, p.key)
            vals[p.key] = tuple(v) if p.kind == "COLOR" else v
    vals["seed"] = pg.seed
    return Params(**vals)


def write_values(pg, gen, values):
    kinds = {p.key: p.kind for _g, items in gen.PARAMS for p in items}
    for k, v in values.items():
        if k == "seed":
            pg.seed = int(v)
        elif k in kinds:
            if kinds[k] == "COLOR":
                v = tuple(float(c) for c in to_rgb(v))
            setattr(pg, k, v)


def apply_preset(pg, gen, preset_name):
    vals = defaults(gen.PARAMS)
    vals.pop("seed")
    vals.update(gen.PRESETS.get(preset_name, {}))
    with suspended():
        write_values(pg, gen, vals)


def copy_params(src, dst, gen):
    with suspended():
        for k in param_keys(gen):
            setattr(dst, k, getattr(src, k))


def _preset_enum(gen):
    return [(name, name, "") for name in gen.PRESETS]


classes = (RockParams, TreeParams, CliffParams, FoliageParams, RugParams, MushroomParams, CrystalParams,
           GeodeParams, BuildParams, FxParams, PillarParams)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    O, S = bpy.types.Object, bpy.types.Scene
    O.pg_kind = EnumProperty(name="Generator", items=[("NONE", "None", ""), (rock.KIND, "Rock", ""),
                                                      (tree.KIND, "Tree", ""), (cliff.KIND, "Cliff", ""),
                                                      (foliage.KIND, "Foliage", ""), (rug.KIND, "Ground Mat", ""),
                                                      (mushroom.KIND, "Mushroom", ""), (crystal.KIND, "Crystal", ""),
                                                      (geode.KIND, "Geode", ""), (structure.KIND, "Cardboard", ""),
                                                      (fx.KIND, "Effect", ""), (pillar.KIND, "Kith Pillar", "")],
                            default="NONE")
    O.pg_rock = PointerProperty(type=RockParams)
    O.pg_tree = PointerProperty(type=TreeParams)
    O.pg_cliff = PointerProperty(type=CliffParams)
    O.pg_foliage = PointerProperty(type=FoliageParams)
    O.pg_rug = PointerProperty(type=RugParams)
    O.pg_mushroom = PointerProperty(type=MushroomParams)
    O.pg_crystal = PointerProperty(type=CrystalParams)
    O.pg_geode = PointerProperty(type=GeodeParams)
    O.pg_build = PointerProperty(type=BuildParams)
    O.pg_fx = PointerProperty(type=FxParams)
    O.pg_pillar = PointerProperty(type=PillarParams)
    O.pg_preset = StringProperty(name="Preset")
    S.pg_live = BoolProperty(name="Live Update", default=True,
                             description="Regenerate while you drag sliders")
    S.pg_add_rock_preset = EnumProperty(name="Rock Preset", items=_preset_enum(rock))
    S.pg_add_tree_preset = EnumProperty(name="Tree Preset", items=_preset_enum(tree))
    S.pg_add_cliff_preset = EnumProperty(name="Cliff Preset", items=_preset_enum(cliff))
    S.pg_add_foliage_preset = EnumProperty(name="Foliage Preset", items=_preset_enum(foliage))
    S.pg_add_rug_preset = EnumProperty(name="Mat Preset", items=_preset_enum(rug))
    S.pg_add_mushroom_preset = EnumProperty(name="Mushroom Preset", items=_preset_enum(mushroom))
    S.pg_add_crystal_preset = EnumProperty(name="Crystal Preset", items=_preset_enum(crystal))
    S.pg_add_geode_preset = EnumProperty(name="Geode Preset", items=_preset_enum(geode))
    S.pg_add_build_preset = EnumProperty(name="Cardboard Preset", items=_preset_enum(structure))
    S.pg_add_fx_preset = EnumProperty(name="Effect Preset", items=_preset_enum(fx))
    S.pg_add_pillar_preset = EnumProperty(name="Pillar Preset", items=_preset_enum(pillar))
    S.pg_variant_count = IntProperty(name="Variants", default=6, min=1, max=200)
    S.pg_variant_gap = FloatProperty(name="Gap", default=0.5, min=0.0, max=50.0,
                                     description="Space between variants (m)")
    S.pg_export_dir = StringProperty(name="Folder", default="//procgen_exports/", subtype="DIR_PATH")


def unregister():
    O, S = bpy.types.Object, bpy.types.Scene
    for attr in ("pg_kind", "pg_rock", "pg_tree", "pg_cliff", "pg_foliage", "pg_rug", "pg_mushroom", "pg_crystal", "pg_geode", "pg_build", "pg_fx", "pg_pillar", "pg_preset"):
        if hasattr(O, attr):
            delattr(O, attr)
    for attr in ("pg_live", "pg_add_rock_preset", "pg_add_tree_preset", "pg_add_cliff_preset", "pg_add_foliage_preset", "pg_add_rug_preset",
                 "pg_add_mushroom_preset", "pg_add_crystal_preset", "pg_add_geode_preset", "pg_add_build_preset", "pg_add_fx_preset", "pg_add_pillar_preset",
                 "pg_variant_count",
                 "pg_variant_gap", "pg_export_dir"):
        if hasattr(S, attr):
            delattr(S, attr)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
