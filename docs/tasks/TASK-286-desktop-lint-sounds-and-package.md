# TASK-286 · 桌面内容体检、剩余占位音效与便携包（资产线程）

> **2026-12-19 核对**：下方 4.370 GiB 为 12 月 10 日包，不是当前新包实测；2.70 GiB 是估计值。重测时核清发布版本、资源清单、包大小和离树启动。未批准的资产重写方案不视为已经采用。
>
> 以下保留原派发与阶段记录。

状态：2026-12-10 派发；第一至三批当天合入 `36c58aca`，第四、五批已于 2026-12-10 合入主线，待拍板是否按方案一压进 4 GiB 发行线。负责人：Codex 资产线程。依据：审计 `tmp/audit-20261209/game_audit_report.md` §五 P0-5、P1-12、P2，§六 P1-2；收尾 [TASK-226](./TASK-226-desktop-platform.md) 的打包部分。三批连做，每批一个本地提交，第二批做完和全部做完各报一次。

## 第一批：桌面内容体检 `pnpm data:lint --desktop`

审计查出的隐身实体、错配马匹、六国静音和死科技，都是因为 `data:lint` 只查浏览器版 `base` 包。在 `tools/data-lint` 加一个 `--desktop` 模式，读 `packages/data/src/packs/desktop/content.json`，只查文件在不在、引用通不通，不建新框架：
- 每个单位和建筑都能按 `crates/empire-render/src/actors.rs` 的查找顺序（`v2_*` 模型或 VAT → 同兵种 `west_europe` → `models/nature/<key>.glb`）找到文件，列出落到通用兜底的；
- 每个单位和建筑都有专属 HUD 图标（规则照 `web/hud.js` 的 `subjectIcon`），列出回退到通用图标的；
- 八个音乐风格在 `music/cues.json` 里都有 peace、tension、battle、age_up、victory、defeat 曲目；
- 每项科技至少有一座本文明能造的建筑可以研究；`buildingAura` 之类的钩子所引用的建筑确实配置了它。
输出一张分节清单，出错时退出码为 1。整体运行 < 2 秒，不加新测试。数据和科技问题只列出来交主代理转模拟线程，不改 `content.json`。

## 第二批：补缺

- 16 族占位音效换成正式素材，每族 2 个变体，沿用 TASK-285 的做法和响度：battle_light、battle_medium、battle_heavy、building_destroyed、formation_charge、formation_charge_blocked、match_victory、match_defeat、treaty_proposed、treaty_completed、unit_death、unit_hit、work_farm、work_mine、work_slaughter、work_woodcut；
- 第一批列出的缺失 HUD 图标，照现有实心剪影图标集的规格补齐；
- 第一批列出、落到通用兜底的模型，先报清单，由主代理决定补哪些，不要自己开模。

## 第三批：便携 zip（`pnpm desktop:package`）

- `tools/desktop-package/`：release 构建 `empire-client`，关掉 `desktop-dev`（不要动态链接，不要热重载），只开 `webview2-hud` 和正式版需要的特性。产出 `dist/desktop/ProjectEmpire-<版本>-win64.zip`，内含 exe、`assets/`、`hud/`，以及 `ui/` 下 HUD 实际引用的子目录（`assets/ui`、`fonts`）。不要拷 `packages/client/public/assets/models`；
- `package.json` 的 `desktop:package` 改为指向这个脚本；旧浏览器版打包改名为 `web:package`；
- `crates/empire-render/src/lab.rs` 的 `asset_root()`：查找顺序为 `BEVY_ASSET_ROOT`，然后 exe 同级目录下的 `assets/`（目录存在才用），最后 `CARGO_MANIFEST_DIR`；
- 验收：把 zip 解到 `D:\pack-test\`，启动前临时改名 `E:\rtx\crates\empire-client\assets`，防止误读源码树，验完改回。开一局双河渡口，截图有 HUD、模型和音乐；报告 zip 大小和启动耗时。安装包、WebView2 引导安装器和 LTO 留到以后。

## 验收记录（第一至三批）

- 体检 `pnpm data:lint --desktop` 在 `E:\rtx` 跑 3.0 秒，有 24 个错误、1 个警告。转出：21 项科技不可研、herd horse 模型映射交模拟线程（283 补充）；2 个 aura 钩子本来就在 283；`trade_waystation` 进第四批。
- 21 个图标风格与现有剪影一致，通过。32 个音效沿用 285 的合成管线并做了响度对齐，通过。
- 便携包能离开源码树运行，但有 11.70 GiB：PNG 5.3、GLB 3.6、KTX2 2.7，同一贴图常打了两种格式，浏览器时代的 `models/buildings` 与 `models/units` 也占 1.3。这个体积不能发行，所以续派第五批。

## 第四批：中立商路驿站 `trade_waystation`

按风格圣经与中立市场的同一套语言出 `v2_trade_waystation.glb`，走资产全流程，并运行 `assets:validate`。体检的模型节应为 0 错误。

## 第五批：便携包瘦身

- 先量清楚 release 实际读取哪些文件：KTX2 替换 GLB 内嵌 PNG 后，外置 PNG 还读不读；旧 `models/buildings`、`models/units` 还有哪些查找路径会走到（`lab.rs` 的观察场景不算正式路径）。只打包会被读到的文件；
- 改变运行时行为的瘦身（例如剥掉 GLB 里内嵌的 PNG），只报出“方案 + 能省多少”，由主代理定；
- 目标是 zip ≤ 4 GiB；做不到就报告体积大头和对应方案。仍然只做一次 release 构建（不改代码就不必重编，复用上次的 exe），实机验收同第三批；
- 不改 `package.py` 以外的打包结构，不新增恢复与回滚机制。

## 验收记录（第四、五批，2026-12-10）

- **第四批通过**：`v2_trade_waystation`（2×2 格、5,636 三角面、蓝红差异 0 像素、原生 24 px 可辨）通过审片与 `assets:validate`，已发布至运行时资产根；配合 TASK-283 合入后 `pnpm data:lint --desktop` 全部五节达到 **0 Error / 0 Warning**。
- **第五批实机通过，体积待拍板**：只裁剪不可达文件使 ZIP 由 **11.70 GiB → 4.370 GiB**（−62.66%，4,707 条目全部通过 CRC），离源码树 `D:\pack-test\` 启动双河渡口 3.633 s 就绪且画面、HUD、音乐均正常；距 4 GiB 发行线仍超 **378.40 MiB**。剩余三大头：640 个 v2 GLB 1,847.57 MiB（其中已映射 KTX2 的冗余内嵌 PNG 占 ~1,708.89 MiB）、260 套 VAT 动画 PNG 1,338.03 MiB、2,032 个 KTX2 1,038.27 MiB。若需进 4 GiB，推荐在打包阶段将已映射 GLB 预重写为直接引用 KTX2 并剥离冗余 PNG（约压至 **2.70 GiB**，且源码树 GLB 保持原样）。

## 边界

- Allowed：`tools/data-lint/**`、`tools/desktop-package/**`、根 `package.json` 的脚本行、`crates/empire-client/assets/audio/**`、HUD 图标源与产物、`packages/assets-gen/**`、`crates/empire-render/src/lab.rs` 的 `asset_root()`、`crates/empire-client/Cargo.toml` 的 `[features]`（只能新增特性组合，不改 `default`）、本工单。
- Forbidden：`[profile.*]`、`.cargo/config.toml`、依赖版本、`packages/data/**`、`crates/empire-sim/**`，以及其余渲染和 HUD 代码。
- release 构建只编一次，用 `job-lock run --exclusive`，并且只在模拟线程不编译时跑。release 在共享 target 下的产物打包后删掉；不另设 `CARGO_TARGET_DIR`。临时文件放在 `tmp/task-286/`，交付后清理。
- 时限：每批半天。卡住就报告停下，下一步由主代理定。
