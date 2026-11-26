# 《代号：帝国 (Project Empire)》项目总控看板 (PROJECT BOARD)

> 本文件是整个仓库的**唯一实时进度看板**：记录里程碑进展、已归档工单、当前待办/进行中工单、技术债（超大文件拆解计划）与自动化平衡预警。每次里程碑验收提交后必须同步更新。

---

## 1. 里程碑全景状态

| 里程碑 | 主题 | 状态 | 关键验收指标 |
| :--- | :--- | :---: | :--- |
| **M0** | Monorepo 骨架、契约、确定性内核、基础 3D 渲染 | ✅ 已完成 (`d004ad1`) | 5 包 DAG、定点数学、基础建造采集 |
| **M1** | HPA*/流场/ORCA 寻路、24 个 Blender 5.3 模型、微操与音效 | ✅ 已完成 (`10c358b`) | 210 人过门不卡死、骨骼动画、4 贴图地形 |
| **M2** | 8 大非对称文明、44 科技、公平 RMS、4 层 AI、46 个精品模型 | ✅ 已完成 (`e59c3cf`) | 100×128² 地图认证、35/35 单测、46 GLB |
| **M3** | 攻城/僧侣/圣物、67 模型、AAA 羊皮纸×墨绿 UI、高低坡平滑移动 + 全套极速复用工具链 | ✅ 已完成 (`3fe321c`) | **67/67 GLB PASS**、**80+ 单测全绿**、`qa:visual` 7/7 零报错 **193 FPS**、10 个复用工具 |
| **M3.5** | **反屎山结构重构 & 首批平衡修正**（拆解 3 个超千行上帝文件 + 补齐 `trebuchet` 资产 + 修复长枪兵/弓手平衡 + `squad:status` 大文件告警） | ✅ 已完成 (`0e88af6`) | **68/68 GLB PASS**、**85/85 单测全绿**、`data:lint --strict` **40/40 (100%)** 0 警告、`qa:visual` **196.3 FPS**、克制三角 0 失衡告警 |
| **M3.8** | **活体世界交互与表现细节 + 朱漆鎏金 UI 升级**（村民贴边不打空气、树木倾倒留树桩/矿脉塌缩/动物侧卧/温和漫游、村民职业外观与携物、真脚手架建造、建筑 4 阶战损坍塌、受击白闪与完整死亡动画、Opus 朱漆鎏金 UI + `world-renderer.ts` 瘦身） | ✅ 已完成 (本轮合并) | **74/74 GLB PASS**、**93/93 单测全绿**、**大文件告警 0**、`data:lint --strict` 0 警告、`qa:visual` **7/7 PASS (115–240 FPS)** |
| **M4A** | **双核起飞：次世代 3D 视觉标杆 + 帝国核心后端骨架**（3× 面数预算解锁 + `pbr_craft.py` + 8 大王牌精雕重制 + PMREM IBL/Bloom/云影/3D 草浪/融地贴花；动态外交三态/进贡/盟友视野/奇观圣物弑君胜利；贸易马车/中立商驿/动态物价/木门石门锁定/修理/警钟/自动续耕） | ✅ 已完成 (本轮归档) | **104/104 单测全绿**、**80/80 GLB PASS**、`data:lint --strict` **46/46 (100%)** 0 警告、`qa:visual` **8/8 PASS (132–238 FPS)**、**大文件告警 0** |
| **M4B** | **M4 前端实操闭环 · 史诗动态配乐拟音 · 3D 资产 Wave 2 齐平**（多方 1v1/2v2/FFA/弑君大厅 + 外交进贡面板 + 拖拽拉墙 + 警钟/修理/城门/贸易/续耕 + 战报与战后结算；Web Audio 动态中世纪配乐与多层物理拟音；6 个 M4 专属 PBR 高模 + 4 个高反差旧资产重制 + 精致粒子/地形微法线/城门动效） | ✅ 已完成 (本轮归档) | **104/104 单测全绿**、**80/80 GLB PASS**、`data:lint --strict` **46/46 (100%)** 0 警告、`qa:visual` **8/8 PASS (122–234 FPS)**、**大文件告警 0** |
| **M5** | **AI 托管观摩 · 大兵团战法 · 建筑防穿模 · 两张史诗新图 · 3D 资产 Wave 3**（主控 F6 随时 AI 托管/接管；建筑陡崖禁建 + 自适应石砌挡土台基彻底根治穿模悬空；僧侣招降/跨时代兵种升级线/骑兵冲锋/长矛拒马/侧背增伤/老兵升星/斥候夺羊/攻城轰地；《霜脊高地》与《丝路绿洲》新图；主城建筑与步骑 10 件 PBR 升维） | ✅ 已完成 (本轮归档) | **113/113 单测全绿**、**80/80 GLB PASS**、**53 科技 · 6 地图**、`data:lint --strict` 0 警告、`qa:visual` **8/8 PASS (115–232 FPS)**、**大文件告警 0** |
| **M6** | **深度经济协同 · 一田一农 · 八文明规则级异化 · 神圣遗址 · 3D 资产 Wave 4**（农田严格 1/1 单农与磨坊自动吸附；空间影响圈邻接协同/城堡烽火网；通用 `EffectHook` 执行器激活 8 文明规则差异；神圣遗址僧侣占领产金与全占倒计时；分权 AI 副官全权/内政/军团；绵羊/鹿/浆果/棕榈/农田/铁匠铺/市场/修道院/攻城厂/遗址 10 件 PBR 精雕；修复多航点寻路拥堵死锁） | ✅ 已完成 (本轮归档) | **119/119 单测全绿**、**81/81 GLB PASS**、**55 实体 · 53 科技 · 8 文明**、`data:lint --strict` **47/47 (100.0%)** 0 警告、`qa:visual` **8/8 PASS (116–238 FPS · 均 194.3 FPS)**、**大文件告警 0** |
| **M7** | **时代双路线抉择 · 帝国威望与敕令 · 主动战技 · 冲车进驻 · 反攻城/加农炮 · 3D 资产 Wave 5**（封建/城堡/帝王 2 选 1 战略路线、威望累积与 3 大限时帝国敕令、盾墙/急行/齐射主动战技 `[F]`、冲车进驻 4 步兵加速加伤、重型扭力弩炮 & 重型加农炮 + 火药弹道爆炸与炮鸣号角音效；6 大非西欧文明主城 + 2 新攻城器 + 4 后期资产 12 件次世代 PBR 升维；AI 停滞工地自动续建 + 停靠泊位防撞增强） | ✅ 已完成 (本轮归档) | **125/125 单测全绿**、**83/83 GLB PASS（累计 50 件次世代 PBR）**、**57 实体 · 53 科技 · 8 文明**、`data:lint --strict` **49/49 (100.0%)** 0 警告、`qa:visual` **8/8 PASS · 0 报错 · 0px 溢出**、**大文件告警 0** |
| **Wave 6** | **全库 100% 次世代 PBR 资产大一统 + 建筑自然融地渲染升级**（剩余 27 件建筑/精锐/投石机/道具 PBR 精雕 → 全库 **83/83 (100%)** 次世代齐平；6 张 **1024×1024** 高清无缝地表；Three.js 有机 FBM 融地土裙、接触阴影 AO、微浮雕地形与水面日照倒影） | ✅ 已完成 (本轮归档) | **125/125 单测全绿**、**83/83 GLB PASS (100% PBR 齐平)**、**6 张 1024px 地表**、`data:lint --strict` **49/49 (100.0%)**、`qa:visual` **全场景 0 报错**、**大文件告警 0** |
| **M8A** | **画质与体验质变：电影级光影(SSAO/黄金时刻) · 零闪烁 · 4 时代建筑/4 阶兵种蜕变 · 资源受损重构 · 防穿模 · 活体动态 · 核心 10 模型重制 · 智能 AI**（33° 黄金时刻 + 4096 阴影 + WebGL2 深度图 SSAO/色彩分级；消除建筑地面鼓包与全层 Z-fighting 闪烁；全 8 文明建筑 4 时代演化 + 兵种 4 阶可视换装；分层矿脉/摘果/锯木资源受损重构；单位/动物骨骼活体微动；静止单位软分离 + 近战/冲车贴边攻城 + 动物防穿建筑；AI 经济重平衡/多 TC/修城/齐推/主动战技；10 大高频核心资产旗舰重制） | ✅ 已完成 (本轮归档) | **136/136 单测全绿**、**83/83 GLB PASS**、`data:lint --strict` **49/49 (100.0%)**、`qa:visual` **8/8 PASS (124–236 FPS · 0 报错 · 0px 溢出)**、**大文件告警 0** |
| **M8B** | **8 大文明规则级大分化 · 经济/科技/军事/防御 4 新通用建筑 · 4 新通用兵种 + 早期特色替换兵 · 8 座文明专属特色建筑**（含全套 Blender 5.3 PBR 建模、声明式模拟机制、AI 流派适配与大厅/科技树/分类建造面板升级） | 🔄 进行中 | 100% 声明式零硬编码 + 100% 新模型 PBR 覆盖 + `qa:visual` 实机验收 |

---

## 2. 当前活跃工单（`docs/tasks/` — M8B 八文明非对称特色建筑与兵种建筑大扩编）

| 工单 | 主题 | 负责线 | 文件边界（严格零重叠） | 状态 |
| :--- | :--- | :--- | :--- | :---: |
| [TASK-051](./tasks/TASK-051-m8b-declarative-civ-auras-petard-and-ai.md) | 声明式 `buildingAura` 光环引擎 · 爆破自爆 · 步兵筑城 · 8 文明 AI 适配 | Codex 1 | `packages/sim/**` | 🔄 进行中 |
| [TASK-052](./tasks/TASK-052-m8b-blender-generic-buildings-and-units.md) | Blender 5.3 工厂 A：4 通用新建筑 + 6 新兵种（10 件旗舰 PBR `.glb`） | Codex 2 | `blender/gen_m8b_generic_pack.py` + 10 个新 `.glb` | 🔄 进行中 |
| [TASK-053](./tasks/TASK-053-m8b-blender-8-civ-unique-buildings.md) | Blender 5.3 工厂 B：8 大文明专属特色建筑（8 件地标级 PBR `.glb`） | Codex 3 | `blender/gen_m8b_civ_landmarks.py` + 8 个文明建筑 `.glb` | 🔄 进行中 |
| [TASK-054](./tasks/TASK-054-m8b-client-build-tabs-civ-showcase-and-fx.md) | 前端全链路：4 分类建造栏 · 文明专属档案/科技树 · 爆破火枪特效 · 影响圈 | Codex 4 | `packages/client/index.html`, `packages/client/src/**` | 🔄 进行中 |

### 3D 次世代 PBR 资产升级波次追踪（✅ 全库 83/83 + 6 张 1024px 地表 100% 齐平！）
- **Wave 1 (✅ M4A 已完工 · 8 件)**：`oak_tree`, `pine_tree`, `gold_mine`, `town_center_west_europe_dark`, `castle_west_europe_castle`, `villager`, `knight`, `archer`
- **Wave 2 (✅ M4B 已完工 · 10 件)**：`stone_gate`, `palisade_gate`, `trade_cart`, `neutral_market`, `outpost`, `king`（6 新高模）+ `stone_wall`, `watch_tower_feudal`, `stone_mine`, `spearman`（4 高反差重制）
- **Wave 3 (✅ M5 已完工 · 10 件)**：`house_west_europe_{dark,feudal}`, `barracks_west_europe_dark`, `archery_range_west_europe_feudal`, `stable_west_europe_feudal`, `lumber_camp_dark`, `mining_camp_dark`, `mill_dark`, `militia`, `scout_cavalry`
- **Wave 4 (✅ M6 已完工 · 10 件)**：`sheep`, `deer`, `berry_bush`, `palm_tree`, `farm`, `blacksmith_west_europe_feudal`, `market_west_europe_feudal`, `monastery_west_europe_castle`, `siege_workshop_west_europe_castle`, `sacred_site`
- **Wave 5 (✅ M7 已完工 · 12 件)**：`springald`, `bombard_cannon`, 其余 6 大非西欧文明城镇中心 (`town_center_*_dark`), `battering_ram`, `mangonel`, `monk`, `university_west_europe_castle`
- **Wave 6 (✅ 已完工 · 剩余全部 27 件 + 6 张 1024px 地表 + 建筑有机融地渲染 → 100% 全库大一统！)**：西欧封建/城堡/帝王主城 + 奇观 + 封建兵营/木栅栏 + 6 大文明民居（12）；8 大文明专属精锐 + 巨型投石机 + 掷矛/骑射（11）；圣物/木桥/巨岩/野花（4）+ 6 张 1024px 高清地表贴图 + Three.js 建筑自然融地与终极光影精修

---

## 3. 技术债与反“屎山”追踪清单

| 优先级 | 目标文件 / 问题 | 现状指标 | 状态 / 计划 |
| :---: | :--- | :---: | :--- |
| **P0** | `packages/data/src/packs/base/entities.ts` | ~~1,811 行~~ → 已拆为 7 个领域模块 | ✅ M3.5 清零 (`d48f268`) |
| **P0** | `packages/client/src/main.ts` | ~~1,679 行~~ → 已拆为 9 个 `app/` 控制器 | ✅ M3.5 清零 (`b9657da`) |
| **P0** | `packages/sim/src/engine.ts` | ~~1,301 行~~ → 已拆为 `engine/` 7 个核心模块 | ✅ M3.5 清零 (`0e88af6`) |
| **P1** | `trebuchet` 3D 模型与图标缺口 | `data:lint --strict` **40/40 (100.0%)** | ✅ M3.5 清零 (`0e88af6`) |
| **P1** | 长枪兵/弓箭手基础数值失衡 | `balance:lab` 4/6 兵种矩阵 **0 失衡告警** | ✅ M3.5 清零 (`d48f268`) |
| **P2** | `tools/squad-status` 反屎山自动体检 | 自动扫描 `>800 行` 源码与临时目录残留 | ✅ M3.5 清零 (`d48f268`) |
| **P1** | `packages/client/src/render/world-renderer.ts` | ~~946 行~~ → 已拆出 4 个活体演出模块，全仓 `>800 行` 告警 **`0`** | ✅ M3.8 清零 |

---

## 4. 已归档工单总览（`docs/tasks/archive/`）

| 工单 | 主题 | 负责线 | 状态 |
| :--- | :--- | :--- | :---: |
| [TASK-001](./tasks/archive/TASK-001-pathfinding-flowfield-orca.md) | HPA* + 流场 + ORCA 避障与阵型 | Codex 1 | ✅ |
| [TASK-002](./tasks/archive/TASK-002-fair-rms-generator.md) | 四模板公平随机地图生成器（RMS） | Codex 1 | ✅ |
| [TASK-003](./tasks/archive/TASK-003-hierarchical-tactical-ai.md) | 四层不作弊战术 AI + Arena 统计 | Codex 3 | ✅ |
| [TASK-004](./tasks/archive/TASK-004-blender53-dark-feudal-asset-pack.md) | 黑暗/封建首批 24 个 Blender 5.3 模型与贴图 | Codex 2 | ✅ |
| [TASK-005](./tasks/archive/TASK-005-scene-civs-castle-assets.md) | 概念先行生态、四文明建筑、四时代 TC 与城堡包 | Codex 2 | ✅ |
| [TASK-006](./tasks/archive/TASK-006-siege-unique-units-assets.md) | 三新文明建筑、大学奇观、攻城僧侣、8 精锐与石矿/浆果重制 | Codex 2 | ✅ |
| [TASK-007](./tasks/archive/TASK-007-siege-monk-relic-sim.md) | 攻城最小射程/溅射、防卫火力、僧侣圣物与数据驱动禁限 | Codex 1 | ✅ |
| [TASK-008](./tasks/archive/TASK-008-asymmetric-civ-ai-arena.md) | 八大非对称文明自适应 AI + Round-Robin Arena | Codex 3 | ✅ |
| [TASK-009](./tasks/archive/TASK-009-aaa-ui-and-visual-art-direction.md) | 羊皮纸×墨绿 AAA UI 重构 + 3D 光影/地台/迷雾/高低坡平滑移动 | Codex 4 | ✅ |
| [TASK-010](./tasks/archive/TASK-010-sim-debug-godmode-scenarios.md) | 确定性 `debug_*` 神模式指令 + 5 大一键沙盒场景 | Codex 1 | ✅ |
| [TASK-011](./tasks/archive/TASK-011-fast-incremental-asset-pipeline.md) | Blender `--only` 极速增量构建 + 3 秒单体审片卡 | Codex 2 | ✅ |
| [TASK-012](./tasks/archive/TASK-012-fast-verify-and-visual-qa-cli.md) | 2 秒快检 `verify:fast` + 16 秒多视角视觉巡检 `qa:visual` | Codex 3 | ✅ |
| [TASK-013](./tasks/archive/TASK-013-balance-lab-and-data-lint.md) | 等造价兵种克制实验室 `balance:lab` + 数据体检 `data:lint` | Codex 1 | ✅ |
| [TASK-014](./tasks/archive/TASK-014-replay-doctor-scaffold-squad-status.md) | 录像医生 `replay:doctor` + 脚手架 `pack:scaffold` + 总控 `squad:status` | Codex 3 | ✅ |
| [TASK-015](./tasks/archive/TASK-015-refactor-sim-engine.md) | 拆解 `packages/sim/src/engine.ts` 为职责清晰的 `engine/` 模块 | Codex 1 | ✅ |
| [TASK-016](./tasks/archive/TASK-016-trebuchet-100pct-assets.md) | 补齐 `trebuchet` 巨型配重投石机，实现 40/40 (100%) 资产覆盖 | Codex 2 | ✅ |
| [TASK-017](./tasks/archive/TASK-017-split-entities-balance-and-squad-lint.md) | 拆解 `entities.ts` + 克制三角平衡修正 + `squad:status` 大文件/临时目录告警 | Codex 3 | ✅ |
| [TASK-018](./tasks/archive/TASK-018-refactor-client-main.md) | 拆解 `packages/client/src/main.ts` 为 9 个 `app/` 控制器模块 | Codex 4 | ✅ |
| [TASK-019](./tasks/archive/TASK-019-living-gather-reach-and-roles.md) | 村民贴边交互不打空气、职业角色与资源倒地状态 | Codex 1 | ✅ |
| [TASK-020](./tasks/archive/TASK-020-living-world-props-kit.md) | 6 个轻量活体世界 3D 道具（树桩、脚手架、4 类携物） | Codex 2 | ✅ |
| [TASK-021](./tasks/archive/TASK-021-wildlife-wander-and-living-sandbox.md) | 野生动物确定性温和漫游与 `eco_stress` 活体沙盒 | Codex 3 | ✅ |
| [TASK-022](./tasks/archive/TASK-022-living-world-visuals-and-renderer-slim.md) | 活体世界 3D 演出升级 + `world-renderer.ts` 瘦身清零大文件告警 | Codex 4 | ✅ |
| [TASK-023](./tasks/archive/TASK-023-m4-diplomacy-tribute-victory.md) | 动态外交三态 · 进贡 · 盟友视野 · 奇观/圣物/弑君多模式胜利 | Codex 1 | ✅ |
| [TASK-024](./tasks/archive/TASK-024-nextgen-pbr-hero-assets-remaster.md) | Blender 5.3 次世代 PBR 管线 + 8 大王牌资产精雕重制（3× 预算） | Codex 2 | ✅ |
| [TASK-025](./tasks/archive/TASK-025-m4-trade-gates-repair-bell.md) | 贸易马车/中立商驿 · 动态物价 · 城门锁定 · 修理 · 警钟 · 自动续耕 | Codex 3 | ✅ |
| [TASK-026](./tasks/archive/TASK-026-nextgen-threejs-cinematic-rendering.md) | Three.js 电影级渲染升维（PMREM IBL/Bloom/云影/3D 草浪/融地贴花） | Codex 4 | ✅ |
| [TASK-027](./tasks/archive/TASK-027-audio-music-and-foley-overhaul.md) | 次世代 Web Audio 动态中世纪配乐 + 混响母线 + 多层拟真拟音 + 音量设置 | Codex 1 | ✅ |
| [TASK-028](./tasks/archive/TASK-028-assets-wave2-m4-bespoke-and-seam-remaster.md) | 3D 资产 Wave 2：6 个 M4 专属 PBR 高模 + 4 个高反差旧资产重制 | Codex 2 | ✅ |
| [TASK-029](./tasks/archive/TASK-029-m4-frontend-diplomacy-trade-controls.md) | M4 前端实操闭环（多方大厅/外交进贡/拖拽拉墙/警钟/修理/城门/贸易/结算） | Codex 3 | ✅ |
| [TASK-030](./tasks/archive/TASK-030-vfx-polish-gates-terrain-microrelief.md) | 3D 视觉精修（精致粒子/城门开关动画/信号光柱/地形微法线/4 方小地图） | Codex 4 | ✅ |
| [TASK-031](./tasks/archive/TASK-031-m5-autopilot-tactics-and-slope-build.md) | 主控 AI 随时托管 · 陡崖禁建 · 招降/冲锋/拒马/侧背/老兵/夺羊/轰地 | Codex 1 | ✅ |
| [TASK-032](./tasks/archive/TASK-032-assets-wave3-town-and-starter-units-pbr.md) | 3D 资产 Wave 3：主城日常建筑 & 民兵/轻骑 10 件次世代 PBR 升维 | Codex 2 | ✅ |
| [TASK-033](./tasks/archive/TASK-033-m5-two-epic-maps-upgrades-and-autopilot-ui.md) | 《霜脊高地》《丝路绿洲》2 张史诗新图 · 9 项兵种升级线 · AI 托管前端闭环 | Codex 3 | ✅ |
| [TASK-034](./tasks/archive/TASK-034-building-slope-plinth-and-m5-visuals.md) | 根治不平地形建筑穿模（石砌挡土台基）· M5 战法视觉 · 雪原/沙漠增强 | Codex 4 | ✅ |
| [TASK-035](./tasks/archive/TASK-035-m6-farm-cap-influence-civ-hooks-sacred-sites.md) | 一田一农 · 采食梯度 · 空间影响圈协同 · 通用 `EffectHook` 执行器 · 神圣遗址 · 分权 AI | Codex 1 | ✅ |
| [TASK-036](./tasks/archive/TASK-036-assets-wave4-sheep-eco-midgame-buildings-sacred-site.md) | 3D 资产 Wave 4：绵羊/鹿/浆果/棕榈/农田 + 中盘四大建筑 + 神圣遗址 10 件 PBR 精雕 | Codex 2 | ✅ |
| [TASK-037](./tasks/archive/TASK-037-m6-civ-asymmetry-auto-farm-ring-co-commander-ui.md) | 8 文明规则 `hooks` 配置 · 地图神圣遗址 · 磨坊吸附农田圈 · 分权 AI 副官 UI | Codex 3 | ✅ |
| [TASK-038](./tasks/archive/TASK-038-m6-influence-rings-sacred-site-and-civ-fx.md) | 建筑空间影响圈虚环 · 神圣遗址占领圣环与进度 · 文明特效反馈 · 小地图星标 | Codex 4 | ✅ |
| [TASK-039](./tasks/archive/TASK-039-m7-age-branches-edicts-abilities-ram-garrison.md) | 时代双路线晋升 · 帝国威望与敕令 · 主动战技 · 冲车进驻加速 · 重弩/加农炮弹道 | Codex 1 | ✅ |
| [TASK-040](./tasks/archive/TASK-040-assets-wave5-new-siege-6-civ-tcs-and-late-pbr.md) | 3D 资产 Wave 5：重弩炮/加农炮 + 6 大非西欧文明主城 + 冲车/投石车/僧侣/大学 12 件 PBR | Codex 2 | ✅ |
| [TASK-041](./tasks/archive/TASK-041-m7-age-branch-ui-edicts-abilities-sfx-and-ai.md) | 时代双路线弹窗 · 威望敕令栏 · 战技 `[F]` 与冲车进驻交互 · 炮鸣号角音效 · AI 适配 | Codex 3 | ✅ |
| [TASK-042](./tasks/archive/TASK-042-m7-ability-auras-cannonball-vfx-and-edict-fx.md) | 主动战技 3D 光环 · 加农炮炽热弹道与冲击波 · 冲车满载徽记 · 敕令金光脉冲 | Codex 4 | ✅ |
| [TASK-043](./tasks/archive/TASK-043-wave6a-12-remaining-buildings-and-wonder-pbr.md) | Wave 6A：剩余全部 12 栋建筑与世界奇观次世代 PBR 精雕 | Codex 1 | ✅ |
| [TASK-044](./tasks/archive/TASK-044-wave6b-8-unique-elites-trebuchet-and-units-pbr.md) | Wave 6B：8 大文明精锐 + 巨型投石机 + 掷矛/骑射 11 件 PBR 精雕 | Codex 2 | ✅ |
| [TASK-045](./tasks/archive/TASK-045-wave6c-relic-bridge-props-and-1024px-terrain-textures.md) | Wave 6C：圣物/木桥/巨岩/野花 4 件 + 6 张 1024×1024 高清无缝地表贴图 | Codex 3 | ✅ |
| [TASK-046](./tasks/archive/TASK-046-wave6d-threejs-full-pbr-lighting-terrain-water-polish.md) | Wave 6D：Three.js 建筑有机融地土裙、1024px 微浮雕地形、水面光学与 PBR 精修 | Codex 4 | ✅ |
| [TASK-047](./tasks/archive/TASK-047-m8a-anti-clipping-physics-and-smart-ai.md) | M8A：物理防穿模引擎革命（静止软分离/贴边攻城/动物防穿）+ 智能 AI 战术内政大升级 | Codex 1 | ✅ |
| [TASK-048](./tasks/archive/TASK-048-m8a-core-10-assets-remaster-and-animal-rigs.md) | M8A：核心高频 10 大资产旗舰重制 + 动物真骨骼动画 + 资源分层子网格 | Codex 2 | ✅ |
| [TASK-049](./tasks/archive/TASK-049-m8a-age-unit-evolution-resource-fx-and-living-motion.md) | M8A：全文明 4 时代建筑蜕变 + 兵种 4 阶换装 + 资源受损重构 + 活体生物动态 | Codex 3 | ✅ |
| [TASK-050](./tasks/archive/TASK-050-m8a-cinematic-lighting-ssao-and-zero-flicker.md) | M8A：电影级光影大换血（黄金时刻/4096 阴影/SSAO/色彩分级）+ 根治地面鼓包与全层闪烁 | Codex 4 | ✅ |
