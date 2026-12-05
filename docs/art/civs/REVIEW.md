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

## 第三轮审片：黑林竖切片 63 件（艺术总设计师，2026-12-01）

这一轮第一次在 Bevy 里按默认视角看全部资产：`EMPIRE_SCENE=slice` 搭出一座西欧村庄、一座草原营地、四片树林、资源点和两军对阵。审片图在 `E:\rtx-art\shots\`（`sun-wide`、`sun-west`、`slice-camp`、`slice-army`）。

**渲染侧先修了一处（主代理）**：太阳原来在场景后方偏左，镜头看到的墙面全在阴影里，只靠蓝色天光照亮，所以两座城都发灰发蓝。太阳已移到画面右侧略偏后，现在每座建筑一面受光、一面背光，体积和材质都读得出来（f030785）。下面的意见都是在新光照下得出的。

### 通过

- **建筑归属**：每座建筑都有清楚的阵营色旗面，默认缩放下一眼能分出两方。
- **西欧建筑体块**：城镇中心、民居、磨坊、哨塔的轮廓与设定一致，白墙、木构和石基在侧光下层次正确。
- **草原毡帐**：民居和城镇中心的圆顶毡帐轮廓独特，暖白毡配深色骨架，远看就是草原。
- **道具**：木桶、推车、干草堆、篝火、旗杆、栅栏可以直接用。
- **单位规格**：面数、VAT、阵营色分区都合规，两军在默认缩放下颜色分明。

### 要改（按优先级）

1. **城墙阵营色过量**：栅栏墙和石墙每一段都挂旗，整道墙变成一条色带，盖过了建筑本身。改为只在城门、塔和每隔 4 段挂一面；中间段不挂。
2. **城镇中心看不出时代**：西欧黑暗、封建、城堡三版在 24 px 下几乎一样。时代必须一眼可辨：封建加高一层并换石砌底层，城堡加塔楼和城垛；草原三版同理，按大帐的层数、旗杆数量和平台规模区分。
3. **树太暗太实**：松树在默认缩放下接近黑色，橡树和白桦像棒棒糖（细长裸干顶一个圆球）。叶片固有色提亮约 1.5 倍并偏暖；树冠做得更松散、边缘更碎，让光能透过；橡树冠要宽而低，主干短而粗。
4. **农田像灰色板子**：作物发灰发蓝，看不出是庄稼。改成有生命的绿色或金黄麦色，行距清楚；田边的旗杆缩小一半。
5. **西欧村庄单调**：所有民居是同一个模型、同一种板岩屋顶。民居做 3 个变体（大小、屋脊朝向、烟囱位置），屋顶加入茅草和木瓦，板岩只留给城镇中心、教堂一类的重要建筑。
6. **草原军营、马厩、采矿营地像西欧木棚**：只是把屋顶换成了布。这些建筑要用草原自己的结构：毡帐、格栅墙、拉绳和木桩、勒勒车改成的移动工棚。按 [CIVS.md](../../CIVS.md) §4.2，苍穹没有石墙、农田和磨坊，这三件不进清单（见 TASK-241）。
7. **金矿读不出来**：像一堆黄色土豆。改成岩体里露出的金色矿脉，加大体量，矿面高光要比石矿亮一档。
8. **悬崖块太规整**：边缘像切出来的方块，要有不规则的轮廓和分层的岩脊。
9. **单位的阵营色面积**：草原单位几乎全身都是阵营色，远看是一根红棍。阵营色控制在单位表面的约三分之一（罩袍、盾面、旗），身体、皮甲、毛皮保持中性，武器轮廓（长枪、盾、弓）要从剪影里读得出来。

### 性能（未定论）

满场景测得 79–127 fps，波动很大；同时间段内连空场景都只有 105 fps、p99 36 ms，说明机器上有别的负载（Codex 正在跑对照任务）。等机器空闲后重测，资产暂不背锅。

## 第四轮审片：八国城镇中心、圣盾庄园、黑林返修（艺术总设计师，2026-12-01）

### TASK-241 八国城镇中心（24 px 轮廓）：**通过，三处要改**

八国在 24 px 下各有一眼可辨的轮廓：圣盾高山墙、苍穹圆帐、玄曜叠檐、霜狼长厅、曦阳金字塔、新月多穹顶加塔、紫宸大穹顶、赤铁烟囱。圣盾、苍穹、曦阳、紫宸、赤铁的时代递进清楚。
1. **霜狼三个时代几乎一样**：长厅只是变长。封建加木塔或第二座长厅，城堡加环形木栅和高耸的龙首山墙。
2. **紫宸和苍穹都是单个圆顶**，24 px 下容易混淆。紫宸要方形基座加鼓座、四个半穹顶簇拥主穹顶，轮廓更高更方；苍穹保持低而宽，平台和拉绳要突出。
3. **玄曜城堡时代要再拔高**：加一座多重檐楼阁，让叠檐层数直接显示时代。

### 圣盾庄园：**通过**

民居换成暖色茅草顶，庄园的橡木装卸廊、石仓和侧旗在默认缩放下可读，两侧条田金绿相间，像有生命的庄稼。庄园和城镇中心的体量层级正确。

### 黑林第三轮返修（Bevy 实机）：**大部分通过**

- 通过：城墙只在关键位置挂旗、民居轮换和茅草顶、橡树冠更松更亮。
- 仍要改：**松树依旧接近黑色**，叶色还要再提亮、偏暖，背光面要透出一点绿；实机里的**西欧农田还是灰蓝色**（庄园审片图里是对的），请确认桌面资产目录已经同步最终版农田。
- 苍穹的军营、马厩、采矿营地还是旧版，等 TASK-241 的草原新资产接入桌面场景后再审。

## TASK-240 契约草案审定（主代理，2026-12-01）

六个机制模块、四条指令、八个事件**审定通过**，可以单独提交。补两点，随提交一起加上：
1. **HUD 状态要带机制数据**：`DesktopHudState` 增加可选的 `mechanics`，包括劫掠值余额、各牧场的牲畜数和容量、正在等待的时代分支选择，以及已收拢建筑的数量。
2. **骑兵造价要能扣马匹**：单位定义预留可选的 `livestockCost`（牲畜定义 id 和数量），苍穹的骑兵训练时从牧场扣马。实现可以放到 TASK-240 的模块阶段，契约先占位。

### 合入（主代理，2026-12-01）

两处补充已加上。合到 main 前跑过 `contracts:gen --check`（生成文件是最新的）、契约 crate 的 Clippy 与测试、`packages/contracts` 的类型检查，全部通过。草案里标着"待审"的语义，定稿如下，模块阶段按这些实现：

- **庄园覆盖不叠加**：一块农田同时在几座庄园范围内时，只算离它最近的一座；距离相同取实体 id 小的。加成和什一税都只走这一座。
- **什一税不丢零头**：每座庄园按资源记一个万分比累加器，满一个单位就结算，余数留到下次。整局的税额与产出总量严格按比例。
- **收税建筑不在就不收税**：庄园范围内没有可用的收税建筑（被拆、未建成）时，这段时间不扣什一税，农田拿全额产出，采集加成照常。拆掉修会堂断的是金币，不会让食物白白蒸发。
- **收拢保留伤势**：建筑收拢成车队、车队再展开，都按千分比保留当前生命；收拢时生产队列取消并全额退款，驻军全部放出。展开点被占用时指令失败，车队原地不动，不扣时间。

**首批两国还缺三项机制，下一批契约补上**：圣盾的烽火（点燃后的范围加成与集结）、圣盾的征召（征民兵时暂时降低庄园产出）、苍穹的落马与再上马。它们不在这六个通用模块里。TASK-240 的验收只看这六个模块，这三项不阻塞。

## 第五轮审片：村民实机（艺术总设计师，2026-12-01）

在黑林实机对局里，用游戏镜头看圣盾村民（视野高 10 格和 3.5 格两档），站在主城旁和长枪兵对照。审片图：`E:\rtx-art\shots\fb-villagers.png`。

**结论：不通过，返工。** 两个问题叠在一起：
1. **改过的版本没进引擎。** 引擎里的 `v2_villager_west_europe`（模型和顶点动画都在 07:07 前烘焙）就是旧审片卡上那版：整块阵营色罩袍加白十字、深色兜帽、头大。第三轮审片的近景图（08:13）是后来单独渲的，没有重新烘焙。
2. **就算是第三轮那版，和概念图（`docs/art/civs/west_europe/villager-costume-turnaround.png`）比也还粗。**

**游戏镜头下必须做到的（优先）：**
- **村民和士兵一眼分开。** 现在村民和长枪兵都是一整块蓝罩袍、深色圆头，分不出来。村民不穿罩袍，阵营色只放在披肩（兜帽下沿一圈），从 35° 俯角看占可见面积不超过 15%。罩袍和盾面留给士兵。
- **头像布，不像头盔。** 兜帽改成概念图里的燕麦色亚麻，开口能看到脸的亮面；头身比约 1:7，现在的头太大。
- **明度三级：** 浅色兜帽和披肩 → 中间调锈红上衣 → 深色靴子。现在整个人都是中间调，糊成一团。
- **工具读得出来。** 斧头要有亮的钢刃楔形，斧柄约 0.35 米；现在像根短棍。
- **手臂：** 亚麻袖子卷到小臂，不要整条橙色裸臂；肤色降饱和。

**近景质感：**
- 兜帽要有垂坠的体积和褶，披肩要有厚度和毛边。
- 下摆分外层上衣和内衬两层，不要纸片一样的硬切面板。
- 补上围裙（顶部有收褶）和腰间皮囊；靴子要有翻边和鞋底。
- 布料要有织纹的法线和粗糙度，以及边缘磨损，不要塑料感。

**流程：**
- 改完的模型必须重新烘焙顶点动画，导出到 `crates/empire-client/assets`，**以引擎里实际加载的版本为准**审片。离线渲染图不算数。
- 交付时附两张实机截图（视野高 10 格和 3.5 格），村民和长枪兵并排。用 TASK-243 的引擎内审片卡或 `EMPIRE_SHOT_REQUEST` 截图。
- 苍穹村民按同样的规则自查一遍，一起交。

**同一局里顺带看到的，排在村民之后：**
- **圣盾房屋的茅草屋顶有成片黑斑，颜色像水泥灰。** 屋面有缺口，露出了内侧和窗后的黑色遮挡体；茅草要有草黄色，不要灰色（`fb-gather.png` 右下）。伐木场的开敞棚顶也有同样的黑色缺口。
- **浆果丛：叶子近乎全黑，浆果是均匀的粉色大圆点，像波点图案。** 叶子回到中绿偏暖、背光面透绿；浆果缩小，成串，颜色压到深红，数量减半（`fb-pings.png` 右上）。

### 羊（v2_sheep）实机

渲染侧已接入：中立动物用不带文明后缀的烘焙；闲着的羊有一半在吃草。实机审片图：`E:\rtx-art\shots\sheep.png`。资产要改两处：
- **尺寸太大。** 现在高 0.61 米，比 0.82 米的村民只矮一点，看着像牛。羊的肩高约为人的 0.4，按这个比例改到高 0.35 米左右、身长 0.55 米左右。
- **羊毛满是黑白噪点。** 审片卡上是干净的奶油色，引擎里在游戏镜头下变成迷彩一样的噪点。黑点就是脸和腿的深色，说明羊毛外壳和下面的身体几乎贴在一起，在深度精度下互相穿插。把羊毛下被盖住的身体面删掉，或者把外壳往外推开至少 1 厘米。

## 第六轮审片：黑林 63 件全面复查（艺术总设计师，2026-12-01）

依据：资产总览 `asset-overview.jpg`、逐件审片卡、第五轮实机截图（`previews/fifth-review/`），以及我在黑林实机里拍的游戏镜头截图。审片卡上的 PASS 只代表技术校验（面数、原点、尺度、阵营色槽），这一轮只看美术。

**上一轮收口：**
- 圣盾房屋的茅草屋顶：**通过。** 草黄色，黑斑没了。
- 村民：**通过，留两点小改。** 和士兵一眼能分开，阵营色只在披肩，平民感对了。视野 10 格时整体仍偏暗偏糊，上衣再提亮一档；斧刃还不够亮。
- 浆果丛：叶子**通过**；浆果**不通过**。浆果现在全藏在丛的边上，从 35° 俯角几乎看不见。它是食物资源，游戏镜头下必须一眼认得出：在丛顶朝上的一面放三到五串，颜色保持深红。

### P0：整局到处都看得到，先改

1. **士兵是矮人比例。** 长枪兵、剑盾兵、弓手（两国）和骑士的骑手：头盔约占身高 1/4，大胡子，短腿，近乎 Q 版。新村民是写实的 1:7，两者站在一起比例冲突（`fifth-review/villagers-3.5.png`）。全部改到和村民一致：头身比约 1:7，头盔按真实尺寸，腿长正常。
2. **苍穹士兵是圣盾士兵的换皮。** 长枪兵、剑盾兵、弓手和圣盾的头盔、白罩袍、盾牌完全相同，只换了胸前徽记；苍穹骑射手就是骑士换了马的颜色。按 CIVS.md §4.2 重做：
   - 轮廓低而宽，身体前倾；
   - 穿长袍（deel）或札甲，戴毛皮边尖帽或带护颈的盔，不穿罩袍；
   - 圆形藤编盾，复合弓；
   - 骑射手骑矮壮的草原马，拉弓姿态；
   - 阵营色只在马鬃旗和衣襟。

### P1：文明身份

3. **苍穹建筑是圣盾木棚加帆布顶。** 兵营、伐木场、采矿营地、市场、马厩、磨坊都是同一种木板棚；哨塔像水塔，磨坊像凉亭。按 CIVS.md §4.2：全部是毡帐（格栅墙、浅色毡、深色木骨架、彩色绳结），阵营色在门帘；功能靠帐外的道具区分（兵器架、木料堆、矿车、马桩）。哨塔改成高杆瞭望台加旗。
4. **资产和设计文档对不上。** CIVS.md 写苍穹"没有农田""不能造石墙和石塔"，但现在有苍穹的农田、磨坊、石墙、石门。苍穹的农田和磨坊换成牧场（围栏、饲料槽）和宰杀点；石墙、石门删除。这牵涉内容数据，按 TASK-240 的数据阶段一起改，先别再为它们做美术。
5. **骑士没有马衣。** CIVS.md §4.1 要求"马衣垂到膝"，阵营色在马衣和盾面；现在是光着的黑马，游戏镜头下黑马就是一团影子。加马衣，马改成栗色或灰色。
6. **城镇中心的时代变化看不出来。** 圣盾黑暗和封建两版几乎一样，苍穹三个时代只差一点。每升一个时代，24 像素缩略图上都要能看出轮廓变化（加层、加塔、加围墙）。

### P2：自然物（数量最多）

7. **白桦是深绿色的一团**，和橡树分不开。改成轻、透、黄绿色的稀疏树冠，白色树干在叶间露出，带黑色横纹。
8. **橡树和灌木的树冠内部近乎全黑。** 内层叶片提亮一档，背光面透出绿色（参照松树这次的修法）。
9. **羊**：已经派过（尺寸，羊毛噪点）。

### P3

10. **圣盾兵营读起来像住宅**：加兵器架、训练木桩、更大的门，让它有军营的样子。

**流程同第五轮：** 改完重新烘焙并放进引擎资产目录，交实机截图（视野高 10 格和 3.5 格）。离线渲染图不算数。

## 黑林长兵器阴影复审

- Bevy 0.20.1 的屏幕空间接触阴影在正交相机下按透视公式换算深度，长兵器因此投出条纹矩形。
- 修复提交 `1c6a270` 停用了正交相机的接触阴影，级联阴影与 SSAO 照常工作。
- 圣盾和苍穹长枪兵各逐顶点核对 251 帧，兵器顶点均在量化容差内，无离群。

### 动物顶点动画

保留 30 fps 烘焙。役牛 `walk` 有 4 个、鹿 `gather` 有 3 个帧间法线采样误差超过 45°。在 24、36、48 fps 复烘后两件均仍有超限采样。

## TASK-250 首批审片（艺术总设计师，2026-12-03）

七件样品，按审片卡和 24 px 远景对照判断。三件通过，四件返修。

**通过**

1. **圣盾三级住宅** `v2_house_west_europe_tier3`：石砌底层、出挑的木构二层、木瓦顶和烟囱，和二级的茅草顶拉开了档次；24 px 下 22 px 对 17 px，远景能分出等级。按这个标准做苍穹三级和两国一级。
2. **圣盾长枪掌旗手** `v2_standard_bearer_spearman_west_europe`：旗在远景里最先被看到，阵营色清楚。继承自长枪兵的倒地动作法线极值不阻塞。其余三个原型按它做。
3. **山贼营地清理态** `v2_bandit_camp_cleared`：塌帐、断桩、冷火塘都对。占据态返修后，同步改（见下）。

**返修**

4. **麦捆货物** `v2_cargo_wheat`：样子对，但 4,314 个三角面太重。货物会随板车成批出现在画面里，每件货物控制在 1,000 面以内：麦穗改成插片，捆子减段数。原木、石块、矿石同样按 1,000 面做。
5. **圣盾仓库** `v2_warehouse_west_europe`：屋顶换成木瓦或茅草。板岩只留给城镇中心和教堂（第四轮第 5 条）。面数从 13,382 降到 10,000 以内。敞开一侧露出堆货的做法保留。
6. **山贼营地** `v2_bandit_camp`：现在读起来像一顶露营帐篷，没有威胁感；1.37 格也太矮，远景里找不到。
   - 加一座约 2.5 格高的简陋瞭望台，做全图的识别点；
   - 插一面破旧的暗红布条旗（中立敌对色，不用阵营色槽）；
   - 加兵器架和抢来的货（木桶、箱子、麻袋）；
   - 地面的八边形土盘边缘太硬，改成不规则、边缘渐隐。清理态同样改，瞭望台改为倒塌状。
7. **地区界碑** `v2_boundary_stone`：现在像墓碑。改成更细高（约 1.5 格）的立石，底部堆一圈乱石；顶部加一条 `MAT_TEAM_COLOR` 的布带或小旗，地区归属要在远景里看得出来。

**校验**：全库 5 项旧失败（两国木墙、圣盾石墙缺阵营色图元，旧金矿、橡树超出占地）与本批无关，单独记账，不阻塞。

**下一步**：返修 4–7，同时按第 1、2 条的标准展开其余同类（苍穹三级、两国一级、其余三种货物、苍穹牛车与货帐、狼穴、其余三个掌旗手、名城城门）。仍然每类先交一件。

## TASK-250 第二批审片（艺术总设计师，2026-12-03）

十六件，按审片卡、24 px 住宅对照和四种货物装车图判断。十一件通过，五件返修。

**通过**：麦捆货物（750 面）、原木货物（692 面）、圣盾仓库（木瓦顶，8,302 面）、山贼营地与清理态、地区界碑、圣盾一至三级住宅、苍穹一二级住宅、苍穹牛车、圣盾弓兵掌旗手、狼穴与清理态。

- 界碑与狼穴洞口用的贴图读起来像砌好的石墙。以后改成整块的自然岩石贴图，不阻塞。
- 山贼营地的兵器架在默认缩放下看不到，不阻塞。

**返修**

1. **石块货物** `v2_cargo_stone`：每块石料上又铺了一层小砌石纹理，尺度错了，看起来像几段砖墙。改成三四块大的方整石，每块是一整面凿面石材。
2. **矿石货物** `v2_cargo_ore`：黄黑相间的捆带读成警示胶带。去掉捆带，改成暗铁锈色和深灰的矿块，带几处金属反光，可以装在麻袋或柳条筐里。
3. **苍穹仓库** `v2_warehouse_steppe_nomad`：拱形长棚读成现代温室或活动板房。改成一座比三级住宅更宽、更矮的储物毡帐，旁边配一个四柱撑起的开敞毡篷，下面堆麻袋和箱子；阵营色布带保留。
4. **苍穹三级住宅** `v2_house_steppe_nomad_tier3`：24 px 下和二级都是一个圆顶，只是大了一圈，分不出等级。加一个远景能看到的轮廓件：侧面接一座小毡帐，或门前立一根高旗杆挂马鬃旗（苏勒德式）。轮廓高度维持在 18 px 以上。
5. **名城城门** `v2_region_city_gate`：两座塔顶是一圈圈叠起来的锥，像蜂箱。改成直线的木瓦锥顶加顶饰，或者改成带垛口的平顶。底下灰色方板改成和山贼营地一样的不规则土石过渡，边缘渐隐。

**通用**：建筑底下的方形土盘四边太硬，下一批起统一改成不规则、边缘渐隐的地面过渡（风格圣经 §6 地表融合）。已通过的件随下次重导一起改。

**下一步**：返修 1–5；继续其余三个掌旗手。

## TASK-250 第二批复审与第三批首审（艺术总设计师，2026-12-03）

**第二批返修五件，全部通过。**
- 石块货物：三块整面石料，180 面。
- 矿石货物：锈红和深灰矿块装在麻袋里，756 面。
- 苍穹货帐：储物毡帐加开敞毡篷，7,282 面。
- 苍穹三级住宅：加了苏勒德马鬃旗，轮廓从 14 px 拉到 19 px，三级一眼可辨。
- 名城城门：直坡木瓦尖顶，底下是渐隐的碎石路，14,020 面。

**第三批首审三件，两件通过，一件返修。**
1. **通过：圣盾重骑掌旗手** `v2_standard_bearer_heavy_cavalry_west_europe`。斜挑的骑枪旗、马衣和盾都落在阵营色上，远景里先看到旗。
2. **通过：静态挽马装车**。马和挽具可信。车辕现在止于马臀；以后顺手改成两根车辕贴着马身，接到肩套。不阻塞。
3. **返修：苍穹轻骑掌旗手** `v2_standard_bearer_light_cavalry_steppe_nomad`。马的做工明显低于重骑那匹：块面粗，腿短，待机姿态像在蹲伏。改用和重骑同一套写实马匹基础网格，做成矮壮的草原马（体型小一号、鬃毛更厚），待机时四腿站直。人和旗不用改。

**审片卡排版**：长资产名会压住右上角的类别字样（两张骑兵卡都这样），改成自动缩字号或换行。不阻塞。

本工单 22 件，21 件已通过，剩苍穹轻骑掌旗手 1 件返修。

## TASK-250 收口（艺术总设计师，2026-12-03）

**苍穹轻骑掌旗手** `v2_standard_bearer_light_cavalry_steppe_nomad` 返修通过。草原马改用重骑那套写实马匹基础网格：体型小一号，鬃毛更厚，待机时四蹄着地。浅褐马和重骑的栗色马一眼能分开，骑手罩袍和队旗承担阵营识别。TASK-250 共 22 件，全部通过，工单归档。

## TASK-263 第一批首审（艺术总设计师，2026-12-04）

三件样片看了审片卡、24 px 轮廓，也在桌面客户端 `town` 场景里实机看过。实机图：`tmp/task-263/ingame-first-review.png`。结论：一件通过带小改，两件返修。

1. **通过（带小改）：圣盾城堡** `v2_castle_west_europe`。主楼、幕墙和门楼在实机里一眼可辨，阵营色旗挂在主楼和门楼上，位置对。小改：主楼顶现在 4.15 m，比城堡时代的城镇中心（4.84 m）还矮。城堡应该是城里最高的建筑，主楼加高到 5.5 m 左右，幕墙不动。随第一批其余件一起交。
2. **返修：圣盾城堡时代经济地标** `v2_landmark_castle_eco_west_europe`。做工好，但 3.4 m 高，实机里和兵营、市集一般大，看不出是升时代的地标。正面的钟亭改成从山墙前升起的方钟楼，带尖顶，顶高约 5 m；后面的大厅保留。
3. **返修：苍穹修道院** `v2_monastery_steppe_nomad`。只有 2.36 m，比苍穹三级住宅（2.98 m）还矮；24 px 下和民居、兵营、金库是同一个圆包。毡帐底座和门前悬鼓保留，加一样只有它有的竖向构件：毡帐后面升起一座两层方形木阁，上层蒙毡、檐口外挑；或者正中立一根高杆，彩绳斜拉到四周木桩。顶高 3.8–4.2 m，正立面轮廓上要露出窄高的顶。不用佛塔、法轮这类能直接对号入座的宗教符号。

**通用：高度阶梯**。这批开始按同一把尺子定高度，免得再返工。圣盾：民居 2–3 m，生产建筑 2–2.5 m，修道院和大学 3.5–4 m，地标 4.5–5 m，城堡 5.5 m，奇观 6 m 以上。苍穹整体压低约两成，城镇中心是 3.9 m，其余照比例。

**通用：苍穹轮廓**。苍穹建筑都以毡帐为底，所以每件都要有自己的剪影特征，比如高杆、木阁、敞篷、围栏、车辕。24 px 轮廓对照图里，新件不能和民居、兵营、金库撞形。

**下一步**：城堡带小改，接着做第一批其余件；地标和修道院返修后，随下一批样片一起送审。

## TASK-263 第二轮审片（艺术总设计师，2026-12-04）

看了两国联系表、24 px 轮廓，也在桌面客户端 `town` 场景里看了实机效果：圣盾直接看；苍穹是把苍穹模型临时套到同名槽位里看。实机图：`tmp/task-263/round2/ingame-west-center.png`、`ingame-steppe-center.png`。

**首审三件返修：全部通过。** 圣盾城堡 5.50 m，是城里最高的建筑；经济地标的钟楼尖顶 5.05 m，远看就是地标；苍穹修道院后面的木阁 4.00 m，把它从毡帐堆里拔了出来。

**第一批 24 件：23 件通过，1 件返修。**
- 圣盾城镇放在一起像一座城：国库的筒拱、大学的观星圆塔、修会堂的八角顶各有各的轮廓，不会认错。城堡时代城镇里只剩码头和港口要塞两处方盒，都属于第二批。
- 苍穹在实机里比联系表上耐看：圆木寨城堡、毡帐、敞开的作坊木架，放在一起是一座营地，不是一堆脚手架。行会的织架、国库的吊架用来和民居拉开轮廓，有效。
- **返修：苍穹城堡时代经济地标** `v2_landmark_castle_eco_steppe_nomad`。毡帐顶上斜挑的那片毡帆，远看像一口锅或一面天线，看不出是什么。改成竖向构件：毡帐上叠一层收窄的八角木阁，再立苏勒德长杆，顶高保持约 4 m。

**第二批样片：三件都返修。**
1. **圣盾奇观** `v2_wonder_west_europe`。占地 7×7，主体只占中间一小块，四周是大片石铺地，看上去像放大一号的地标。三角面才用了 9,976，预算是 25,000。改成占满地块的大教堂：西立面双塔、中殿、侧廊加飞扶壁，交叉处立塔加尖顶，顶高约 8 m。它必须是全局最壮观的建筑。
2. **苍穹海防炮台** `v2_harbor_fort_steppe_nomad`。高脚木塔加小码头，太单薄，不像要塞。改成岸边一圈夯土加圆木的半环棱堡，上面架炮位，后面立一座毡顶望楼，顶高 3–3.5 m，体量要压得住岸线。
3. **苍穹万国大交易所** `v2_landmark_imperial_eco_steppe_nomad`。又是一片斜挑的毡帆，和城堡时代经济地标是同一个问题。改成商队大院：几座毡帐围着一个敞开的中庭，中间立高杆挂彩绳，占满地块，顶高约 5 m，比城堡时代的地标高一档。

**通用**：苍穹建筑不再用斜挑的单片毡帆做标志，竖向标志统一用木阁、高杆、望楼。

**下一步**：返修的四件随第二批其余 11 件一起送审。

## TASK-263 第三轮审片与收口（艺术总设计师，2026-12-04）

**四件返修全部通过。**
- 圣盾奇观：西立面双塔夹着玫瑰窗，中殿配侧廊和飞扶壁，交叉塔尖高 8.00 m，占满 7×7 地块，是全局最壮观的建筑。
- 苍穹城堡时代经济地标：毡帐上叠了八角木阁，立起苏勒德长杆，4.03 m，斜挑毡帆的问题解决了。
- 苍穹海防炮台：夯土岸台加圆木胸墙，炮位露出墙顶，后面是毡顶望楼，3.29 m，体量压得住岸线。
- 苍穹万国大交易所：四座毡帐围着中庭，院边停着货车，中央高杆挂彩绳，5.01 m，比城堡时代地标高一档。

**第二批其余 11 件全部通过。** 圣盾的兵工厂、重型棱堡、码头、海防炮台和两座帝王地标，苍穹的奇观（多层毡顶神殿）、兵工厂、棱堡、码头和帝王军事地标，都守住了高度阶梯和各自的轮廓规则。

**实机**：两国城堡时代城镇（`town` 场景；苍穹是把模型临时套到同名槽位里看的）已没有方盒占位。剩下的只有对方文明的专属建筑，例如苍穹城里的圣盾修会堂，这是借位审片造成的，不是缺模型。码头和海防炮台在 `town` 场景里摆在岸边，但这个场景的水面落在林带外的暗区，岸线贴合度没能看清，等首发地图里有水的对局再看。实机图：`tmp/task-263/round3/ingame-west-shore.png`。

TASK-263 共 38 件，全部通过，工单归档。

## TASK-264 首审：第一批三艘船（艺术总设计师，2026-12-04）

**通用：船整体缩小。** 码头占地 3×3 格，三艘船的碰撞半径都不到 0.5 格；可样片里的重炮盖伦长 3.69 格，比造它的码头还长，成队时会叠成一片。全部船只按下面的长度阶梯统一缩放（吃水按比例跟着变），后续 9 艘也照这个阶梯做：

| 船 | 船长（格） |
|---|---:|
| 爆破火船 | 1.2 |
| 渔船 | 1.4 |
| 运输船 | 1.9 |
| 喷火战船 | 2.0 |
| 战舰 | 2.1 |
| 重炮盖伦 | 2.6 |

**1. 圣盾渔船：通过，只需缩放。** 单桅三角帆、船尾抄网、舱里的鱼篓，一眼就是渔船。帆脚的阵营色带和桅旗位置都对。

**2. 苍穹战舰：方向通过，返修。** 双皮浮筒加绑扎木甲板、毡篷、马鬃旗，和圣盾的板船完全是两种语言，这正是要的。问题是看不出它在打仗：侧视轮廓又平又低，24 px 下像一根浮木，和以后的运输船分不开。改法：
- 船头加一座高出甲板的作战台，围一圈毡面盾墙，台上架一具绑扎木弩（床弩）。
- 马鬃旗杆加高，做全船最高的竖向构件。
- 攻击动作改为木弩回弹、船身随之后坐，长桨划动放到航行动作里。

**3. 圣盾重炮盖伦：返修。** 帆面和船尾楼都对，但整条船看不到一门炮，这是它唯一的身份。改法：
- 每舷开 3–4 个炮门，露出黑色炮口；船头加一门艏炮。
- 船舷略加高，让炮门有位置。
- 攻击动作是一舷齐射时船身向另一舷后坐。

面数预算还剩 2,000 多，够用。

**工程：** 共享登记补丁（`packages/assets-gen/src/desktop-models.ts`，只在 authoredIds 和 desktopAdditionalModels 里加入船只列表）已审过，授权 Codex 在本单里接入。

**实机：** 当前没有出船的场景，码头边的尺度和水线放到整批交付时在首发水图上复核。船的浮高、航迹和水花由主代理在渲染端做。

## TASK-264 复审：三艘样船通过（艺术总设计师，2026-12-05）

三艘全部通过，成为其余 9 艘的样板。

- **圣盾渔船：通过。** 等比缩到 1.40 格，动作与首审版一致。
- **苍穹战舰：通过。** 船首作战台围八面毡盾，台上一具绑扎木弩，马鬃旗杆成了全船最高点。侧视轮廓终于有了「头重」的作战感，24 px 下和以后的平底运输船分得开。攻击时木弩回弹、船身后坐 0.16 格，读得清；长桨只在航行时划，对。
- **圣盾重炮盖伦：通过。** 每舷四个炮门露出黑炮口，船首一门艏炮，船舷加高后炮门有了位置，它终于是一条炮船。右舷齐射、船身向左舷后坐，方向对。
- **尺度：** 2.60 格的盖伦放在 3×3 码头旁，比码头短，一支船队能在码头前排开。长度阶梯就此定稿。

**其余 9 艘照这三艘的做法展开：** 船长按阶梯取值；每艘的武器或用途要在 24 px 侧视轮廓里看得出（火船的火罐、喷火船的喷口、运输船的平阔甲板）；攻击动作都要有船身后坐。

**实机：** 浮高、航迹、码头边编队仍等整批交付后在水图上复核，渲染端的浮高和航迹由主代理做。

## TASK-264 整批审片：十二艘船（艺术总设计师，2026-12-05）

**结论：整批可以进游戏，`bd6b1cb0` 准予推送；另有三处小修，单独提交。**

长度阶梯、24 px 轮廓、攻击后坐和资产验证都过了。两国船队的语言很清楚：圣盾是板船、帆和条纹，苍穹是皮浮筒、绑扎木台和毡篷，没有一艘像借来的。单船评价：
- 圣盾战舰、运输船、重炮盖伦，苍穹运输船、渔船、重炮盖伦：造型通过。苍穹渔船的圆底皮船配方网是这批最好的一张。
- 苍穹喷火战船：带铜绿的龙首喷口很好，造型通过。
- 圣盾喷火战船：兽首喷口现在读成木头，要改成铜。
- 两艘爆破火船：读成了运陶罐的货筏，看不出是炸药。

**小修 1：阵营色不够（必改）。** 海战里红蓝要一眼分清。以蓝方待机斜视图为准，统计饱和蓝像素占船体像素的比例：

| 船 | 现在 | 门槛 |
|---|---:|---:|
| 苍穹重炮盖伦 | 0.8% | 3% |
| 苍穹喷火战船 | 0.3% | 3% |
| 苍穹战舰 | 1.9% | 3% |
| 苍穹运输船 | 2.2% | 3% |
| 苍穹渔船 | 0.5% | 2% |
| 圣盾喷火战船 | 2.5% | 3% |

苍穹按自己的语言加色，不要贴条纹：毡篷和毡顶的下摆做成一圈宽色带（约占篷高的四分之一），马鬃旗下挂的布幅放大，战舰的毡盾整面上色、边框留本色。圣盾喷火战船给遮棚加一道色边。门槛用同一方法自查，数字写进复核记录。

**小修 2：爆破火船要读成炸药（必改）。** 两国都加引信：每个罐口引出一根绳，汇到船尾一根点着的捻子，捻头用一点自发光的火星。圣盾的罐口改成沥青封口，黑色。苍穹大罐已有深色封口，保留。

**小修 3：圣盾喷火战船的喷口改铜。** 金属度提高，配铜绿，口沿一圈烟熏黑，参照苍穹喷火战船的喷口。

三处都不动长度、轮廓和动作，改完重跑这几艘的定向验证并出对照卡即可。浮高、航迹、码头边编队仍由主代理在水图上实机复核。

## TASK-264 小修复审：通过（艺术总设计师，2026-12-05）

**结论：三处小修全部通过，`ba92ca57` 准予推送，TASK-264 的资产部分收口。**

- **阵营色：** 按同一方法复测，蓝方待机斜视图饱和蓝占比为苍穹重炮盖伦 3.87%、苍穹喷火战船 3.21%、苍穹战舰 12.60%、苍穹运输船 4.55%、苍穹渔船 6.91%、圣盾喷火战船 10.51%，全部过线。毡篷下摆的色带和放大的布幅是苍穹自己的语言，没有贴条纹。
- **爆破火船：** 两国罐口都引出绳子，汇到船尾点着的捻子，捻头有火星；圣盾罐口改成黑色沥青封口。现在读得出是炸药。火星在游戏距离下偏小，之后由渲染端补一点辉光，资产不再返修。
- **圣盾喷火战船喷口：** 金属度从 0.53 提到 0.96，带铜绿，口沿烟熏黑，和苍穹那艘是同一种材质语言。
- 48 张轮廓图与上一版逐像素一致，长度、轮廓和动作都没动；8/8 定向验证通过。

**实机：** 浮高、航迹、溅水和码头边编队仍由主代理在水图上复核。

## TASK-264 第二批陆上样片首审与水图实机（艺术总设计师，2026-12-06）

**结论：毡篷商队牛车、战垒工兵通过；赭衣掌旗医官返工。`af20ae3b` 暂不推送，医官改完一并推。**

- **牛车：** 用的是 `authoring/sources/ox` 的牛和 `building-atlases` 里的车。四蹄交替起落，左右车轮随步伐各转满 360°，倒地时牛跪卧、车停住。通过。
- **工兵：** 走 `villagers/body` 人物底模管线。三根木桩高出盔顶、镐头横出肩外，24 px 下能和普通步兵分开。通过。
- **医官（返工）：** 脚本用的是旧程序生成器 `units_geometry`（躯干、四肢、帽子都是拼出来的），没有走人物底模。所以身形矮胖、头偏大；在共同比例下，身体团块比同国掌旗长矛兵和村民宽了将近一倍。24 px 下旗杆断开，旗面成了孤立色块。要求：
  - 按工兵的路子重做：`human-base-male` 加 `steppe-villager-workwear` / `soldier-workwear` 的苍穹服装，动作用重定向；
  - 旗杆加粗到 24 px 斜视下连成一线；
  - 审片卡加一列苍穹步兵参照。
- **规则：** 今后所有人形单位一律用人物底模，坐骑和牲畜用 `authoring` 里的底模。审片时先看构建脚本，导入了 `units_geometry` 身体部件的人形单位直接退回。

**水图实机（`naval_review`，`37e5f2ac`）：** 西岸码头边的盖伦、桨船、火筏吃水正常，和码头的比例对得上。东岸有几艘在默认镜头外，没拍全。资产层面不再返修。船行驶时没有航迹，停泊时不随水起伏，这是渲染端的缺口，归主代理，不算本单。

## TASK-264 医官复审（艺术总设计师，2026-12-06）

**结论：通过，`7623e944` 准予推送，附一处小修。** 改用 `villagers/body` 的人物底模，配苍穹服装和重定向动作，比例回到和掌旗长矛兵同一个尺度，身形不再矮胖。24 px 下旗面、旗杆和持旗人连成一体。

**小修（不阻塞推送）：** 旗杆加粗过头了，现在比持旗人的小腿还粗。半径减到四成左右，旗面缩到约 0.8 倍，以 24 px 斜视下仍连成一体为准。
