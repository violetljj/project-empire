# TASK-092 — 调试与检阅利器升级：`F9` AI 实时策略透视 + `8×` 观战倍速 + 两大全新沙盒场景（时代跃迁阅兵 / M10A AI 对抗）

- **负责人**：Codex 2
- **所属阶段**：M10 调试与观战工具升级（让玩家与开发者 1 秒在浏览器实机检阅 AI 个性化策略、M10A 系统与建筑/单位时代演进！）

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改/新建以下完全隔离的文件**：
  - `packages/sim/src/scenarios/**`（新增 2 个沙盒场景与注册）
  - `packages/client/src/ui/dev-drawer.ts`、`packages/client/src/ui/dev-drawer.css`
  - `packages/client/src/app/session-controller.ts`（仅若需支持 `8×` 模拟倍速按钮/快捷切换，保持极小改动！）与 `packages/client/index.html`（仅若需给速度条增加 `8×` 按钮）
- **绝对禁止修改**：`packages/client/src/render/**`（Codex 4 正在 `TASK-090`）、`packages/client/src/audio/**`、`packages/sim/src/ai/**`（Codex 5 正在 `TASK-089`）、`packages/sim/src/systems/**`、`packages/data/**`（Codex 3 正在 `TASK-080`）、`packages/assets-gen/**`（Codex 1 正在 `TASK-091`）。
- **严禁执行 `git commit`**。

---

## 1. 核心交付内容

### 1.1 两大高价值一键沙盒场景（`packages/sim/src/scenarios/**`）
请先速览现有 `packages/sim/src/scenarios/` 的注册方式，新增 2 个支持 `?scenario=<id>&dev=1` 与 `F9` 按钮一键跳转的沙盒：
1. **`age_evolution`（时代跃迁与奇观阅兵场）**：
   - 在开阔平地分列展示从黑暗到帝王的核心建筑与兵种：西欧/异域城镇中心、`5×5` 帝国奇观、6 座升代地标、富金矿/富石矿、古商道驿站，以及步兵/长枪/弓手/骑士/8 文明特色精锐，预备充足资源与已研关键升级科技，方便 1 秒直达肉眼检阅 `TASK-090` / `TASK-091` / `TASK-085` 全部视觉成果！
2. **`m10a_duel`（高级 AI 个性化对决观察场）**：
   - 开局即安排两名不同文明（如 `steppe_khanate` vs `aurelian_empire` 或 `xuanyao_dynasty` vs `aegis_kingdom`）的 `grandmaster` AI 对抗，视野默认可按 `F9` 切全图透视，地图中线明确布置富矿与古商道驿站，方便 1 秒打开浏览器用 `4× / 8×` 倍速实时观摩 AI 运营、切国策、建地标、抢驿站与战术拉扯！

### 1.2 `F9` 调试台新增「AI 实时策略透视」与 `8×` 观战倍速（`dev-drawer.ts`）
- 在 `F9` 神模式调试抽屉中新增紧凑可读的 **「AI 实时态势面板」**：
  - 按玩家列出：文明名、当前时代、人口/上限、资源库存、**经济政策（`economicPolicyId`）**、**繁荣度档位（`prosperityTier` / 分数）**、**已采纳信条（`doctrineId`）**、**最新副官/AI 决策动作（`autopilotStatus`）**、当前得分与已研科技数；
  - 全部数据直接读取现有 `RenderSnapshot.players`（零改动模拟核！）；
  - 新增 **`8×`** 观战加速档位（仅在开启 `F9` 调试台或顶栏速度栏紧凑新增，务必确保 `1280×800` 与 `1024×768` 依然 **`0px` 溢出**！）；
  - 把新建的 `age_evolution` 与 `m10a_duel` 接入 `F9` 一键场景切换按钮群！

---

## 2. 验证与交付标准

1. 运行类型检查与测试：
   ```bash
   pnpm --filter @empire/sim exec tsc --noEmit
   pnpm --filter @empire/client exec tsc --noEmit
   pnpm exec vitest run packages/sim/tests/sandbox.test.ts
   ```
2. 跑快速浏览器巡检验证两个新场景与 `1024×768` 零溢出零报错：
   ```bash
   pnpm qa:visual --only main,narrow --extra-scenarios age_evolution
   ```
3. 回复时汇总新增场景、AI 透视面板与 `qa:visual` 实测结果，严禁 `git commit`。
