# TASK-285 · 补齐隐身实体、缺模建筑与六国音乐

状态：2026-12-09 派发，排在 TASK-280 之后。负责人：Codex 资产线程。主代理审片。

## 为什么

外部审计 `tmp/audit-20261209/game_audit_report.md` §五（在 `E:\rtx` 下）：几样地图目标和资源在四张首发图上没有 v2 模型，渲染时直接隐身；几座建筑和一批攻城器退化成方盒或别的兵种；八国里有六国局内没有音乐。主代理会在渲染端补兜底映射（TASK-284），本单补真资产。

## 范围（先核对清单，再做）

先用脚本列出 `desktop/content.json` 实际引用、磁盘上却没有 v2 模型或 VAT 的定义，回报清单后接着做，不用等审片。至少包括：

1. **地图实体**：`sacred_site`、`relic`、`shore_fish`、`deep_fish`、`desert_lion`；金盆悬崖的 `v2_layered_cliff_straight_v2`、`_v3` 两个变体。
2. **建筑**：霜狼马厩与市场、中立市场。
3. **新月攻城与火器**：`desert_oasis` 风格缺的投石机、抛石车、弩炮、重型火炮等可训单位 VAT（以清单为准）。
4. **音乐**：玄曜、新月、霜狼、紫宸、曦阳、赤铁六国各补 `peace` ×2、`tension`、`battle`、`age_up`、`victory`、`defeat`，写进 `cues.json`，风格对应 CIVS.md 各国的音乐描述。用 `tools/audio-gen` 现有流程。
5. **音效**：56 个 `_placeholder_` 音效里，先换点击、选中、下令、建造完成、受袭警报、升代这六类高频音。

## 约定

- 造型和材质按 ART_DIRECTION 与 274 的标准，沿用已有的人形、服装、武器和道具底子；三角面和贴图预算同 274。
- 鱼和狮子要有待机动作；圣地是地面标志加小型祭坛，读起来要明显是争夺点。
- 每批 6–7 件一个本地提交，不合并不推送。音乐和音效单独成批。

## Allowed / Forbidden

- **Allowed**：`packages/assets-gen/**`、`tools/desktop-assets/**`、`tools/audio-gen/**`、`crates/empire-client/assets/**`（模型、VAT、音频与 `cues.json`）、`previews/`、`tmp/task-285/**`。
- **Forbidden**：`crates/**/src/**`、`packages/data/**`、其他文明已定稿资产。

## 验收

- `pnpm assets:validate --only <本批 id>` + `pnpm verify:fast`；
- 审片页：每件蓝红双色加 24 px 原生缩图；音乐给每首的时长和一段 20 秒试听；
- 第 1、2 批做完回报一次，其余做完再回报一次。
