# TASK-113: M11-W2 前端 — 五大文化地貌视觉演出 + P0 RTS 硬核操作手感全面升级

- **负责人**：Codex 4（`packages/client` 前端渲染、交互与 HUD）
- **前置契约（已落地并编译通过）**：
  - `packages/contracts/src/content.ts`: 5 个文化地貌 `biome`（`east_asia_jiangnan`, `japanese_sakura`, `european_valley`, `desert_oasis`, `nordic_fjord`）
  - `packages/contracts/src/commands.ts`: `queued?: boolean`、`train.count: 1..15`
  - `packages/contracts/src/snapshot.ts`: `EntityRenderState.queuedWaypoints`、`PlayerHudState.gatherersByResource`、`SimEvent` `'under_attack'`
  - `packages/data/src/packs/base/entities/nature.ts`: `bamboo_grove`, `sakura_tree`（资产缺失时须优雅降级程序树冠，严禁阻塞！）
- **严格文件写入边界（零重叠）**：
  - 仅允许修改/新增 `packages/client/src/**`（含新建拆分模块，确保**所有文件 `< 780` 行，零大文件告警**）：
    - 推荐新建清晰子模块：
      - `packages/client/src/render/cultural-scenery.ts`（文化地标道具散射与文化桥梁选择）
      - `packages/client/src/render/queue-path-visuals.ts`（选中单位 Shift 队列金色路径线与航点标渲染）
      - `packages/client/src/app/under-attack-tracker.ts`（遇袭队列追踪、`Tab` 轮切跳转与 HUD 警报控制）
  - **严禁触碰**：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/assets-gen/**`、`packages/client/public/assets/**`。

---

## 核心交付要求

### A. 五大文化地貌电影级视觉与 16 图大厅
1. **文化地表色温与水体调色**：
   - 在 `terrain-builder.ts` / `map-section.ts` / `river-water.ts` / `minimap.ts` 中为 5 个新 `biome` 定制高审美调色与小地图色素：
     - `east_asia_jiangnan`（烟雨江南）：温润青瓷草坡 + 碧玉运河水色 + 淡雅水墨青雾韵味；
     - `japanese_sakura`（樱林古社）：柔苔翠绿草地 + 淡绯樱花粉点缀 + 清透浅溪；
     - `european_valley`（莱茵城堡谷）：深邃莱茵翡翠谷地 + 冷灰石灰岩崖壁 + 湛蓝宽河；
     - `desert_oasis`（黄金沙海绿洲）：暖金琥珀沙丘 + 亮松石绿洲水体 + 赭石岩脉；
     - `nordic_fjord`（英灵雪湾）：凛冽银白积雪 + 寒松苔岩 + 深邃冰川峡湾海蓝。
2. **文化地标道具合批散射（`cultural-scenery.ts` + `map-scenery.ts`）**：
   - 修正 `map-scenery.ts` 与 `resource-visuals.ts` 中树木识别（支持 `bamboo_grove` 与 `sakura_tree` 倾倒/树桩与轻微林间色差；模型尚未加载时优雅降级，不报错）。
   - 按 `biome` 经 `SceneryInstances` 合批散射新地标道具（完全支持战争迷雾且零帧率回退）：
     - `east_asia_jiangnan`：运河渡口优先铺设 `prop_bamboo_bridge`，古道与高台旁置 `prop_chinese_archway` + `prop_stone_lantern`；
     - `japanese_sakura`：参道与圣山四周矗立 `prop_torii_gate` + `prop_stone_lantern`，溪流铺 `prop_bamboo_bridge`；在 `living-ambience.ts` 为樱花地貌飘落轻盈粉白樱花瓣微粒！
     - `european_valley`：渡口优先 `prop_stone_arch_bridge`，崖顶与路口点缀 `prop_ancient_ruins` + `prop_cliff_outcrop`；
     - `desert_oasis`：绿洲与沙漠商驿四周矗立 `prop_desert_obelisk` + `prop_ancient_ruins`；
     - `nordic_fjord`：峡湾岬角与雪道旁矗立 `prop_nordic_runestone` + `prop_cliff_outcrop`。
3. **16 张地图大厅优雅排布（`skirmish-lobby.ts`）**：
   - 将地图选择列表优化为清晰的分组/标签或紧凑网格（经典战场 / 极端地形 / 文明风貌，16 张地图全部可选且带简短标签），确保 1280×800 与 1024×768 零溢出。

### B. P0 RTS 硬核操作手感 4 大升级
4. **Shift 队列指令 + 3D 金色路径预览（`battlefield-orders.ts` + `queue-path-visuals.ts`）**：
   - 按住 `Shift` 右键地面/资源/敌人、按住 `Shift` 下达 `attack_move`、以及按住 `Shift` 连续放置建筑时，给指令附上 `queued: true`（同时保留对受损攻城车/建筑的 `Shift+右键` 修理逻辑不受破坏）。
   - 新建 `queue-path-visuals.ts`，在 `world-renderer.ts` 中为当前选中己方单位的 `queuedWaypoints` 渲染纤细柔和的鎏金虚线折线与棱形航点标（零每帧 GC，低开销）。
5. **小地图右键战术指令 + 遇袭红波雷达与一键跳转（`minimap.ts` + `under-attack-tracker.ts`）**：
   - 在小地图 `canvas` 上拦截 `contextmenu` 并监听右键（`button === 2`）：
     - 选中单位时：向对应世界坐标直接发出 `attack_move`（若处于 A-Move 模式）或 `move` 指令（支持 `ev.shiftKey` 设为 `queued: true`！），并在小地图目标点闪现绿/红指令涟漪 + 播放对应音效；
     - 仅选中建筑时：直接向该点发出 `set_rally` 集结点指令！
   - 监听快照中的 `SimEvent` `'under_attack'`（仅 `viewerPlayerId`）：
     - 在小地图上渲染醒目的猩红扩散脉冲环（持续 4.5s）并播放低频节流告警音效；
     - 在顶栏/战场控制区提供紧凑的 **`⚔ 遇袭 [Tab]`** 告警按钮（仅近 12 秒内遇袭时显示，平时隐藏零占地）；点击或按 `Tab` 键瞬间将镜头跳转至最近遇袭点，连按可在多条战线间轮切！
6. **顶栏四资源实时采集人数显示 + 点击轮选（`hud-controller.ts` + `hud-topbar.css`）**：
   - 读取 `p0.gatherersByResource`（缺省安全降级为 0），在顶栏食/木/金/石 4 个数字旁以精致紧凑角标展示当前各资源采集人数（确保 1024×768 下顶栏不换行、不溢出！）。
   - 点击某项资源的采集人数角标，可一键选中该资源的采集村民并居中镜头。
7. **`Shift+点击` / `Shift+快捷键` 批量训练 ×5 + 多建筑均衡队列分发（`command-panel.ts` + `keyboard-input.ts`）**：
   - 在命令按钮与快捷键回调中传入 `shiftKey`：按住 `Shift` 点击训练按钮或按 `Shift + Q/W/E/R/...` 一次批量训练 **5 个单位**（并在 Tooltip 注明「`Shift+点击` 批量 ×5」）。
   - **多建筑联选均衡暴兵**：当同时选中多座己方同类型（或均具生产能力）的建筑（如 3 座兵营、2 座靶场）时，命令栏展示公共可训练兵种与总排队徽标；每次点击训练（或 `Shift` 批量 ×5）自动按**当前 `productionQueue.length` 最短优先**均匀分发给各座选中建筑！

---

## 验收标准与必跑命令
1. 所有新增/修改文件均严格 `< 780` 行，零 TypeScript `strict` 错误，零未捕获异常。
2. 必须通过：
   ```bash
   pnpm typecheck
   pnpm --filter @empire/client build
   pnpm qa:visual --only home,main,villager,narrow,lobby,civ_parade,naval_clash --extra-scenarios civ_parade,naval_clash
   ```
   - 确认 `qa:visual` 全绿（0 页面/Console/WebGL/网络报错，1280×800 与 1024×768 均 0px 溢出）。
