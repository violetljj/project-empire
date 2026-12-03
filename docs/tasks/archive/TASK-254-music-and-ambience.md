# TASK-254 · 竖切片音乐与环境声

状态：2026-12-03 验收归档（`c09479ab`）：19 首音乐与 4 段环境声，用户试听定稿，主代理独立复核响度与循环。2026-12-03 派发，与 TASK-253 并行。负责人：Antigravity（用其音乐生成功能产出）；声音方向由主代理定，音乐的听感由用户试听定稿（主代理只能做技术检查，听不到声音）。运行时由 Codex 在 [TASK-253](./TASK-253-audio-foundation.md) 里接，接口是下文的 `cues.json`。

## 方向

声音方向见 TASK-253 开头。对音乐的补充：

- 克制、写实、有时代感。旋律简单，留出空间，不做好莱坞式的满编制轰鸣。
- **圣盾**：鲁特琴、风笛、竖笛、手鼓、无词圣咏（只唱元音），调式音阶。
- **苍穹**：马头琴、呼麦、口弦、皮鼓、马蹄般的节奏型，开阔的草原长音。
- 不写可辨认的歌词。提示词里不出现任何现有游戏、作曲家或曲目的名字，不模仿现成配乐。

## 曲目（共 19 首）

| 状态 | 每国数量 | 时长 | 要求 |
|---|---|---|---|
| peace 和平 | 3 | 2–3 分钟 | 可循环，或有干净的收尾 |
| tension 紧张 | 1 | 60–90 秒 | 无缝循环 |
| battle 交战 | 2 | 60–90 秒 | 无缝循环 |
| age_up 升时代 | 1 | 5–8 秒 | 短乐句 |
| victory 胜利 / defeat 失败 | 各 1 | 20–40 秒 | 收尾曲 |

两国各 9 首，另加 1 首共用的主菜单曲（2–3 分钟）。

**环境声床**：森林、河流水面、草原风、城镇人声与劳作，各一段 60–120 秒的无缝循环，不带旋律，和音乐一起生成。

## 技术规格

- 48 kHz 立体声 `.ogg`（Vorbis，约 160 kbps）。母带 WAV 放在 `tmp/task-254/masters/`，不进仓库。
- 响度：音乐 −18 LUFS（积分），环境声 −24 LUFS；真峰值 ≤ −1 dBTP。
- 循环曲要么首尾无缝，要么在 `cues.json` 里给出循环点（采样数）。

## 交付接口 `crates/empire-client/assets/audio/music/cues.json`

```json
{
  "cues": [
    {
      "id": "west_europe.peace.1",
      "file": "music/west_europe/peace_1.ogg",
      "state": "peace",
      "civ": "west_europe",
      "loop": true,
      "loopStartSample": 0,
      "loopEndSample": 7056000,
      "lufs": -18.1
    }
  ]
}
```

- `state` 取 `menu | peace | tension | battle | age_up | victory | defeat | ambience`。
- `civ` 取 `west_europe | steppe_nomad | shared`。
- 环境声用 `state: "ambience"`，`id` 写成 `ambience.forest` 这样。

## 来源记录

报告里顺带写一句生成工具和日期，主代理记进 `docs/ASSET_PIPELINE.md`。项目暂不商用，不做授权审查。

## 文件边界

- Allowed：`crates/empire-client/assets/audio/music/**`、`crates/empire-client/assets/audio/ambience/**`、`tmp/task-254/**`。
- Forbidden：所有代码（`crates/**/src`、`tools/**`、`packages/**`）、`assets/audio/manifest.json`（归 TASK-253）、`docs/`。

## 验收

- 19 首曲目和 4 段环境声到齐，`cues.json` 字段完整。
- 技术检查（响度、峰值、循环接缝、时长）由主代理用脚本做；不合格的退回重做。
- 用户在桌面版里试听定稿。每国先交 1 首和平曲和 1 首交战曲试听，风格通过后再出全套。
- 提交到 `main` 并推送，仓库里只放 `.ogg` 和 `cues.json`。
