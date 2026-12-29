# 代号：帝国 · Windows 试玩发布

**给玩家：只发「代号帝国.exe」。** 从[公开发行页](https://cnb.cool/project-empire-2026/windows/-/releases)取启动器，不是仓库 ZIP。Windows x64、.NET Framework 4.8、WebView2，玩家无需安装开发工具、登录 CNB 或申请试玩码。双击启动器 → 选目录 → 安装游戏 → 开始游戏。公网临时对局的房间邀请与下载安装无关。

**给发布者：** [先验收便携包](../../../docs/DEV_TOOLKIT.md#发行验收)。只用已核实可公开的本项目 Windows ZIP，绝不把源仓、玩家档案、诊断日志或凭据放进 ZIP。发布工具运行于 Windows x64，使用本机 .NET SDK 的编译器、框架程序集、仓库 Node 依赖与 QA 浏览器、Python 3.14+（cryptography 43+、requests）。不需要签名服务。更新签名供启动器验证游戏，**不等于** Windows Authenticode 签名。

## 下一次发版

**一次 main 推送对应一次 CNB 交付。** 本地提交不发布，可以先累积本批内容。统一从源码仓执行 `ship`，不要分开执行裸 Git 推送与独立的 `push` 或 `release --push`。这是项目发布入口，不是托管平台上的推送钩子。

本机已在 F:\ProjectEmpire-Releases\trial-001\windows 配置独立的 CNB 发行仓库克隆和官方 CLI 凭据助手；仅用于发布身份。别把游戏源码仓的 origin 改成 CNB。登录过期时在发行克隆中用 CNB CLI 登录 cnb.cool。换机器时可改用仅在发布进程有效的 CNB_TOKEN（有制品库写权限），或交互式隐藏输入，不要将令牌写入命令、脚本或版本库。

~~~powershell
# 在源码仓运行。先固定、复核这批提交；记录两端完整 SHA，重试时不要重新取值。
git fetch origin main
$base = git rev-parse origin/main
$commit = git rev-parse HEAD
git log --oneline "$base..$commit"
git diff --stat $base $commit
# 用目标提交的已验收 ZIP、新目录、单调递增序号和本次说明替换以下示例。
$zip = 'F:\ProjectEmpire-Releases\trial-003\win64\ProjectEmpire-0.1.2-win64.zip'
$out = 'F:\ProjectEmpire-Releases\trial-003\release'
$cnb = 'F:\ProjectEmpire-Releases\trial-001\windows'
pnpm desktop:launcher release --zip $zip --out $out --serial 3 --version 0.1.2 --notes "本次更新内容"
# 到这里仍是离线操作。复核 source.txt、发行包与说明后，执行下面这行才会公开。
pnpm desktop:launcher ship --base $base --commit $commit --input $out --cnb-checkout $cnb
~~~

- **仅文档或发布工具**（根 README、AGENTS、docs/ 或 updates/ 下非启动器客户端文件）：不制作新包，改用 `pnpm desktop:launcher ship --base $base --commit $commit --input $currentRelease --unchanged`。其中 `$currentRelease` 是与当前 CNB 正式版完全一致的本地签名目录。推送前后均要匿名复核，不改玩家版本号。包含游戏改动时不可用此选项。
- **验收及重试**：常规发布先上传并匿名验签 v序号，再推指定提交，最后切换 stable 并复读两端。出现 `Paired delivery verified` 才算完成，记录提交、版本标签和清单摘要。两端并非原子事务；若已推 Git 但 stable 未切换，使用**原命令、原 SHA 与原签名目录**重试，不重新打包。远端已有其他提交或新版本时先核对差异，不强推或覆盖。
- 上次已发布的序号不可重用。version 供人阅读，serial 决定新旧。相同哈希不重复上传。需要撤回有问题的版本时，用更大的序号发布经验证的修复提交，勿回拨 stable。不要并行发布到同一个频道。
- 使用默认频道 oci.cnb.cool/project-empire-2026/windows/desktop。先上传变化的数据块并提交 v序号 标签，匿名取回清单验签后才切换 stable，再匿名核对。公开仓库的内容不限朋友访问。每次 release 都能生成启动器，但相同频道、协议和发布密钥下，更新游戏不必重发 EXE；只有启动器本身升级时才需替换公开发行页附件。
- 首次 build / release 在 %LOCALAPPDATA%\ProjectEmpirePublisher 生成 P-256 发布密钥（signing.dpapi，仅本机当前用户可解密）和验签公钥（publisher.pub）。**保留原用户配置和密钥**，不要删除或改名，不要上传私钥。只复制 DPAPI 文件到另一账户不能恢复签名能力。丢失密钥后不能让旧启动器信任新密钥。
- 首装与更新先下载、验签和解包到独立版本目录，校验通过才切换 current.json。未变包复用本地文件；断点粒度 8 MiB。磁盘需容纳新版本与下载缓存，更新还保留一个旧版本。切换前备份 %APPDATA%\ProjectEmpire\saves 到安装根下 backups；回退不覆盖存档，暂停自动安装刚退回的更新，后续更高序号可继续更新。修复需要联网。本机版本可用但联网失败时可离线启动。

## 只更新大厅或 HUD

无需重编游戏或把同一工作树的其他改动混进来。保留已验收的上版便携 ZIP，单独准备只含本轮变更的扁平 HTML / JS / CSS 目录。若替换大厅页面，先用 [好友配置](../../../docs/DEV_TOOLKIT.md#联机与中继) 的 `friend_config.configure` 处理该页面的副本；补丁工具不会读本机地址或注入配置。

~~~powershell
node tools/job-lock/cli.mjs run --name hud-patch --resource light --output $zip -- python -B tools/desktop-package/updates/hud_patch.py --zip $previousZip --out $zip --version 0.1.2 --hud-dir $overlay
pnpm verify:release --smoke --temp-stage --zip $zip
~~~

工具验证原包文件摘要、模块依赖和资源引用，更新版本号、启动清单和来源记录，不更改原包。仅适合增加或覆盖文件；要删除或改动非 HUD 资源时，走完整打包流程。核对实际界面和操作后，按上节签名并发布。

## 验证

~~~powershell
pnpm desktop:launcher test                              # 仅合成包、本地 HTTP 和真实 Windows 控件
pnpm desktop:launcher test --live                       # 另从正式频道匿名验签、读取真实分片
pnpm desktop:launcher verify-live --out F:\ProjectEmpire-Releases\trial-002\readback
~~~

verify-live 使用相同 UI、下载器与安装逻辑，隔离测试配置，下载整版并运行随包只读核对。只对自有可信发行使用；不提交账号信息，不启动实际对局，不能代替便携包运行验收。输出含截图、隔离配置和完整安装副本。若仅需单独构建 EXE，用 pnpm desktop:launcher build --out <新文件.exe>。离线演示可在 release 时指定 --repo local，启动器和 channel 同目录使用；该模式不适合只分发单个 EXE。
