# TASK-211 — M24（4 线）：联机安全与终局生命周期 · 存档/录像加固 · Web Audio 复音池与音效补全 · Windows 桌面打包

## 背景与目标

基于 M24 全仓只读深度审计（`#31`、`#35`），联机帧同步、本地存档/录像、Web Audio 音频管线与 Windows 桌面打包存在多处 P0 级漏洞与体验断档：
1. **联机帧同步安全与生命周期漏洞**：中继房未拦截客户端伪造 `set_player_autopilot`；服务端缺少 `'ended'` 终局态，赛后仍在空转回合并误触发 AI 接管；断线重连期间主线程加载文化资产的同时 `turn_bundle` 推高 Tick，触发 `WorldRenderer` 开局二次重建；大厅 ping 广播风暴、缺少 WS 心跳保活、宽限期计时偏差与空白昵称问题。
2. **存档/录像版本与存储竞态**：`REPLAY_SIMULATION_VERSION` 仍停留在 `'m21'`（M23 已新增 ~50 项科技与平衡改动）；沙盒场景录像观看跳过 `scenario.setup(sim)`；`indexeddb-storage.ts` 优先读旧 `localStorage` 永久屏蔽新 IDB 存档，且 Worker 自动存档绕过 `MatchArchive.mutate()` 互斥锁；进驻建筑的单位在读档后丢失编队；`replay:doctor` 忽略规则、出生布局与沙盒场景；多人录像「继续存档」错置 `localPlayerId = 0`；长局录像与自动存档体积膨胀。
3. **Web Audio 复音爆炸、泄露与细节断档**：`FoleyVoices` 缺全局复音/节点上限；`matchEnded` 观战与 `8x`/`16x` 录像快进期间战场命中/采矿/返仓音效仍无节制狂响；`AmbienceBed.stop()` 快速重启音轨重叠与 `chirp.stop()` 抛错；`VoiceBank.setLanguage()` 不释放旧 `AudioBuffer`；`ScoreVoices.flute()` 颤音振荡器未注册停止；`sfxVolume === 0` 误杀升代号角与胜利凯歌；`F10`/`Esc` 暂停重置战场与季节氛围；`StreamedOst` 清单阻塞与 `failed` 未清；缺少拆毁/取消建造、城门锁/开、过桥脚步、M21/M23 建筑与医官/龙骑兵/风琴炮专属音效。
4. **Windows 桌面打包断链**：`pnpm` 严格依赖下 `client-build.ts` 在 `packages/client` 内找不到 `typescript/bin/tsc`；`package-desktop.ts` 强依赖 Node `LICENSE` 且批处理漏传 `%*`；`app-window.ts` URL 精确匹配易漏重定向。

本工单在严格保持与 1/2/3/5 线**零文件重叠**的前提下，系统完成上述四条子系统的加固与打磨。

---

## 改造清单与技术要点

### 1. 联机帧同步安全、终局与重连稳定性
1. **禁注 `set_player_autopilot` 防宗师托管作弊**：
   - `tools/mp-server/src/room-lockstep.ts:51-56`：除 `debug_*` 外，**拒绝一切客户端提交的 `set_player_autopilot` 指令**（返回 `forbidden` 错误），仅允许服务端自身通过 `systemCommands` 下发 AI 接管/收回指令；
   - `packages/client/src/worker/lockstep-runtime.ts:67-81`：仅当指令来自合法服务端接管/系统通道或匹配已登记断线席位切换时允许执行，过滤客户端直接注包的 `set_player_autopilot`。
2. **引入服务端 `'ended'` 终局态与赛后清理**：
   - 核对并完善 `NetRoomState.phase`（如支持 `'ended'`）流转：`tools/mp-server/src/room-manager.ts` 与 `room-lockstep.ts` 在所有客户端确认对局结束 / 收到终局同步信号或无存活人类玩家继续对局时切入 `'ended'`，停止 `armDeadline()` 回合超时与断线 AI 接管（`room-manager.ts:236-237`）；
   - `packages/client/src/app/multiplayer-session.ts:374-384`：`matchEnded()` 中无条件清理计时器与停止回合发送（关闭或停用 `LockstepClient` 的 `flushTimer` / 赛后回合上行，保留必要的结算状态而不触发 `room-manager.ts:237` 的赛后 AI 接管）。
3. **消除断线重连 `WorldRenderer` 二次重建竞态**：
   - 梳理 `packages/client/src/app/multiplayer-session.ts:217-220`、`packages/client/src/net/lockstep-client.ts:145-156`、`packages/client/src/worker/sim.worker.ts:481-500` 与 `packages/client/src/app/session-controller.ts:511-570`：
   - 在重连期间（Worker 执行 `fastForward` 且主线程 `await ensureArchStylesLoaded` 与 `prepareOpening()` 完成 `frames.start()` 前），避免提前解冻 `scheduleFlush()` 或让实时抵达的 `turn_bundle` 推进 `snapshot.tick` 越过 `ready` 帧的 `tick`，确保 `sameRestoredTick` 成立或由重连状态机统一门控启动，杜绝开局刚渲染完立即撕毁重建 `WorldRenderer` 与 `MinimapRenderer`。
4. **大厅、心跳、宽限期与开发指纹稳定性**：
   - `tools/mp-server/src/room-manager.ts:270-280` & `packages/client/src/ui/multiplayer-lobby.ts:483-500`：仅当影响大厅展示的字段或 `rttMs` 跨档位/实质变化时广播，或节流延迟更新，消除每 3s `ping` 触发全员 `structuredClone(room.state)` 与 DOM 重绘风暴；
   - `tools/mp-server/src/ws-server.ts`：补齐服务端 WebSocket Ping/Pong 活性检测与半开死连接超时清理（防止 `hostPaused` 清除 `deadline` 后僵尸连接永驻）；
   - `packages/client/src/app/multiplayer-session.ts:106-112` & `tools/mp-server/src/room-lockstep.ts:140-152`：按席位独立记录/同步断线重连宽限期截止时间，修复新观察到的断线席位复用全局 `max(pauseRemainingMs)` 造成的倒计时偏差；
   - `tools/mp-server/src/room-manager.ts:166, 178`：校验并规范化 `playerName.trim()`，拒绝纯空白昵称；
   - `packages/client/vite.config.ts:16-31`：确保开发模式下 `simulationBuild` 能感知依赖包重新构建后的更新（避免仅在 Vite 启动时哈希一次导致版本误判）。

### 2. 存档、读档与确定性录像系统加固
1. **同步升级 `REPLAY_SIMULATION_VERSION` 至 `'m24'`**：
   - `packages/contracts/src/commands.ts:241`：将 `REPLAY_SIMULATION_VERSION` 更新为 `'m24'`；
   - `packages/client/src/worker/replay-runtime.ts:13-51`：维护历史版本映射与兼容回退逻辑，确保新版存档明确标记 `'m24'`，历史兼容处理不出错；
   - 同步核对并更新 `packages/client/tests/lockstep-client.test.ts` 中对 `REPLAY_SIMULATION_VERSION` 的断言。
2. **修复沙盒场景录像播放跳过 `scenario.setup(sim)`**：
   - `packages/client/src/worker/replay-runtime.ts:107`：无论 `this.resume` 为 `true` 还是 `false`，只要存在 `scenario`，创建引擎时均须执行 `scenario.setup(sim)`（同时在 `!this.resume` 观看模式下按需清理 `aiControllers`，与 `commandLog` 回放保持一致），修复沙盒场景录像出现空地图与校验失败问题。
3. **根治 `BrowserStorageAdapter` `localStorage` 屏蔽、Worker 互斥与易失态丢档**：
   - `packages/client/src/storage/indexeddb-storage.ts:51-99`：
     - 当 IndexedDB 可用时优先信任 IDB（或仅在 IDB 缺失该键时回退读取 `localStorage`，且成功写入 `writeCheckpoint` 后必须同步清理对应的 `localStorage` 旧键），并在 `writeCheckpoint` 遇到 IDB `QuotaExceededError` 或不可用时提供安全回退与错误状态反馈，禁止静默丢档；
   - `packages/client/src/storage/match-archive.ts:169-194, 257-264`：
     - `saveAutomaticMatch`（Worker 自动存档）接入串行互斥保护并保持记录/索引原子一致性，杜绝与主线程 `MatchArchive` 读写并发踩踏 `AUTOSAVE_ID`；
     - 修正 `saveOrOverwrite` 在存储超限退化为 `volatile` 内存态时索引未落录/一致性问题，确保当前页面会话内读写自洽并准确提示 `volatile`。
4. **保留驻军单位编队、`replay:doctor` 规则对齐与长局压缩**：
   - `packages/client/src/app/save-load-controller.ts:61-68` & `packages/client/src/worker/sim.worker.ts`：读档恢复 `controlGroups` 时（`restoreArchiveView`），保留存活但当前驻扎在建筑/运输船内（`isInsideGarrison`）的编队成员 ID（可由 Worker `ready` 快照元数据或辅助集合提供存活/驻军 ID，**不修改 `packages/sim/**`**）；
   - `packages/client/src/app/save-load-controller.ts:136`：`F8` 快捷读档遇到先前挂起的 `F5` 快存失败时，仅提示快存未成功并继续尝试读取最近一份有效快存/自动存档，不再直接中止；
   - `packages/client/src/ui/archive-modal.ts:11-15, 218-230`：文明/地图/时代名称优先从活跃 `registry`（或动态注入注册表）解析；打开多人录像选择「继续存档」时正确保留 `replay.viewerPlayerId`（而非强行置 `localPlayerId = 0`）并合理接管原人类席位 AI；
   - `tools/replay-doctor/src/playback.ts:34-45`：对齐 `replayRules(doc)`、`assignPlayerStarts(..., doc.spawnLayout)` 及 `scenario.setup(engine)`，消除非默认规则局或沙盒场景的误报分叉；
   - **长局录像压缩瘦身**：在 `packages/client/src/storage/match-archive.ts` / `packages/client/src/app/match-recordings.ts` / Worker 导出链路中对超长 `ReplayDocument` 实施紧凑序列化或浏览器原生 `CompressionStream('gzip')`（带解压自动识别与同步降级兼容），大幅降低 1–2 小时对局存档/导出体积与主线程卡顿。

### 3. Web Audio 复音池限流、资源释放与音效细节补全
1. **全局复音/节点上限与观战/快进静音门控**：
   - `packages/client/src/audio/foley-voices.ts:20-75`：在 `FoleyVoices` 增加全局活跃声部/同时发声数硬上限（如按优先级或时间窗口限制并发 `gesture` / 活跃音频节点数量，超出时抑制低优先高频近战碎片，防止 400 单位混战每发 16–18 节点爆炸）；
   - `packages/client/src/render/battlefield-feedback.ts:88-184` & `packages/client/src/app/session-controller.ts:518-520, 631-635`：当 `game.matchEnded` 为真、或处于 `playback` 倍速快进（`> 1x`）/ `seek_replay` 跳转时，彻底静音 `onCombatHitFeedback`、`onDepositFeedback`、`onWorkTickFeedback` 与 `onGunpowder`，防止赛后及快进爆音。
2. **修复音频生命周期泄露与抛错**：
   - `packages/client/src/audio/ambience-bed.ts:162-187, 229-239`：`stop()` 追踪并显式清理未决淡出节点，防止 160ms 内重启音轨叠加泄露；`stopBird()` 中 `chirp.stop()` 包裹 `try/catch`，防止 `InvalidStateError` 中断 `this.weather` 清理；
   - `packages/client/src/audio/voice-bank.ts:115-122`：切换 `voiceLanguage` 时清理不再使用的旧语种 `this.buffers` 缓存（或按语种分桶清空），释放已解码 `AudioBuffer` 内存；
   - `packages/client/src/audio/score-voices.ts:142-156`：将 `flute()` 中的 `vibrato` 振荡器及 `depth` 增益节点纳入 `this.score` 追踪，确保 `voices.release()` 提前收束时一并停止 `vibrato`；
   - `packages/client/src/audio/sound-engine.ts:203, 436-440`：将 `stingerOut` 从 `sfxInput` 解耦（归入独立或音乐/主干受控总线），`playAgeUpHorn()` 与 `playVictoryFanfare()` 不再受 `this.sfx`（`sfxVolume === 0`）阻断；
   - `packages/client/src/app/session-controller.ts:300-306`：仅在真正切回主页/退出对局或重开（`resetSession`）时调用 `audio.resetCombat()`，`F10`/`Esc` 普通暂停（`speed === 0`）不再清空战斗强度与季节环境音；
   - `packages/client/src/audio/streamed-ost.ts:160-171, 238-261`：`setHomeMode` 等场景切换时重置必要的 `this.failed` 重试状态；`manifestState === 'pending'` 期间不阻断程序化配乐兜底；`!wanted` 时正确通知 `notify(false)` 恢复兜底配乐。
3. **补全缺失音效与新兵种/建筑路由（零触碰 `packages/data/**` 与 `command-panel.ts` / `battlefield-orders.ts`）**：
   - `packages/client/src/audio/foley-synth.ts` & `sound-engine.ts` & `snapshot-audio.ts`：
     - 区分「拆毁确认/已建成建筑坍塌」与「施工取消/退场」音效，为 `constructionProgress < 1` 被拆除的建筑地基在 `snapshot-audio.ts:276` 触发轻量施工拆除/木石散架声；
     - 区分城门「上锁 vs 解锁」与「自动开关门」状态变化（在 `snapshot-audio.ts` 监听 `gateLocked` / `gateOpen` 跃迁并调用区分化的 `playGateToggle` / `playGateLock` 提示音）；
     - 补全桥梁行军脚步音效（在 `snapshot-audio.ts` 或 `foley-synth.ts` 对过桥单位或经 `battlefield-feedback` 桥梁坐标检测输出木/石桥面脚步声反馈）；
   - `packages/client/src/audio/building-foley.ts:104-169` & `sound-engine.ts:19-35`：
     - 补全 M21/M23 建筑映射：`war_camp`、`treasury_vault`、`khan_ger_fort`、`pagoda_beacon`、`runestone_circle`、`theodosian_bastion`、`obsidian_forge`、`iron_rail_depot`；
     - 为带有 `'healer'` / `'field_medic'` 标签的单位（如 `hospitaller_standard`）路由至教团/医官语音（`monk_select` / `monk_order`）与圣堂/药囊 foley，不再误喊步兵冲锋吼声；
     - 修复 `carbine_dragoon`（`'cavalry'` + `'gunpowder'`）与 `organ_gun`（`'siege'` + `'gunpowder'`）在 `unitFoley` 中被 `gunpowder` 提前拦截的问题，合并播放火器机簧声与马蹄/炮轮移动声。

### 4. Windows 桌面一键打包修复
1. `tools/desktop-launcher/src/client-build.ts:28-31`：从仓库根 `root`（`path.join(root, 'package.json')`）或工作区回退解析 `typescript/bin/tsc`，解决 `pnpm` 严格依赖隔离下 `packages/client` 无 `typescript` 依赖导致的 `ERR_MODULE_NOT_FOUND`。
2. `tools/desktop-launcher/src/package-desktop.ts:70-74`：
   - 仅当 `LICENSE` 文件存在时再拷贝 `NODE-LICENSE.txt`（并在 `artifacts` 发布清单中按实际生成项拷贝，兼容 nvm/fnm/scoop/portable Node）；
   - 生成的 `启动《代号：帝国》.bat` 在调用 `launcher.mjs` 时追加 `%*` 透传启动参数（如 `--port`、`--scenario`）。
3. `tools/desktop-launcher/src/app-window.ts:53`：放宽页面 Target URL 匹配（如匹配 origin/前缀或规范化 URL），避免浏览器重定向或参数补全导致窗口句柄匹配失败。

---

## 工程红线与约束

1. **大文件与模块化红线**：`session-controller.ts` 改动后须继续保持 **`≤ 720` 行**；所有新增辅助模块（如 gzip 录像压缩、复音池管理器、服务端房间状态辅助）须控制在 **`≤ 450` 行**。
2. **契约先行**：`packages/contracts/src/multiplayer.ts:63` 的 `NetRoomStateSchema.phase` 已内置 `'ended'` 枚举，无需修改 `multiplayer.ts`；本次在 `packages/contracts/` 下仅允许修改 `packages/contracts/src/commands.ts`（如更新 `REPLAY_SIMULATION_VERSION`），其余跨端状态/压缩辅助优先在 `tools/mp-server` 与 `packages/client/src/{net,storage}/` 内部实现，严禁修改未授权的 `packages/contracts/src/` 文件。
3. **测试与临时文件零污染**：测试结束后必须清理任何临时目录，禁止向源码目录遗留测试生成文件。

---

## 严格文件写入边界（零重叠）

**仅允许修改 / 新增以下文件**：
- `packages/contracts/src/commands.ts`
- `tools/mp-server/**`
- `tools/replay-doctor/**`
- `tools/desktop-launcher/**`
- `packages/client/vite.config.ts`
- `packages/client/src/{net,storage,worker,audio}/**`
- `packages/client/src/app/{match-recordings,multiplayer-session,save-load-controller,session-controller}.ts`
- `packages/client/src/ui/{archive-modal,multiplayer-lobby}.ts`
- `packages/client/src/render/battlefield-feedback.ts`
- `packages/client/tests/{lockstep-client.test.ts,m24-mp-save-audio.test.ts}`

**严禁修改**：
- `packages/client/src/ui/settings-menu.ts`
- `packages/client/src/app/{battlefield-orders,command-panel}.ts`
- `packages/client/src/render/{world-renderer,render-budget}.ts`
- `packages/data/**`
- `packages/sim/**`
- `packages/assets-gen/**`

---

## 验收命令

1. `pnpm typecheck`
2. `pnpm vitest run packages/client/tests/m24-mp-save-audio.test.ts packages/client/tests/lockstep-client.test.ts packages/client/tests/m145-audio-vfx.test.ts`
3. （可选回归验证）`pnpm replay:doctor`（验证非默认规则 / 沙盒场景录像检测）与 `pnpm squad:status`（确认 0 大文件告警、0 临时目录告警）

完成后请向 `@coordinator` 简洁回报：
- 联机安全/重连防二次重建/终局态修复点；
- `REPLAY_SIMULATION_VERSION` 升级、IDB 存储竞态修复、驻军编队保留与压缩策略；
- Web Audio 复音池/泄露修复/新音效覆盖清单；
- Windows 桌面打包修复项及上述 3 条验收命令的真实通过结果。
