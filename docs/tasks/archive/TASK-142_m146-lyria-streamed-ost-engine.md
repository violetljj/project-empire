# TASK-142: M14.6 Lyria 3.5 真交响原声流式播放器与平滑交叉淡化引擎

- **指派**：Codex 1（流式原声音乐引擎 + 主页/战局切歌接线）
- **优先级**：P0（与 TASK-143 空间声景拟音、TASK-144 事件总控、浏览器 Lyria 3.5 产曲四线全并行，严格零文件重叠）

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/client/src/audio/streamed-ost.ts`（新建独立模块，控制 `≤ 260` 行）
  - `packages/client/src/audio/medieval-music.ts`（薄壳协调接入 `StreamedOst` 并新增 `setHomeMode(home: boolean): void`）
  - `packages/client/src/app/session-controller.ts`（薄壳调用：主页态与战局态切换时调用 `(sound as { setHomeMode?: (h: boolean) => void }).setHomeMode?.(home)` 或对应公开方法，保证与 TASK-144 合并前后的类型安全）
  - `packages/client/tests/m146-streamed-ost.test.ts`（新建单测）
- **严禁触碰**：`sound-engine.ts`、`snapshot-audio.ts`、`foley-*.ts`、`ambience-bed.ts`、`building-foley.ts`、`packages/sim/**`、`packages/contracts/**`、`packages/client/public/assets/music/*.mp3`。
- **严禁执行**：`git commit` / `git push`。

---

## 2. 核心设计要求

### 2.1 清单驱动、零 404 优雅降级（Asset Decoupling 红线）
- 启动/首次解锁音频时异步读取 `/assets/music/manifest.json`（格式：`{ "tracks": string[] }`，例如 `["home_overture", "civ_xuanyao_dynasty", ...]`）：
  - **绝对禁止对未在 `manifest.json` 中列出的 `.mp3` 发起请求**，从而确保无论已安装 0 首、2 首还是全部 11 首，Chrome 控制台与网络面板永远保持 **0 个 404 报错**（`qa:visual` 严格要求 0 network errors！）；
  - 当目标曲目未安装在清单中、或加载失败时，自动平滑回退到现有程序化 `MedievalMusic` 合成引擎，绝不静音断档、绝不抛未捕获异常。

### 2.2 11 首曲目路由与防抖状态机
支持以下标准曲目 ID（对应 `/assets/music/<id>.mp3`）：
- 主页巡航：`home_overture`
- 8 大文明发展曲：`civ_aegis_kingdom`、`civ_steppe_khanate`、`civ_xuanyao_dynasty`、`civ_crescent_sultanate`、`civ_frostwolf_jarldom`、`civ_aurelian_empire`、`civ_solaris_dominion`、`civ_ironforge_guild`
- 战斗高潮曲：`battle_skirmish`（持续激战）、`battle_climax`（奇观/圣物/遗址决胜 60 秒）

路由优先级（提供纯函数 `resolveOstTrack(...)` 方便单测）：
1. 若 `homeMode === true` → `'home_overture'`；
2. 否则若 `countdownTension >= 0.42` → `'battle_climax'`（若未安装则降级 `'battle_skirmish'`，再降级文明曲）；
3. 否则若处于战斗态（滞回防抖：进入战斗阈值 `combatIntensity >= 0.48`，退出战斗需连续保持 `combatIntensity < 0.22` 至少 `3.5` 秒，避免零星擦枪走火频繁切歌）→ `'battle_skirmish'`；
4. 否则 → `'civ_' + civId`（若该文明曲未安装，可优先回退同建筑风已安装曲目或直接交给程序化 `MedievalMusic`）。

### 2.3 双通道流式平滑交叉淡化（Crossfade）与号角压低（Ducking）
- 使用双槽位流式播放（`HTMLAudioElement` 设置 `loop = true` + `crossOrigin = 'anonymous'`，接入 `ctx.createMediaElementSource` → 独立 `GainNode` → `duck` → `fade` → `musicOut`；并在节点复用/销毁时做好异常兜底）；
- 切歌时执行约 **`1.8s` 等功率平滑交叉淡化**（新曲从 `0 → 1`，旧曲 `1 → 0` 后暂停归零，无爆音无卡顿）；
- `MedievalMusic.playStinger('age' | 'victory' | 'defeat')` 触发号角/终章时，复用同一 `this.duck` 节点自动将真音轨柔和压低至 `0.34` 并在号角结束后恢复 `1.0`；
- 当 `StreamedOst` 成功激活并接管当前曲目时，暂停程序化 `MedievalMusic` 的音符定时器避免两套音乐重叠打架；当切换到的曲目未安装或加载失败时，自动恢复程序化 `MedievalMusic` 无缝接棒；
- 响应 `start()` / `stop()`（静音、切后台、音量归零时立即平滑停播，恢复前台时续播）。

### 2.4 与 `session-controller.ts` 接线
- 在主页展示（`at-home`）时通知音频进入 `homeMode = true`（播放 `home_overture`）；进入遭遇战、沙盒、联机对局或录像回放时切换 `homeMode = false`（按当前观察者文明与战况动态切歌）。

---

## 3. 验收标准与验证命令

1. 新建 `packages/client/tests/m146-streamed-ost.test.ts`：
   - 验证 `resolveOstTrack` 在主页、8 文明发展、激战滞回防抖、决胜 60 秒倒计时各状态的路由结果；
   - 验证清单为空或缺少某文明曲目时返回 `undefined`（零 404 请求，回退程序化配乐）；
   - 验证清单包含全部 11 首时按优先级准确选中并切换。
2. 必跑验证命令（全部退出码 `0`）：
   - `npx vitest run packages/client/tests/m146-streamed-ost.test.ts`
   - `pnpm typecheck`
   - `pnpm --filter @empire/client build`
   - `pnpm squad:status --fast`
