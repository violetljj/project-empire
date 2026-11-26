# TASK-027: 次世代 Web Audio 史诗动态配乐与拟真拟音引擎（M4B）

- **负责线程**：Codex 1（音频 DSP & 过程式音乐合成引擎）
- **前置契约**：Antigravity 已在 `packages/client/src/audio/sound-engine.ts` 锁定公开 API 签名，使 Codex 3 与 Codex 4 可无缝调用、零文件冲突。
- **严格文件边界（零重叠）**：
  - 允许修改：`packages/client/src/audio/sound-engine.ts`, `packages/client/src/ui/settings-menu.ts`, `packages/client/src/ui/settings-menu.css`
  - 允许新增：`packages/client/src/audio/reverb-bus.ts`, `packages/client/src/audio/foley-synth.ts`, `packages/client/src/audio/medieval-music.ts`
  - **严禁修改**：`packages/contracts/**`, `packages/sim/**`, `packages/assets-gen/**`, `packages/client/src/render/**`, `packages/client/src/app/**`

---

## 1. 核心目标

彻底告别当前 183 行简陋的“单振荡器 8-bit 哔哔声”，用零外部音频文件依赖的 **高级 Web Audio API 物理建模 + 卷积混响 + 动态自适应中世纪配乐引擎**，打造匹配《代号：帝国》电影级 3D 画面的沉浸听觉体验！

## 2. 四大声学与配乐模块（职责单一，每文件 `≤ 320` 行）

### 模块 1：`packages/client/src/audio/reverb-bus.ts`（母线混音、防削波限制与温暖大厅混响）
- 构建专业主干信号链：`sfxDry + sfxWet(Convolver) → sfxGain`、`musicDry + musicWet(Convolver) → musicGain` → `masterGain` → **`DynamicsCompressorNode`（防爆音防削波限制器）** → `ctx.destination`。
- 程序化生成平滑温暖的立体声 **大厅脉冲响应（1.6s 指数衰减过滤噪声 IR）** 喂给 `ConvolverNode`，让鲁特琴、笛声、警钟、号角立刻拥有厚重真实的中古教堂/原野空间感！
- 音量偏好（`musicVolume`, `sfxVolume`, `musicEnabled`, `muted`）持久化到 `localStorage`（带 try/catch 安全读写）。

### 模块 2：`packages/client/src/audio/medieval-music.ts`（自适应动态中世纪配乐）
- 在用户首次交互（点击/按键）唤醒 `AudioContext` 后柔和淡入，严格遵守浏览器 Autoplay 策略，静音或关闭配乐时优雅暂停调度器不浪费 CPU。
- **和平发育层（~76 BPM，D 多利亚 / 历史古调式）**：
  - **拨弦鲁特琴 / 竖琴琶音**：用 Karplus-Strong 拨弦滤波或快速衰减泛音叠加 + 低通包络 + 柔和立体声像，温暖清脆、绝不刺耳；
  - **温暖大提琴 / 风笛低音持续和弦（Drone Pad）**：双略微失谐锯齿/三角波过温和低通滤波 + 极缓慢呼吸包络；
  - **悠扬木笛 / 竖笛间奏旋律**：每隔数小节吟唱一段古雅短乐句（带微妙颤音与呼吸感），每次循环有温和变化避免机械重复。
- **战斗紧张层（由 `setCombatIntensity(0..1)` 平滑驱动，交战升起、停战 8 秒后柔缓回落和平）**：
  - **中古战鼓 / 定音鼓节奏脉冲**：低频皮鼓轰鸣 + 边框打击切分；
  - **低沉铜管战号长音 + 弦乐急促固定音型**：让大规模攻城与团战瞬间燃起来！
- **高光过门（Stingers）**：升时代、胜利/战败时短暂自动压低背景乐（Ducking）并奏响多声部管弦铜管号角！

### 模块 3：`packages/client/src/audio/foley-synth.ts`（多层拟真拟音替换全部旧音效）
- 所有高频音效加随机微小音高/滤波抖动（`±6%`）与节流，防止听觉疲劳：
  - **砍木 (`wood`)**：木质共鸣腔敲击 + 清脆木屑撕裂高频瞬态；
  - **采矿 (`mine`)**：清亮金属镐撞击岩石双泛音 + 细碎落石噪声；
  - **建造/修理 (`build`)**：扎实铁锤砸木板双音节；
  - **采集食物 (`food`)**：轻柔草叶/谷穗沙沙声；
  - **城镇警钟 (`playTownBell`)**：真实青铜大钟非谐波泛音列（基频 + 2.0× + 2.4× + 3.0× 长余韵混响），一响全场震撼！
  - **城门开合 (`playGateToggle`)**：厚重铁闸/木门摩擦低频 + 门栓落锁金属声；
  - **进贡与贸易金币 (`playTributeCoins`)**：3–5 枚清脆错落金币叮当级联；
  - **外交姿态变化 (`playDiplomacyHorn`)**：结盟（明亮大三度竖琴+号角）、中立（沉稳单音钟）、宣战（低沉苍凉双音战号）；
  - **地图信号灯 (`playMapFlare`)**：清透高辨识度雷达/号哨提示音；
  - **战斗命中 (`playCombatHit`)**：`sword`（金属刃交错铿锵）、`arrow`（弓弦弹射+箭矢入肉轻响）、`siege`（沉重滚石落地低频轰鸣）；
  - **选人/下令/完工/训练**：温润木质与铜器质感，彻底消除刺耳方波！

### 模块 4：接入 `packages/client/src/ui/settings-menu.ts` & `settings-menu.css`
- 在现有的 `F10` 设置弹层（主题切换下方）新增简洁优雅的「音频」区块：
  - **史诗配乐开关** + **配乐音量滑块** + **音效音量滑块**（直接调用 `sound.setMusicEnabled / setMusicVolume / setSfxVolume`），完全沿用现有 CSS 变量，视觉无缝融合！

## 3. Non-Goals（严格禁止过度工程）

- **严禁**引入任何外部 `.mp3`/`.ogg` 大体积文件或第三方音频库。
- **严禁**在无头 Chrome (`qa:visual`) 里因未手势激活 AudioContext 抛出未捕获异常或 Console 警告！
- **不改** `packages/sim/**` 或 `packages/client/src/app/**`。

## 4. 最小验收命令（跑通即交付）

```bash
pnpm verify:fast
pnpm qa:visual
```
