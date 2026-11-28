# TASK-172：M18 繁荣帝国经济节奏与宏大军团数值重塑

> **负责线**：Codex 3（空闲即刻开工）  
> **所属里程碑**：M18（繁荣帝国数值重塑 · 跨时代建筑演化 · 全库真 PBR/WebP 翻新）  
> **核心目标**：扭转当前资源储量偏抠门、采集偏慢、造兵与升时代耗时过长导致“很难铺开繁荣帝国与声势浩大军团”的体验痛点，在不破坏兵种克制三角与 8 文明相对平衡的前提下，全面提升经济爽感、造兵吞吐与中后期大军团对决张力。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改以下文件，**严禁触碰边界外任何文件**（特别是 `packages/contracts/`、`packages/client/`、`tools/mp-server/`、`packages/assets-gen/`）：

- `packages/data/src/packs/base/ages.ts`
- `packages/data/src/packs/base/civilizations.ts`
- `packages/data/src/packs/base/entities/nature.ts`
- `packages/data/src/packs/base/entities/units.ts`
- `packages/data/src/packs/base/entities/eco-buildings.ts`
- `packages/data/src/packs/base/entities/mil-buildings.ts`
- `packages/data/src/packs/base/entities/expanded-buildings.ts`
- `packages/data/src/packs/base/entities/expanded-units.ts`
- `packages/data/src/packs/base/entities/unique-units.ts`
- `packages/data/src/packs/base/entities/siege-and-support.ts`
- `packages/data/src/packs/base/entities/m11w3-generic.ts`
- `packages/data/src/packs/base/entities/m11w3-civ-units.ts`
- `packages/sim/src/engine/match-setup.ts`
- `packages/sim/tests/`（仅同步更新因数值/开局人口/节奏升级而受影响的断言阈值，绝不削弱核心不变量）

---

## 2. 实测诊断与具体数值改造方案

当前保守瓶颈实锤：
- `gold_mine` 仅 **250 金**、`stone_mine` 仅 **220 石**、`pine_tree` 仅 **100 木**（采两下就枯竭，逼着疯狂换点）；
- 村民 `gatherPerTickMilli` 仅 `18–22`（`0.36–0.44/s`）、携量仅 `10`、`trainTicks` 高达 `500`（25s）；
- 房屋和城镇中心仅给 **5 人口**（开局 `4/5` 立刻卡人口，想凑 100 人口大军得满图拍 20 栋房）；
- 步弓骑训练长达 `420–640 ticks`（21–32 秒），城堡时代升代耗时 `4400 ticks`（3 分 40 秒），帝王时代 `2450 食 + 1800 金 / 6600 ticks`（5 分 30 秒）！

### 改造方向（保持 8 文明特色与 0 护甲泄露！）
1. **丰饶资源储量（2.2×–3× 扩容，告别“采两下就空”）**（`nature.ts` + `eco-buildings.ts`）：
   - `gold_mine`：`250 → 750`；`rich_gold_mine` 按比例提至 `1400+`；
   - `stone_mine`：`220 → 550`；`rich_stone_mine` 按比例提至 `1000+`；
   - 各类树木（`pine_tree` / `oak_tree` / `palm_tree` / `bamboo_grove` / `sakura_tree`）：提至 `220–260` 木；
   - `berry_bush`：`125 → 250` 食；可猎/可牧动物（羊/鹿/野猪）与鱼群同步适度增丰（约 `+35%`）；
   - `farm` 农田储量提升约 `+75%`（且造价适度亲民如 `50 木`），减少中后期频繁枯田焦虑。
2. **顺滑起手与高吞吐采集建造**（`civilizations.ts` + `units.ts` + `eco-buildings.ts` + `match-setup.ts`）：
   - **人口空间翻倍爽感**：`town_center` 提供人口 `5 → 10`，`house` 提供人口 `5 → 10`（保持 25 木，彻底解放爆兵人口节奏，轻松冲向 150–200 人口大军！）；
   - **开局更舒展**：各文明基础起始资源整体上调至约 `300 食 / 300 木 / 150 金 / 200 石` 档位（保留各文明原有相对差异偏移！），起始村民 `3 → 4` 名（高时代开局 `match-setup.ts` 同步水涨船高）；
   - **村民效率跃升**：`gatherPerTickMilli` 全面上调约 `+45%`（约 `food: 32, wood: 29, gold: 28, stone: 26`），`carryCapacity: 10 → 15`，`buildPowerPerTick: 10 → 15`，`trainTicks: 500 → 340`（17s）。
3. **加快时代跃迁节奏，让中后期盛世真正打得出来**（`ages.ts`）：
   - **封建时代**：`400 食`，`advanceTicks: 1400`（70s，原 125s）；
   - **城堡时代**：`850 食 + 400 金`，`advanceTicks: 2000`（100s，原 220s）；
   - **帝王时代**：`1400 食 + 900 金`，`advanceTicks: 2600`（130s，原 330s）。
4. **宏大军团造兵节奏与建筑施工提速**（`units.ts` / `expanded-units.ts` / `unique-units.ts` / `siege-and-support.ts` / `m11w3-*` / `mil-buildings.ts`）：
   - 常规与精锐陆海军单位 `trainTicks` 统一缩短约 **28%–35%**（如民兵/长枪/弓手约 `280–340 ticks` = 14–17s，骑士/精锐约 `360–440 ticks`，攻城器缩短约 25%）；
   - 常见军事/经济建筑 `buildTicks` 缩短约 **25%–30%**（分基地 `town_center` `3000 → 2100`，兵营/靶场/马厩 `1000 → 700`），让多线拍营暴兵、扩城建都一气呵成！
   - **严守战斗数值克制平衡**：本工单只调经济/训练/建造成长节奏，**不破坏兵种基础攻防与护甲克制公式**，必须保证 `pnpm balance:lab --mode audit` 保持 **0 护甲泄露 · 24/24 时代达标**！

---

## 3. 验收命令与汇报要求

```powershell
pnpm data:lint --strict
pnpm balance:lab --mode audit
pnpm balance:lab --mode civ-economy --ticks 1800
pnpm sim:arena --matches 2 --ticks 600
pnpm test:fast
```
请同步检查并修复可能受新经济节奏影响的旧单测（例如固定断言起始村民为 3 或开局人口上限为 5 的测试），确保 `pnpm test:fast` 与 `pnpm sim:arena` 100% 全绿。完成后汇报关键前后数值表、`civ-economy` 1800 tick 8 文明新发育数据与验证结果。
