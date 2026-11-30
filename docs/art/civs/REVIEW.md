# 圣盾王国与苍穹汗国设定集

TASK-238 首批审片。建筑从默认镜头能读出的屋顶与体块开始，门窗、檐口和纹样再收束到装饰带。两页均为 1664 × 936，采用同一组暖斜光与冷天光。

## [圣盾王国](west_europe/style-sheet.jpg)

1. **建筑轮廓**　城镇中心是双山墙加方钟塔，民居收成单陡坡屋顶，兵营横向展开。城堡靠厚方塔取胜，奇观靠教堂交叉塔与连廊拉高层次。
2. **构件**　门有半圆石拱与方木框，窗有尖拱与双连窗。石檐做阶梯托齿，木檐露短椽，雕饰用浅刻四叶花加细收边。
3. **单位**　村民用束带长衣和毛呢兜帽，步兵用壶盔、锁甲和鸢盾，骑兵靠重肩甲、较高的马身和骑乘姿态辨认。
4. **阵营色**　罩袍、盾面、队旗留 `MAT_TEAM_COLOR`，配浅色宽十字。审片用军蓝 `#385778`、旧骨白 `#D2C5A8`、烟熏橡木 `#705044`、冷板岩 `#454B56`。
5. **材质**　`stone_ashlar`、`plaster_lime`、`wood_old_planks`、`tile_slate`、`metal_iron`、`cloth_wool`。瓦片和墙石首先读出较大的明暗块。

## [苍穹汗国](steppe_nomad/style-sheet.jpg)

1. **建筑轮廓**　城镇中心是高台大毡帐，民居是低圆毡顶，兵营铺成长条张布棚。城堡是双守楼与木栅围合，奇观用叠层毡顶、石台和马尾旗拉开高度差。
2. **构件**　门有阶梯木楣与卷帘，窗用顶圈通风和木格小窗。檐口露绳扎与放射椽，织带使用阶梯人字和菱格。
3. **单位**　村民穿交领羊毛衣，步兵用短札甲和圆盾。弓骑用短弓、贴身护甲、低壮草原马和侧鞍袋组成轮廓。
4. **阵营色**　罩袍、盾面、队旗留 `MAT_TEAM_COLOR`，配浅色双人字。审片用孔雀青 `#377575`、浅毡色 `#DBCAAA`、陶褐 `#794638`、炭蓝灰 `#363F45`。
5. **材质**　`cloth_felt`、`cloth_linen`、`wood_planed`、`wood_bark`、`earth_rammed`、`metal_iron`。建筑织带的底色属于文明强调色。

## [共用材质与装饰带](../../../packages/assets-gen/materials/README.md)

设定页用内置 ImageGen 分两张制作。西欧参考[黄金时刻桥头会战](../exploration/round2/02-golden-hour-bridge.jpg)的材质与光照，草原另参考[冬夜草原营地](../exploration/round2/03-winter-steppe-camp.jpg)的毡帐结构。设定页是审片用视图，制作时以游戏默认镜头复核三维比例。

<details>
<summary>ImageGen 出图提示词</summary>

两页使用同一段版式提示词，分别追加各自的设定。

```text
Use case: stylized-concept. Create ONE finished high-resolution 16:9 horizontal production concept sheet, with an exactly readable editorial layout for a medieval RTS 3D artist. Design as sparse clean editorial specimen plates on a matte cool charcoal-grey studio board, warm slant key light from upper left and cool blue-grey sky fill. Reference the miniature game's realism, believable rough photographed surfaces, readable silhouettes, and lighting only from the provided reference(s). Make every building and costume physically plausible, entirely original, rendered like miniature PBR maquettes. Use a slight neutral shadow under each item, no outdoor backdrop or decorative frames. Everything including text has safe outer margins. At top leave a slim title bar. In the upper 45% present EXACTLY five distinct isolated buildings in one left-to-right row, all same 45-degree game-facing view with scale and clean silhouettes. Put exactly these short labels under the five columns: TOWN CENTER, HOUSE, BARRACKS, CASTLE, WONDER. Lower area: left half a 4-column by 2-row components matrix, exactly 8 close-ups, two each per column: DOORS, WINDOWS, EAVES, TRIM. Right half 3 clear pairs of small-scale model turnarounds, front and right profile of the SAME design for each of VILLAGER, INFANTRY, CAVALRY, include horse in both cavalry views. Highlight the team-color swatch with restrained color only on surcoat, shield face and a small separate pennant, with fine lines labeled SURCOAT, SHIELD and FLAG; also show the isolated simple shield glyph used on those three fields. In a compact bottom row show exactly four color chips with the provided exact hex codes under them and a short material row with the provided exact asset IDs, black or light grey readable sans-serif captions as appropriate. No microtext, placeholder text, logos, watermarks, scenery, game HUD, modern fasteners or existing game asset designs. Visually balance both halves of the lower board. Top row buildings need dominant scale. All views must fit without clipping, no repeated views of the same building.
```

圣盾王国

```text
Exact title KINGDOM OF AEGIS, small subtitle WEST_EUROPE. A sober temperate late medieval stone-and-timber kingdom. Design silhouette vocabulary: narrow steep double-pitched gables, squared limestone tower bodies, deep round arches, dark structural oak, staggered blue-grey slate. Five shapes left to right: (1) high twin-gable civic hall with square bell turret and open arched porch, (2) one tall asymmetric slate gable cottage with whitewashed infill over rubble plinth, (3) long low drill hall with short attached guardroom and visible racks under the overhang, (4) chunky square keep with two short square crenellated flanking towers and limestone curtain walls, (5) limestone chapter cathedral with one tall squared crossing tower and dimensional stepped cloister, contrast the stone bulk and vertical hierarchy. Components: round arch chamfer and a framed rectilinear door, lancet window and paired mullion, stepped stone cornice and carved oak rafter tails, cut double-bead stone and a repeating shallow quatrefoil oak band. The military heraldry is a single broad pale cross with four slightly flared ends on a shield, no other complex symbols. Villager linen belted kirtle and wool hood, infantry iron kettle helm with blue wool surcoat, shield and mail, cavalry heavy mail/plate shoulder silhouette and harness, cape/surcoat and shield same blue, pennant blue. Palette in order: #385778 #D2C5A8 #705044 #454B56. Exact material IDs: stone_ashlar, plaster_lime, wood_old_planks, tile_slate, metal_iron, cloth_wool.
```

苍穹汗国

```text
Exact title KHANATE OF THE STEPPE, small subtitle STEPPE_NOMAD. Nomadic engineering of the continental steppe. Use the second reference for yurt construction and the first for the matching warm/cool studio light. Vocabulary low circular cream-grey felt caps on thin radial lattices, exposed horsehair lashings, thick stitched band with flat geometric stepped chevrons, oiled larch on shallow packed-earth terraces; no masonry cathedral, onion domes or western stone towers. Five shapes left to right: (1) broad council ger under low felt cap with raised ring vent and radial ribs, timber platform and three shallow steps, (2) smaller squat family ger with an exposed rope lattice and single low door, (3) long low archer drill shed with roof of taut cloth stretched over timber frames, (4) timber palisade ring fort with two low octagonal timber guards and protected ger inside, (5) large tiered council pavilion on a cairn terrace with clustered smaller ger caps and a tall single ceremonial horsehair standard. Components: carved timber lintel with stepped border and roll-up felt doorway, two shapes of shutter/vent opening on ger structure, tied circular eave rope and exposed radial rafter end, two horizontal trims one stitched stepped-chevron band and one geometric diamond loom border. Heraldry a single broad rising double chevron in cream on peacock teal, good at 20 px. Villager wrapped knee-length plain wool coat and cap; infantry distinct round shield, padded split coat, compact lamellar torso and teal cloth surcoat; horse archer lean quilted lamellar, compact recurved bow, staggered saddlebag and a low steppe pony, teal surcoat and small teal pennant. Palette in order: #377575 #DBCAAA #794638 #363F45. Exact material IDs: cloth_felt, cloth_linen, wood_planed, wood_bark, earth_rammed, metal_iron.
```

</details>

## 审片结论（艺术总设计师，2026-12-01）

### TASK-238 两页设定：**通过**，按以下四条修改后进入建模

1. **文明强调色 ≠ 玩家阵营色**。阵营色由玩家席位决定（8 种），不属于文明。文明身份靠**纹章形状**表达（圣盾王国是宽十字，苍穹汗国是双人字）。两页里把军蓝、孔雀青直接放进罩袍、盾面、队旗，这只是审片示意。建模时，这三个部位一律走 `MAT_TEAM_COLOR`，纹章图形另作贴花，并要验证在全部 8 种阵营色上都清晰可辨。文明强调色只用在非阵营部位，例如织带、檐口彩绘、门楣。
2. **圣盾王国要拉开明度层次**。石灰岩、灰泥、方整石都是浅米色，默认缩放下整座城会糊成一片米黄。木构架用深色橡木；墙体在石材与粉刷之间做明暗交替；屋顶板岩必须是**中性灰**，绝不能偏蓝，否则会和蓝色阵营混淆（`tile_slate` 同理）。城镇中心的钟楼是远景里的标志，比例还可以再放大。
3. **苍穹汗国要避免"一片米色圆顶"**。毡帐和草原地面的明度太接近。每座建筑都要有深色结构作锚点：木平台、绳扎、深色门楣，再加一条彩色织带。兵营那座布棚的轮廓最弱，要加高立柱、加深屋檐阴影；城镇中心和民居除了大小，还要靠高台和旗杆在剪影上拉开区别。
4. **单位**：两页都过关。罩袍和盾面在默认缩放下要占足够面积，宁可略微夸张。

### TASK-237 共享材质库：**通过**，修 3 项

- `metal_copper` 像塑料：整体油亮、颜色均匀。改成粗糙度有变化，并加铜绿斑驳。
- `tile_slate`、`tile_blue_gray` 去饱和到中性灰，理由同上，防止被读成蓝色阵营。`tile_blue_gray` 现在像方格金属板，等做东亚文明时按筒瓦和板瓦的截面重做。
- 4 套由单张照片近似出的 PBR 可以暂时使用，在 `LICENSES.md` 标为"待替换"，以后有合适的实拍扫描就换掉。

### TASK-237 装饰带：**西欧不通过，草原部分通过**

问题出在方法上。檐口托齿、门拱隅石、窗棂、绳扎都是在照片上画了几道细线，读起来像矢量线稿，不像雕刻：没有体积，没有投影。装饰带的正确做法是：**先在 Blender 里把线脚截面、托齿、绳股、木椽真实建模，再把法线、AO 和高度烘焙到条带上**，这是装饰带的标准流程。
- 保留：`carving_quatrefoil`、`eave_oak_rafters`、`beam_oak_chamfer`、`woven_step_chevron`、`woven_diamond`、`window_lattice`。
- 重做：`eave_stone_dentil`、`door_arch_quoin`、`window_lancet_moulding`、`window_mullion`、`eave_lashed_rope`、`eave_rolled_felt`、`door_felt_strap`、`door_oak_threshold`、`beam_larch_lashed`。

### 下一步

TASK-239 竖切片**可以开工**：先用共享材质建模；装饰带的重做与它并行，完成后替换进去。新增规格两条：**每个模型最多 2 套 UV**（Bevy 只支持 2 套）；**单位的罩袍、盾面、队旗各是独立的 `MAT_TEAM_COLOR` 区域，纹章做成贴花**。

## 第二轮审片（艺术总设计师，2026-12-01）

**材质返修**：通过。铜绿和瓦片按返修报告的数据采信。

**西欧装饰带重做：木作通过，石作 4 条仍不通过**（`eave_stone_dentil`、`door_arch_quoin`、`window_lancet_moulding`、`window_mullion`）。现在是先建模再烘焙了，方向对，但浮雕依旧读不出来：底石的纹理噪点太碎，盖过了托齿、隅石和线脚的体积。改法：
- 底石换成更大尺度、更安静的方整石（或单独为装饰带调一张平静的石面）；
- 浮雕深度加到 3–6 cm，AO 对比加强，让低角度阳光下有清晰的投影带；
- 审片图改用低角度侧光（太阳高度 20–30°）渲染，正光看不出浮雕。

草原 4 条暂不复审，按同样标准自检。

**两座城镇中心：通过，补一条硬规则**
- 圣盾王国：钟楼、拱廊、双山墙的轮廓与设定一致；白墙、深色木构、中性灰板岩的明度层次正确。
- 苍穹汗国：木平台和栏杆给了深色锚点，浅毡配深色骨架，对比到位。
- **硬规则：建筑也必须带阵营色。** 两座的检查卡都显示"模型无阵营色面"。每座建筑至少要有一处 `MAT_TEAM_COLOR` 区域（队旗、门帘、遮檐布或屋脊旗），否则远景无法判断归属。按设定页上的旗帜位置补上，所有建筑都适用。
- 占地尺寸必须和数据包里该建筑的格子数一致，建模前先核对 `packages/data` 里的占地定义。
