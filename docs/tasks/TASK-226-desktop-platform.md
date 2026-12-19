# TASK-226 · 桌面平台服务与打包

> **2026-12-19 核对**：当前 [打包入口](../../tools/desktop-package/package.py) 输出 Windows 便携 ZIP。[286](./TASK-286-desktop-lint-sounds-and-package.md) 的离树启动不覆盖安装、卸载和干净账户复验；先核对安装器交付，再验其生命周期。历史目标里的启动参数不等同于现有启动器：`pnpm desktop:run --scenario …` 会选择浏览器工具。
>
> 以下保留原派发与阶段记录。

状态：本机验收通过，待在新建的 Windows 本地账户上复验安装与卸载。负责人：Codex。

## 目标

1. **平台服务**（`crates/empire-client/src/platform/`）：
   - 数据目录统一放在 `%APPDATA%/ProjectEmpire/`，包括存档、录像、设置、日志；
   - 设置文件与浏览器版 `game-preferences` 的字段对齐；
   - 单实例运行；
   - 崩溃时写崩溃日志，附带最近 200 行日志和 GPU、驱动信息；
   - 启动参数：`--backend dx12|vulkan`、`--windowed`、`--scenario <id>`、`--replay <file>`。
2. **打包**（`tools/desktop-package/`）：
   - 一条命令 `pnpm desktop:package`，产出 Windows x64 的便携 zip 和安装包，安装包用 WiX 或 cargo-packager；
   - 自动带上转换好的桌面资产和 WebView2 引导安装器；
   - 优化：发行版开启 LTO、按 CPU 指令集基线编译，去掉调试符号但另存 PDB。
3. **启动体验**：显示启动画面；首次运行时检测 WebView2 运行时，缺失就引导安装；检测显卡是否支持，不支持时给出明确提示，不能直接崩溃。
4. **更新预留**：留出版本号和更新检查的接口，先不接任何服务。

## 文件边界

- Allowed：`crates/empire-client/src/platform/**`、`tools/desktop-package/**`、根 `package.json` 新增的 `desktop:package` 脚本、本工单。
- Forbidden：`src/main.rs`、`src/render/**`、`src/hud/**`、`src/host/**`、`src/input/**`。

## 验收

- 在一台干净的 Windows（或者新建的 Windows 用户）上，用安装包装好后能正常启动；卸载干净。
- 按工单格式提交并推送。
