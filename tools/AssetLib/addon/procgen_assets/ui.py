"""Sidebar panel (View3D > N panel > ProcGen) and Add > Mesh menu entries."""

import bpy

from .ops import STATS
from .props import GENERATORS, PROP_NAME

OPEN_BY_DEFAULT = {"Shape", "Trunk", "Crown", "Foliage", "Layers", "Plant", "Fern", "Bush", "Moss", "Grass",
                   "Hanging", "Form", "Cap", "Cluster", "Material", "Bands", "Beads"}


class PROCGEN_PT_main(bpy.types.Panel):
    bl_label = "ProcGen Assets"
    bl_idname = "PROCGEN_PT_main"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "ProcGen"

    def draw(self, context):
        layout = self.layout
        sc = context.scene

        col = layout.column(align=True)
        row = col.row(align=True)
        row.prop(sc, "pg_add_rock_preset", text="")
        op = row.operator("procgen.add", text="Add Rock", icon="MESH_ICOSPHERE")
        op.kind, op.preset = "ROCK", sc.pg_add_rock_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_tree_preset", text="")
        op = row.operator("procgen.add", text="Add Tree", icon="OUTLINER_OB_FORCE_FIELD")
        op.kind, op.preset = "TREE", sc.pg_add_tree_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_cliff_preset", text="")
        op = row.operator("procgen.add", text="Add Cliff", icon="MOD_SOLIDIFY")
        op.kind, op.preset = "CLIFF", sc.pg_add_cliff_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_foliage_preset", text="")
        op = row.operator("procgen.add", text="Add Foliage", icon="OUTLINER_OB_HAIR")
        op.kind, op.preset = "FOLIAGE", sc.pg_add_foliage_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_rug_preset", text="")
        op = row.operator("procgen.add", text="Add Mat", icon="MESH_PLANE")
        op.kind, op.preset = "RUG", sc.pg_add_rug_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_mushroom_preset", text="")
        op = row.operator("procgen.add", text="Add Mushroom", icon="LIGHT_SPOT")
        op.kind, op.preset = "MUSHROOM", sc.pg_add_mushroom_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_crystal_preset", text="")
        op = row.operator("procgen.add", text="Add Crystal", icon="OUTLINER_OB_POINTCLOUD")
        op.kind, op.preset = "CRYSTAL", sc.pg_add_crystal_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_geode_preset", text="")
        op = row.operator("procgen.add", text="Add Geode", icon="SHADING_SOLID")
        op.kind, op.preset = "GEODE", sc.pg_add_geode_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_build_preset", text="")
        op = row.operator("procgen.add", text="Add Cardboard", icon="HOME")
        op.kind, op.preset = "BUILD", sc.pg_add_build_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_fx_preset", text="")
        op = row.operator("procgen.add", text="Add Effect", icon="FORCE_LENNARDJONES")
        op.kind, op.preset = "FX", sc.pg_add_fx_preset
        row = col.row(align=True)
        row.prop(sc, "pg_add_pillar_preset", text="")
        op = row.operator("procgen.add", text="Add Kith Pillar", icon="LIGHTPROBE_VOLUME")
        op.kind, op.preset = "PILLAR", sc.pg_add_pillar_preset

        obj = context.active_object
        if obj is not None and obj.type == "CURVE":
            box = layout.box()
            box.label(text="Curve selected: lay a cliff along it", icon="CURVE_DATA")
            op = box.operator("procgen.cliff_run", icon="MOD_CURVE")
            op.preset = sc.pg_add_cliff_preset
            box.label(text="Tweak height, overlap, tiers in the redo panel (F9)")
            box.separator()
            box.label(text="...or climb it with stone steps", icon="SORT_ASC")
            box.operator("procgen.stair_run", icon="MOD_ARRAY")
            box.label(text="Width, rise, markers in the redo panel (F9)")
            return

        obj = context.active_object
        if obj is None or obj.pg_kind == "NONE":
            layout.label(text="Select a generated object to edit it.", icon="INFO")
            return
        if obj.mode == "EDIT":
            layout.label(text="Leave Edit Mode to regenerate.", icon="ERROR")
            return

        gen = GENERATORS[obj.pg_kind]
        pg = getattr(obj, PROP_NAME[obj.pg_kind])

        box = layout.box()
        st = STATS.get(obj.name)
        head = box.row()
        head.label(text=obj.name, icon="MESH_DATA")
        if st:
            head.label(text="%s tris  %.0f ms" % (format(st["tris"], ","), st.get("ms", 0)))
        row = box.row(align=True)
        row.operator_menu_enum("procgen.apply_preset", "preset",
                               text=obj.pg_preset or "Preset", icon="PRESET")
        row = box.row(align=True)
        row.prop(pg, "seed")
        row.operator("procgen.new_seed", text="", icon="FILE_REFRESH")
        row = box.row(align=True)
        row.prop(sc, "pg_live", toggle=True, icon="PLAY")
        row.operator("procgen.regenerate", icon="FILE_REFRESH")

        typed = getattr(gen, "TYPED_GROUPS", {})
        chosen = getattr(pg, gen.TYPE_PARAM) if typed else None
        for group, items in gen.PARAMS:
            want = typed.get(group)
            if want is not None and chosen not in (want if isinstance(want, tuple) else (want,)):
                continue          # controls for another plant / build type
            header, body = layout.panel("PROCGEN_%s_%s" % (gen.KIND, group),
                                        default_closed=group not in OPEN_BY_DEFAULT)
            header.label(text=group)
            if body is None:
                continue
            c = body.column(align=True)
            for p in items:
                c.prop(pg, p.key)

        header, body = layout.panel("PROCGEN_batch", default_closed=False)
        header.label(text="Batch & Export")
        if body is not None:
            row = body.row(align=True)
            row.prop(sc, "pg_variant_count")
            row.prop(sc, "pg_variant_gap")
            body.operator("procgen.variants", icon="MOD_ARRAY")
            body.prop(sc, "pg_export_dir")
            body.operator("procgen.export_glb", icon="EXPORT")
            body.operator("procgen.freeze", icon="FREEZE")


def _add_menu(self, context):
    self.layout.separator()
    op = self.layout.operator("procgen.add", text="Generated Rock", icon="MESH_ICOSPHERE")
    op.kind = "ROCK"
    op = self.layout.operator("procgen.add", text="Generated Tree", icon="OUTLINER_OB_FORCE_FIELD")
    op.kind = "TREE"
    op = self.layout.operator("procgen.add", text="Generated Cliff", icon="MOD_SOLIDIFY")
    op.kind = "CLIFF"
    op = self.layout.operator("procgen.add", text="Generated Foliage", icon="OUTLINER_OB_HAIR")
    op.kind = "FOLIAGE"
    op = self.layout.operator("procgen.add", text="Generated Ground Mat", icon="MESH_PLANE")
    op.kind = "RUG"
    op = self.layout.operator("procgen.add", text="Generated Mushroom", icon="LIGHT_SPOT")
    op.kind = "MUSHROOM"
    op = self.layout.operator("procgen.add", text="Generated Crystal", icon="OUTLINER_OB_POINTCLOUD")
    op.kind = "CRYSTAL"
    op = self.layout.operator("procgen.add", text="Generated Geode", icon="SHADING_SOLID")
    op.kind = "GEODE"
    op = self.layout.operator("procgen.add", text="Generated Cardboard Build", icon="HOME")
    op.kind = "BUILD"
    op = self.layout.operator("procgen.add", text="Generated Effect", icon="FORCE_LENNARDJONES")
    op.kind = "FX"
    op = self.layout.operator("procgen.add", text="Generated Kith Pillar", icon="LIGHTPROBE_VOLUME")
    op.kind = "PILLAR"


classes = (PROCGEN_PT_main,)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.VIEW3D_MT_mesh_add.append(_add_menu)


def unregister():
    bpy.types.VIEW3D_MT_mesh_add.remove(_add_menu)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
