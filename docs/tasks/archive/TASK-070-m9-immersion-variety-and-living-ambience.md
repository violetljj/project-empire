# TASK-070: M9 沉浸感与自然多样性革命（打破复制粘贴感 · 农田拼布 · 树林风曳与季相 · 羊群/战马毛色 · 炊烟飞鸟 · 多变体加载）

## 设计洞察
当 3D 单体精度已经达标后，决定 RTS 画面像“塑料沙盘”还是“鲜活中世纪世界”的最大分水岭是**多样性与生命气息**：
- 50 棵一模一样的橡树排成林，再高面数都像复制粘贴；
- 矿堆全是一个模具大小形状，显得假；
- 8 块农田全朝同一个方向、8 栋民居全是一模一样的瓦色朝向，显得像棋盘；
- 10 只绵羊身高毛色完全相同、20 匹战马全是同一匹克隆马，缺乏生命感；
- 城镇里没有袅袅炊烟、天空中没有零星盘旋飞鸟，世界显得“静止无人住”。

## 目标
在 **零额外 Draw Call 暴涨、零模拟确定性破坏（100% 纯表现层、按 `entity.id` 确定性哈希）** 的前提下，打造一套贯穿森林、矿脉、城镇、农田、动物群与天空生态的**有机多样性与活体氛围引擎**！

## 文件边界（严格零重叠 — 紧接 `TASK-068` 在 Codex 4 上执行）
- **允许写**：
  - `packages/client/src/render/entity-variety.ts`（新建，≤ 300 行：确定性形态/缩放/朝向/色偏/林下苔影/树冠风曳规则）
  - `packages/client/src/render/living-ambience.ts`（新建，≤ 260 行：单批次 `InstancedMesh` 晴空盘旋飞鸟群 + 活跃城镇/民居/铁匠铺/高炉袅袅炊烟与零星炉火微粒）
  - `packages/client/src/assets/asset-manager.ts`（支持 `manifest.json` 同 `logicalKey` 多变体模型列表 `resolveModelVariant(defId, archStyle, age, variantSeed)`！）
  - `packages/client/src/render/{world-renderer,atmosphere-fx,resource-visuals}.ts`（薄壳接入，严守 `world-renderer.ts < 790` 行，全仓大文件告警 `0`！）
- **严禁写**：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/assets-gen/**`、`packages/client/src/ui/**`。
- **严禁自行 `git commit`**。

## 核心沉浸感特性（全部基于 `entity.id` 确定性伪随机哈希，保证画面稳定不乱闪）

### 1. 森林、灌木与矿脉彻底告别“复制粘贴” (`entity-variety.ts` + `asset-manager.ts`)
- **多变体模型无缝支持**：升级 `AssetManager.resolveModel` 支持按 `variantSeed`（传入 `entity.id`）从同一 `logicalKey` 的所有已注册变体（例如 `oak_tree` / `oak_tree_v2` / `oak_tree_v3`、`gold_mine` / `gold_mine_v2` / `gold_mine_v3`、`house_*_v2`）中确定性挑选模型！在变体 `.glb` 到位前平滑回退主模型；
- **树木自然有机变化**：
  - 非等比宽窄与高矮变化（`scaleXZ ∈ [0.84, 1.18]`、`scaleY ∈ [0.78, 1.24]`）、全向 `0–360°` 随机旋转、自然树干微倾（`±4.5°`）；
  - 细腻叶片色相微差（暖阳金绿 / 苍翠森林绿 / 偏冷深松绿 / 极少数秋意琥珀点缀，通过轻量材质着色或颜色实例偏置实现，**尽量从 4–5 套共享微偏色材质池挑选，绝不为每棵树新建独立材质破坏合批！**）；
  - 轻柔错峰树冠微风摇曳（仅对可见且在视锥内的树木执行轻量矩阵/欧拉摆动）；
- **矿脉大小与形态差异化**：
  - 结合 `entity.resourceInitial` 储量体量 + `entity.id` 哈希，动态调节金矿/石矿的宽扁/高耸比例（`scaleXZ ∈ [0.84, 1.20]`、`scaleY ∈ [0.76, 1.24]`）与全向朝向，以及微妙岩体暖/冷灰偏色（从 3 套共享矿岩偏色池选取），让一片 4 矿金矿区呈现错落起伏的真实天然矿场！

### 2. 农田拼布、民居错落与城墙做旧 (`entity-variety.ts`)
- **农田 90° 拼布田垄**：按 `entity.id` 哈希为每块完工农田施加 `0° / 90° / 180° / 270°` 旋转（相邻农田自然形成交错纵横的中世纪欧洲田野拼布！）+ 3 档作物成熟色偏（嫩绿初熟 / 温暖麦金 / 熟透琥珀），彻底消灭棋盘复制感！
- **民居朝向与乡土色彩**：`house` 类 2×2 建筑按 `entity.id` 施加 `90°` 离散朝向变化（确保仍居中落在 2×2 格子内）+ 3 档轻微屋顶/墙面自然风化色偏；
- **城墙与木栅自然做旧**：相邻石墙/木栅在高度微调（`±3%`）与石面风化色调上略带自然手作差异（严守城墙 X/Z 接缝不露洞！）。

### 3. 兵团与兽群生命差异化 (`entity-variety.ts`)
- **绵羊/梅花鹿兽群**：按 `entity.id` 赋予自然体格差异（`0.85–1.14×`——成年母羊与小羊羔错落成群！）、绵羊羊毛 3 档自然毛色（洁白暖乳 / 温暖燕麦 / 约 12% 概率罕见黑褐花斑古种羊！）；
- **步兵与骑兵个体差异**：极克制的身高体格微差（`0.95–1.05×`，保持阵型整齐但不再像塑料复制品）+ 骑兵战马毛色从 3 档自然马色微偏（枣红 / 栗棕 / 深骝，绝不改动 `MAT_TEAM_COLOR` 阵营色！）。

### 4. 鲜活中世纪世界氛围 (`living-ambience.ts` — 极低开销 ≤ 2 Draw Calls!)
- **晴空盘旋飞鸟群**：1 个极轻量的 `InstancedMesh`（约 6–10 只翼展柔和扑翼的小型飞鸟剪影）在已探索的森林/河谷高空缓缓盘旋滑翔（受战争迷雾遮蔽，未探索区不可见）；
- **城镇袅袅炊烟**：在已完工且处于视野内的 `town_center`、`house`、`blacksmith`、`arsenal`、`steam_foundry` 屋顶烟囱上方缓缓飘起极轻柔透明的淡白/暖灰炊烟微粒（当建筑正在生产/研发时烟气略微活跃，营造“有人在打铁烤面包”的强烈烟火气！）。

## 验收命令
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios siege_battle,eco_stress,slope_march
```
- 确认 `0` 报错、`0px` 溢出、性能保持极速（`main ≥ 180 FPS`、`siege_battle ≥ 170 FPS`、`eco_stress ≥ 190 FPS`），亲眼打开截图确认树林、农田、羊群与炊烟极具自然生机与多样层次！
