# 桌面对局宿主

设置 `EMPIRE_OBSERVE=1` 启动全 AI 观战。所有席位都交给 AI，原有人机难度沿用，新接管的席位使用 Standard。镜头从第一席基地开局，可以移动，地图和 HUD 始终使用第一席的战争迷雾与资源视角。观战时不能给单位下指令。文件开局和黑林骨架开局使用同一套规则。

| 操作 | 桌面按键 |
| --- | --- |
| 暂停或继续 | `P` 或 `Pause` |
| 减慢一档 | `[` |
| 加快一档 | `]` |

速度有 0.5、1、2、4、8 倍五档。启动时可用 `EMPIRE_SPEED=8` 直接选档，默认 1 倍。在暂停时改速，继续后按新速度推进。WebView 输入框获得焦点时，战场快捷键让出键盘。

HUD 消息 `type: "state"` 每次携带数值 `speed` 和布尔值 `paused`。第一席被淘汰或整局结束时，消息提供该席的 `outcome` 与 `summary`。2v2 中第一席先败时摘要随即定格，队友仍可继续对局。全局终局冻结宿主时钟。

| HUD 字段 | 口径 |
| --- | --- |
| `outcome.result`、`outcome.reason`、`outcome.tick` | 本席的 `victory` 或 `defeat`，胜负事件的原因与发生 tick。原因取 `conquest`、`surrender`、`wonder`、`relic`、`sacred_sites`、`regicide`。 |
| `summary.durationMs` | 从开局到本席终局边界的游戏时间，单位毫秒。 |
| `summary.unitsTrained`、`summary.unitsLost` | 本席完成训练的单位数，以及模拟统计的单位损失。开局自带单位和时代赠兵不计入训练。 |
| `summary.buildingsBuilt`、`summary.buildingsLost` | 本席完工的建筑数及建筑损失。 |
| `summary.resourcesCollected` | 本席累计采集的 `food`、`wood`、`gold`、`stone`。 |

无窗口运行一场全 AI 对局时，在 PowerShell 里设置 `$env:EMPIRE_OBSERVE = '1'`，再运行 `cargo run -p empire-host --release --example match_smoke -- 2 1`。两个位置参数依次为席位数（2 或 4）和种子（1 到 5）。程序在自然终局或一小时游戏时间上限输出 JSON，包含胜者、胜因、结束 tick 和各席位状态。
