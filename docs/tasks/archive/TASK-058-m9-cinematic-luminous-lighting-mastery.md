# TASK-058: M9 电影级通透光影、空气透视与色彩立体感精雕（保深沉冷阴影 + 亮部晶莹通透）

## 目标
解决 RTS 画面中经典的「偏暗发闷」与「单纯拉亮变发灰没质感」两难问题，将《代号：帝国》的实时 WebGL2 画面推升至对标 **《帝国时代 IV》×《纪元 1800》×《庄园领主》** 的**电影级通透立体白昼光影**——受光面明媚晶莹、材质高光清澈、背光面保留深沉天蓝冷阴影与扎实接触阴影、空气中带有呼吸感与远景暖阳纵深！

## 文件边界（严格零重叠）
- **允许写**：
  - `packages/client/src/render/{battle-lighting,ssao-grade-pass,post-fx,terrain-builder,atmosphere-fx,river-water,scene-palette,world-renderer}.ts`
  - 可新建独立薄模块 `packages/client/src/render/sunlight-atmosphere.ts`（≤ 250 行），严守 `world-renderer.ts` `< 790` 行，全仓大文件告警为 `0`！
- **严禁写**：`packages/sim/**`、`packages/data/**`、`packages/contracts/**`、`packages/assets-gen/**`、`packages/client/src/ui/**`、`packages/client/src/app/**`。
- **严禁自行 `git commit`**。

## 核心视觉工程规格

### 1. 高对比清澈日光 + 天蓝冷阴影物理环境（`battle-lighting.ts`）
- **绝不靠简单抬高环境光把阴影洗白**！保持极具雕刻感的黄金斜阳角度（约 34°–36°）与 4096 级柔和 PCF 阴影；
- **升级 PMREM 天空盒 `bakeSky`**：构建更具层次的物理瑞利蓝天穹顶（清澈蔚蓝天顶 + 暖金晴空地平线 + 鲜明太阳耀斑高光瓣 + 柔和草地暖反光底面），让盔甲钢面、金矿、瓦屋顶和河流呈现清亮灵动的高光反射而非灰蒙蒙的死色；
- **精准调校主副光色温分离**：清澈暖白直射日光（提亮受光面）+ 沉稳清透的天蓝冷调半球光与柔和轮廓 Rim Light（勾勒深色树冠、骑兵头盔、城堡城垛背光边缘的晶莹轮廓线）。

### 2. 通透空气感、草地受光肌理与水面波光（`terrain-builder.ts`, `river-water.ts`, `atmosphere-fx.ts` / `sunlight-atmosphere.ts`）
- **地形明暗层次与生机**：优化 `terrain-builder.ts` 受光草地与林间光斑对比——阳光直射的草坡鲜活清亮带丝绒微光，云影区改为清透带轻微冷蓝偏色的柔和流云（告别发脏发暗的黑灰云斑！），坡面受光棱线有细腻暖金提亮；
- **空气透视与日光浮尘微粒**：在视野可见区加入极轻柔的**阳光空气纵深感（温和距离暖金/天蓝大气散射，绝不糊掉近景锐度）**与在树林/城镇上空缓缓漂浮的**柔和金色日光微粒（Sunlit Motes）**，赋予场景流动的呼吸感；
- **清澈河水波光**：强化 `river-water.ts` 的晴空天光倒影与斜阳细碎金鳞高光；
- **严防历史回归铁律**：**严禁**在建筑底面添加凸起土坡（`bank`/`bankLift`）或复用 `terrainMesh.material` 于局部 `groundMarks`，确保建筑贴地绝对零鼓包、零 Z-fighting 闪烁！

### 3. 电影级亮部通透色彩分级与干净接触阴影（`ssao-grade-pass.ts`, `post-fx.ts`, `world-renderer.ts`）
- 升级 `ssao-grade-pass.ts` 的后处理分级为**电影感高动态通透曲线 + 局部清晰度（Local Contrast/Vibrance）**：
  - 暗部与接触阴影扎实沉稳、带细腻天蓝底韵（绝不发灰泛白）；
  - 中间调色彩鲜明自然、不发闷不发黄；
  - 亮部高光通透灿烂、带温和 Filmic Roll-off 不死白过曝；
  - 极轻柔的屏幕边缘收光（保持焦点聚合而不压暗画面）；
- 精调选择性 Bloom（仅金矿、暖光窗、火盆、炮火/爆破柔和绽放，绝不糊画面）与深度感知双边 AO（墙脚/马蹄/树根接地真实，零人物外圈黑边、零迷雾锯齿）。

## 验收命令（务必亲眼审图确认通透度与立体质感！）
```powershell
pnpm typecheck
pnpm --filter @empire/client build
pnpm qa:visual --extra-scenarios siege_battle,slope_march
```
- 打开检查 `tools/qa-visual/out/01_main_1280x800.png`、`06_siege_battle.png`、`08_slope_march.png`，确保画面**既通透鲜活又明暗立体、0 报错、0 溢出、高帧率（≥ 100 FPS）、0 建筑鼓包/闪烁**！
