# TASK-145: M14.6 三语配音与战局旁白引擎（中文 / English / 日本語 / 关闭 可选切换）

- **指派**：Codex 5（Client 音频语音包引擎 + 设置菜单三语切换 + 全事件语音接线）
- **优先级**：P0（TASK-142/143/144 已全部落盘，本单独占后续接入，零冲突）

---

## 1. 严格文件边界（禁止越界）

- **仅允许读写**：
  - `packages/client/src/audio/voice-bank.ts`（新建独立模块，控制 `≤ 250` 行）
  - `packages/client/src/audio/reverb-bus.ts`（在 `AudioPreferences` 扩展 `voiceLanguage` 与 `voiceVolume`，增加独立干声/轻混响 `voiceInput` 或清晰增益通道）
  - `packages/client/src/audio/sound-engine.ts`（挂载 `VoiceBank`，暴露语音语言/音量读写及 `playNarrator` / 兵种回应 / 嘲讽语音联动）
  - `packages/client/src/audio/snapshot-audio.ts`（薄壳接入开局、升时代、城墙破口、遇袭警报旁白触发）
  - `packages/client/src/app/session-controller.ts`（若需在开局/升时代/胜负时补充旁白触发，薄壳 1-3 行）
  - `packages/client/src/ui/settings-menu.ts` & `packages/client/src/ui/settings-menu.css`（音频分组新增「语音语言：中文 / English / 日本語 / 关闭」选择器与「语音音量」滑块）
  - `packages/client/tests/m146-voice-bank.test.ts`（新建无头单测）
- **严禁触碰**：`packages/sim/**`、`packages/contracts/**`、`packages/assets-gen/**`、`packages/client/public/assets/music/**`、`packages/client/public/assets/voices/*.mp3`、`packages/client/src/render/**`。
- **严禁执行**：`git commit` / `git push`。

---

## 2. 标准 24 条三语配音 ID 契约

语音清单位于 `/assets/voices/manifest.json`，格式：
```json
{
  "languages": ["zh", "en", "ja"],
  "voices": {
    "zh": ["narrator_match_start", "..."],
    "en": ["narrator_match_start", "..."],
    "ja": ["narrator_match_start", "..."]
  }
}
```
对应音频 URL：`/assets/voices/${lang}/${clipId}.mp3`。

标准 24 个 `clipId`：
- **帝国旁白（8 条，高优先级）**：
  - `narrator_match_start`（开局）
  - `narrator_age_feudal`、`narrator_age_castle`、`narrator_age_imperial`（时代晋升）
  - `narrator_under_attack`（我方遇袭警报，22 秒冷却防刷屏）
  - `narrator_wall_breach`（我方或可见城墙告破，12 秒冷却）
  - `narrator_victory`、`narrator_defeat`（胜负结算）
- **兵种指令回应（12 条，常规优先级，严格 `1.6s` 防刷屏节流）**：
  - 村民：`villager_select`、`villager_work`、`villager_build`
  - 步兵：`infantry_select`、`infantry_move`、`infantry_attack`
  - 骑兵：`cavalry_select`、`cavalry_attack`
  - 弓手/火枪：`ranged_select`、`ranged_attack`
  - 攻城器/战舰：`siege_order`、`ship_order`
- **多人联机经典嘲讽真语音（4 条，优先级高于常规指令，1.5s 冷却）**：
  - `taunt_11`、`taunt_14`、`taunt_21`、`taunt_30`

---

## 3. 核心设计要求

### 3.1 `voice-bank.ts`：清单驱动、零 404、防叠音与优雅降级
- **零 404 红线**：首次播放或切换语言时先读取一次 `/assets/voices/manifest.json`；若某 `clipId` 不在当前语言的 `voices[lang]` 清单中，**绝不发起 `.mp3` 请求**，直接静默返回（确保未安装全量语音或关闭语音时 0 network error）。
- **防叠音与优先级**：
  - 同时最多播放 1 条语音：
    - `narrator`（优先级 3）> `taunt`（优先级 2）> `unit`（优先级 1）；
    - 高优先级到达时立即淡出/停掉正在播的低优先级语音；
    - 正在播放高优先级旁白时，低优先级选兵/移动语音直接忽略，绝不两张嘴同时说话！
  - 节流规则：`unit` 类全局 `1.6s` 最小间隔（避免连点右键变成鬼畜），`narrator_under_attack` `22s` 冷却，`narrator_wall_breach` `12s` 冷却，`taunt` `1.5s` 冷却。
- **缓存与切语**：按 `${lang}/${clipId}` 缓存解码后的 `AudioBuffer`（或 `HTMLAudioElement` 降级），在设置面板实时切换 `zh → en → ja → off` 时立即生效（切到 `off` 立即停播当前语音）。

### 3.2 设置菜单 UI（`settings-menu.ts` & `settings-menu.css`）
- 在「音频」`<fieldset class="sp-audio">` 中优雅新增：
  - **语音语言**（4 项单选分段按钮或 `<select id="sp-voice-language">`）：`中文` (`zh`) · `English` (`en`) · `日本語` (`ja`) · `关闭` (`off`)，默认 `zh`；
  - **语音音量**（`<input type="range" id="sp-voice-volume" min="0" max="100" step="1" />` + `<output>`），默认 `85%`；
  - 风格完全贴合现有朱漆鎏金/羊皮纸多主题，**在 `1280×800` 与 `1024×768` 下均 0 溢出**，不撑破弹窗高度。

### 3.3 语音事件自然联动（不破坏原有 foley）
- **选兵 / 下令（`sound-engine.ts`）**：
  - `playSelectUnit(tags)` → 按标签路由 `villager_select` / `cavalry_select` / `ranged_select` / `infantry_select` / `siege_order` / `ship_order`；
  - `playOrderMove(tags)` → 路由 `villager_work` / `cavalry_select` / `infantry_move` / `siege_order` / `ship_order`；
  - `playOrderGather()` → `villager_work`；`playBuildPlace()` → `villager_build`；
  - `playOrderAttack(tags?)`（兼容可选 `tags` 参数）→ 路由 `cavalry_attack` / `ranged_attack` / `infantry_attack`；
  - `playChatChime(code)` → 若 `code` 为 `'11'|'14'|'21'|'30'`，除原音效外触发对应 `taunt_<code>`（若该嘲讽真语音已在清单中则优先播真语音）；
  - `playVictoryFanfare(won)` → 叠加 `narrator_victory` / `narrator_defeat`；
- **战局旁白（`snapshot-audio.ts` / `session-controller.ts`）**：
  - 时代晋升（`feudal` / `castle` / `imperial`）触发对应 `narrator_age_*`；
  - 观察者开局首帧（非主页、非录像快进）触发 `narrator_match_start`；
  - 我方遇袭 / 城墙破口分别触发 `narrator_under_attack` / `narrator_wall_breach`（遵循防刷屏冷却）。

---

## 4. 验收标准与验证命令

1. 新建 `packages/client/tests/m146-voice-bank.test.ts`：
   - 验证清单过滤（未列出 ID 零网络请求）、三语切换（`zh` / `en` / `ja` / `off`）、旁白优先级打断/屏蔽单位语音、高频单位指令 `1.6s` 节流、`localStorage` 偏好读写向后兼容。
2. 必跑验证命令（全部退出码 `0`）：
   - `npx vitest run packages/client/tests/m146-voice-bank.test.ts`
   - `pnpm typecheck`
   - `pnpm --filter @empire/client build`
   - `pnpm squad:status --fast`
