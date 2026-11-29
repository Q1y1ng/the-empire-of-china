# 万人大礼堂 · 建模工作流（接手先读这一份）

这份文件讲**怎么干**，不讲口径。口径（尺寸、座席表、视线结论）在 `README.md`，
工具的分工与断言清单在 `tools/audit/README.md`。本节内容全部来自 2026-11-23 → 11-29
这一轮的实际翻车与修复，不是规范模板。

> **只有 5 分钟**：读第 1 节认识五层结构 → 第 3 节八条铁律 → 第 9 节边界。
> **要动手改一个数**：第 2 节闭环 + 第 6 节步骤。
> **要加一条校验**：第 5 节。
> **出问题了**：第 7 节症状表。

---

## 1. 五层结构：谁负责什么，谁不许越界

| 层 | 文件 | 职责 | 不许做 |
| --- | --- | --- | --- |
| ① 数据 | `hall_data.py` | **唯一数据源**：坐标、观众厅、座席求解、主席台陈设参数、穹顶高度场 | 不许 `import bpy`（必须能被纯 py 直接 import，供断言与视线脚本复用）；不许写死「算出来的量」 |
| ② 构建 | `build_hall.py` | Blender 无头建模：网格、材质、灯、机位、渲染、glb、manifest | 不许自己定义尺寸（只读 `hall_data`）；不许在循环里复制样板代码 |
| ③ 自检 | `tools/audit/` | 断言（0.2 s）、接触表（11 s）、manifest 差分、几何自检、断言自检 | 不许改 `tools/grandhall/`（只读、只报告）；不许「猜一个通过」 |
| ④ 账本 | `tools/audit/acceptance.json` | 作者原话 → 类型 → 绑定哪条断言 → 状态 | 不许只做人情记录（每条都得挂到一条真断言上） |
| ⑤ 产物 | `docs/assets/`、`build/hall_manifest.json`、`CHANGELOG.md` | 图集、glb、schema、变更史 | 不许只更新其中一部分 |

**为什么是这个形状**：作者一天进模型看 5 次，旧闭环是「40 s 建模 + 3 min20 出 13 张 Cycles
+ 6 min 打包 235 MB 进 Unity」＝ 10 分钟/次。而作者提的 5 条缺陷里 4 条是**关系与规格**
（净空 1.99 m、座椅悬空 0.40 m、没有横向过道、椅背朝向），Cycles 图和面级体检都看不出来。
所以把「能算的数」全部前移成 0.2 s 的断言，人只看断言没覆盖的那部分。

---

## 2. 日常闭环（本机实测）

```bash
cd tools/grandhall

# 建模 + 落 manifest（★ manifest 每次都要带，否则断言读的是上一轮的旧数）
"E:/SteamLibrary/steamapps/common/Blender/blender.exe" -b --factory-startup \
  -P build_hall.py -- --precise --no-render --draco \
  --manifest "E:/AI/帝国/build/hall_manifest.json"        # 21–24 s

cd ../..
py -3 tools/audit/check.py --no-shots      # 断言 11 条         0.2 s
py -3 tools/audit/check.py                 # 断言 + 16 机位接触表 13–14 s
py -3 tools/audit/selftest.py              # 断言自检 7 例       4 s
py -3 tools/grandhall/sightline.py --summary   # 视线：每层能看见几排
py -3 tools/audit/check.py --geom          # 真实三角面互穿/悬空/法线（Blender，约 +2 s）
py -3 tools/contract.py                    # 与广场/宫城模型的跨模型契约
```

**出图**（改完几何才需要，**凡是画面里出现该构件的图都要重出**，否则图文矛盾）：

```bash
cd tools/grandhall
# 单张试片（确认构图/曝光，3–6 s）
blender -b --factory-startup -P build_hall.py -- --precise --no-glb \
  --samples 32 --res 960 --only "三层坐姿" --out "$TEMP/try"
# 整套精模（15 张 1920×1080 / 128 spp，6–8 min；纵剖另出，共 16 张）
blender -b --factory-startup -P build_hall.py -- --precise --no-glb \
  --samples 128 --res 1920 --out "E:/AI/帝国/docs/assets"
# 纵剖 A—A（必须带 --cut，否则被跳过）
blender -b --factory-startup -P build_hall.py -- --precise --no-glb \
  --samples 96 --res 1920 --cut --only "纵剖A—A" --out "E:/AI/帝国/docs/assets"
```

单张 1920×1080 / 128 spp 约 30–45 s（OptiX + 降噪，RTX 3060 Laptop）；Workbench 接触表单张 0.2–1.5 s。

---

## 3. 八条铁律（每条都对应一次真实翻车）

1. **尺寸只在 `hall_data` 一处**。改一个数必须自动传导到所有下游；如果两处都要改，说明设计错了。
   座椅倒角那轮，扶手外缘因为倒角从 0.270 收到 0.262，`seat.module` 立刻报出来——这就是单一来源的价值。

2. **派生量不手填**（作者原话：「是墙来找座椅不是座椅去找墙」）。
   进深 = 末排 + 出门余量、`PLATFORM.x_front` = 屏风 + 净距 + 模块进深、`row_pitch` = 桌深+座深+净距。
   一律在 `hall_data` 里写成算式，再由断言**重算一遍跟存储值对**——谁把它改回手填的常数，断言立刻红。

3. **样板只写一次，复制靠变换**（作者建议：「不如精细做一个然后复制粘贴」）。
   座椅 = `_seat_boxes()` 一个样板 + `_stamp()` 逐座变换；主席台 = 一人位模块 × 140。
   千万不要在 1 万次循环里重复 8 遍魔数——那是「改一处漏三处」的根源。

4. **断言必须能被打红**。一条永远 PASS 的断言比没有更糟：它让人以为查过了。
   每加一条，就去 `tools/audit/selftest.py` 补一种「已知缺陷注入」，要求它 FAIL。
   做不到，说明判据写虚了。现在 `seat.forward` 有 6 种注入（模板翻半圈、单座转 90°、零向量、
   报告区间造假、role 与基准不匹配…），全部 FAIL、原样 PASS。

5. **断言不采信构建端自报的数**。`seat.forward` 的朝向是**从真正落进网格的顶点**取
   「座心 − 靠背心」反推的；断言端拿到 manifest 里的原始 `(座心, 朝向)` **自己重算**一遍，
   还要求重算值与记录值差 ≤0.02、样本落在构建端报的区间内。只信一个 cos 等于信注释。

6. **改了坡度/尺寸，必须重跑视线与净空**。`2d581b5` 为了补「二三层净空 2.46」把坡度从
   38%/48% 压到 26%/28%，**没重跑 `sightline.py`**，README 却一直写着 99/99；实际只剩
   二层 2/19、三层 1/14 排看得见台面。凡是动 `TIERS` 的 z0/slope/前缘，三件事一起跑：
   `sightline.py --summary`、`check.py`、`tier.overhang`。

7. **交付件与图集同轮更新**。主席台重做后，8 张图里都有它；只重出 2 张就是把图集做成自相矛盾。
   判据：**画面里出现改动的构件 → 那张图作废**。

8. **Blender 的坑**：
   - 脚本抛异常**也返回 exit 0** → 必须看输出里的 `RESULT {...}` 行才算成功。
   - `--draco` 忘了带 → glb 从 10 MB 涨到 105 MB。
   - `--manifest` 忘了带 → 断言读上一轮旧数（曾让 bal1/bal2 标高差 3.2/8.9 却全 PASS）。
   - MSYS 控制台是 cp936 → 每个脚本开头 `sys.stdout.reconfigure(encoding="utf-8")`。
   - 路径用 `/` 或 `E:/…`，MSYS 下别写 `\`。

---

## 4. 作者裁决怎么落账（这是会复利的一层）

作者每次走进模型说的话，**同一轮内**三步落定：

```bash
# ① 原话原样入库，绑定断言（类型：几何/关系/规格/语义）
py -3 tools/audit/acceptance.py --add "<原话，一字不改>" --kind 规格 --assert dais.rake --status open
# ② 做完改成 fixed，并把实测数字写进 note
py -3 tools/audit/acceptance.py --close A-008 --status fixed --note "5 排 ×28＝140，每排抬 0.13，x_front 由屏风倒推 −501.60"
```

`check.py` 每次会报「未守住」条数。作者提过的，构建时机器先挡——他下次只看新的。

**沟通纪律**（作者明确表达过的）：
- 做完再报，**不要把做完的事说成「还剩两条路」**（原话：「你不是都做了吗咋还给我说还剩两条路」）。
- 用数字说话，不要花架子；不确定就问，别先按自己理解做一遍（尤其术语、歧义、与现场事实冲突时）。
- 「别教条」：空间不够就抬楼/往地下要，不要靠削席数解决问题。

---

## 5. 加一条新断言（完整清单，5 个文件）

1. `tools/audit/asserts.py`：写 `def xxx():`，返回 `(ok|None, 一句话结论, [细节行])`；
   `ok=None` 表示 SKIP/WARN（不假装通过）。口径与门槛写成模块级常量，别散落在函数里。
2. 同文件 `main()` 的 `checks` 列表里加 `("xxx", "中文口径", *xxx())`。
3. `tools/audit/selftest.py`：补一种能弄红它的注入（若该断言只读 `hall_data` 而不读 manifest，
   无法注入 → 在 README 里说明，靠人工复核兜底）。
4. `tools/audit/README.md`：断言清单表加一行（口径 + 门槛），条数同步。
5. `CHANGELOG.md` `## [未发布]`：同一轮写，跟代码进同一个 commit。

---

## 6. 加一样新构件（以「主席台陈设」为完整范例）

```python
# ① hall_data.py：参数 + 派生量，写清不变式
PLATFORM = {...}                       # 尺寸
PLATFORM["row_pitch"] = 桌深 + 桌后净距 + 座深 + 靠背缝 + 靠背厚 + 椅后净距
PLATFORM["x_front"] = screen_x + screen_gap + half_front + (rows-1)*row_pitch + half_back

# ② build_hall.py：一个 build_xxx() 函数，样板只写一次，逐位 _stamp 复制
def build_dais(): ...                  # 每座：_stamp(SEAT, seat_t, ...) / 桌面 / 金线 / 台阶

# ③ 朝向若涉及椅子，必须记进 FACING（role/aim/n/样本），由 seat.forward 复核
_note(acc, x, y, pc, bc, keep=True); FACING.append(_face_entry(acc))

# ④ 在 build 序列里排好次序（灯/相机之前）；manifest 自动带上
# ⑤ 加断言（第 5 节），跑 check.py
# ⑥ 重出所有含该构件的图（第 2 节），同步 README/CHANGELOG
```

判断一个构件该不该进 `manifest`：**自检层能不能只靠这个数就复算**。能，就必须写进去；
只写「结论」不写「样本」等于让断言替构建端背书。

---

## 7. 症状 → 病根 → 药

| 症状 | 病根 | 药 |
| --- | --- | --- |
| 座椅整体浮起 0.18 m | `Mesh.box()` 是**底锚**（cz…cz+h），调用按中心锚写 | 中心锚用 `boxc()`；`seat.floor_gap` 拦 |
| 整排椅子读成「隔断墙」 | 靠背 1.16 m 高、宽满座距 | 收到 0.98 m、收腰 0.04；看接触表近景 |
| 主席团九椅背对观众 | 靠背放在 pad 的 +x 侧；注释写着对、几何是反的 | 朝向从顶点反推 + `seat.forward`；别再靠注释 |
| 断言说净空 2.46，实测 3.566 | 构建端用未 clamp 公式外推到 r=86.5 | 一律 `tier_z(clamp=True)`，同半径比较 |
| 断言突然报 −2.51 m 净空 | 两层挑台径向重叠后，旧口径「全局最低 − 最高楼板」失效 | 改成逐排同半径 + 板厚由网格最低点反推 |
| 二三层视线只剩 2/19 排 | 改坡度没重跑 `sightline.py` | 铁律 6；`sightline.py --summary` 进闭环 |
| 几何自检报 5 万对相交 | `BVHTree.overlap()` 报的是**包围盒相交的面** | 逐边 `intersect_ray_tri` 求真相交（113 对） |
| glb 105 MB | 忘了 `--draco` | 命令写死 `--draco` |
| 图集里新旧混着 | 只重出了「受影响的 2 张」 | 铁律 7：画面里有它就重出 |
| 断言全 PASS 但模型是错的 | 断言只读构建端自报的数 | 铁律 5：拿原始样本自己重算 + selftest |
| glb 浏览器打开全黑 | 用了 Draco 压缩但查看器没装 `DRACOLoader` | `tools/audit/view.py` 已补 |
| Blender 报错但进程退出码 0 | bpy 脚本异常被吞 | 只认 `RESULT` 行 |

---

## 8. 现况数字（2026-11-29，改完请同步这张表）

| 项 | 值 | 出处 |
| --- | --- | --- |
| 观众厅席数 | **9,949**（池座 5,069／二层 2,777／三层 2,103） | `hall_data.tier_rows()` |
| 主席台陈设 | **140 人位**（5 排 × 28），每排抬 0.13 m | `hall_data.PLATFORM` |
| 密度 | 1.976 席/m²（人民大会堂实物 2.13） | `seat.density` |
| 三角形 / 物体 / glb | 1,447,668 / 104（含灯） / 10.2 MB | `RESULT` 行 |
| 断言 | **11 条全为硬卡**（无 SKIP／WARN）；`seat.forward` 逐样本重算 | `check.py --no-shots` |
| 视线 | 池座 42/42、二层 19/19、三层 14/14 见台面 | `sightline.py --summary` |
| 耗时 | 建模 21–24 s；断言 0.2 s；接触表 13 s；整套精模 6–8 min | 本机 |

---

## 9. 边界（越界会毁别人的活）

- **不要碰 `tools/palace/`**——宫城模型有另一个会话在做，同一目录树同时只许一个会话操作。
- `tools/plaza/`、`tools/grandhall/` 属本工作流；`tools/audit/` 只读建模目录、只报告。
- **删除操作**：本机 E 盘曾因递归删除跟随 junction 被整盘清空。禁止 `Remove-Item -Recurse`；
  删前查 `LinkType`；详见 `$DSH_HOME/AGENTS.md` §1。
- 提交：一次 commit 只做一件事，**同一轮写 CHANGELOG**；阶段性成果立刻
  `git push origin feat/military-orbat`。本机凭据走 gh 助手，`git push` 直接推即可。
- **推送报错 ≠ 失败**：用 `git ls-remote origin <branch>` 跟 `git rev-parse HEAD` 比对，
  别只看回显，也别换姿势重试（网络抖动重试 3–5 次）。
- 临时产物一律放 `$TEMP`；`.blend` 每次构建覆盖，接触表脚本先复制再打开。

---

## 10. 已知欠账（别以为是新问题）

- **中央前厅 119.5 m 留白**：作者 2026-11-28 明说「这一轮不定，到时候再填其他功能区」——不是漏建。
- **主席台背后那道 21 m 墙是素木饰**：`EMBLEM.show=False`，作者 2026-11-24 裁决「浮雕不做了」。
  只放 6.4 m 金圆盘会是一块空白圆面，所以没加。
- **红毯 / 国徽 / 两侧红帷幕**：作者 11-29 的实物参考图里有，但未裁决；材质库里
  `地毯·帝国红`已有，换一行即可。
- **`geom.py` 报的一百多对真实相交**：多数是构造性榫接（椅背嵌进座箱那类），需要一次人工白名单（`geom_allow.json`）。
- **图集张数**：`README.md` 里写的「九机位」已经落后于实际——`docs/assets/` 下是 **16 张**（15 张 + 纵剖 A—A）。
