# TASK-080 — 全局数值工程、护甲特攻泄露根治与非对称文明克制链标定（自主建模版）

- **所属阶段**：M10-Balance（数值工程与非对称平衡重构）
- **授权与工作方式（目标驱动 + 充分自主 + 达标即收工）**：
  - 本单授予你**充分的数值建模与算法自由度**——不强制死套某个写死的攻击/血量常数，请发挥你在数学建模与仿真闭环上的强项，直接利用已就位的 **`pnpm balance:lab --mode audit`**、**`pnpm balance:lab --mode civ-economy --workers 8`** 与 **`pnpm sim:arena --round-robin --fast --workers 12`** 自行迭代校准整套数值！
  - **防钻牛角尖止损线**：一旦下述**第 3 节 5 条量化门禁**全部绿灯达标，立刻收工交付，严禁为了追求绝对 50.0% 对称或边角 1% 胜率陷入无休止微调！

---

## 0. 工程红线与文件边界

- **允许修改范围**：
  - `packages/sim/src/systems/combat.ts`（仅限修复 `computeArmorClassDamage` 特攻护甲类泄露及对应单测）
  - `packages/data/src/packs/base/**`（兵种、建筑、资源、时代、科技、国策、文明修饰器等声明式数值）
  - `packages/sim/src/mapgen/resources.ts`（如需调整单家出生点金/石块数以强化中盘争夺张力）
  - `docs/GDD.md`（同步记入新的数值模型与非对称克制总表，遵守单一真相源）
- **绝对禁止修改**：`packages/sim/src/ai/**`、`packages/client/**`、`packages/assets-gen/**`、`tools/**`。
- **零硬编码红线**：全部数值差异与克制必须纯声明式表达在 `@empire/data`，严禁在 `packages/sim` 加 `if (civId / defId)`；严禁 `git commit`。

---

## 1. 必须根治的底层根因与已知畸变点（实测基线）

上轮 `pnpm balance:lab --mode audit` 已暴露以下必须解决的结构性问题：
1. **777 处护甲类特攻泄露（[combat.ts](file:///e:/rtx/packages/sim/src/systems/combat.ts#L31-L52)）**：
   - 将 `computeArmorClassDamage` 改为标准双轨语义：**`melee` / `pierce` 为基础物理通道（全体生效）**；其余**特攻类（`cavalry` / `camel` / `infantry` / `archer` / `monk` / `villager` / `building` / `siege` / `stone_defense` / `wall` 等）仅当目标 `armorByClass` 显式声明了该护甲类时才生效**；
   - 同步清理全表 `entities/*.ts` 中过时的防泄露补丁（如步兵/弓手身上的 `...SPEAR_BONUSES`、民兵身上的 `archer: 4`），让每个单位/建筑只声明自己真实的护甲类（如步兵 `infantry: 0`、弓手 `archer: 0`、骑兵 `cavalry: 0`、骆驼 `camel: 0`、重甲骑兵可留高额特防如甲胄骑兵 `cavalry: 12`），并顺手修正 `unique-units.ts` 8 个特色兵的 `visualAssetKey` 指向各自真实 `id`。
2. **地标施工耗时 10× 倒挂**：
   - 因村民 `buildPowerPerTick = 10`，原 M10A 6 座升代地标 `buildTicks`（1800/2400/3000）实测 3 农仅需 **3s / 4s / 5s** 完工，而 TC 升代要 130s！请按合理博弈重新校准地标 `buildTicks` 与 TC `advanceTicks`（让“派 3–4 农在前线/内环造地标换更快升代与永久光环” vs “TC 队列省农工”形成有意义的取舍）。
3. **默认 `agrarian` 国策零代价通胀**：
   - 当前开局默认 `agrarian` 靠 `-8% 采金` 在黑暗时代白嫖 `+20% 采食`，请改成真正前期有取舍的权衡（或中性起步/真代价），避免虚高开局食物流速。
4. **城防与攻城失衡**：
   - 当前 `stone_wall` 仅 5 石就有 1800 HP（`360 HP/石`，比城堡高 50 倍）且冲车要撞 80 秒！请统一校准城墙、箭塔、要塞、城堡的木石性价比曲线与冲车/爆破手/投石机/加农炮的破城 TTK 阶梯。
5. **史诗奇观占地对齐**：
   - 将 `wonder` 的 `footprint` 升级为 **`tilesX: 5, tilesY: 5`**，与 `TASK-085` 史诗奇观模型精准匹配。

---

## 2. 设计方向（由你自主建模与定量推演）

1. **全局对局节奏：经典紧凑型（20–30 分钟一局）**
   - 理论单城模型与实战窗口对齐：**黑暗→封建 4–5 分钟、封建→城堡 10–12 分钟、城堡→帝王 18–22 分钟**；
   - 资源密度、出生点主/副金矿数量与中立 180% 富矿/古商道驿站形成清晰的中盘控图张力（避免家里金矿多到 20 分钟不用出门）。
2. **平衡哲学：鲜明非对称 + 健康克制链（严禁搞“平均主义”）**
   - **兵种代差清晰**：黑暗→封建→城堡→帝王同系兵种形成明显能力递进（消除“封建弓箭手 DPS 追平帝王火绳枪手”、训练秒数倒挂等异常）；
   - **克制环清晰可反制**：步兵/长枪/弓手/投矛/斥候/骆驼/骑士/重弩/攻城/8 大文明特色兵各有不可替代的战场生态位；修复护甲泄露后一并调校原先极端胜率的单位（如 `eagle_scout`、`jaguar_warrior`、`steppe_mangudai`、`nomad_horse_archer`、`repeater_crossbowman`、`heavy_crossbowman`、`imperial_camel`、`cataphract`）；
   - **8 文明强弱峰谷鲜明**：保留前期快攻型（苍穹/霜狼）、中盘重击型（圣盾/曦阳）、运营商贸型（新月/玄曜）、后期铁壁火药型（紫宸/赤铁）的独特手感与克制闭环——优势对位落在健康的 **`55%–62%`** 区间，绝无无解碾压或废文明。

---

## 3. 量化验收门禁（全部绿灯即刻收工，禁止过度微调！）

运行以下 4 条命令并确保全部通过：
1. **`pnpm balance:lab --mode audit`**：
   - 第 1 节：**`✅ 0 处特攻护甲泄露`**；
   - 第 2 节：跨时代同系步射/骑射无严重 DPS 倒挂；
   - 第 3 节：封建矩阵与城堡矩阵 **`0` 处反制标签倒挂**，无 **`>78%`** 无解怪或 **`<18%`** 废兵；
   - 第 4 节：石墙性价比与冲车/巨投/加农炮/爆破手拆城 TTK 梯度合理；
   - 第 5 节：8 文明封建/城堡/帝王窗口与地标施工秒数均对齐紧凑经典型标尺；
2. **`pnpm --filter @empire/data build ; pnpm --filter @empire/sim build ; pnpm data:lint --strict`** → `0 Error · 0 Warning`；
3. **核心与回归测试全绿**（含新增护甲类不泄露回归单测）：
   ```bash
   pnpm exec vitest run packages/data/tests/ packages/sim/tests/sim.test.ts packages/sim/tests/m6-eco-civ-depth.test.ts packages/sim/tests/m8b-civ-buildings-and-units.test.ts packages/sim/tests/m10a-depth-systems.test.ts packages/sim/tests/siege-monk.test.ts
   ```
4. **多核快速竞技场抽检 + 确定性验证**：
   ```bash
   pnpm sim:arena --matches 2 --ticks 600
   pnpm sim:arena --round-robin --ticks 2400 --fast --workers 10
   ```
5. 简洁更新 `docs/GDD.md` 数值与克制链章节，汇报改动前后 `balance:lab --mode audit` 关键对比数据即可收工！
