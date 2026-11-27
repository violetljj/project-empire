# TASK-090 — 全建筑与全兵种「随文明时代与科技晋升」可见外观演进系统

- **负责人**：Codex 4（待 `TASK-087` 音效完工后立即接棒）
- **所属阶段**：M10 视觉沉浸与时代仪式感升级
- **背景与痛点（代码审计实锤）**：
  当前 `packages/client/src/render/evolution-visuals.ts` 存在 3 个明显短板导致玩家感受不到“建筑和单位随升级变化”：
  1. **致命 Bug（第 174 行）**：`if (entity.kind === 'building' && entity.age !== 'dark' ...)` 在建筑首次创建时判定——所有黑暗时代建造的建筑（城镇中心、房屋、兵营、磨坊、伐木场等）**永久不会挂载 `EvolutionRig`**，升到帝王时代也纹丝不动！
  2. **非军事单位零演进**：村民与贸易马车被直接跳过，升到城堡/帝王时代或研究完手推车/重装商队后外观毫无变化；
  3. **兵种外观演进过于趋同且不响应时代**：步兵、长枪兵、弓手、骑兵全部套用完全相同的几颗通用球/披风，且忽略文明时代（`entity.age`），辨识度不够鲜明。

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `packages/client/src/render/**`**（重点 `evolution-visuals.ts`、`world-renderer.ts`，如需拆子模块可建 `packages/client/src/render/evolution-kits.ts` ≤ 350 行防止上帝文件！）。
- **绝对禁止修改 `packages/sim/**`、`packages/contracts/**`、`packages/data/**`、`packages/assets-gen/**`、`tools/**`**。
- **性能红线**：严禁拖慢 FPS（所有演进配件必须沿用 `mergeGeometries` 按材质合批、共享材质、零每帧分配，`main` 保持 `> 170 FPS`、`siege_battle` 保持 `> 150 FPS`！）。
- **严禁执行 `git commit`**。

---

## 1. 核心交付内容

### 1.1 修复建筑演进挂载 Bug + 实时高阶模型热替换（`world-renderer.ts` + `evolution-visuals.ts`）
- **修复黑暗时代建筑永不演进 Bug**：所有合资格建筑从 `dark` 时代起即挂载 `EvolutionRig`（`tier = 0` 时零网格零开销），一旦玩家晋升封建（`tier 1`）→ 城堡（`tier 2`）→ 帝王（`tier 3`），**立刻触发金色升级流光脉冲 + 动态切换对应时代的建筑饰件**！
- **多时代 GLB 实时热替换核查**：检查 `world-renderer.ts` 在 `entity.age` 发生变化时，若 `AssetManager.resolveModelVariant(entity.defId, entity.archStyle, entity.age, entity.id)` 解析出**新的高阶时代 `.glb` 模型**（例如西欧 TC 4 时代、房屋/兵营 2–3 时代、以及 Codex 1 正在 `TASK-091` 制作的 6 大异域文明城堡时代城镇中心！），必须**立刻无闪烁无缝替换该建筑的 3D 模型**并重新对齐 `EvolutionRig` 与金色晋升特效！
- **建筑 4 时代鲜明层次演进（兼容异域文明 `archStyle` 配色！）**：
  - `Dark (0)`：质朴原木与茅草基调；
  - `Feudal (1)`：四角石砌墙角石（quoins）、青铜屋脊尖顶、单面垂挂阵营旗；
  - `Castle (2)`：大理石柱头与底座饰边、暖光壁灯（夜间/高对比极美）、双面阵营长幡、华丽屋脊青铜球冠；
  - `Imperial (3)`：双层鎏金屋脊尖塔与鹰徽、宽金边皇家垂幅、暖金壁灯群与庄严石基装饰（同时按 `archStyle` 微调金/青铜/玉石点缀色调，避免东亚/沙漠/中美洲建筑贴上违和西欧元素！）。

### 1.2 全兵种分职业可见演进（`evolution-kits.ts` + `evolution-visuals.ts`）
把原单一 `soldier` 扩展为 **6 种清晰可辨的职业演进套件**，并综合计算 `tier = min(3, Math.max(Math.floor(ageIndex / 1.5), techUpgradeScore))`（即：**哪怕没点完铁匠铺，时代升级也会让全军产生可见换装，点了剑士/长枪/弩手/圣骑线与铁匠铺升级后更进一步华丽蜕变！**）：
1. **步兵/剑士（`infantry`）**：1 阶钢护肩与铁盔边 → 2 阶加厚肩甲+阵营色战袍披风+盔翎 → 3 阶冠军金冠头饰+金边大盾徽+飘扬皇家斗篷；
2. **长枪/戟兵（`anti_cavalry`）**：1 阶铁护腕/护颈 → 2 阶高耸羽冠头盔+阵营战旗肩带 → 3 阶帝国戟兵金纹重肩甲+背插迷你战旗；
3. **弓手/弩手/火枪（`ranged`）**：1 阶加固革帽/箭囊饰带 → 2 阶精钢护腕+短斗篷 → 3 阶劲弩/皇家火铳金边披肩+羽饰高帽；
4. **骑兵/重骑/骆驼（`cavalry` / `camel`）**：1 阶马额铁面甲饰片 + 骑士肩甲 → 2 阶战马阵营色马衣饰带 + 骑士高盔翎 + 骑枪小三角旗 → 3 阶皇家圣骑镀金马胸甲 + 华丽金边长披风 + 金鹰枪幡；
5. **攻城器械（`siege`）**：1 阶青铜包角与铁铆钉加固 → 2 阶阵营色长三角战旗 → 3 阶帝国金边旌旗与金鹰徽记；
6. **村民与贸易马车（`villager` / `trade`）**：1 阶封建结实腰袋/木箱饰边 → 2 阶城堡精铁工具饰环/商车彩篷金穗 → 3 阶帝王鎏金工匠绶带/皇家金边商车徽章！

---

## 2. 验证与交付标准

1. 类型检查与生产构建通过：
   ```bash
   pnpm --filter @empire/client exec tsc --noEmit
   pnpm --filter @empire/client build
   ```
2. 运行浏览器实机巡检（包含 `main` 与 `siege_battle`，确认零报错、零溢出且 FPS 保持高位！）：
   ```bash
   pnpm qa:visual --only main,siege_battle
   ```
3. 回复时汇总修复细节、6 大职业与 4 时代建筑演进亮点及实测 FPS，严禁 `git commit`。
