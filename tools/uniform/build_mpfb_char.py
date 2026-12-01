import bpy, os, math
from mathutils import Vector
bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")
from bl_ext.user_default.mpfb.services import HumanService, LocationService
from bl_ext.user_default.mpfb.entities.objectproperties import GeneralObjectProperties

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)

sc = bpy.context.scene
sc.MPFB_NH_add_phenotype = True
sc.MPFB_NH_phenotype_gender = "male"
sc.MPFB_NH_phenotype_height = "maxheight"
sc.MPFB_NH_phenotype_race = "asian"
sc.MPFB_NH_phenotype_influence = 1.0
sc.MPFB_NH_scale_factor = "METER"
print("create ->", bpy.ops.mpfb.create_human())

base = None
for o in bpy.data.objects:
    if GeneralObjectProperties.get_value("object_type", entity_reference=o) == "Basemesh":
        base = o
bb = [base.matrix_world @ Vector(c) for c in base.bound_box]
h0 = max(v.z for v in bb) - min(v.z for v in bb)
print("base height %.4f" % h0)

cloth = os.path.join(LocationService.get_user_data(), "clothes",
                     "toigo_male_double-breasted_suit", "toigo_male_double-breasted_suit.mhclo")
obj = HumanService.add_mhclo_asset(cloth, base, asset_type="Clothes", subdiv_levels=0,
                                   material_type="MAKESKIN", set_up_rigging=False,
                                   interpolate_weights=True, import_subrig=False, import_weights=True)
print("clothes ->", obj.name if obj else None, len(obj.data.vertices) if obj else 0)

# 缩放到 1.86 m：整体缩放并应用
k = 1.86 / h0
base.scale = (k, k, k)
bpy.context.view_layer.objects.active = base
base.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
base.select_set(False)
bb = [base.matrix_world @ Vector(c) for c in base.bound_box]
print("scaled height %.4f  (k=%.4f)" % (max(v.z for v in bb) - min(v.z for v in bb), k))

# 皮肤材质
m = bpy.data.materials.new("SKIN"); m.use_nodes = True
b = m.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.22, 0.11, 0.06, 1)
b.inputs["Roughness"].default_value = 0.62
base.data.materials.clear(); base.data.materials.append(m)

out = os.path.join(os.environ["TEMP"], "mpfb_char_186.blend")
bpy.ops.wm.save_as_mainfile(filepath=out)
print("SAVED", out)
