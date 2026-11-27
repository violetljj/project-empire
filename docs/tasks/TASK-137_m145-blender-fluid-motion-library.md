# TASK-137: M14.5 Blender 5.3.0 全军底层骨骼动作库大升级与无损重注

- **指派**：Codex 2（Blender 5.3.0 骨骼动画库专家）
- **优先级**：P0（M14.5 动作流畅度升级 · 与 TASK-136 前端运行库并行零冲突）
- **前置已确认的真实现状**（来自对全部 74 个带骨 GLB 的轨道实查）：
  1. `militia / spearman / villager / shield_swordsman / halberdier / eagle_scout / monk` 的 `attack` / `gather` / `build` 只有上半身 5 根骨头有关键帧，**`Root / Thigh.L/R / Shin.L/R` 全部 0 关键帧冻成垂直木桩**；
  2. `knight / hussar_raider / camel_rider / imperial_camel` 的 `attack` 22 根骨头里只动 6 根，**战马四腿、`Withers`、马尾在攻击时 100% 僵死像木马**；
  3. `archer / royal_longbowman / hand_cannoneer / hand_cannoneer_guard / heavy_crossbowman / petard / king` 与骑射手因 `unit_motion.py` 中 `if locked: continue`，在 `walk` 与 `idle` 中**双臂完全 0° 锁死成雕像**，`archer` 的 `attack` 甚至 `Chest` 与 `Head` 也没动；
  4. `idle` 幅度极小（胸腔 `5mm / 2.7°`）、`foot_run` 盾兵摆臂仅 `9°` 且上下起伏仅 `1cm`，RTS 俯视角下几乎不可见；
  5. `monk.glb` 的 `attack` 仅 7 个关键帧；M11-W3 新增的 4 个人形/骑兵（`shield_swordsman`, `halberdier`, `hussar_raider`, `royal_longbowman`）尚未纳入 `reanimate_m9_units.py`。

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/assets-gen/blender/unit_motion.py`
  - `packages/assets-gen/blender/reanimate_m9_units.py`
  - 如需支持 M11-W3 四将无损重注或微调专家动作脚本，仅限 `packages/assets-gen/blender/` 内相关动画文件（严禁改动网格外形/贴图/材质/三角面预算）
  - 通过无损动画重注更新 `packages/client/public/assets/models/units/*.glb` 的动画轨道（**严禁修改网格几何、材质或重新触发全库 180 模型图标重烘**）
- **严禁触碰**：`packages/client/src/**`、`packages/sim/**`、`packages/contracts/**`、`packages/data/**`、非 `units/*.glb` 的建筑/自然资产。
- **严禁执行**：`git commit` / `git push`。

---

## 2. 五大核心骨骼动作升级

### 2.1 攻击与劳作「全身发力链」（彻底消除直挺挺木桩打架/砍树）
- **步兵近战 `attack`**（`militia`, `spearman`, `shield_swordsman`, `halberdier`, `eagle_scout`, `frost_berserker`, `jaguar_warrior`, `villager`, `king`, `petard`）：
  - 引入完整的 **起手蓄力（Anticipation）→ 跨步爆发挥砍/突刺（Lunge & Strike）→ 2 帧力量顿帧（Impact Hold）→ 余势收招回位（Follow-through & Recovery）**：
  - **下盘全员参与**：蓄力时 `Root` 略沉并微向后转髋，后腿微屈蓄力；出招瞬间前腿（`Thigh.L` / `Shin.L`）迈出弓步、后腿蹬直发力、`Root` 沿前进方向（Blender `-Y`）前探 `~0.045–0.075m` 并下压重心，之后通过 `ground_stride` / 最低脚底贴地校验确保**双脚不穿地、不浮空**！
  - **盾手与副手联动**：`Arm.L`（以及不破坏双手握持时的 `Fore.L`）在挥砍时做自然的反作用力收护/举盾格挡，长枪/戟突刺时双手协同压低前刺、胸胯大角度拧转（`Chest` yaw ±22°~28°），从 RTS 俯视角一眼看清利落劈砍与猛烈突刺！
- **村民 `gather`（砍树/采矿）与 `build`（敲锤建造）**：
  - 加入清晰的**下蹲蓄力 + 膝盖弹性屈伸 + 腰背发力下砸**（`Root` z 起伏 + `Thigh`/`Shin` 同步微屈伸 + `Arm.L` 平衡摆动），让村民伐木凿石建房充满干劲和重量感（同时确保脚底稳贴 `z=0`）。
- **步兵远程 `attack`**（`archer`, `royal_longbowman`, `skirmisher`, `heavy_crossbowman`, `repeater_crossbowman`, `hand_cannoneer`, `hand_cannoneer_guard`）：
  - **严禁破坏现有的双手弓弦/枪托 IK**！在保留专家级手臂/弓弦/武器轨道的基础上，补齐下盘与躯干的**侧身射击弓步 + 胸/头跟随瞄准 + 开火/撒放后坐力**（尤其是 `hand_cannoneer` / `hand_cannoneer_guard` 的火药后坐冲量与 `archer` 的 `Chest`/`Head` 侧身拉弓联动）。
- **骑兵 `attack`**（`knight`, `scout_cavalry`, `templar_paladin`, `cataphract`, `hussar_raider`, `camel_rider`, `imperial_camel`, `cavalry_archer`, `nomad_horse_archer`, `steppe_mangudai`）：
  - 彻底终结「攻击时马变木马」！在 `attack` 中给战马注入生动的**战斗踏步与重心联动**：
    - 蓄力时 `Withers` 微抬并后坐、前蹄（`Front.L/R` 与 `.lower`）微抬踏步蓄势、`HorseHead` 昂头压缰、`Tail` 甩起；
    - 出招瞬间 `Withers` 前压、`HorseHead` 点头甩动、马尾挥扫，骑手 `Chest` 与双腿（`Thigh`/`Shin` 夹镫发力）大幅侧倾探出横斩或挺枪冲刺，随后战马稳稳落蹄回位（确保马蹄不穿入地下）！
- **僧侣 `monk` `attack`（招降/治疗吟唱）**：
  - 将原本僵硬的 7 帧剪辑重制为流畅的 28–34 帧高举法杖、重心起伏、头胸庄严律动与副手祈祷手势。

### 2.2 解放远程/双手单位跑步与待机的「雕像上身」
- 在 `foot_run` 和 `idle` 中修正 `locked = kind in TWO_HANDED or "Weapon" in p.bones` 的粗暴一刀切：
  - **安全原则**：凡是双手共握同一件武器/弓/火枪的骨架，禁止让左右臂朝相反方向独立乱甩（否则会脱手穿模）；
  - **正确解法**：把活跃的奔跑弹性通过 `Chest`（更饱满的前倾、上下弹性颠簸与肩部微转）+ **双肩/双臂同步微幅刚性托举颠簸（如上下对称微弹性、绝不拉开双手间距）**，或者保持双手相对 `Chest` 稳定同时让 `Chest` 本身承担更生动的奔跑节奏与头颈稳定反补偿，使弓手、长弓手、火枪手、连弩手、国王、爆破兵与骑射手在跑动和待机时看起来灵活自然、绝不脱手！
  - 请务必通过 Blender 关键帧实测确认 `archer`、`royal_longbowman`、`hand_cannoneer`、`repeater_crossbowman`、`cavalry_archer` 的双手在 `walk`、`idle`、`attack` 全程与武器/弓弦紧贴无脱离。

### 2.3 RTS 俯视角可读性强化（`foot_run` / `canter`）
- 面向 20–35 格 RTS 镜头距离优化动作张力（自然不浮夸、一眼看出活力）：
  - **`foot_run`**：
    - 更饱满的步幅与抬膝（`thighs` 适度加大至约 `-36°..+42°`，膝盖屈伸更有弹性）；
    - `Chest` 垂直弹性起伏从 `0.0105m` 提升至 `~0.022–0.026m`，胸胯反扭（`Chest` yaw `±13°–14°` 对抗 `Root` yaw `∓5.5°`），`Head` 反向稳像；
    - 盾兵（`SHIELD`）摆臂幅度从 `9°/13°` 提升到 `~16°–20°`（护盾随步频有力微晃不穿胸），普通步兵/村民摆臂 `~30°–34°` 并带明显小臂惯性滞后；
    - 保持 `ground_stride` 逐帧锁脚底贴地，零浮空零穿地！
  - **`canter`（马步/骆驼奔跑）**：
    - 略微增强 `Withers` 俯仰浪涌与腾空期弧线（`flight` / `pitch`）、马头随步频点头摆动与马尾飘扬幅度，骑手在马镫上的压浪起伏（posting）更有弹性。

### 2.4 鲜活多节拍 `idle`（告别塑料站桩）
- 升级 `idle`（保持无缝首尾闭合循环）：
  - 放大 RTS 可读呼吸与重心左右切换（`Chest` 呼吸起伏与重心横移提升约 `2×`，并加入轻微的双腿/髋部重心转移——`Root` 微侧移+单膝微松弛再换脚，注意脚底不离地不滑步）；
  - 加入警觉环顾（`Head` 自然两段扫视）、单手武器/盾牌轻微晃动微调；
  - 战马在 `idle` 中增加更明显的点头喷息、摆尾驱蝇与偶发微幅前蹄轻点/换重心。

### 2.5 覆盖全军（含 M11-W3 四将）并严守资产合同
- 将 M11-W3 四个人形/骑兵单位（`shield_swordsman`, `halberdier`, `hussar_raider`, `royal_longbowman`）也接入 `reanimate_m9_units.py`（或同套无损动画重注流程），使全部 **29 个** 步兵/村民/弓手/火枪/英雄/骑兵/商车单位统一升级完毕！
- 全部输出 `.glb` 必须通过 `pnpm assets:validate` 100% 校验（包络、原点、三角面、材质、必需动作轨完整）。
- 导出前后抽查至少 5 个典型单位（`villager`, `spearman`, `archer`, `knight`, `hand_cannoneer`）在 Blender 里的关键帧姿态自检（脚底高度、双手握持距离、马蹄贴地），确保无穿地、无脱手、无骨骼翻折。

---

## 3. 验收标准与验证命令

1. 运行 Blender 5.3.0（`F:\SteamLibrary\steamapps\common\Blender\blender.exe`）执行无损动作重注覆盖全部目标单位（25 M9/M9B 单位 + 4 M11-W3 单位 = 29 个 `.glb`），确认 0 异常、0 bind-pose 冲突。
2. 必跑验证命令（全部退出码 `0`）：
   - `pnpm assets:validate`（全部 `180/180` 模型 100% PASS）
   - `pnpm data:lint --strict`（`106/106` 0 警告）
   - 输出修改前后核心单位（`villager`, `militia`, `spearman`, `archer`, `knight`, `hand_cannoneer`, `royal_longbowman`, `hussar_raider`, `monk`）的 GLB 动画骨数与关键帧对比表，证明：
     - 近战/村民/骑兵 `attack` 下盘/马腿骨数显著增加（不再是 5–6 根骨头冻死）；
     - 远程单位 `walk` / `attack` 上身与下盘活起来且无脱手；
     - `monk` `attack` 流畅细化；
     - 所有新增或修改的脚本与 `.glb` 均无临时目录残留（`pnpm squad:status` 0 临时目录告警）。
