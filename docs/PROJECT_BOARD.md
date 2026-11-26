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
| **M3.5** | **反屎山结构重构 & 首批平衡修正**（拆解 3 个超千行上帝文件 + 补齐 `trebuchet` 资产 + 修复长枪兵/弓手平衡 + `squad:status` 大文件告警） | ✅ 已完成 (本轮归档) | **68/68 GLB PASS**、**85/85 单测全绿**、`data:lint --strict` **40/40 (100%)** 0 警告、`qa:visual` **196.3 FPS**、克制三角 0 失衡告警 |
| **M3.8** | **活体世界交互与表现细节**（村民贴身互动不打空气、树木倾倒/矿产塌缩/动物倒地、村民职业工具与携物装束、真实脚手架建造、建筑 4 阶战损燃烧坍塌、单位受击闪与完整死亡动画、城镇烟火微风 + `world-renderer.ts` 瘦身） | 🔄 进行中 (`TASK-019..022`) | 彻底消灭“打空气/纸片感”，大文件告警清零，详见 [INNOVATION_GAMEPLAY_BLUEPRINT.md](./INNOVATION_GAMEPLAY_BLUEPRINT.md) |
| **M4** | **战爽度与现代微操**（`BuffInstance` 原语 + 冲锋/拒马/侧背/高地射程/浅滩木桥/密林伏击/百战老兵/农田吸附/右键弧线阵） | 📋 已规划 | 详见 [INNOVATION_GAMEPLAY_BLUEPRINT.md](./INNOVATION_GAMEPLAY_BLUEPRINT.md) |
| **M5** | **中盘战略博弈**（`Zone/Aura` 原语 + 中立据点/古典疆域线/时代双地标/帝国敕令/城门登墙） | 📋 已规划 | 详见 [INNOVATION_GAMEPLAY_BLUEPRINT.md](./INNOVATION_GAMEPLAY_BLUEPRINT.md) |
| **M6** | **八文明灵魂机制 & 战地旗手**（`AbilityDef` + `EffectHook` 零硬编码） | 📋 已规划 | 详见 [INNOVATION_GAMEPLAY_BLUEPRINT.md](./INNOVATION_GAMEPLAY_BLUEPRINT.md) |
| **M7** | **动态四季/霜冬冰河 & 帝国肉鸽远征模式** | 📋 已规划 | 详见 [INNOVATION_GAMEPLAY_BLUEPRINT.md](./INNOVATION_GAMEPLAY_BLUEPRINT.md) |

---

## 2. 当前活跃工单（`docs/tasks/` — M3.8 活体世界交互与演出升级）

| 工单 | 主题 | 负责线 | 文件边界（严格零重叠） | 状态 |
| :--- | :--- | :--- | :--- | :---: |
| [TASK-019](./tasks/TASK-019-living-gather-reach-and-roles.md) | 村民贴身交互距离、职业角色与资源倒地状态 | Codex 1 | `packages/sim/src/systems/{economy,movement}.ts`, `engine/snapshot-builder.ts` | 🔄 进行中 |
| [TASK-020](./tasks/TASK-020-living-world-props-kit.md) | 6 个轻量活体道具 GLB（树桩/脚手架/4 类携物） | Codex 2 | `packages/assets-gen/**`, `public/assets/**` | 🔄 进行中 |
| [TASK-021](./tasks/TASK-021-wildlife-wander-and-living-sandbox.md) | 野生动物温和漫游 + `eco_stress` 活体沙盒 | Codex 3 | `packages/sim/src/systems/wildlife.ts`, `engine.ts`, `sandbox-scenarios.ts` | 🔄 进行中 |
| [TASK-022](./tasks/TASK-022-living-world-visuals-and-renderer-slim.md) | 活体世界 3D 演出升级 + `world-renderer.ts` 瘦身 `<700 行` | Codex 4 | `packages/client/src/render/**`, `app/entity-presentation.ts` | 🔄 进行中 |

---

## 3. 技术债与反“屎山”追踪清单

| 优先级 | 目标文件 / 问题 | 现状指标 | 状态 / 计划 |
| :---: | :--- | :---: | :--- |
| **P0** | `packages/data/src/packs/base/entities.ts` | ~~1,811 行~~ → 已拆为 7 个领域模块 | ✅ M3.5 清零 (`d48f268`) |
| **P0** | `packages/client/src/main.ts` | ~~1,679 行~~ → 已拆为 9 个 `app/` 控制器 | ✅ M3.5 清零 (`b9657da`) |
| **P0** | `packages/sim/src/engine.ts` | ~~1,301 行~~ → 已拆为 `engine/` 7 个核心模块 | ✅ M3.5 清零 |
| **P1** | `trebuchet` 3D 模型与图标缺口 | `data:lint --strict` **40/40 (100.0%)** | ✅ M3.5 清零（68/68 GLB PASS） |
| **P1** | 长枪兵/弓箭手基础数值失衡 | `balance:lab` 4/6 兵种矩阵 **0 失衡告警** | ✅ M3.5 清零 (`d48f268`) |
| **P2** | `tools/squad-status` 反屎山自动体检 | 自动扫描 `>800 行` 源码与临时目录残留 | ✅ M3.5 清零 (`d48f268`) |
| **P1** | `packages/client/src/render/world-renderer.ts` | **946 行**（当前全仓库唯一 `>800 行` 文件） | 📋 随 M3.8 拆出资源动态/建筑战损/村民装束模块，压至 `< 700 行` |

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
