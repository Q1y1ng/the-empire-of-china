# -*- coding: utf-8 -*-
"""建 1.86 m 男、绑 MPFB 标准骨架、穿双排扣西装并把手臂放下来。

    blender -b --factory-startup -P tools/uniform/build_mpfb_char.py

产物：`$TEMP/mpfb_char_186.blend`（供 `build_mpfb_coat.py` 继续加工）。

先绑骨架再穿衣是关键：衣服带 `set_up_rigging=True` 才有权重，摆姿势时袖子才跟得上。
贴图用 MPFB 自带 mhmat；肤色自建（skins 资产包未装）。
"""
from __future__ import annotations

import bpy
import math
import os

from mathutils import Matrix, Vector

bpy.ops.preferences.addon_enable(module="bl_ext.user_default.mpfb")
from bl_ext.user_default.mpfb.services import HumanService, LocationService, TargetService  # noqa: E402
from bl_ext.user_default.mpfb.entities.objectproperties import GeneralObjectProperties  # noqa: E402

TARGET_HEIGHT = 1.860
import sys as _sys
_argv = _sys.argv[_sys.argv.index("--") + 1:] if "--" in _sys.argv else []
_opts = {}
for _i in range(0, len(_argv) - 1, 2):
    _opts[_argv[_i].lstrip("-")] = _argv[_i + 1]
ARM_DROP_DEG = float(_opts.get("arm", 30.0))
ARM2_DEG = float(_opts.get("arm2", 12.0))   # 前臂再收的量
LEG_IN_DEG = float(_opts.get("leg", 7.0))
HEAD_SCALE = float(_opts.get("headscale", 1.00))
NECK_SCALE = float(_opts.get("neckscale", 1.00))
TARGETS = [s for s in _opts.get("targets", "").split(",") if "=" in s]
SKIN = _opts.get("skin", "young_asian_male")     # skins/ 资产名；空串=退回自建单色皮肤
HAIR = _opts.get("hair", "short01")
BROWS = _opts.get("brows", "eyebrow004")         # 004 最直、最厚：像军人
LASHES = _opts.get("lashes", "eyelashes01")
DETAIL = int(_opts.get("detail", 1))             # 0 = 旧行为（无五官、单色皮、单色料）
MATTYPE = "MAKESKIN"   # 合法值只有 MAKESKIN / GAMEENGINE / PROCEDURAL_EYES；别的值会「不建材质」→ 渲染成白色
HEAD_LIFT = float(_opts.get("headlift", 0.0))   # 平移头骨（不是缩放，不会沿层级传播）   # 拉长颈骨 → 抬高头、下移肩线的相对位置       # 双腿内收，把站姿从 A 字形并到参考照的窄站姿      # 从 A-pose 摆到垂臂（只转上臂一节；两节同转会抱到身前）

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
# MPFB 自带 targets（在扩展的 data/targets 里，不需要另装）：建人后、绑骨前施加
for item in TARGETS:
    tname, tval = item.split("=")
    try:
        TargetService.set_target_value(base, tname.strip(), float(tval))
        print("TARGET %s=%.2f" % (tname, float(tval)))
    except Exception as e:
        print("TARGET FAIL", tname, e)
if TARGETS:
    bpy.context.view_layer.update()

bb = [base.matrix_world @ Vector(c) for c in base.bound_box]
h0 = max(v.z for v in bb) - min(v.z for v in bb)
k = TARGET_HEIGHT / h0
base.scale = (k, k, k)
bpy.context.view_layer.objects.active = base
base.select_set(True)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
base.select_set(False)
bb = [base.matrix_world @ Vector(c) for c in base.bound_box]
print("height %.4f (k=%.4f)" % (max(v.z for v in bb) - min(v.z for v in bb), k))

# ---------------------------------------------------------------- 骨架
bpy.context.view_layer.objects.active = base
res = bpy.ops.mpfb.add_standard_rig()
print("rig ->", res)
rig = [o for o in bpy.data.objects if o.type == "ARMATURE"]
print("armatures:", [o.name for o in rig])
rig = rig[0] if rig else None

# ---------------------------------------------------------------- 穿衣（带权重）
cloth = os.path.join(LocationService.get_user_data(), "clothes",
                     "toigo_male_double-breasted_suit", "toigo_male_double-breasted_suit.mhclo")
obj = HumanService.add_mhclo_asset(cloth, base, asset_type="Clothes", subdiv_levels=0,
                                   material_type=MATTYPE,
                                   set_up_rigging=(rig is not None),
                                   interpolate_weights=True, import_subrig=False, import_weights=True)
print("clothes ->", obj.name if obj else None, len(obj.data.vertices) if obj else 0)
print("clothes 顶点组数:", len(obj.vertex_groups) if obj else 0)

# ---------------------------------------------------------------- 五官与毛发（MPFB 自带，CC0）
# 之前头是光头裸脸：没有眼球、眉毛、睫毛、头发，所以渲染出来是「人体模型」而不是人。
# 这些资产都是 mhclo，和衣服同一套装配流程，绑定后跟头骨走。
UD = LocationService.get_user_data()
print("USERDATA", UD)


def add_part(sub, name, asset_type):
    p = os.path.join(UD, sub, name, name + ".mhclo")
    if not os.path.exists(p):
        print("PART MISSING", p)
        return None
    o = HumanService.add_mhclo_asset(p, base, asset_type=asset_type, subdiv_levels=0,
                                     material_type=MATTYPE,
                                     set_up_rigging=(rig is not None),
                                     interpolate_weights=True, import_subrig=False,
                                     import_weights=True)
    print("PART %-9s %-12s %s  v=%s" % (asset_type, name, o.name if o else None,
                                        len(o.data.vertices) if o else 0))
    return o


if DETAIL:
    add_part("eyes", "high-poly", "Eyes")       # 眼球（自带虹膜材质，默认棕）
    add_part("teeth", "teeth_base", "Teeth")
    add_part("eyebrows", BROWS, "Eyebrows")
    add_part("eyelashes", LASHES, "Eyelashes")
    add_part("hair", HAIR, "Hair")
    # 皮鞋：资产自带 normal map 的黑牛津，比自建 loft 强得多（旧 loft 读成一坨）
    add_part("clothes", _opts.get("shoes", "shoes04"), "Clothes")


# ---------------------------------------------------------------- 垂臂
if rig:
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    for side, sign in (("L", 1.0), ("R", -1.0)):   # +X 侧为 .L；绕 Y 正向把 +X 压向 −Z
        for bname, deg in (("upperarm01." + side, ARM_DROP_DEG), ("lowerarm01." + side, ARM2_DEG)):
            pb = rig.pose.bones.get(bname)
            if not pb:
                print("缺少骨骼", bname)
                continue
            piv = pb.matrix.translation.copy()
            R = Matrix.Rotation(math.radians(deg * sign), 4, "Y")
            pb.matrix = Matrix.Translation(piv) @ R @ Matrix.Translation(-piv) @ pb.matrix
            bpy.context.view_layer.update()
    for side, sign in (("L", 1.0), ("R", -1.0)):
        pb = rig.pose.bones.get("upperleg01." + side)
        if pb:
            piv = pb.matrix.translation.copy()
            R = Matrix.Rotation(math.radians(LEG_IN_DEG * sign), 4, "Y")
            pb.matrix = Matrix.Translation(piv) @ R @ Matrix.Translation(-piv) @ pb.matrix
            bpy.context.view_layer.update()
    if abs(NECK_SCALE - 1.0) > 1e-6:
        for bn in ("neck01", "neck02"):
            nb = rig.pose.bones.get(bn)
            if nb:
                nb.scale = (1.0, NECK_SCALE, 1.0)   # 骨骼局部 Y 轴＝骨长方向
        bpy.context.view_layer.update()
        print("neck scaled x%.3f" % NECK_SCALE)
    if abs(HEAD_LIFT) > 1e-9:
        hb = rig.pose.bones.get("head")
        if hb:
            hb.matrix = Matrix.Translation((0.0, 0.0, HEAD_LIFT)) @ hb.matrix
            bpy.context.view_layer.update()
            print("head lifted %.3f m" % HEAD_LIFT)
    if abs(HEAD_SCALE - 1.0) > 1e-6:
        hb = rig.pose.bones.get("head")
        if hb:
            # 头身比：本项目 7.9 头身、参考照约 7.2。缩放头骨（绕颈根），让 f=0.85 落在脖颈而不是肩上。
            hb.scale = (HEAD_SCALE, HEAD_SCALE, HEAD_SCALE)
            bpy.context.view_layer.update()
            print("head scaled x%.3f" % HEAD_SCALE)
    bpy.ops.object.mode_set(mode="OBJECT")
    print("pose applied")

# ---------------------------------------------------------------- 皮肤
if SKIN:
    sk = os.path.join(UD, "skins", SKIN, SKIN + ".mhmat")
    if os.path.exists(sk):
        # ENHANCED_SSS：真皮带 subsurface + 整张 diffuse（脸部有眼窝阴影、唇色、胡须过渡）
        HumanService.set_character_skin(sk, base, skin_type="ENHANCED_SSS")
        print("SKIN", SKIN)
    else:
        print("SKIN MISSING", sk)
        SKIN = ""
if not SKIN:
    m = bpy.data.materials.new("SKIN")
    m.use_nodes = True
    pb = [n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
    pb.inputs["Base Color"].default_value = (0.22, 0.11, 0.06, 1)
    pb.inputs["Roughness"].default_value = 0.62
    base.data.materials.clear()
    base.data.materials.append(m)

# ---------------------------------------------------------------- 白手套
# 礼服配白手套；MPFB 没有手套资产，这里按骨骼权重组把「手」那一圈面换到第二个材质槽。
# 只改材质不改网格：手型保留，颜色/粗糙度换成棉白。
GLOVES = int(_opts.get("gloves", 1))
if GLOVES:
    KEYS = ("hand", "finger", "thumb", "metacarp", "palm", "lowerarm")
    hg = set(g.index for g in base.vertex_groups
             if any(k in g.name.lower() for k in KEYS))
    idx = set()
    for v in base.data.vertices:
        for ge in v.groups:
            if ge.group in hg and ge.weight > 0.5:
                idx.add(v.index)
                break
    if not hg or not idx:
        print("GLOVES 没找到手部权重组/顶点", len(hg), len(idx))
    else:
        gm = bpy.data.materials.new("GLOVE_WHITE")
        gm.use_nodes = True
        gp = [n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED"][0]
        gp.inputs["Base Color"].default_value = (0.60, 0.585, 0.560, 1.0)
        gp.inputs["Roughness"].default_value = 0.52
        gp.inputs["Sheen Weight"].default_value = 0.18
        base.data.materials.append(gm)
        slot = len(base.data.materials) - 1
        nf = 0
        for p in base.data.polygons:
            if all(vi in idx for vi in p.vertices):
                p.material_index = slot
                nf += 1
        print("GLOVES faces=%d verts=%d groups=%d" % (nf, len(idx), len(hg)))

# 剖面自检：评估后的世界坐标宽度（用于对标参考照的分位宽度）
dg = bpy.context.evaluated_depsgraph_get()
_ev = base.evaluated_get(dg)
_m = _ev.to_mesh()
_W = [base.matrix_world @ v.co for v in _m.vertices]
_ev.to_mesh_clear()
_ztop = max(v.z for v in _W)
print("PROFILE arm=%.1f arm2=%.1f leg=%.1f  ztop=%.3f" % (ARM_DROP_DEG, ARM2_DEG, LEG_IN_DEG, _ztop))
for _f in (0.10, 0.25, 0.40, 0.55, 0.70, 0.85):
    _z = _f * _ztop
    _sel = [v for v in _W if abs(v.z - _z) < 0.006]
    if _sel:
        print("  f=%.2f  width=%.3f" % (_f, (max(v.x for v in _sel) - min(v.x for v in _sel)) / _ztop))
for _sx, _lbl in ((1, "+X"), (-1, "-X")):
    _sel = [v for v in _W if v.z < 0.12 and v.x * _sx > 0]
    if _sel:
        print("  脚 %s 中心 x=%.3f" % (_lbl, (min(v.x for v in _sel) + max(v.x for v in _sel)) / 2))

out = os.path.join(os.environ["TEMP"], "mpfb_char_186.blend")
bpy.ops.wm.save_as_mainfile(filepath=out)
print("SAVED", out)
