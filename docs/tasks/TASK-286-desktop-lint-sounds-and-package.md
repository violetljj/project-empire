# TASK-286 · 桌面内容体检、剩余占位音效与便携包（资产线程）

状态：2026-12-10 派发。负责人：Codex 资产线程。依据：审计 `tmp/audit-20261209/game_audit_report.md` §五 P0-5、P1-12、P2，§六 P1-2；收尾 [TASK-226](./TASK-226-desktop-platform.md) 的打包部分。三批连做，每批一个本地提交，第二批做完和全部做完各报一次。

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

## 边界

- Allowed：`tools/data-lint/**`、`tools/desktop-package/**`、根 `package.json` 的脚本行、`crates/empire-client/assets/audio/**`、HUD 图标源与产物、`packages/assets-gen/**`、`crates/empire-render/src/lab.rs` 的 `asset_root()`、`crates/empire-client/Cargo.toml` 的 `[features]`（只能新增特性组合，不改 `default`）、本工单。
- Forbidden：`[profile.*]`、`.cargo/config.toml`、依赖版本、`packages/data/**`、`crates/empire-sim/**`，以及其余渲染和 HUD 代码。
- release 构建只编一次，用 `job-lock run --exclusive`，并且只在模拟线程不编译时跑。release 在共享 target 下的产物打包后删掉；不另设 `CARGO_TARGET_DIR`。临时文件放在 `tmp/task-286/`，交付后清理。
- 时限：每批半天。卡住就报告停下，下一步由主代理定。
