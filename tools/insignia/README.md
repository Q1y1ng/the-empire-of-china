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
| 板 | 52 × 110 × 3，圆角 R6 | 圆角矩形挤出 + 0.35 倒角 |
| 滚条 | 半径 0.50／股 0.38，节距 4.4 | **三股搓绳几何**（`rope()` 绕路径螺旋） |
| 三竖杠 | 距中轴 ±8.45，宽约 2.8 | 同搓绳，节距 3.8 |
| 帅星 | R 18.0，起尖 3.0 | 中心起尖的 10 个三角刻面 + 背面平盖，平直着色 |
| 麦穗 | 环 R 21.4，带半宽 1.55 | 椭圆截面实体带（外缘按粒数起齿）+ 压扁麦粒浮雕 + 穗尖芒 |

配色：金 `(0.83, 0.575, 0.15)`、银 `(0.70, 0.735, 0.775)`、缎地 `(0.004, 0.004, 0.005)`。

## 材质

- 金/银：金属 1.0、粗糙 0.22–0.26、各向异性 0.85–0.9；**纵向丝股**用 Wave（BANDS/X，
  scale 1300）驱 Bump，读作盘金绣的丝线股。
- 缎地：黑缎 + 双层编织（45° twill 850 + 细经纬 2600）＋ sheen，压 `Specular IOR Level`
  到 0.22 才黑得下去。
- 帅星：粗糙 0.13、更亮的金，纹理降到 0.10，让刻面自己吃光。

## 已知欠账

- 麦穗在 3/4 视角下仍偏「刺环」，粒形与穗尖的收头还要再调（正投影视角可接受）。
- 帅星刻面在侧光下暗面偏死，需要补一块反光板或抬 fill。
- 板头形状：现为圆角矩形，参考图里的「山形头」尚未做。
