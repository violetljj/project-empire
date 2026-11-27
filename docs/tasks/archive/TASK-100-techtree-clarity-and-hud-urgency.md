# TASK-100 — 科技树明亮度与可读性重塑 · 战斗 HUD 紧急警示层级

> **负责线**：Codex 1  
> **文件写入边界（严格零重叠）**：
> - `packages/client/src/ui/tech-tree.css`
> - `packages/client/src/ui/tech-tree-modal.ts`
> - `packages/client/src/ui/hud-topbar.css`
> - `packages/client/src/ui/hud-feedback.css`
> - 严禁修改 `home-screen*`、`skirmish-lobby*`、`diplomacy-modal*`、`postmatch-modal*`、`settings-menu*`、`campaign-dialogs.css`、`hud-controller.ts`、`session-controller.ts` 或 `render/**`。

---

## 1. 背景与评审洞察

实机评审指出 UI 上最吃力的两处高频体验短板：
1. **科技树越需要提前规划的内容越暗越模糊**：当前 `.tt-cell:not(.unlocked) { opacity: .62 }` 把未来时代整列变暗，`.tt-card:disabled { opacity: .7; filter: saturate(.25) }` 又再叠暗一层（`0.62 × 0.7 = 0.43` 透明度！），再加上 `10px` 灰字造价，玩家想规划下一时代路线时非常费眼。
2. **战斗 HUD 紧急信号不够抓眼**：人口卡满（`.population.capped`）、闲置村民（`#btn-idle-vil.has-idle`）、胜利倒计时（`#victory-countdown`）这三件会立刻改变玩家操作的危急提示，目前辨识度弱于旁边的常驻功能按钮。

---

## 2. 详细改造要求

### A. 科技树清晰度与可读性全面升级（`tech-tree.css` + `tech-tree-modal.ts`）
1. **彻底取消双重叠暗**：
   - 移除 `.tt-cell:not(.unlocked)` 的整体 `opacity: .62` 压暗！改用**清透微妙的时代列背景色阶与顶部锁头/星标时代标题**区分已解锁与未来时代；
   - 待解锁/未来时代的兵种与科技卡片保持 **高对比清晰亮度（`opacity: 0.94–1.0`，清晰可辨的图标与暖象牙白标题）**，仅在卡片角标/状态文字清晰注明锁图标与所需时代或前置条件；
   - 仅**本文明明确禁用的卡片（`.node-banned`）**使用清晰红色斜划/禁用标记，且文字依然清晰不糊。
2. **放大并着色造价与前置信息**：
   - 将 `.tt-card-sub` 字号从 `10px` 提升至 `11.5px–12px`，提高对比度（告别昏暗 `var(--slate)`），并用柔和资源色或清晰标签区分食/木/金/石与前置依赖；
   - 保持 `1280×800` 与 `1024×768` 视口下零横向裁切、零布局溢出！

### B. 战斗 HUD 紧急警示视觉层级（`hud-topbar.css` + `hud-feedback.css`）
1. **人口卡满（`.population.capped`）**：
   - 醒目的朱砂/琥珀边框高亮 + 柔和节奏呼吸脉动光晕 + 亮红/暖金数值，一眼提醒玩家“卡人口了，快拍房子！”。
2. **闲置村民（`#btn-idle-vil.has-idle`）**：
   - 明快鎏金渐变徽章 + 轻快脉冲外环，让闲置村民数远比静态顶栏按钮更抢眼，点击即定位干活。
3. **胜利倒计时横幅（`#victory-countdown`）**：
   - 强化为高冲击力居中帝国危机/决胜横幅（鲜明鎏金×朱砂双色镶边、醒目倒计秒数字体放大、柔和警报光晕呼吸），保证玩家在激战中余光一瞥就能精准读出倒计时与归属势力！
4. 严守 `prefers-reduced-motion` 与 `[data-motion="reduced"]` 兼容（减弱动效时关闭闪烁动画但保留高对比静态警示边框）。

---

## 3. 验收标准

- `pnpm --filter @empire/client exec tsc --noEmit` 0 报错；
- `pnpm --filter @empire/client build` 成功通过；
- `pnpm qa:visual --only main,narrow,techtree` 全部 PASS、0 报错、0px 溢出（可顺手人工核对 `05_techtree.png` 确认未来时代清晰明亮）。
