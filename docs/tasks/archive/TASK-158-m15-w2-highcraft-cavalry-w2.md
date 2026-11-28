# TASK-158 — M15-W2 高精骑兵与骆驼兵团全线升级（5 大剩余骑乘兵种）

## 1. 目标与视觉方向
结合你刚建成的 **22 种 1024px 实拍级无缝 PBR 材质库（`pbr_craft.py`）+ WebP GLB 压缩（`common_utils.py`）**，并延续你在 `M15-W1` 打造的写实解剖级战马与 `1:7` 骑手水准，将全游戏中 **最后 5 个仍处于旧低模骨架的骑乘兵种** 全部升级至博物馆级高精水准，实现全游戏 **10/10 骑乘兵种 100% M15 高精覆盖**：
1. **`cavalry_archer`**（`cavalry_siege`）：通用骑射手——敏捷草原轻战马、毛毡鞍褥、复合反曲弓、腰间箭囊与锁子/皮甲 `1:7` 骑手；
2. **`nomad_horse_archer`**（`cavalry_siege`，苍穹汗国特色）：游牧轻弓骑——毛绒翻边皮帽/尖顶铁盔、皮毛镶边札甲、长尾草原骏马、马侧弧形箭壶与游牧旗穗；
3. **`hussar_raider`**（`cavalry_siege`）：轻翼骠骑——高辨识度**帝王翼骑兵**造型！背负双翼羽架、半身锻钢胸甲、闭面/护鼻翼盔、曲刃骑兵军刀与腾跃高头骏马；
4. **`camel_rider`**（`cavalry_siege`）：轻装骆驼骑兵——**全新解剖级写实单峰骆驼**（修长弯颈、真实驼峰、宽厚蹄足、流苏织毯鞍具与缰绳）+ 缠头面巾遮面沙漠骑手（持长矛/弯刀与圆盾）；
5. **`imperial_camel`**（`hero_elite`，新月苏丹国专属）：沙海重驼兵——**重甲披挂单峰战驼**（镀金铜面甲 Chanfron、鳞甲/锁甲马衣、织金锦缎垂饰）+ 闭面铁盔配丝绸头巾面纱的重甲沙漠骑将、弧形大马士革弯刀与镀金圆盾！

> 充分释放你的坐骑解剖与跨文明骑兵甲胄设计想象力！尤其是单峰骆驼的写实肌肉骨骼轮廓与沙漠织金披挂、以及翼骑兵的标志性羽翼剪影，让战场一眼惊艳。

## 2. 强制工作流（2D 标准四视图 → 3D 建模 → 双图验收）
1. **先用内置文生图产出制作级单位标准四视图**（存入 `packages/assets-gen/concepts/m15_w2_cavalry/`）：纯色干净底、无强透视畸变（正/侧/背 + 3/4 视图），特别是单峰骆驼坐骑体态与翼骑兵翼架结构要清晰。
2. **严格成年英雄比例与扬长避短面部工艺**：
   - 所有骑手严格遵循 **`1:6.8 – 1:7.3`** 真实成年比例，采用闭面盔/护鼻护颊盔/沙漠面巾遮面，严禁大头娃娃或怪异裸脸五官。
3. **独占生成器与共享边界**：
   - 新建独占生成器 `packages/assets-gen/blender/gen_m15_highcraft_cavalry_w2.py`（支持 `--only`）。
   - 可**只读 import** `gen_m15_highcraft_cavalry.py` 中的战马/骑手公共辅助函数（如需复用），但**严禁修改** `gen_m15_highcraft_cavalry.py`、`pbr_craft.py`、`common_utils.py`、`asset-catalogue.ts`。
4. **面数、动画与材质合同**：
   - `cavalry_siege`（前 4 个）：目标 **`20,000 – 27,000` tris**（硬上限 28,000）；
   - `hero_elite`（`imperial_camel`）：目标 **`26,000 – 34,500` tris**（硬上限 36,000）；
   - 全员必须包含坐骑+骑手联动柔和蒙皮骨骼与 4 条完整流畅动作轨：`idle`、`walk`、`attack`、`death`；
   - 规范 **`MAT_TEAM_COLOR`** 阵营色材质槽（鞍毯、披风、盾面、翼饰/头巾饰带），结合新 22-material 实拍 PBR 库 + WebP 压缩（1024px 图集）。

## 3. 验收命令
```powershell
pnpm assets:build --only cavalry_archer,nomad_horse_archer,hussar_raider,camel_rider,imperial_camel --skip-previews
pnpm assets:inspect --id hussar_raider
pnpm assets:inspect --id camel_rider
pnpm assets:inspect --id imperial_camel
pnpm assets:validate
```
完成后简洁回报：5 骑乘单位三角面数、GLB 体积、`assets:validate` 结果与双图对比结论。
