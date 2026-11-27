# TASK-087 — 音效与自适应配乐（Audio SFX + BGM）工作室级升级

- **负责人**：Codex 4
- **所属阶段**：M10 沉浸视听体验升级
- **授权与工作方式**：授予你**充分的 DSP 合成与音乐编曲自由度**（Web Audio 零外部大音频依赖、纯程序化高质感合成 + 立体声混音与空间衰减），打造真正耐听、有层次、一听就上头的中世纪史诗 RTS 视听体验！注意止损：音色温暖自然、零爆音/零内存泄漏、构建与 `qa:visual` 全绿即收工。

---

## 0. 严禁越界声明（零冲突多线协作）

- **仅允许修改 `packages/client/src/audio/**` 与极少量薄壳接入点（`packages/client/src/app/**` 中事件触发音效、传入当前玩家 `archStyle` 与 `age`）**。
- **绝对禁止修改 `packages/sim/**`、`packages/contracts/**`、`packages/data/**`、`packages/assets-gen/**`、`tools/**`**。
- **单文件复杂度红线**：按职责拆分子模块（如新增 `packages/client/src/audio/civ-motifs.ts`、`packages/client/src/audio/ambience-bed.ts`、`packages/client/src/audio/building-foley.ts`，每文件 ≤ 350 行），不要把 `foley-synth.ts` 或 `medieval-music.ts` 塞成上帝文件！
- **严禁执行 `git commit`**。

---

## 1. BGM 自适应配乐全面升级（`medieval-music.ts` + `civ-motifs.ts` + `ambience-bed.ts`）

现有 `medieval-music.ts` 仅有单一 8 小节 D-Dorian 循环，长局容易听腻且缺乏时代推进感与文明风味。请升级为 **4 维自适应中世纪配乐系统**：

1. **多乐段 A/B/C 曲式与留白呼吸（告别 8 小节死循环）**：
   - 设计 **3 个互相关联的乐段（A 主题抒情 / B 主题展开 / C 过渡留白休止）**，配以自然呼吸感（如乐句间 2–4 拍微静默、轻柔竖琴/鲁特琴泛音过渡），长局听 30 分钟依然舒缓耐听不烦躁；
2. **文明调式与乐器色彩（按玩家 `archStyle` 切换，零硬编码单文明）**：
   - `west_europe`：经典 D Dorian（鲁特琴 + 长笛 + 圆号）；
   - `east_asia`：D 宫五声音阶（古筝/琵琶拨弦亮度 + 萧笛气声颤音 + 大鼓）；
   - `desert_oasis`：D Hijaz / Phrygian Dominant 调式（乌德琴拨弦 + 帧鼓手鼓质感）；
   - `steppe_nomad`：宽广五声马头琴低音持续音（Drone）+ 疾驰骑马切分节奏；
   - `nordic_viking`：深沉 A Aeolian 低音弦乐 + 粗犷号角与皮革战鼓；
   - `byzantine_med`：庄严教会调式双声部圣咏垫底（柔和共振峰合成）+ 铜铃泛音；
   - `meso_sun`：木笛 + 温暖木槌马林巴/陶鼓律动；
   - 新增 `sound.setMusicalContext(archStyle, age)`，切文明或进入对局时平滑衔接，不生硬切断！
3. **四时代配器演进（Dark → Feudal → Castle → Imperial）**：
   - **黑暗时代**：清澈克制的独奏拨弦 + 微风自然底噪；
   - **封建时代**：加入温暖中音弦乐铺底与轻快长笛对位；
   - **城堡时代**：加入浑厚低音大提琴与远景铜管和声；
   - **帝王时代**：交响层次全开（低音持续、宽声场弦乐与高贵铜管点缀），听觉上真实感受帝国崛起！
4. **三级动态战斗过渡（Peace → Skirmish → Epic Siege）+ 极轻自然环境底噪（`ambience-bed.ts`）**：
   - 和平期叠入极克制、温暖低通滤波的**微风/林间偶发远鸟**环境床（音量严格受 `sfxVolume` 或独立温和衰减控制，绝不刺耳）；
   - 小规模遭遇（`combatIntensity 0.15–0.55`）渐入定音鼓与弦乐短弓；大规模会战/攻城（`> 0.55`）切入重战鼓、铜管号角齐鸣与高频冲击，战斗结束后平滑回落至和平主题！

---

## 2. 触感型 RTS 音效升级（`building-foley.ts` + `foley-synth.ts` + `sound-engine.ts`）

1. **功能建筑专属选中音效（`playSelectBuilding(defId?, tags?)`）**：
   - 打破“点所有建筑都同一个闷响”的单调感！按建筑语义标签/类别触发极具辨识度的短促中世纪拟音（≤ 0.35s、克制防疲劳）：
     - `blacksmith` / `arsenal` / `steam_foundry`：清脆铁砧敲击（金属双泛音）；
     - `market` / `guild_hall` / `caravanserai_palace` / `trade_waystation`：钱袋铜币轻响 + 羊皮纸卷声；
     - `lumber_camp`：清脆木楔砍击回响；
     - `mining_camp`：镐击岩矿金石声；
     - `mill` / `granary`：温和木风车齿轮嘎吱 + 谷粒沙响；
     - `stable` / `chapter_house` / `ovoo_pasture`：短促轻柔马蹄踏土/勒缰声；
     - `barracks` / `mead_hall` / `archery_range`：金属抽剑 / 弓弦轻弹；
     - `monastery` / `sun_pyramid`：空灵温暖修院铜钟泛音；
     - `castle` / `wonder` / `town_center` / `age_landmark`：沉稳庄重石门/号角微鸣；
2. **兵种分类选中与指令反馈（`playSelectUnit(tags?)` / `playOrderMove(tags?)`）**：
   - 步兵（甲胄盾牌轻碰）、骑兵（马蹄轻踏）、弓手（箭袋/弓弦）、攻城器（重木轴车轮嘎吱）、僧侣（柔和钵铃）、村民（工具轻响），全部带音高微扰动与频率限流（防多选狂点炸耳）；
3. **M10A 新系统专属反馈音效**：
   - `playPolicySwitch()`（国策羊皮纸火漆盖章 + 低沉铜印声）；
   - `playDoctrineAdopt()`（帝国宪章庄严和弦钟鸣）；
   - `playWaystationCapture()`（商道驿站占领双音号角 + 铜铃）；
   - `playVeteranPromote(rank)`（晋升 1/2/3 星渐进短号角，3 星王牌清亮华彩！）；
   - `playTechComplete()`（科技研发完工清脆竖琴上行琶音，区分于造兵完工）；
4. **防爆音与混音安全（`reverb-bus.ts`）**：
   - 核查并确保总线尾部有温和的 **`DynamicsCompressorNode` 软限幅保护**，百人混战同时触发剑矢/火炮/战鼓时依然清晰通透、绝不削波破音！
   - 全部旧 `SoundEngine` 方法签名保持 100% 向后兼容（新增参数全部可选）。

---

## 3. 验证与交付标准

1. 类型检查与客户端构建全绿：
   ```bash
   pnpm --filter @empire/client exec tsc --noEmit
   pnpm --filter @empire/client build
   ```
2. 跑核心浏览器巡检确保 `0 console error / 0 pageerror / 0 AudioContext crash` 且帧率不退步：
   ```bash
   pnpm qa:visual --only main
   ```
3. 回复时汇总新增音频模块、文明调式/时代演进与建筑/M10A 音效清单及构建实测结果，严禁 `git commit`。
