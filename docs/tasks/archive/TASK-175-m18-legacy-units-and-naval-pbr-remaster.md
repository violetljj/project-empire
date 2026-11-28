# TASK-175：M18 全军残余 16 件旧单位与战舰真 PBR + WebP 精雕翻新（含 1:7 成年英雄比例）

> **负责线**：Codex 4（接续 `TASK-170` 之后执行）  
> **所属里程碑**：M18（繁荣帝国数值重塑 · 跨时代建筑演化 · 全库真 PBR/WebP 翻新）  
> **核心目标**：清零 `public/assets/models/units/` 中最后剩余的 **16 件旧版 PNG 模型**（6 员特殊陆地单位 + 全部 10 艘海战舰船），实现全游戏 **100% 陆海单位 1:7 成年比例 + 真写实 PBR 材质球 + WebP 轻量化**！

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改以下**专属旧生成器脚本**与概念目录，**严禁触碰 `asset-catalogue.ts`、`TASK-173/174/176` 脚本或前端/模拟代码**（注意：`gen_m8b_generic_pack.py` 现 783 行，若改动请务必拆出轻量辅助模块确保 `≤ 750` 行，**严禁任何文件超 800 行**！）：

- **概念设计目录**：`packages/assets-gen/concepts/m18_units_naval/`
- **专属生成器脚本（原地升级，零改 `asset-catalogue.ts`！）**：
  - `packages/assets-gen/blender/gen_wave2_figures.py`（`king`）
  - `packages/assets-gen/blender/gen_trade_cart.py`（`trade_cart`）
  - `packages/assets-gen/blender/gen_wave5_monk.py`（`monk`）
  - `packages/assets-gen/blender/gen_wave6_foot_elites.py`（`jaguar_warrior`）
  - `packages/assets-gen/blender/gen_m8b_generic_pack.py`（仅翻新其中 `petard`、`eagle_scout` 2 员单位，可抽子模块防超 800 行）
  - `packages/assets-gen/blender/gen_m11_naval.py`（6 艘通用战舰：`fishing_boat`, `transport_ship`, `war_galley`, `fire_ship`, `demolition_raft`, `cannon_galleon`）
  - `packages/assets-gen/blender/gen_m11w3_roster.py`（4 艘文明海上旗舰：`viking_longboat`, `treasure_junk`, `mamluk_dhow`, `dromon_fire_ship`）

---

## 2. 翻新标准与设计要求

1. **三视图先行 → 精雕建模 → 双图自检**：
   - 先用内置文生图产出标准单位四视图 / 战舰侧俯 3/4 视图存至 `concepts/m18_units_naval/`；
   - **6 员陆地单位严格遵守 1:6.8–1:7.4 真实成年英雄比例（严禁大头娃娃与突兀几何眼球！）**：
     - `king`：威严披风礼甲与王冠仪剑（深阴影冠檐/浓须柔和面部块面）；
     - `monk`：修道院兜帽长袍与鎏金圣杖（深兜帽阴影扬长避短）；
     - `jaguar_warrior`：曦阳美洲豹首战盔与黑曜石锯剑、羽饰圆盾；
     - `eagle_scout`：羽冠头盔与长矛；`petard`：皮围裙工兵帽与火药桶；
     - `trade_cart`：精致实木辐条车轮、帆布蓬帐、拉车挽马与货箱金袋！
   - **10 艘海战舰船全面升维**：真实船壳肋骨木板质感、布帆鼓风褶皱与缆绳索具、船首撞角/希腊火喷口/舷侧火炮/维京龙头与盾排/郑和宝船多桅硬帆楼阁/拜占庭德罗蒙火焰塔，全部带清晰 `MAT_TEAM_COLOR` 帆面与旗帜！
2. **严格按 M15 放宽面数标准精雕重做 + 真 PBR/WebP（旧模型仅 2.6k–7.6k 严重不达标！）**：
   - **目标面数下限与预算**：
     - `infantry`（`monk` / `petard` / `eagle_scout`）：**`9,500 – 14,500` 三角面**（硬上限 `15,000`）；
     - `hero_elite`（`king` / `jaguar_warrior` + 旗舰战舰 `cannon_galleon` / `treasure_junk` / `dromon_fire_ship`）：**`18,000 – 34,000` 三角面**（硬上限 `36,000`）；
     - `cavalry_siege`（`trade_cart` 与通用战舰 `fishing_boat`/`transport_ship`/`war_galley`/`fire_ship`/`demolition_raft`/`viking_longboat`/`mamluk_dhow`）：**`14,000 – 25,000` 三角面**（硬上限 `26,000`）；
   - 全部 16 件接入 22 套 1024px 真实 PBR 材质球（木作/金属/织布/皮革/鎏金）与 WebP 内嵌贴图压缩，彻底清零 `units/` 目录下所有旧 PNG；
   - **完整保留各自必需骨骼动作轨**（对照 `manifest.json` 的 `expectedAnimations`，`assets:validate` 必须 100% PASS）。

---

## 3. 验收命令与汇报要求

```powershell
pnpm assets:build --only king,trade_cart,monk,jaguar_warrior,petard,eagle_scout,fishing_boat,transport_ship,war_galley,fire_ship,demolition_raft,cannon_galleon,viking_longboat,treasure_junk,mamluk_dhow,dromon_fire_ship --skip-previews --jobs 3
pnpm assets:inspect --id king,monk,jaguar_warrior,trade_cart,cannon_galleon,treasure_junk
pnpm assets:validate --quiet
pnpm squad:status
```
完成后汇报 16 件模型面数、体积、动画轨与审片自检结论（确保大文件告警 0）。
