# AGENTS.md — 《代号：帝国 (Project Empire)》双 AI 工程宪法

本文件是 **Antigravity** 与 **Codex** 在本仓库协作开发时的最高工程准则。任何新功能、算法、建模脚本或修复都必须严格遵守本文件规定的模块边界、确定性红线与验证流程。

---

## 1. 仓库定位与双 AI 分工边界

| 角色 | 主导模块 | 核心职责 |
| :--- | :--- | :--- |
| **Antigravity** | `packages/contracts`, `packages/data`, `packages/client`, `docs/`, 全局集成 | 契约维护、内容包 Schema、ECS/核心玩法状态机、Three.js 渲染/Shader/迷雾、微操与 HUD、音效、浏览器实机验收、编写任务工单 |
| **Codex** | `packages/sim` 算法子系统, `packages/assets-gen`, `tools/` 算法压测 | HPA*/流场/ORCA 避障与阵型、公平随机地图生成器（RMS）、四层智能 AI、Blender 5.3.0 参数化 3D 模型与动画脚本、风格化无缝贴图与 2D 图标/UI 美术 |

### 模块依赖红线（严格 DAG，禁止反向或循环依赖）
```text
@empire/contracts   (零内部依赖，纯类型 + Zod Schema)
        ▲
@empire/math        (依赖 contracts；定点数学 / PRNG / 空间索引 / 确定性哈希)
        ▲
@empire/data        (依赖 contracts；可拓展内容包 ContentPack 与注册表编译)
        ▲
@empire/sim         (依赖 contracts, math, data；100% 无头确定性模拟核，严禁引用 DOM / WebGL / Three.js)
        ▲
@empire/client      (依赖 contracts, math, data, sim；Vite + Three.js 渲染、Web Worker 宿主、微操、HUD、音效)
```

---

## 2. 六条不可违背的工程红线

1. **模拟核 100% 确定性（Determinism Law）**：
   * 在 `packages/math` 与 `packages/sim` 中，**严禁调用 `Math.random()`、`Date.now()`、`performance.now()` 或依赖非确定性集合遍历顺序**。
   * 所有位置、速度、距离计算在权威状态中统一使用 **32 位整型定点数（1 逻辑瓦片 = `1000` 毫瓦片 `MILLI_TILE`）** 与 `@empire/math` 提供的 `SeededRng` / 查表三角函数（LUT）。
   * 每新增或修改模拟逻辑，必须保证 `pnpm sim:arena --matches 2 --ticks 600` 的重放一致性（相同种子 + 相同指令，最终 `stateHash` 100% 相同）。
2. **零硬编码内容规则（Zero Hardcoded Civ/Unit Branching）**：
   * 禁止在 `packages/sim` 中写 `if (civId === 'xuanyao')` 或 `if (defId === 'knight')` 类特判。
   * 文明被动、时代解锁、科技加成、单位替换必须通过 `@empire/data` 的 `ContentPack`、`StatModifier`、`EffectHook` 与 `ArmorClasses` 标签系统表达。
3. **契约先行（Contract-First）**：
   * 任何跨包通信数据结构（`SimCommand`、`RenderSnapshot`、`SimEvent`、`ContentPack`、`AssetManifest`、`MapDocument`、`IAIController`）必须先定义在 `packages/contracts` 并同步更新 Zod Schema。
4. **AI 不作弊原则（Fog-of-War Honesty）**：
   * 所有 `IAIController` 实现只能读取经战争迷雾过滤后的 `PlayerView`，输出标准 `SimCommand`，不得直接读写 `World` 内部敌方未探索实体状态（除非显式开启测试用调试标志）。
5. **资产优雅降级（Asset Decoupling）**：
   * `packages/client` 通过 `assets/manifest.json` 解析 3D `.glb` 与 2D 贴图，缺失资产时必须自动降级到通用时代模型或程序几何占位，严禁抛未捕获异常阻塞游戏运行。
6. **严守 TypeScript 严格模式**：
   * 全仓库启用 `strict: true` 与 `noUncheckedIndexedAccess: true`，禁止新增 `@ts-ignore` 或无理由 `any`。

---

## 3. Blender 5.3.0 本地资产管线规范

本机 Blender 安装路径（默认探测顺序：`BLENDER_BIN` 环境变量 → Steam 默认路径 → PATH）：
* **路径**：`F:\SteamLibrary\steamapps\common\Blender\blender.exe`
* **版本**：**Blender 5.3.0**

### Blender 5.x Python API 强制注意点（防止旧版 3.x 脚本报错）
1. **Principled BSDF 端口**：禁止使用已移除的旧名（如 `Specular`、`Subsurface Color`、`Transmission`）；使用 4.x/5.x 标准名称（`Base Color`、`Metallic`、`Roughness`、`IOR`、`Specular IOR Level`、`Coat Weight`、`Emission Color`、`Emission Strength`、`Alpha`）。
2. **平滑着色**：禁止调用已废弃的 `mesh.use_auto_smooth = True`；通过 `for p in mesh.polygons: p.use_smooth = False/True` 或按法线角分割/倒角修改器控制硬边风格化切面。
3. **动作与动画导出**：为动作兼容 Blender 4.4+/5.x Slotted Actions，优先使用高阶 API `obj.keyframe_insert(...)` 写入关键帧，或在操作 FCurves 时通过 `packages/assets-gen/blender/common_utils.py` 提供的兼容辅助函数处理。
4. **坐标系与原点**：建模完成后统一执行 Apply Transform，使 **底面几何中心位于 `(0, 0, 0)`**，glTF 导出开启 `export_yup=True`（导出后为 glTF 标准 `+Y` 向上、`+Z` 朝前），**`1.0 Blender meter = 1.0 logical tile`**。
5. **阵营色材质槽**：所有可随玩家阵营变色的部件（旗帜、屋顶饰带、盾牌、披风）必须使用名为 **`MAT_TEAM_COLOR`** 的独立材质槽；Three.js 加载时自动替换为带 `uTeamColor` 的实例化/共享材质。
6. **强制校验**：任何新生成的 `.glb` 必须通过 `pnpm assets:validate` 校验（检查 GLB 头、节点原点偏移、尺度包络、三角面数预算、`MAT_TEAM_COLOR` 规范与动画名称）。

---

## 4. 标准开发与验收命令

```bash
# 安装依赖
pnpm install

# 全仓库类型检查（TypeScript Project References）
pnpm typecheck

# 运行全套单元测试
pnpm test

# 运行无头确定性仿真与重放哈希校验
pnpm sim:arena --matches 2 --ticks 600

# 使用 Blender 5.3.0 批量构建 3D .glb 资产并生成 manifest.json
pnpm assets:build

# 校验已生成的 .glb 资产是否符合合同
pnpm assets:validate

# 启动开发服务器（浏览器实机体验）
pnpm dev

# 一键全量验收（提交/合并前必跑）
pnpm verify
```

---

## 5. 文档索引与任务工单

* 玩法与数值总设：[docs/GDD.md](./docs/GDD.md)
* 技术架构与拓展规范：[docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)
* 美术与 Blender 5.3 资产合同：[docs/ASSET_PIPELINE.md](./docs/ASSET_PIPELINE.md)
* 里程碑与验收标准：[docs/MILESTONES.md](./docs/MILESTONES.md)
* 可直接派发的独立任务工单：[docs/tasks/](./docs/tasks/)
