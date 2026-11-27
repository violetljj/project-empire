# TASK-116: M11-W3 前端 UI 与视觉 — 双特色建筑/兵种全量展示 · 新建造栏 · 海上旗舰与风琴炮演出

- **负责人**：Codex 4（`packages/client` 前端 UI、大厅、科技树与 3D 表现）
- **前置契约（已落地并编译通过）**：
  - `packages/contracts/src/content.ts`: `CivilizationDef.extraUniqueBuildingIds?: string[]`
  - 20 件新实体 ID 约定（参见 `TASK-114` / `TASK-115`）：
    - 通用建筑：`war_camp`, `treasury_vault`, `stone_bastion`
    - 通用兵种：`shield_swordsman`, `halberdier`, `hussar_raider`
    - 6 新特色单位/旗舰：`royal_longbowman`, `organ_gun`, `viking_longboat`, `treasure_junk`, `mamluk_dhow`, `dromon_fire_ship`
    - 8 新第 2 特色建筑：`jousting_arena`, `khan_ger_fort`, `pagoda_beacon`, `madrasa_dome`, `runestone_circle`, `theodosian_bastion`, `obsidian_forge`, `iron_rail_depot`
- **严格文件写入边界（零重叠）**：
  - 仅允许修改/新增 `packages/client/src/**`（所有文件严格 `< 780` 行，零大文件告警！）。
  - **严禁触碰**：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/assets-gen/**`、`packages/client/public/assets/**`。

---

## 核心交付要求

### 1. 全面支持 `extraUniqueBuildingIds`（零硬编码）
- **`command-panel.ts`**：
  - 将 3 座新通用建筑加入村民建造菜单 `buildMenu`：
    - `eco`: 加入 `treasury_vault`
    - `mil`: 加入 `war_camp`
    - `def`: 加入 `stone_bastion`
  - 将当前文明的 **`[uniqueBuildingId, ...(extraUniqueBuildingIds ?? [])]`** 全部动态展示到对应分类建造页中（并统一打上专属紫金角标 `cmd-unique`），且确保只展示该文明拥有的专属建筑；
  - 生产命令栏正确过滤各文明专属兵种与 4 艘码头专属旗舰（仅当 `ownUnique` 时在对应文明码头/城堡/靶场/攻城厂显示，带紫金专属徽记）。
- **`skirmish-lobby.ts`**（遭遇战大厅文明档案卡）：
  - 将文明档案卡从单特色升级为清晰优雅的 **双特色建筑 + 双特色单位/旗舰** 展示（紧凑排布，严控高度，确保 1280×800 与 1024×768 零溢出！）。
- **`tech-tree-modal.ts`**（科技树弹窗）：
  - 在文明专属区块与建筑列中完整展示 `[uniqueBuildingId, ...(extraUniqueBuildingIds ?? [])]` 及所有专属单位与海上旗舰（过滤他国专属建筑与专属旗舰，避免污染科技树）。

### 2. 新单位/旗舰/建筑的 3D 表现、特效与优雅降级
- **`naval-visuals.ts` / `naval-combat-fx.ts` / `naval-fallback.ts`**：
  - 识别所有带 `ship` 标签的新旗舰（`treasure_junk`, `viking_longboat`, `mamluk_dhow`, `dromon_fire_ship`），自动享有水面浮力摇摆、白浪 V 型尾迹（巨型宝船可微调尾迹宽度更气派！）、希腊火喷射（`dromon_fire_ship`）与舰炮火光，并在模型尚未加载时提供优雅降级几何占位。
- **`vfx-system.ts` / `snapshot-audio.ts`**：
  - `organ_gun` 与 `treasure_junk` 命中/齐射时触发火药烟雾与炮击声效（基于 `gunpowder` 标签或武器弹道类型，零硬编码 `defId` 依赖！）。
- **`entity-presentation.ts` / `faction-pennants.ts`**：
  - 新通用建筑、8 座第 2 特色建筑的中文角色描述与战旗锚点/光环摘要自然显示，缺失资产绝不抛错。

---

## 验收标准与必跑命令
1. 所有修改/新增文件均 `< 780` 行，零 TypeScript 错误。
2. 必须通过：
   ```bash
   pnpm typecheck
   pnpm --filter @empire/client build
   pnpm qa:visual --only home,main,villager,narrow,lobby,techtree,naval_clash --extra-scenarios naval_clash
   ```
   - 确认大厅（双特色建筑/单位展示）、科技树、村民建造栏在 1280×800 与 1024×768 均 **0px 溢出、0 报错**！
