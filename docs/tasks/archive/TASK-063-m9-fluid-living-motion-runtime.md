# TASK-063: M9 单位与生物动作流畅度运行时引擎大升级（根治 50ms 步态微卡 · 惯性前倾 · 多骨骼次级生命感）

## 根因诊断（实测定位）
实机中单位与动物动作发僵、像发条锡兵，前端 `living-motion.ts` 存在 4 个核心问题：
1. **50ms 步态微卡停帧 Bug（`living-motion.ts:180`）**：`setEffectiveTimeScale(distance / (gameDt * nominalSpeed))` 直接用单帧位移算播放速度；当 20Hz 快照插值到达 `alpha = 1` 时 `distance` 短暂归 0，导致行走动画每 50ms 被强制冻结 1–2 帧，产生明显的机械顿挫感！
2. **生硬瞬间切帧（`living-motion.ts:149`）**：`walk` 仅 `0.03s` 淡入淡出，待机/起步/停步/攻击切换像抽搐切镜头；
3. **缺少物理重量感、动量惯性与骨骼次级动态**：单位起步/停步没有加速前倾与刹停回弹，待机时几乎静止成雕像，缺少自然重心微移、头部随机环顾张望、骑兵奔袭伏身、战斗蓄力扭腰与打击顿挫；
4. **动物颈部双重叠加冲突**：绵羊/梅花鹿的 `.glb` 已带 Blender `Neck`/`Head`/`EarL`/`EarR` 低头吃草骨骼动画，`living-motion.ts` 在其上硬叠加额外 `neck.rotateX`，在 `idle ↔ walk` 切换时导致发僵或突兀甩头。

## 目标
不改任何模拟核逻辑，仅在渲染演出层把全部 **步兵、骑兵、弓手、村民、绵羊、梅花鹿与攻城单位** 的实时动态升级为**丝滑、有重量感、充满呼吸与自然生命力**的商业 RTS 水准（同时严守零额外性能负担！）。

## 文件边界（严格零重叠 — 紧接 `TASK-060` 之后执行）
- **允许写**：
  - `packages/client/src/render/living-motion.ts`（核心重写升级，≤ 360 行）
  - `packages/client/src/render/world-renderer.ts`（仅如需传入少量状态参数，严守 `< 790` 行）
- **严禁写**：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/assets-gen/**`、`packages/client/src/ui/**`。
- **严禁自行 `git commit`**。

## 核心改造规格
1. **彻底根治 50ms 步态微卡 (`setEffectiveTimeScale`)**：
   - 新增平滑阻尼速度状态 `smoothedSpeed = damp(smoothedSpeed, travelSpeed, 10, dt)`；
   - `walk` 动画播放速率由 `clamp(smoothedSpeed / nominalSpeed, 0.72, 1.75)` 平滑驱动，绝不再被单帧 `distance === 0` 归零冻结！
2. **电影级动作融合与防抽搐滞回**：
   - 动作切换采用 `crossFadeTo` 平滑权重过渡：`idle ↔ walk` `0.16s`、`walk ↔ attack` `0.12s`、`idle ↔ gather/build` `0.15s`，死亡无缝过渡 `0.10s`；
   - 优化移动判定滞回阈值与最短停留窗口，消除到达目标边缘或微推挤时“走-停-走-停”鬼畜抖动。
3. **真实重量感与惯性动力学（零性能消耗，纯四元数/欧拉阻尼）**：
   - **起步前倾与刹停回弹**：追踪平滑加速度 `accel = (smoothedSpeed - prevSmoothedSpeed) / dt`，起步与奔跑时身体自然前倾（步兵 `5°–8°`、骑兵冲锋 `9°–13°`），停步时柔和后仰回稳；
   - **转向压弯（Banking）与高低坡贴合**：骑兵高速转弯自然侧倾压弯，步兵上坡微前倾、下坡微后仰；
   - **打击感与蓄力回弹**：攻击/砍树/挖矿挥击节拍叠加有节奏的躯干扭转（`Chest` 骨骼叠加微扭）+ 击中瞬间干脆的前冲/弓弦后座回弹曲线！
4. **活体多骨骼次级动态（告别静态雕像，自动兼容所有 M9 新骨架）**：
   - 构造时缓存常见骨骼引用（`Head`, `Chest`, `Arm.L/R`, `Fore.L/R`, `HorseHead`, `Tail`, `Neck`, `EarL`, `EarR`）；
   - **待机生命感**：为每个单位分配错峰生物节律——缓慢重心左右微晃 + 胸廓呼吸 + 间隔 3–7 秒自然转头左顾右盼（`Head` 平滑偏航）+ 骑兵战马偶尔甩尾/点头；
   - **奔跑与行走增强**：在现有 `walk` 剪辑基础上，为人形轻微增强胸腰反向扭转与手肘自然弯曲感、为骑兵增强奔袭节律起伏与马尾飘动，使跑步显得轻盈有力而非滑冰；
   - **动物动作协调**：检测动物是否已有 Blender 烘焙的 `Neck`/`Head` 动画轨道——若有则用柔和权重平滑叠加随机张望与耳动，彻底避免与原生吃草动画打架；若无则提供完整平滑吃草/抬头警觉循环！
5. **性能友好**：遵循 `TASK-060` 视锥+迷雾裁剪原则，屏外实体零额外开销。

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios siege_battle,slope_march
```
- 确认 `0` 报错、`0px` 溢出、高帧率不回退，且单位行走/待机/交战/动物漫游画面自然舒展！
