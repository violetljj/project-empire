# TASK-218 · Bevy 桌面客户端地基

状态：进行中。负责人：主代理（渲染与界面）。路线依据：[ARCHITECTURE §3](../ARCHITECTURE.md) 的 M1 阶段。这是正式客户端的第一步，不是试点。

## 第一周：先排掉五个硬风险

| 风险 | 验收内容 |
| :--- | :--- |
| GLB 资产 | 经 `tools/desktop-assets` 转换后，建筑、植被和带蒙皮动画的单位都能正确显示；动画能播放；`MAT_TEAM_COLOR` 换成阵营色；材质没有退化 |
| WebView2 叠加 | 加载一块真实 HUD 面板；输入能正确分流（点面板由界面处理，点空白处穿透到战场），键盘焦点正确，透明合成正确，拖动镜头时没有长帧 |
| DX12 / Vulkan | 两个后端都跑；记录实际启用的 GPU 功能（GPU 预处理、剔除、间接绘制）和帧时间 |
| 2000 个以上动画单位 | 分开测 CPU 端的动画采样与层级变换、GPU 蒙皮、阴影各自的开销。GPU 蒙皮不等于动画全在 GPU 上，如果 CPU 端撑不住，就改走顶点动画贴图 |
| 实时状态交换 | 大量单位每 tick 移动时，模拟线程到渲染侧的数据交换不能拖长帧时间 |

任何一项走不通，就按 ARCHITECTURE §3.4 处理，并立刻告诉用户。

## 之后：地基

3. 地形：读取 `MapDocument`。在 TASK-217 完成前，先读 TS 版导出的 JSON。
4. 镜头：45° 等距视角，平移、缩放、旋转，与浏览器版手感一致。
5. 实体渲染：按定义 ID 映射到 GLB，同模型合批，动画状态机（待机、移动、采集、攻击、死亡）。
6. HUD 通道：模拟侧约 10 Hz 推送差量 HUD 状态给 WebView，界面通过 JSON 回传 `SimCommand`。

## 文件边界

- Allowed：根 `Cargo.toml`、`crates/empire-client/**`、`crates/empire-contracts/**`（与 TASK-217 共用，地图类型由 Codex 新增）、本工单。
- Forbidden：`crates/empire-sim/**`、`packages/sim/**`、`empire-native/src/**`。

## 完成标准

能加载一张真实地图，看得到建筑、植被和会动的单位，阵营色正确；HUD 面板能叠加并交互。
