# TASK-238 · 八个文明的建筑与服饰设定集

> **2026-12-19 核对**：两页首批设定获批与六页扩展终审是不同事项。先对照[设定与审片记录](../art/civs/REVIEW.md)，按文末六页逐一核销；后续文明换装和建筑投产不能代替本单的审片结论。
>
> 以下保留原派发与阶段记录。

状态：前两页已通过；六页扩展设定与装饰带供主代理统一审片。负责人：Codex（文生图、装饰带）。依据 [ART_DIRECTION](../ART_DIRECTION.md) v0.3 与[第二轮审片](../art/civs/REVIEW.md#第二轮审片艺术总设计师2026-12-01)。

## 目标

建模之前，先为每个文明定下统一的造型语言。光影和材质沿用同一套写实电影感，文化差异只体现在造型、纹样和强调色上。

每个文明出一页设定集（一张 16:9 的拼版图），内容：
1. **建筑轮廓**：城镇中心、民居、兵营、城堡、奇观五座建筑的 45° 视图，要能看出这个文明的屋顶形式、墙体材料和比例特征；
2. **构件细节**：门、窗、檐口、装饰纹样各 2–3 个特写，作为 TASK-237 装饰带贴图的依据；
3. **单位**：村民、步兵、骑兵三个兵种的正面和侧面，标明罩袍、盾面、队旗这些阵营色部位，并给出纹章图形；
4. **配色**：本文明的强调色 3–5 个色值，以及主要材料清单（对应 TASK-237 的材质名）。

## 顺序

先做 **圣盾王国（west_europe）** 和 **苍穹汗国（steppe_nomad）** 两页，用于黑林隘道竖切片；审过之后再做其余 6 个：玄曜皇朝、新月商邦、霜狼公国、紫宸拜占庭、曦阳神国、赤铁工坊邦。

## 硬性规则

- 造型要可信，并以历史建筑为灵感，但不照搬任何现有游戏的建筑、单位或界面设计。
- 每个文明内部的造型语言要统一，文明之间一眼能分清。
- 远看要靠大轮廓辨认（屋顶形状、塔楼、穹顶、毡帐），不靠小细节。
- 不用特定文化的绘画语言作画，光影统一用写实电影感。

## 产出与边界

- 图片放 `docs/art/civs/<archStyle>/`，单张不超过 2 MB；每页附 5 行要点说明，写在本工单下方。
- Allowed：`docs/art/civs/**`、本工单。Forbidden：代码、资产、`docs/ART_DIRECTION.md`。

## 验收

先交两个文明，主代理审片通过后再做其余 6 个。每一批按工单格式提交并推送。

## 审片结论（艺术总设计师，2026-12-01）

详见 `docs/art/civs/REVIEW.md` 末尾。概要：
- TASK-238 两页设定通过，按四条修改：文明强调色不进阵营色槽，文明身份改用纹章形状表达；圣盾王国拉开明度层次，板岩用中性灰；苍穹汗国给每座建筑加深色结构锚点；罩袍和盾面面积要足够。
- TASK-237 材质库通过，修 3 项：`metal_copper` 去掉塑料感；`tile_slate` 和 `tile_blue_gray` 改为中性灰；单张照片近似出的 PBR 标为待替换。
- TASK-237 装饰带：西欧部分不通过，草原部分通过。9 条要改为"先建模、再烘焙"的标准做法重做，保留 6 条。
- TASK-239 可以开工，装饰带重做与它并行。

## 六文明扩展设定

每页包含五座建筑、八个构件、三个兵种的正面与右侧、四枚固定色样，以及罩袍、盾面、队旗的阵营色留白。先在 [24 像素灰阶建筑对照](../art/civs/architecture-24px.jpg)看剪影，再放大设定页看构造。下方旗帜位置沿城镇中心、民居、兵营、城堡、奇观的顺序给出，供建模时放独立 `MAT_TEAM_COLOR` 区域。纹章另制贴花。

### 玄曜皇朝

1. 双层与单层挑檐区分城镇中心和民居，兵营横向展开为开敞校场，筑台堡托起四座小望楼，观星仪撑起奇观的最高点。
2. 淡墙与深色柱网交替。屋顶用中性灰筒瓦搭板瓦，筒口的圆影和单坡的折线在小图里仍可分开。
3. 斗拱按真实叠挑做出阴影，门钉、井格和云钩各有独立剖面。第二轮加出筒瓦口沿。赭褐与浅铜色留在回纹和云钩。 [24° 装饰带审片](../../packages/assets-gen/materials/previews/trim_east_asia_bands.jpg)
4. 村民的宽笠、步兵的高缨与横展札甲、骑兵的披片与窄长鞍布分开三个角色。
5. 纹章用四长四短八芒星。队色放在柱间挂旗、门帘、校场檐旗、城门双旗、观星台侧旗。 [设定页](../art/civs/east_asia/style-sheet.jpg)

### 新月商邦

1. 布棚围出集市大院，露台民居和低平兵营强调水平线。城堡集中为高方塔和夯土墩，奇观用单一大穹顶加细密外廊。
2. 干燥浅灰黄墙体由阴暗雪松廊柱、门洞和深色石脚托住。大穹顶用中性灰，灰泥边饰与陶色集中在入口。
3. 木屏切成八芒星漏孔，与灰泥圆心花饰拉开区别。门头用连续的阶形拱石，檐底用收尖托架和宽滴水条。 [24° 装饰带审片](../../packages/assets-gen/materials/previews/trim_desert_oasis_bands.jpg)
4. 浅长袍村民、圆盾与缠头盔步兵、升高鞍具和叠挂行囊的驼骑形成长、圆、高三组形体。
5. 纹章用开口新月与方印。队色放在商廊布旗、露台门帘、兵营女儿墙旗、堡门双帜、穹顶外廊单旗。 [设定页](../art/civs/desert_oasis/style-sheet.jpg)

### 霜狼公国

1. 交叉长屋屋脊、低矮草皮民居、深开口斜撑兵营、木桩山堡、纵向叠檐大会堂分别占一类剪影。
2. 湿灰屋瓦与淡木墙之间插入深焦油木柱，巨石基础承受北地坡面的长影。草皮厚边压成灰褐。
3. 劈瓦逐层压搭，木椽末端分岔。第二轮露出锻铁长铰的尖端与木板底座。狼颌纹与破冰折线做成屋脊以下的木雕带。 [24° 装饰带审片](../../packages/assets-gen/materials/previews/trim_nordic_viking_bands.jpg)
4. 村民包头宽衣，常备步兵用毛领和大圆盾横向扩肩，狂战士用出鞘的斧头和前探的低重心拉出轮廓。
5. 纹章用单一开口狼颌。队色放在长厅双旗、民居门帘、兵营梁旗、木堡门旗、阶檐廊柱旗。 [设定页](../art/civs/nordic_viking/style-sheet.jpg)

### 紫宸拜占庭

1. 八角圆廊和侧置蓄水池定城镇中心，民居用平顶圆拱阳廊，兵营用低纵筒拱，堡的双层圆墙显厚，奇观用主穹顶统领三层半穹顶。
2. 白石与深砖水平咬砌，柱廊内有冷暗锚点。大穹顶用中性铅灰，暗紫只落在室外可见的小面积镶嵌。
3. 圆头窗的石珠线、砖拱隅石与砖托齿搭出近景纹理。马赛克方砖排成放射扇形，留出接缝。 [24° 装饰带审片](../../packages/assets-gen/materials/previews/trim_byzantine_med_bands.jpg)
4. 椭圆盾与宽袖穗拉开步兵，具装骑兵从盔到瘦长马身都覆密片，和赤铁的方罩板、重马形成对比。
5. 纹章用竖梗对分的厚羽叶。队色放在主廊旗、民居阳台布条、兵营筒拱前旗、圆堡中殿旗、奇观外柱廊旗。 [设定页](../art/civs/byzantine_med/style-sheet.jpg)

### 曦阳神国

1. 城镇中心用宽梯托起矮平台，民居有收边芦苇单檐，兵营是横开深檐台基，城堡有沉入墙面的双梯垛，奇观用更高的多层石阶。
2. 深玄武岩脚座承接浅色石灰灰泥。大屋面压成中性土灰，土黄和琥珀只出现在线脚、圆章与窄条嵌面。
3. 阶状石门、芦苇束绑与深窗口都有实际截面。第二轮把日轮分出圆盘和四枚短方芒的台阶。 [24° 装饰带审片](../../packages/assets-gen/materials/previews/trim_meso_sun_bands.jpg)
4. 村民的筐篮挂在背侧，步兵用低圆盾、短宽软甲，鹰羽斥候向后扫的羽肩和空手侧面显示快步兵轮廓。
5. 纹章用四枚短方芒和中间圆盘。队色放在阶台双旗、屋门帘、练兵檐布、堡垛旗、金字塔入口对旗。 [设定页](../art/civs/meso_sun/style-sheet.jpg)

### 赤铁工坊邦

1. 斜挑吊梁压住宽炉房，民居用单坡矮顶和偏轴烟囱，兵营开三折锯齿采光顶，城堡是外倾腰鼓炉堡，奇观用成簇烟管与高料斗。
2. 耐火砖低墙和烟黑铁肋形成深浅锚点。屋面用中性折边铁，红棕和旧黄铜放在接缝、铆钉座与铸号里。
3. 屋面立缝、斜托架和方孔八齿铸号均用实体几何。第二轮在窗的铁格交点落下圆铆钉。 [24° 装饰带审片](../../packages/assets-gen/materials/previews/trim_ironforge_guild_bands.jpg)
4. 村民厚皮围裙、步兵方形甲裙与棱边盾、骑兵的宽板护具和厚蹄体形在同类角色里保持区分。
5. 纹章用方孔八齿铸轮。队色放在吊架旗、锻工棚布、兵营柱间旗、炉堡门帜、奇观料斗侧旗。 [设定页](../art/civs/ironforge_guild/style-sheet.jpg)

## 装饰带母版

六套各 8 条，由 Blender 实体搭建后投射法线、环境光遮蔽和高度，再合成现有实拍库的底色与材质数据。每套保存 2048² 底色、切线法线、ORM、高度与米制布局。 [48 条 Blender 母版](../../packages/assets-gen/materials/trims/relief_masters_expansion.blend) · [米制布局与制作入口](../../packages/assets-gen/materials/README.md)

两轮在同一 24° 侧光下逐条检查，并从对侧以同角度复核代表条带。每文明选一个造型修改并排保留，最后复核 48 条的实际高度、法线、AO、V 向扩边和布局。实烘峰值为 2.77–5.90 cm，最浅的是马赛克方砖。 [六文明装饰带前后对照](../art/civs/trim-refinements.jpg)

<details>
<summary>内置 ImageGen 生成提示词</summary>

首批四页依次以圣盾设定页和黄金时刻桥头会战作版式、材质和布光参考。紫宸与赤铁的定稿只用桥头会战作材质和布光参考。

共用提示词

```text
Use case: stylized-concept. Create one exactly 16:9 horizontal production concept sheet for an original historical miniature RTS, in the template of reference 1. Reference 1 is for editorial arrangement and physically modeled pieces only, do not copy its designs, text or coloring. Reference 2 is for shaped sunlight, tactile PBR detail, restrained palette and believable miniature realism only. Matte charcoal support, warm low lateral key, cool blue gray fill, no actual outdoor background. Precisely FIVE isolated, distinct buildings in one row, equally framed, nearly orthographic three-quarter view, all visible, no clipping. Set these five short captions in order exactly: TOWN CENTER, HOUSE, BARRACKS, CASTLE, WONDER. Lower left: 4-column by 2-row component macro grid, two each for DOORS, WINDOWS, EAVES, TRIM, visibly modeled cross sections and chiseled/beveled details, no line-art simulation. Lower middle: full-body orthographic FRONT and RIGHT views of each of three roles listed below, their clothes/armor as detailed below. Lower right: three white/non-colored team fabric or shield samples labeled SURCOAT, SHIELD, FLAG showing the same single shape as a separate dark neutral applique, matching an unfilled team channel. Add the isolated glyph at the right. Team areas must remain neutral off-white here, including the flags of the five buildings, never paint them with the civilization pigments. Four short swatches in a row, exact four listed hex labels beneath, followed by exact listed material IDs on one line. Accent pigments only in small fixed joinery, trim, stucco bands, or embossed decorative ceramics. Large roof masses and any domes must be neutral, realistic mid-value or charcoal, with visible value break from pale wall faces and heavy, darker structural anchors. Exact name and short identifier as header, no subtitle copy. All elements within a 4% safe area, sharp and readable at medium size, precise spacing, no placeholder text, third-party design, watermark, modern material or visual clutter.
```

紫宸和赤铁采用以下共用提示词

```text
Use case: stylized-concept. Create one exactly 16:9 horizontal production concept sheet for an original historical miniature RTS, with an orderly editorial specimen-plate grid. The supplied reference is solely for shaped sunlight, tactile PBR detail, restrained palette and believable miniature realism; avoid its architecture and clothes. Matte charcoal support, warm low lateral key, cool blue gray fill, no actual outdoor background. Precisely FIVE isolated, distinct buildings in one row, equally framed, nearly orthographic three-quarter view, all visible, no clipping. Set these five short captions in order exactly: TOWN CENTER, HOUSE, BARRACKS, CASTLE, WONDER. Lower left: 4-column by 2-row component macro grid, two each for DOORS, WINDOWS, EAVES, TRIM, visibly modeled cross sections and chiseled/beveled details, no line-art simulation. Lower middle: full-body orthographic FRONT and RIGHT views of each of three roles listed below, their clothes/armor as detailed below. Lower right: three white/non-colored team fabric or shield samples labeled SURCOAT, SHIELD, FLAG showing the same single shape as a separate dark neutral applique, matching an unfilled team channel. Add the isolated glyph at the right. Team areas must remain neutral off-white here, including the flags of the five buildings, never paint them with the civilization pigments. Four short swatches in a row, exact four listed hex labels beneath, followed by exact listed material IDs on one line. Accent pigments only in small fixed joinery, trim, stucco bands, or embossed decorative ceramics. Large roof masses and any domes must be neutral, realistic mid-value or charcoal, with visible value break from pale wall faces and heavy, darker structural anchors. Exact name and short identifier as header, no subtitle copy. All elements within a 4% safe area, sharp and readable at medium size, precise spacing, no placeholder text, third-party design, watermark, modern material or visual clutter.
```

玄曜皇朝

```text
Exact title XUANYAO DYNASTY, identifier EAST_ASIA. Late imperial East Asian timber hall vocabulary with shallow upswept eaves, convincing barrel/cap tile cross sections in neutral ash, dark oiled timber and pale lime walls on stone or hard earth platforms. Five original models: a ceremonial double eaved three-bay civic hall with a broad raised plinth, a compact single side-gable courtyard house, a long low open timber drill gallery, a square terraced rammed earth fortress with four dark timber watch-roofs, and a tall stepped observatory with an open copper instrument atop a wood gallery. Detail grid elements: recessed iron stud gate and board door, straight square lattice and punched wood screen, double-tier interlocking brackets and two actual capped tiles, and a key-fret lattice and cloud-hook relief. Roles VILLAGER (cotton tied jacket, straw cap), INFANTRY (lamellar brigandine and horsehair plume, compact shield), CAVALRY (scale shoulders and saddle cloth). Heraldry: one eight-ray star, four broad axial long rays and four shorter diagonal square rays. Fixed swatches #96634E #C3AA75 #D5CCB9 #383632. IDs wood_old_planks, stone_ashlar, plaster_lime, tile_blue_gray, metal_copper.
```

新月商邦

```text
Exact title CRESCENT SULTANATE, identifier DESERT_OASIS. Sand-colored rammed earth, ash gray plastered vaults and domes, perforated screens and deeply sheltered colonnades with dark cedar and very restrained copper. Five original models: a low arcaded caravan court with square shaded water tower, a single-block sun-baked courtyard home with screened roof, a flat roof desert barracks with deep shadowed stables, a towering square mud brick fort with corner turrets, a scholarly ribbed dome pavilion on a fan of arcades. Detail grid: stepped horseshoe masonry and cedar door, pierced screen and deep square slit, crisp tapering cornice brackets and vaulted lintel, eight-pointed star cut in plaster and small fretwork band. Roles VILLAGER (linen caftan and woven belt), INFANTRY (mail sleeves, wrapped helmet and small round shield), CAMEL RIDER (real camel, large high saddle with practical baggage and a light lance). Heraldry: robust open crescent above one square a half-width below, clear alone as an applique. Fixed swatches #8A5E44 #C9AF81 #D6C8AD #45403A. IDs earth_rammed, plaster_lime, wood_planed, stone_limestone, cloth_linen.
```

霜狼公国

```text
Exact title JARLDOM OF FROSTWOLF, identifier NORDIC_VIKING. Northern medieval heavy pine construction, black tarred edge members, weathered gray shingles and turf (dull stone/soil hue), pale cross plank infill, coarse boulder footings. Five original models: a tall civic mead hall with heavy crossed ridge, a squat plank home with turf-skirted porch, a tall broad open sided barracks with split timber supports, a steep timber hill fort with gated stockade and one dark central lookout, a tall multi-tier timber assembly shrine with intersecting gables and stone approach. Details: round top plank and double iron strap door, shuttered slot and roof vent, split rafter shoe and feathered shingle edge, hound jaw knot and diagonal ice notch key. Roles VILLAGER (rough wool dress, fur-lined cap), INFANTRY (nasal helmet, knees armored and round shield, strong fur shoulders), BERSERKER (wool and leather axe runner), uses infantry rather than cavalry for this faction's design. Heraldry: open hound jaw suggested by a shard-shaped angular head with two prongs and one broad dark negative-space notch. Fixed swatches #806451 #A69B7E #CFC5AC #3B3A37. IDs wood_shingles, wood_bark, stone_rough, cloth_wool, metal_iron.
```

紫宸拜占庭

```text
Exact title AURELIAN EMPIRE, identifier BYZANTINE_MED. Distinct masonry: pale marbled limestone interrupts dark brick horizontal bands. Neutral warm gray tiled domes with dark cap seams, plum pigments limited to mosaics or cornice edging, olive dark bronze anchor. Five original models: a broad arcaded hall and side cistern under a shadowed portico, a two-story stone townhouse with neutral hipped roof, a low continuous long drill hall with repeated round arches, a double-walled rectangular bastion with round bastions, a centralized domed civic basilica with three stepped half domes. Details: brick arch portal and bronze-studded service gate, round headed marble insert and small paired slit, stepped brick dentils and bands of roof pan tiles, interlocked stone discs and small geometric mosaic. Roles VILLAGER (simple linen, wrapped hem), INFANTRY (oval shield and linen wrapped iron shell), CATAPHRACT (fully armored horse and rider with layered shoulder scales). Heraldry: one coherent split fan with two thick paired feathers on a single vertical base, antique but geometric, no ecclesiastical cross. Fixed swatches #745965 #9D6953 #C9B99A #433B36. IDs stone_limestone, tile_terracotta, stone_ashlar, metal_copper, cloth_linen.

CRITICAL OVERRIDES APPLY TO BUILDING AND UNIT SHAPES ABOVE:
Vastly prioritize differentiated round masonry silhouette at 24 pixels. Domed formal engineering with intersecting arcades and vaults; remove West European gables, spires, archetypal square stone keep and single square arched door cottage. TOWN CENTER = low octagonal administration hall with modest central dome, wide semicircular radiating front portico and a low cistern sidecar; HOUSE = flat-roof squared home around a tall arched loggia balcony with rounded half-dome plastered stairwell on one side; BARRACKS = wide low military arsenal with a single visibly barrel-vaulted segmented roof and shallow open semicircular drill canopy; CASTLE = low, wide enclosed double belts of massive curved D-shaped walls and round drums, three unequal curved bastions, large open dark arch recess, no tall square turrets; WONDER = massive central broad neutral lead dome and cascading large half-domes on two sides, radiating narrow colonnade under eaves, the tallest clearly distinct from the low octagonal civic hall. Brick-and-white-stone bonding roughly horizontal rhythm, pale roof shadows, plum only tiny mosaic inlays. INFANTRY recognizable by upright oval shield, wide tasselled fabric cuffs and round iron scale helmet; cataphract tall lean horse entirely armored in articulated small scales tied with cloth, rider's straight conical iron helmet. No knightly tournament gear. Keep all eight study cells and neutral team-channel samples.
```

曦阳神国

```text
Exact title DOMINION OF SOLARIS, identifier MESO_SUN. Late medieval highland Mesoamerican inspiration, basalt base, pale lime-plastered volumes and earth gray stone tops or neutral reed roofs. Deep stacked trapezoid shadows, warm amber only on shallow stone medallions and border inserts. Five original models: a wide council platform reached by a big central stair and one stepped portal, a modest rectangular lime block with low reed roof, a long terrace barracks with broad awning, a crowded stepped enclosure with two recessed bastions, an extraordinarily tall terraced pyramid with two distinct upper platforms and deeply cut stairs. Details: recessed stone gate and corbelled portal, slitted wall niche and dark reed shutter, sharply stepped stone cap and reed end binding, incised sun rings and stacked step-fret. Roles VILLAGER (white cotton, practical woven basket), INFANTRY (sleeveless quilted cotton and circular shield), EAGLE SCOUT (light cotton fast infantry, feathered shoulders, no horse or saddle). Heraldry: one disk with exactly four block rays at cardinal points and one single black center void. Fixed swatches #986B42 #A7925C #D3C5A2 #433E38. IDs stone_rough, plaster_lime, stone_limestone, thatch_reed, cloth_linen.
```

赤铁工坊邦

```text
Exact title IRONFORGE GUILD, identifier IRONFORGE_GUILD. Early industrial craft in the late medieval world, plausible hand forged construction, compact refractory brick and ashlar plinths, soot-black cast ribs, angular folded neutral gray iron roofs, limited burnt oxide and tarnished bronze fittings, avoid fantasy overdone gears. Five original models: a broad town hall with a high crane-side cast bell tower, a compact stone and timber smith's house with dark porch, a long open armory and drill roof with dark braces, a square ashlar foundry fort with stacks and narrow inspection lights, a massive multi-stage bellows works with step-shaped kilns and tall furnace chimneys. Details: riveted paired gate and brick segmental arch, reinforced low window and iron grid, folded sheet cornice and bolted cast bracket, embossed maker sprocket and refractory molding. Roles VILLAGER (heavy leather apron over wool), INFANTRY (practical early iron and thick padded sleeve), CAVALRY (breastplate and small forge-mark shield on practical draft courser). Heraldry: eight-tooth thick forged sprocket with central square void on neutral fields, no cog ornament on other silhouette mass. Fixed swatches #925745 #8B7854 #B2A391 #3B3A37. IDs stone_ashlar, wood_old_planks, tile_slate, metal_iron, metal_copper.

CRITICAL OVERRIDES APPLY TO BUILDING AND UNIT SHAPES ABOVE:
Vastly prioritize the silhouette shapes over all incidental details. Remove the archetypal keep, square medieval towers, gothic gables, church belfries, rows of timber cottages and pointed roofs from the entire design. Crisp foundry architecture far more clearly readable at 24 pixels: TOWN CENTER = low wide power hall with a tall vertical bellows truss and overhanging hoist, three low off-center hexagonal roof vents and single visible giant sling crane arm; HOUSE = round-bottom lean-to with asymmetric thick shed roof, tall clinker chimney rising in front of the low rectangular plaster shell, no paired slopes; BARRACKS = very long open drill shop under three visible northlight sawtooth shed roof profiles with exposed smelting-brace silhouettes; CASTLE = broad stepped octagonal brick blast-furnace KEEP with four truncated conical turrets and heavy sloping industrial buttresses, a central iron drawbridge and crown of chunky chimneys instead of crenellations; WONDER = vast tall three-level steam foundry, exposed vertical dark fuel hoist, three clusters of tall unequal narrow brick stacks, broad stepped belt line. Central masses lean rectilinear/angled, copper restrained at joints only, fold dark neutral iron roofs. INFANTRY has a broad padded coat with lateral horizontal plate apron row, very low rimmed helmet and squared hexagonal industrial buckle shield, not a generic pikeman; CAVALRY heavily built draught horse with strap harness and squared armor shaped by forge tooling, distinct from lithe cataphract and lamellar. Unit sheet staff and weapons ancillary, prioritize shape. No brick accent over 10% of image. Keep all eight studied construction detail cells and the neutral team-channel sample. Do not draw overly colorful flames.
```

</details>
