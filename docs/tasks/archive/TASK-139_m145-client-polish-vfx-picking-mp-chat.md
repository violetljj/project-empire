# TASK-139: M14.5 前端质感精修（盟友与上下文悬停修复 · 箭矢标枪 · 自然阵亡停留 · 战舰横倾 · 建筑活力 · 联机地图预览与局内聊天）

- **指派**：Codex 5（Client 前端交互、视觉细节与联机 UI 精修）
- **优先级**：P1（与 TASK-136/137/138/140 全并行，严格零文件重叠）

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/client/src/app/battlefield-picking.ts`
  - `packages/client/src/render/projectile-visuals.ts`
  - `packages/client/src/render/entity-death-fx.ts`
  - `packages/client/src/render/naval-visuals.ts`
  - `packages/client/src/render/building-lifecycle-fx.ts`
  - `packages/client/src/render/faction-pennants.ts`
  - `packages/client/src/storage/match-archive.ts`
  - `packages/client/src/ui/multiplayer-lobby.ts` & `packages/client/src/ui/multiplayer-lobby.css`
  - `packages/client/src/ui/mp-chat-bar.ts`（新建独立轻量局内聊天/嘲讽浮层组件，建议 `≤ 220` 行）& `packages/client/src/ui/tactical-signals.css`（或新建 `mp-chat-bar.css`）
  - `packages/client/src/app/multiplayer-session.ts` & `packages/client/src/net/lockstep-client.ts`
  - `packages/client/tests/m145-polish.test.ts`（新建单测）
- **严禁触碰**（正由 Codex 4 / Codex 2 / Codex 1 独占）：
  - `packages/client/src/render/living-motion.ts`
  - `packages/client/src/render/world-renderer.ts`
  - `packages/client/src/render/entity-frame.ts`
  - `packages/assets-gen/**`、`packages/client/public/assets/**`、`packages/sim/**`、`packages/contracts/**`、`tools/mp-server/**`。
- **严禁执行**：`git commit` / `git push`。

---

## 2. 六大精修交付需求

### 2.1 修复 2v2/3v3/4v4 盟友红字误标 + 补齐上下文悬停提示（`battlefield-picking.ts`）
- **修复 Bug**：`battlefield-picking.ts:102` 目前仅判断 `hit.ownerId !== game.localPlayerId`，导致把**同队/外交盟友**也标成了红色 `敌方 · 右键攻击` 并切出攻击准星！
  - 改为依据 `latestSnapshot.players` 中观察者与目标所属玩家的 `diplomacy`（优先）或 `team` 关系判定敌友/中立；
  - 悬停**盟友**单位或建筑时显示青绿色（如 `#67d4c8`）`盟友 · <角色或状态>`，绝不显示「敌方」或攻击准星！
- **补齐微操上下文提示与光标**：
  - 选中含步弓手（`archer` 且非骑兵）且悬停己方已完成、有空位（`(hit.garrisonCount ?? 0) < 2`）的 `stone_wall` → 提示 `右键登墙驻守 (${hit.garrisonCount ?? 0}/2)`，光标 `pointer`；
  - 选中村民且悬停受损（`hp < maxHp`）的己方或盟友已完成建筑 → 提示 `右键修理 (${hit.hp}/${hit.maxHp})`，光标 `pointer`；
  - 选中贸易马车且悬停盟友/中立市场或商驿 → 提示 `右键建立商路`，光标 `pointer`。

### 2.2 精致弓箭与独立标枪模型（`projectile-visuals.ts`）
- 升级 `arrow` 模板：保留极低面数与战争迷雾遮罩（`maskByVision`），增加**木质箭杆 + 亮铁三角形箭头 + 白色尾羽 + 极细半透明飞行曳光**；
- 新增独立 `spear`（标枪）模板：**加长木杆 + 钢矛头 + 暗红/金缠布**，不再复用短弓箭；
- 确保克隆与回收零内存泄漏、不增加额外渲染 pass。

### 2.3 阵亡倒地按原时长播完 + 战场短暂停留（`entity-death-fx.ts`）
- **修复截断 Bug**：`startUnit` 目前硬编码 `fallTime = 1.2s`，强行压缩了 `1.42s` 步骑、`1.79s` 猛兽、`2.04s` 战舰的倒地/沉船动画，且倒地 0 秒立刻沉地；
- 改为：`const fallTime = death ? THREE.MathUtils.clamp(death.getClip().duration, 0.9, 2.2) : 1.15;`，`const lingerTime = 1.6;`（倒地后在战场自然停留 1.6 秒），随后 `const fadeTime = 0.8;` 柔和下沉淡出；确保 `death` 剪辑按自然速度完整播完并 `clampWhenFinished = true`。

### 2.4 战舰转向横倾与炮击后坐接口（`naval-visuals.ts`）
- 在 `FloatRig` 增加 `lastYaw`、`turnBank`、`recoilVel` / `recoilRoll` 状态；
- 每帧根据 `yaw` 角速度平滑施加舵向横倾（受 `rollResponse` 与航速调制，最大约 `±0.14 rad`，停船与锁冰归零）；
- 新增 `recoil(root: THREE.Group, intensity = 1): void` 公开方法，供船舷齐射时叠加短促真实的后坐横摇脉冲（0.45s 阻尼衰减归零）。

### 2.5 建筑活跃可读性 + 非 0 号位兼容性（`building-lifecycle-fx.ts` · `faction-pennants.ts` · `match-archive.ts`）
- `building-lifecycle-fx.ts`：`sync(e, visible, viewerPlayerId = 0)`（保持默认 `0` 向后兼容现有调用方），用 `e.ownerId !== viewerPlayerId` 替换硬编码 `e.ownerId !== 0`；
- `faction-pennants.ts`：正在生产/研发（`e.productionQueue && e.productionQueue.length > 0`）的建筑旗帜获得更有活力的鼓风节奏/略大旗幅（不新增 draw call，利用现有 instanced 矩阵或属性即可），一眼分辨活跃营房与闲置营房；
- `match-archive.ts`：不再硬编码要求 `playerId === 0` 存在或强制读 0 号位作为本机玩家，改为优先读取 `viewerPlayerId`（若无则首个非 defeated 或索引 0 玩家），确保多人联机非 0 号位存档/录像正常保存与展示。

### 2.6 多人联机大厅地图预览 + 局内快捷聊天/经典嘲讽浮层（`multiplayer-lobby.*` · `multiplayer-session.ts` · `lockstep-client.ts` · `mp-chat-bar.ts`）
- **联机大厅地图预览卡**：在 `multiplayer-lobby.ts` 配置区展示当前选中地图模板的**精致迷你地形示意预览**（如使用紧凑内联 SVG 渲染平原/双河/群岛/雪山/绿洲/江南/樱林等地貌配色与出生布局示意 + 地图名/简介/推荐规模），切换模板时实时更新；
- **联机局内与大厅聊天 + 经典嘲讽**：
  - 在 `lockstep-client.ts` & `multiplayer-session.ts` 打通已有的 `chat` 收发消息（支持大厅内与开局后局内聊天）；
  - 新建轻量浮层 `packages/client/src/ui/mp-chat-bar.ts`（仅多人联机对局显示，单机默认隐藏，绝不遮挡 HUD，1280×800 与 1024×768 零溢出）：
    - 左下/中下紧凑折叠条，按 `Enter` 聚焦发文字，并提供 4 个一键经典帝国快捷嘲讽/战术喊话按钮：**`11 哈哈` / `14 快开!` / `21 发起总攻` / `30 请求支援`**；
    - 收到房间内任何玩家发来的 `chat` 时，展开带文明色标的精致消息气泡（8 秒后自动淡出），同时映射常见嘲讽码文案（如收到 `"11"` 显示 `11 · 哈哈哈哈！`，`"14"` 显示 `14 · 快开始游戏吧！`，`"21"` 显示 `21 · 全军总攻！`，`"30"` 显示 `30 · 请求紧急支援！`）。

---

## 3. 验收命令（全部退出码 0）

- `npx vitest run packages/client/tests/m145-polish.test.ts`
- `pnpm typecheck`
- `pnpm --filter @empire/client build`
- `pnpm squad:status --fast`（0 大文件告警、0 临时目录告警）
