# TASK-157 — M15-W2 高精步兵第二波（7 大主力重步/远程/火器兵种，1:7 成年英雄比例）

## 1. 目标与视觉方向
延续你在 `M15-W1.5` 打磨出的极佳成年英雄人体比例与精致甲胄工艺，结合现已就绪的 **22 种 1024px 实拍级无缝 PBR 材质库（`mail`、`lamellar`、`steel`、`gilt_bronze`、`cast_iron`、`leather`、`cloth`、`wood`、`gold`）+ WebP 压缩**，将以下 **7 个仍停留在旧低模/大头骨架的主力步兵与精锐远程兵种** 全部升级为 M15 高精写实骨骼动画单位：
1. **`shield_swordsman`**（`infantry`）：重盾剑士——闭面尖顶盔/护面盔、铆钉锁甲与板甲护肩、巨型鸢盾/塔盾（带 `MAT_TEAM_COLOR` 纹章）与单手长剑；
2. **`halberdier`**（`infantry`）：重戟禁卫——帝王时代精工哥特板甲、萨莱特盔+护喉（Bevor）、厚实战裙与修长月牙重戟；
3. **`skirmisher`**（`infantry`）：投矛手——深阴影兜帽或宽檐铁锅盔、轻皮甲与披肩、藤编/木质轻盾、背负标枪箭筒与手持投矛；
4. **`heavy_crossbowman`**（`infantry`）：重甲劲弩手——锁甲板片胸甲、铁锅盔+护颊、背挂大帕维斯护盾、精工绞盘钢臂重弩；
5. **`hand_cannoneer`**（`infantry`）：火绳枪手——宽檐铁盔/摩利翁盔、皮质火药管斜挎带（Bandolier）、带火绳架的青铜/铸铁火绳枪；
6. **`hand_cannoneer_guard`**（`hero_elite`，赤铁行会专属）：重装火铳卫兵——华丽凹槽行会重胸甲、全封闭波纹面甲盔、黄铜镶边重型火铳、厚重火药罐与行会徽旗；
7. **`royal_longbowman`**（`hero_elite`，圣盾王国专属）：皇家重长弓——深兜帽/皇家轻钢帽、金边纹章罩衣、粗壮紫杉木长弓、腰间破甲羽箭袋与精致护臂。

> 充分释放你的历史军备与甲胄设计想象力，打造每一兵种独一无二的剪影与材质层次！

## 2. 强制规范（严防大头娃娃 + 2D→3D 全闭环）
1. **先用内置文生图产出制作级单位标准四视图**（存入 `packages/assets-gen/concepts/m15_w2_infantry/`）：纯色干净底、无强透视畸变（正/侧/背 + 3/4 视图）。
2. **严格成年英雄比例与扬长避短面部工艺**：
   - 全员严格保持 **`1:6.8 – 1:7.3`** 真实成年英雄头身比，修长四肢与扎实肩胯比例（严禁 `1:4.5–1:5.5` Q 版大头）。
   - 作战兵种全面采用**闭面盔 / 护面鼻甲 / 护颊锁甲领 / 深阴影兜帽 / 面巾**，严禁堆出突兀几何眼球与怪异僵硬裸脸五官。
3. **独占生成器与共享模块边界**：
   - 新建独占生成器 `packages/assets-gen/blender/gen_m15_highcraft_infantry_w2.py`（支持 `--only`）。
   - 可**只读 import** 你在 `m15_humanoid_craft.py` / `m15_humanoid_motion.py` 中已验证优秀的骨骼与蒙皮工具，**严禁修改** `gen_m15_highcraft_infantry.py`、`pbr_craft.py`、`common_utils.py`、`asset-catalogue.ts`。
4. **面数、动画与材质合同**：
   - `infantry`（前 5 个）：目标 **`10,000 – 14,500` tris**（硬上限 15,000）；
   - `hero_elite`（`hand_cannoneer_guard`、`royal_longbowman`）：目标 **`20,000 – 32,000` tris**（硬上限 36,000）；
   - 全员必须包含流畅柔和蒙皮与 4 条完整动作轨：`idle`、`walk`、`attack`、`death`（Slotted Actions 兼容，严禁木偶方块关节撕裂）；
   - 必须包含规范 **`MAT_TEAM_COLOR`** 阵营色材质槽（罩袍、盾徽、披风、饰带等），真实 PBR 贴图（512px/1024px WebP）。

## 3. 验收命令
```powershell
pnpm assets:build --only shield_swordsman,halberdier,skirmisher,heavy_crossbowman,hand_cannoneer,hand_cannoneer_guard,royal_longbowman --skip-previews
pnpm assets:inspect --id halberdier
pnpm assets:inspect --id hand_cannoneer_guard
pnpm assets:inspect --id royal_longbowman
pnpm assets:inspect --id shield_swordsman
pnpm assets:validate
```
完成后简洁回报：7 单位三角面数、头身比自检、GLB 体积、`assets:validate` 结果与双图验收结论。
