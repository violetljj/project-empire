# 《代号：帝国 (Project Empire)》项目总控看板 (PROJECT BOARD)

> 本文件是整个仓库的**唯一实时进度看板**：记录里程碑进展、已归档工单、当前待办/进行中工单、技术债（超大文件拆解计划）与自动化平衡预警。每次里程碑验收提交后必须同步更新。

---

## 1. 里程碑全景状态

| 里程碑 | 主题 | 状态 | 关键验收指标 |
| :--- | :--- | :---: | :--- |
| **M0** | Monorepo 骨架、契约、确定性内核、基础 3D 渲染 | ✅ 已完成 (`d004ad1`) | 5 包 DAG、定点数学、基础建造采集 |
| **M1** | HPA*/流场/ORCA 寻路、24 个 Blender 5.3 模型、微操与音效 | ✅ 已完成 (`10c358b`) | 210 人过门不卡死、骨骼动画、4 贴图地形 |
| **M2** | 8 大非对称文明、44 科技、公平 RMS、4 层 AI、46 个精品模型 | ✅ 已完成 (`e59c3cf`) | 100×128² 地图认证、35/35 单测、46 GLB |
| **M3** | 攻城/僧侣/圣物、67 模型、AAA 羊皮纸×墨绿 UI、高低坡平滑移动 + 全套极速复用工具链 | ✅ 已完成（本次提交） | **67/67 GLB PASS**、**80+ 单测全绿**、`qa:visual` 7/7 零报错 **193 FPS**、10 个复用工具 |
| **M3.5** | **反屎山结构重构 & 首批平衡修正**（拆解 3 个超千行上帝文件 + 补齐 `trebuchet` 资产 + 修复长枪兵/弓手平衡） | 🔜 下一顺位（推荐先做） | 消除 >800 行源码文件、`data:lint` 100% 资产覆盖、克制三角回归健康 |
| **M4** | **战爽度与现代微操**（`BuffInstance` 原语 + 冲锋/拒马/侧背/高地射程/浅滩木桥/密林伏击/百战老兵/农田吸附/右键弧线阵） | 📋 已规划 | 详见 [INNOVATION_GAMEPLAY_BLUEPRINT.md](./INNOVATION_GAMEPLAY_BLUEPRINT.md) |
| **M5** | **中盘战略博弈**（`Zone/Aura` 原语 + 中立据点/古典疆域线/时代双地标/帝国敕令/城门登墙） | 📋 已规划 | 详见 [INNOVATION_GAMEPLAY_BLUEPRINT.md](./INNOVATION_GAMEPLAY_BLUEPRINT.md) |
| **M6** | **八文明灵魂机制 & 战地旗手**（`AbilityDef` + `EffectHook` 零硬编码） | 📋 已规划 | 详见 [INNOVATION_GAMEPLAY_BLUEPRINT.md](./INNOVATION_GAMEPLAY_BLUEPRINT.md) |
| **M7** | **动态四季/霜冬冰河 & 帝国肉鸽远征模式** | 📋 已规划 | 详见 [INNOVATION_GAMEPLAY_BLUEPRINT.md](./INNOVATION_GAMEPLAY_BLUEPRINT.md) |

---

## 2. 当前活跃工单（`docs/tasks/` — M3.5 反屎山与品质清零局）

| 工单 | 主题 | 负责线 | 文件边界（严格零重叠） | 状态 |
| :--- | :--- | :--- | :--- | :---: |
| [TASK-015](./tasks/TASK-015-refactor-sim-engine.md) | 拆解 `engine.ts` (1,213 行 → ≤ 450 行) | Codex 1 | `packages/sim/src/engine.ts`, `engine/**` | 🔄 进行中 |
| [TASK-016](./tasks/TASK-016-trebuchet-100pct-assets.md) | 补齐 `trebuchet` 巨型投石机（100% 资产覆盖） | Codex 2 | `packages/assets-gen/**`, `public/assets/**` | 🔄 进行中 |
| [TASK-017](./tasks/TASK-017-split-entities-balance-and-squad-lint.md) | 拆解 `entities.ts` + 克制三角平衡 + `squad:status` 大文件告警 | Codex 3 | `packages/data/src/packs/base/entities*`, `tools/squad-status/**` | 🔄 进行中 |
| [TASK-018](./tasks/TASK-018-refactor-client-main.md) | 拆解 `main.ts` (1,559 行 → ≤ 450 行) | Codex 4 | `packages/client/src/main.ts`, `app/**` | 🔄 进行中 |

---

## 3. 技术债与反“屎山”拆解清单（M3.5 治理重点）

在进入 M4 大规模新机制开发前，仓库扫描发现以下 **3 个超千行文件** 和 **2 处小缺口**，建议在 M3.5 顺手一次清零，避免后续滚雪球：

| 优先级 | 目标文件 / 问题 | 现状指标 | 拆解 / 修复计划 |
| :---: | :--- | :---: | :--- |
| **P0** | `packages/data/src/packs/base/entities.ts` | **1,804 行** | 拆分为 `entities/{buildings,units,unique-units,nature,index}.ts`，按职责管理 |
| **P0** | `packages/client/src/main.ts` | **1,559 行** | 拆分为 `hud-controller.ts`、`input-controller.ts`、`session-controller.ts` 与精简入口 `main.ts`（均 ≤ 450 行） |
| **P0** | `packages/sim/src/engine.ts` | **1,213 行** | 拆分为 `command-dispatcher.ts`、`snapshot-builder.ts` 与核心调度 `engine.ts` |
| **P1** | `trebuchet` 3D 模型与图标缺口 | `data:lint` 覆盖 39/40 (97.5%) | 派 Codex 2 用 `--only trebuchet` 补齐巨型配重投石机，达成 **100% 资产覆盖** |
| **P1** | 长枪兵/弓箭手基础数值失衡 | `balance:lab` 检出：长枪兵 6/6 (100%)，弓箭手 0/6 (0%) | 调整 `spearman` / `archer` 护甲、单价或攻速，使 `balance:lab` 克制三角全部落在健康区间 |
| **P2** | `tools/squad-status` 反屎山自动体检 | 目前查分区改动与资产 | 追加 `> 800 行` 源码文件体积告警与临时文件残留扫描 |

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
