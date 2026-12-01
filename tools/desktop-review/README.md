# 桌面客户端审片与回归

使用已构建的 Bevy 客户端和桌面资产。默认读取 `target/debug/empire-client.exe` 与 `crates/empire-client/assets/`，换模型后运行资产同步即可。`--exe` 和 `--asset-root` 可指定其他构建。需要 Node 22+，像素对比还需要 `python` 和 Pillow。默认在 `tools/desktop-review/out/` 为每次运行新建结果目录。显式指定 `--out` 时也使用新目录，避免覆盖基准。

多个工作树编译时，Cargo 会把最近的客户端和 DLL 链接到 `target/debug/`。要固定到某次开发构建，可将 `--exe` 指向 `target/debug/build/empire-client/` 下对应的原始程序，并用 `--lib-dir` 指定该构建对应的 Bevy DLL 目录。

## 固定机位

```powershell
node tools/desktop-review/cli.mjs capture --backend dx12 --out tools/desktop-review/out/baseline
node tools/desktop-review/cli.mjs capture --backend dx12 --out tools/desktop-review/out/candidate
node tools/desktop-review/cli.mjs compare --baseline tools/desktop-review/out/baseline --candidate tools/desktop-review/out/candidate
```

旧版客户端通过 `EMPIRE_LAB_SECONDS` 和 `EMPIRE_LAB_SHOT` 截取真实窗口。西欧村落和草原营地用默认等距镜头高度 34，中央全景用 46。默认黄金时刻，省略循环播放的 VAT 队伍。旧入口按秒等待，拍摄时请保持窗口尺寸和机位。每个机位保存 PNG、启动日志、实际后端和像素尺寸。`--views` 可指定自定义机位数组。

```json
[{ "id": "western-road", "focus": [-14, 12], "zoom": 34 }]
```

对比需要同场景、后端、光照、焦点、缩放和像素尺寸。报告按原图分辨率统计任一 RGB 通道变化超过 12/255 的像素比例，以及三通道平均绝对差。`--channel-threshold` 可调整差值门槛，`--max-changed-percent` 可启用验收预算，任一机位超出预算时保留报告并返回 2。并排图的第三列是放大四倍的 RGB 差异。

## 渲染侧协议

新版接口需由 Bevy 实现。截图请求就绪后再计稳定帧，由截图保存回调退出进程。统一使用 1280×800 的物理像素视口。

```powershell
node tools/desktop-review/cli.mjs review --asset v2_town_center_west_europe_castle --asset v2_farm_west_europe
node tools/desktop-review/cli.mjs path --backend dx12
node tools/desktop-review/cli.mjs path --backend vulkan
```

`capture`、`review` 和 `path` 通过共享队列独占运行。`path --keyframes` 可替换黑林默认镜头路径。每次记录保留原始帧间隔和汇总，便于复核。

- `EMPIRE_SHOT_REQUEST` 指向 UTF-8 JSON `{ "version": 1, "output": "绝对路径.png", "settleFrames": 60, "width": 1280, "height": 800 }`。
- `EMPIRE_SCENE=review` 与 `EMPIRE_REVIEW_ASSET=<桌面资产清单 ID>` 进入独立审片场景，以黄金时刻、正交高度 34 和资产实际比例排列八个模型。阵营色按 `packages/contracts/src/primitives.ts` 的 `TEAM_COLORS` 顺序，仅替换队色槽。待模型、材质和实例全部可绘制后再响应截图。
- `EMPIRE_CAMERA_PATH` 指向 UTF-8 JSON `{ "version": 1, "output": "绝对路径.json", "warmupSeconds": 5, "keyframes": [{ "atSeconds": 0, "focus": [-14, 12], "zoom": 34 }, { "atSeconds": 4, "focus": [0, 0], "zoom": 28 }] }`。固定首机位预热后，按真实时间在关键帧间线性插值，独占镜头控制。在路径播放期间记录相邻 Bevy 主循环帧的实际毫秒间隔，结束后交付 `{ "version": 1, "backend": "dx12", "adapter": "实际显卡", "frameTimesMs": [16.7, 19.2] }` 并退出。P50／P99 使用最近秩。记录期间无需发起截图读回。

```powershell
node --test tools/desktop-review/protocol.test.mjs
```
