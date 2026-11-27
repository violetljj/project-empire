# TASK-073: M9 底层骨骼动画库全面重构（流体跑步 · 三拍奔马 · 蓄力打击感）+ 全军无损重注动作

## 目标
彻底解决前端反馈「单位和生物动作还是比较僵硬」的**源头短板**：在 Codex 4 刚修完前端播放层 `living-motion.ts` 之后，由本工单从 **Blender 5.3.0 底层骨骼关键帧曲线（`unit_motion.py`）** 入手，全面升级所有人形步兵、骑乘战马/骆驼的 `idle / walk / attack / gather / build / death` 关键帧，并批量重导刷新全部 M9 人形与骑乘单位 `.glb`（**保持 M9 新版 1:6 精美网格与贴图 100% 不变，只升级动作灵魂！**）。

## 文件边界（严格零重叠 — 与 Codex 1/2/4/5 零冲突！）
- **允许写**：
  - `packages/assets-gen/blender/unit_motion.py`（核心重写升级，≤ 360 行）
  - `packages/assets-gen/blender/reanimate_m9_units.py`（新建：快速批量驱动 `gen_m9_organic_core.py`、`gen_m9_core_military.py`、`gen_m9_civ_heroes.py`、`gen_m9b_siege_and_units.py` 重导或无损重注动作到 `packages/client/public/assets/models/units/*.glb`！）
  - 覆盖导出刷新 `packages/client/public/assets/models/units/*.glb`（严禁改 `nature/**`、`buildings/**`、`props/**`！）
- **严禁写**：`packages/assets-gen/concepts/**`、`packages/assets-gen/src/**`、`packages/client/src/**`、`packages/sim/**`、`tools/**`、`manifest.json`。
- **严禁自行 `git commit`**。

## 核心动作升级规格（电影级动画原则：Anticipation → Snap → Follow-Through）
1. **步兵 `walk`（告别 8mm 僵尸直臂滑步！）**：
   - 增加真实运动前倾（`Chest` 前倾 `9°–12°`）与鲜明双频重心起伏（`18–24mm`）；
   - 加大跨步与屈膝幅度（`Thigh ±36°–40°`、`Shin 0°→46°` 折膝抬腿）；
   - **手肘自然弯曲摆臂**（`Arm ±26°` + `Fore` 随摆臂动态弯曲 `22°–52°`，长枪/盾牌/弓箭手保持持械护身姿态而非空手乱甩！）；
   - 明显的胸髋反向扭转（`Chest yaw ±10°`，`Head` 反向稳视前方）。
2. **骑兵/骆驼 `walk`（从僵硬对称慢颠步升级为真三拍奔马/疾驰！）**：
   - 使用真实三拍不对称奔马相位（前左右蹄与后左右蹄错拍蓄力腾跃，大腿/小腿伸展与折叠达 `38°–48°`）；
   - 战马躯干 `Withers` 带节律俯仰与上下起伏（`24–32mm`）、马颈/马头随步态前后伸展点头（`HorseHead ±11°`）、马尾飘扬挥摆（`Tail ±18°`）；
   - 骑手随马背起伏自然“轻骑压浪”前倾减震，持枪/盾手臂稳健微动！
3. **`attack` / `gather` / `build`（强化蓄力 → 爆发打击 → 收势回稳的非线性节奏！）**：
   - 打破均匀等距关键帧！采用非对称节拍：慢蓄力扭腰举械（40% 时长）→ **极速爆发劈砍/刺击/放箭（12% 时长）** → 轻微过冲停顿（impact hit-stop）→ 自然回稳（38% 时长），并在 F-Curve 使用平滑贝塞尔缓动；
   - 村民砍树/挖矿 `gather` 加入明显俯身挥斧与拉回发力；`build` 保持翻转锤头双敲击节拍。
4. **`idle`（高空视角一眼可见的生命呼吸感！）**：
   - 更饱满的胸廓呼吸、缓慢重心左右转换、偶发转头环顾与轻微兵器戒备微调；战马间歇点头、轻甩马尾！
5. **严格保底兼容**：
   - 不丢失任何单位原有的动画轨名（`villager` 保留 `gather, build`；`mangonel`/`trebuchet` 保留 `pack, unpack, fire`；全部单位保留 `idle, walk, attack, death`）；
   - 确保所有重导出的 `units/*.glb` 100% 通过 `pnpm assets:validate`！

## 验收命令
```powershell
pnpm assets:validate
```
- 并抽检确认 `villager`、`knight`、`spearman`、`jaguar_warrior` 动画轨完整、面数与包围盒 100% PASS！
