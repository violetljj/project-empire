# TASK-099 — 8 大文明专属旋律主题与「决胜 60 秒」史诗紧迫配乐

> **负责线**：Codex 2  
> **文件写入边界（严格零重叠）**：
> - `packages/client/src/audio/**`
> - 严禁修改 `packages/sim/**`、`packages/client/src/render/**`、`packages/client/src/ui/**` 或 `packages/client/src/app/**`。

---

## 1. 背景与评审洞察

独立评审精准指出当前配乐系统的两大跃升点：
1. **8 大文明目前共用同一套 20 小节旋律模板**，仅靠调式、速度与配器区分；尤其是 **圣盾王国 (`aegis_kingdom`)** 与 **赤铁工坊邦 (`ironforge_guild`)** 连西欧编配也完全共用，无法做到“闭着眼听 3 秒就知道自己选了哪国”；
2. **决胜倒计时缺少配乐高潮**：当「奇观 / 圣物 / 神圣遗址」进入最后 60 秒读秒时，配乐应把整个战局的紧张感托举至顶点，成就玩家难忘的「最后一分钟险守 / 孤注一掷反扑」体验！

---

## 2. 详细改造要求

1. **8 大文明专属旋律乐句与音色签名（按 `civId` 解析，保留 `archStyle` 降级）**：
   - 在 `civ-motifs.ts`（及可拆分辅助模块，控制单文件 `≤ 450` 行）中为全部 8 个文明编写 **各具辨识度、悦耳耐听的独立 A 段主题乐句（`theme`）与差异化发展/节奏律动**：
     - `aegis_kingdom`（圣盾王国）：庄严堂皇的骑士竖琴 + 铜管上行五度圣咏号角主题（Dorian，沉稳高贵）；
     - `ironforge_guild`（赤铁工坊邦）：**与圣盾彻底区隔！** 铿锵有节拍感的工坊打铁/铜钟律动 + 低音圆号坚定切分进行曲（Mixin/Aeolian，厚重精密工业感）；
     - `xuanyao_dynasty`（玄曜王朝）：灵动大气的东方五声古筝琶音 + 悠扬竹笛长音留白主题；
     - `steppe_khanate`（苍穹汗国）：三连音/附点奔马蹄声低音律动 + 苍茫辽阔马头琴式弓弦宽音程主题；
     - `crescent_league`（新月商邦）：增二度异域乌德琴华彩装饰音 + 手鼓切分跃动商旅主题；
     - `frostwolf_clans`（霜狼氏族）：苍劲深沉的北欧五度空灵弦鸣 + 低沉牛角号战歌主题；
     - `aurelian_empire`（奥瑞利亚帝国）：古典拜占庭辉煌圣咏和声 + 竖琴/铜铙庄严回响主题；
     - `solaris_empire`（太阳神帝国）：明亮木琴（Marimba）双音织体 + 祭祀陶鼓与排箫式呼应主题。
   - 通过 `snapshot-audio.ts` → `sound-engine.ts` → `medieval-music.ts` 传入当前观战玩家的 `civId`（平滑过渡切换，不爆音不卡顿）。
2. **「决胜 60 秒」紧迫配乐高潮层（Countdown Climax）**：
   - 在 `snapshot-audio.ts` 中读取 `snapshot.victoryCountdown`（当存在倒计时且 `remainingTicks <= 60 * 20` 即最后 60 秒，或敌方倒计时进入最后 90 秒时）；
   - 将紧急张力传给 `medieval-music.ts`：即便镜头暂未停在交火点，也自动平滑推高节奏紧迫度（叠加紧促低音弦脉冲、加密战鼓与双号角呼应），当援军真正接战时无缝推向整首乐曲的史诗最高潮！
3. **听感护耳与耐听度**：
   - 保持温暖自然的低通滤波、适度动态余量与柔和包络，避免刺耳高频或久听疲劳。

---

## 3. 验收标准

- `pnpm --filter @empire/client exec tsc --noEmit` 0 报错；
- `pnpm --filter @empire/client build` 成功通过；
- 代码中确认全部 8 个 `civId` 均映射到互不相同的专属旋律主题，且 `victoryCountdown` 紧迫层链路完整贯通。
