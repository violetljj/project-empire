# TASK-197 — M21 八大文明非对称玩法深化 + 新战术兵种 & 机制型科技拓展（含 2D 三视图→Blender 5.3 新资产）

- **负责线程**：Codex 5
- **设计授权**：**充分放开你的游戏设计与美术创意想象力！** 用户明确指出目前“单位种类、科技种类和差异、文明特色和差异，做的还是不够丰富和优秀”。你可以大胆设计真正能改变战局打法的新兵种、机制型/互斥分支科技与更鲜明的八大文明流派差异，只要严格遵守零硬编码（全声明式契约/Hook）与工程规范即可！

---

## 一、核心拓展方向（给方向启发，鼓励自主创意发挥）

### 1. 新增 4–6 种高辨识度战术新兵种（新建 `packages/data/src/packs/base/m21-units.ts`）
填补当前城堡/帝王时代的战术生态空白，每种新兵种必须有**明确战场定位、克制关系与独特主动/被动战术价值**（参考方向，可自由优化命名与机制）：
- **塔盾重装卫兵 / 拒马重步**（城堡，兵营）：超高远程护甲与对弓手/火器抗性，开阵稳推防线；
- **火铳龙骑兵（Carbine Dragoon）**（帝王，马厩/靶场）：高机动骑射火药单位，擅长绕后点杀重甲骑士与攻城器；
- **轻型野战鹰炮（Field Culverin）**（城堡/帝王，攻城厂）：高速部署、超远射程、专克敌方投石机/攻城炮/战舰的反炮兵专家；
- **战地工兵（Combat Sapper）**（城堡，兵营/攻城厂）：高对建筑破坏力且可前线抢修/搭建野战拒马与前哨的工程专家；
- **战地医官 / 军团旗手**（可选，修道院/城堡）：提供范围光环或战地治疗/移速攻速振奋；
- 所有新兵种通过 `packages/data/src/packs/base/index.ts` 的安全后置注入挂入对应建筑的 `production.trainableIds`（**严禁修改 `mil-buildings.ts` / `eco-buildings.ts` 以免与 TASK-196 冲突**！），并合理结合各文明禁用名单体现文化差异（例如游牧/太阳文明各有独特取舍）。

### 2. 新增 14–20 项“改变打法”的机制型 & 互斥分支科技（新建 `packages/data/src/packs/base/m21-techs.ts`）
告别枯燥的 `+1 攻 / +1 甲`，重点补齐：
- **互斥战术路线科技（`exclusiveGroup`）**（至少 3 组二选一战略抉择，比如：骑兵《重甲冲阵》vs《轻鞍奔袭》、弓手《火箭焚城》vs《破甲重镞》、步兵《铁壁方阵》vs《狂飙强袭》、经济《集权征税》vs《自由商帮》）；
- **高存在感功能/机制科技**：如攻城快速架设/高机动、火药溅射与射程质变、僧侣治疗/感化加速、斥候超大视野与反隐强化、城防射程与耐久跃升、军团训练加速与造价优化等；
- **每文明再补 1 项标志性时代特色科技（共 +8 项，使 8 文明各具 3 项独有科技）**，把每个文明的终局打法彻底拉开！

### 3. 拉大 8 大文明非对称玩法特色（`packages/data/src/packs/base/civilizations.ts` + `civ-ai-profiles.ts` + `abilities.ts` + `packages/sim/src/systems/civ-hooks.ts`）
通过声明式 `modifiers`、`hooks`（必要时在 `civ-hooks.ts` 扩展通用声明式 Hook 参数，**严禁 `if (civId === ...)` 硬编码！**）、特色主动技能与更鲜明的禁用/替代生态，让 8 个文明玩起来像 8 套截然不同的流派：
- **圣盾王国**：骑士授勋与什一税庄园、重骑冲锋压制；
- **苍穹汗国**：高机动掠夺经济、拆建筑/击杀爆资源与回血、游牧高人口；
- **玄曜皇朝**：官僚减费与时代爆发、连弩/火器阵列与城防建筑美学；
- **新月商邦**：极低商税、商路双资源回流、骆驼/沙漠高机动控图；
- **霜狼公国**：步兵前线筑营、以战养战掠金、脱战自愈与狂战突进；
- **紫宸拜占庭**：蓄水池联锁城防自愈、廉价反制军团与重装铁骑/希腊火；
- **曦阳神国**：无马高机动鹰豹步兵、击杀赐福爆发与神庙威望速推；
- **赤铁工坊邦**：矿业高炉联锁、攻城火炮造价返还与重工火力覆盖。

### 4. 为每一款新增兵种完成 2D 三视图 → Blender 5.3.0 高精 3D 资产闭环
- 严格遵守全局资产制作规范：
  1. 先用内置文生图产出每个新兵种的 **制作级标准四视图（正/侧/背 + 3/4 视图，纯色干净底）** 存至 `packages/assets-gen/concepts/`；
  2. 在新建的 `packages/assets-gen/blender/gen_m21_units.py` 中严格对照三视图实现 Blender 5.3.0 高精模型：**真实成年英雄比例（1:6.8–1:7.4，严禁大头娃娃）**、作战兵种优先采用**闭面盔/护面甲/深阴影兜帽**规避怪异程序化五官、真实 PBR 贴图 + WebP + Draco 压缩、`MAT_TEAM_COLOR` 独立材质槽、标准骨骼动画（`idle`/`walk`/`attack`/`death`）与 2D 头像图标；
  3. 在 `packages/assets-gen/src/asset-catalogue.ts` 中注册新兵种，执行 `pnpm assets:build --only <new_unit_ids> --skip-previews` + `pnpm assets:inspect --id <id>` 审片双图对照验收。

---

## 二、独占写入边界（严禁越界）

- **允许写入**：
  - `packages/data/src/packs/base/civilizations.ts`
  - `packages/data/src/packs/base/civ-ai-profiles.ts`
  - `packages/data/src/packs/base/abilities.ts`
  - `packages/data/src/packs/base/index.ts`（汇聚 `m21-units.ts` / `m21-techs.ts` 并无冲突地将新兵种 `trainableIds` / 新科技 `researchableIds` 注入目标建筑）
  - `packages/data/src/packs/base/m21-units.ts`（新建）
  - `packages/data/src/packs/base/m21-techs.ts`（新建）
  - `packages/sim/src/systems/civ-hooks.ts`（仅新增通用声明式 Hook 参数支持）
  - `packages/assets-gen/concepts/`（仅新兵种概念图）
  - `packages/assets-gen/blender/gen_m21_units.py`（新建）
  - `packages/assets-gen/src/asset-catalogue.ts`（注册新兵种）
  - 新增文明/兵种/科技单测（如 `packages/data/src/__tests__/m21-expansion.test.ts`）
- **禁止触碰**：`packages/contracts/`、`packages/data/src/registry.ts`、`packages/data/src/packs/base/entities/*`（不要动任何旧实体文件，全部通过 `m21-units.ts` + `index.ts` 注入！）、`packages/data/src/packs/base/techs.ts`、`packages/data/src/packs/base/m10a-progression.ts`、`packages/data/src/packs/base/tactics.ts`、`packages/sim/src/ai/`、`packages/sim/src/systems/economy.ts`、`packages/sim/src/mapgen/`、`packages/sim/src/nav/`、`packages/client/src/`。

---

## 三、验收命令

```bash
pnpm --filter @empire/data typecheck && pnpm --filter @empire/data test
pnpm --filter @empire/sim typecheck && pnpm --filter @empire/sim test
pnpm data:lint
pnpm assets:validate
pnpm balance:lab --mode matchups --budget 1000
pnpm sim:arena --matches 2 --ticks 1200
```
完成后简洁汇报新增兵种、机制/分支科技、8 文明特色深化亮点、新 3D 资产审片结果与测试结论。
