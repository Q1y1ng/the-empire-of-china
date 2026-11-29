# 帅官三等肩章 · 建模与出图

给「帅官三等」（元帅／中帅／准帅）肩章做 3D 模型与成图。口径来自
`docs/assets/军衔肩章(2026)·帅官三等·配色草图.png`（二维配色稿）与
《全国军事编制设定(2026)》第二编。

## 一条命令

```bash
cd tools/insignia

# 三联正投影（1920×1267，128 spp）
"E:/SteamLibrary/steamapps/common/Blender/blender.exe" -b --factory-startup \
  -P build_zhanshang.py -- --res 1920 --samples 128 --view front \
  --out "E:/AI/帝国/docs/assets"

# 元帅单板 3/4（1300×1742，128 spp）
"E:/SteamLibrary/steamapps/common/Blender/blender.exe" -b --factory-startup \
  -P build_zhanshang.py -- --res 1300 --samples 128 --view hero --only 元帅 \
  --out "$TEMP/insignia"

# 宏观查材质（62 mm 视宽，看编织与刻面）
blender -b --factory-startup -P build_zhanshang.py -- --res 900 --samples 48 --view macro
```

参数：`--res` `--samples` `--view front|hero|macro` `--only 元帅|中帅|准帅` `--out`。

## 出图之后：跟参考图对齐比（2026-11-29 起）

成图不能只靠「看一眼像不像」。用 `tools/audit/compare.py` 把参考图和正投成图对齐到同一尺度：

```bash
py -3 tools/audit/compare.py \
  --ref    tools/insignia/refs/帅官三等·真品参考.jpg \
  --render "docs/assets/军衔肩章(2026)·帅官三等·正投.png" \
  --panel 2 --board-mm 52,110 --px-per-mm 8.1702 \
  --out "$TEMP/insignia/cmp.png"
```

`--panel` 取三联里的第几块（0=准帅、1=中帅、2=元帅），`--px-per-mm` = `1920/235`。
输出并排图 + 叠合图 + 「宽高比差 / 亮部列峰 / 列峰配对差」，用法与三条对齐硬约束见
[`tools/audit/README.md`](../audit/README.md) 第十一节。

**第一次跑就抓到的问题**：参考图板 142×354（0.4011）vs 设计 52×110（0.4727），差 18%——
若宽 52 mm，则长应 129.6 mm。这条要作者裁决，别自己改尺寸。

## 渲染纪律（硬性）

**只用 GPU。** `reset_scene()` 会在 Cycles 偏好里依次尝试 OPTIX → CUDA → HIP → METAL →
ONEAPI，找到 GPU 设备就启用并把 CPU 设备关掉；一个都找不到时**直接抛错**，不回落 CPU。
`render()` 在 `bpy.ops.render.render()` 之前再核一次 `cycles.device == "GPU"` 且确有启用中的
非 CPU 设备，否则报「渲染没有走 GPU」。日志里应出现：

```
[gpu] compute=OPTIX devices=NVIDIA GeForce RTX 3060 Laptop GPU(GPU), ...(cpu)
[render] GPU=NVIDIA GeForce RTX 3060 Laptop GPU (OPTIX) -> .../front.png
```

本机实测：1920×1267 / 128 spp 单张 **6 s**（CPU 同参数约 28 s，慢 4–5 倍）。

## 模型口径（mm）

| 件 | 尺寸 | 做法 |
| --- | --- | --- |
| 板 | 52 × 110 × 3，圆角 R6，山形头 apex 9／顶宽 14 | 圆角轮廓挤出 + 0.35 倒角 |
| 底板编织 | 人字织，列宽 2.2 mm、纬 0.62 mm | `weave_nmap()` 用 numpy 算 1024×2176 切空间法线图，`field_panel()` 按轮廓逐行铺网格＋平面 UV |
| 滚条 | 黑缎，r 0.62／股 0.40，节距 3.4 | 三股搓绳几何（`rope()` 绕路径螺旋） |
| 三竖杠 | 距中轴 ±11.1；中杠宽 5.35、两侧 3.35；长 100 | `braid_bar()`：0.19 mm 网格挤出的人字织带（脊/圆珠压边/中脊），顶齐切（沿斜边 0.346·\|x\| 收头）、底收圆 |
| 帅星 | R 18.0，起尖 1.6，立边 0.45 | 压铸式：立边环 + 10 个三角刻面 + 背盖，Bevel 0.16，平直着色 |
| 月桂 | 环 R 19.4，叶 3.7 × 2.35，内外两排 ±1.85，枝尖 ±55° | `_branch()` ×2：每枝从**自己的枝尖**绕到底，叶尖一律朝梢；枝底转直杆穿过中线，两枝在正下方交叉成 X |

层序（离板面，mm，负值朝外）：杠 -0.56 / 叶 -1.10（正面 -1.65）/ 帅星立边 -1.78。
`--diagnose` 会跑 `BVHTree.overlap` 验 星×杠、星×穗、星×叶、穗×杠、叶×杠、叶×穗、杠×杠
七对是否零相交。

配色：金 `(0.83, 0.575, 0.15)`、银 `(0.70, 0.735, 0.775)`、缎地 `(0.004, 0.004, 0.005)`。

## 材质

- 金/银：金属 1.0、粗糙 0.22–0.26、各向异性 0.85–0.9；**纵向丝股**用 Wave（BANDS/X，
  scale 1300）驱 Bump，读作盘金绣的丝线股。
- 编织区（`mat_satin(wmap=...)`）：人字织法线贴图接管 Normal，省掉实体网格；
  板边那条窄边仍走纯缎地。
- 缎地：黑缎 + sheen 0.22 + `Specular IOR Level` 0.14，压到近黑才读得出织纹。
- 帅星：粗糙 0.20、更亮的金，纹理降到 0.28 强度，让刻面和立边自己吃光。

## 已知欠账

- 麦穗在 3/4 视角下仍偏「刺环」，粒形与穗尖的收头还要再调（正投影视角可接受）。
- 帅星刻面在侧光下暗面偏死，需要补一块反光板或抬 fill。
- 板头形状：现为圆角矩形，参考图里的「山形头」尚未做。
