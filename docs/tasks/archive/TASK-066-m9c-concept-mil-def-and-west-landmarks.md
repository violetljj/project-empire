# TASK-066: M9C-2 军事营房、城防堡垒与西欧城堡/奇观 15 栋「2D 概念先行 → Blender 5.3.0 精雕重制」

## 目标
严格执行 `docs/ASSET_PIPELINE.md` 第 3 节新规——**「Codex 内置文生图 2D 概念三视图先行 → Blender 5.3.0 精雕重制 → `pnpm assets:inspect` 双图自检」**，将全部 **15 栋军事训练建筑、城墙城门箭塔与西欧城堡/奇观** 补全 2D 概念图并精雕重制至宏伟写实 PBR 标杆（兼顾建筑 4 时代演化挂点兼容与无缝城墙拼接！）。

## 覆盖资产（15 栋，均导出至 `packages/client/public/assets/models/buildings/`）
先用 Codex 内置文生图生成统一写实中世纪风格 2D 概念参考图存至 `packages/assets-gen/concepts/`，再照图精雕并覆盖导出 `.glb`（底面中心 `(0,0,0)`、`export_yup=True`、`minY=0`、全部带醒目 `MAT_TEAM_COLOR`）：
### A. 军事营房与工坊（6 栋，3×3，≤ 8,000 tris）
1. `barracks_west_europe_dark`（木栅演武兵营、训练假人与兵器架）
2. `barracks_west_europe_feudal`（石基半木正规军营、厚瓦顶与军旗）
3. `archery_range_west_europe_feudal`（彩绘草箭靶场、挡箭木棚与制弓桌）
4. `stable_west_europe_feudal`（宽敞木石战马厩、拱门马槽、草垛与马具架）
5. `siege_workshop_west_europe_castle`（大型重木桁架器械工坊、巨型木轮、吊梁与投石机零件）
6. `arsenal`（皇家石砖火药兵工厂、铁烟囱、青铜炮管与黑火药桶）
### B. 城防墙门与哨塔（7 栋，除 `keep_tower` 2×2 外均为 1×1，≤ 8,000 tris；**城墙/城门必须严格保持 X 轴两端贴边无缝衔接，城门保留可动门扇节点名！**）
7. `outpost`（1×1 侦察木哨塔与瞭望火盆）
8. `palisade_wall`（1×1 尖顶绑绳原木栅墙，厚度适中衔接自然）
9. `palisade_gate`（1×1 原木城门楼与对开厚木门扇）
10. `stone_wall`（1×1 厚重石砌垛口城墙，精准 1.00m 宽无缝拼接）
11. `stone_gate`（1×1 雄伟石拱城门楼、铁闸与对开门扇）
12. `watch_tower_feudal`（1×1 修长挺拔的石砌瞭望箭塔、雉堞箭孔与板岩尖顶）
13. `keep_tower`（2×2 厚重方形重型要塞箭堡、四隅角楼堞口与高挑战旗）
### C. 西欧终极地标（2 栋，4×4，≤ 15,000 tris）
14. `castle_west_europe_castle`（4×4 雄伟石砌四塔诺曼/哥特皇家城堡、护门吊闸、内庭主堡与飘扬阵营巨旗、暖光箭窗）
15. `wonder_west_europe_imperial`（4×4 震撼人心的中世纪帝国金顶大教堂奇观、飞扶壁、华丽彩色玻璃花窗微 `emissive` 与高耸金尖顶）

## 文件边界（严格零重叠 — 与 Codex 1/3/4/5 零冲突！）
- **允许写**：
  - `packages/assets-gen/concepts/` 下对应上述 15 栋建筑的概念图
  - `packages/assets-gen/blender/gen_m9c_mil_def_buildings.py`（新建，`< 750` 行；如需可拆 `m9c_fort_helpers.py`）
  - 覆盖导出上述 15 个 `.glb` 至 `packages/client/public/assets/models/buildings/`
- **严禁写**：`farm.glb`、Codex 1/3 负责的建筑 `.glb`、`nature/**`、`units/**`、`props/**`、`textures/**`、`asset-catalogue.ts`、`manifest.json`、`gen_portraits.py`、`pbr_craft.py`、`.gitignore`、`packages/client/src/**`、`packages/sim/**`。
- **严禁自行 `git commit`**。

## 验收命令
```powershell
pnpm assets:inspect --id castle_west_europe_castle
pnpm assets:inspect --id wonder_west_europe_imperial
pnpm assets:inspect --id keep_tower
pnpm assets:inspect --id barracks_west_europe_feudal
pnpm assets:validate
```
