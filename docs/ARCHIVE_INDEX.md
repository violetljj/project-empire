# 工单归档索引

[当前看板](./PROJECT_BOARD.md) · [未归档工单](./tasks/) · [归档原文](./tasks/archive/) · [阶段记录](./MILESTONES.md)

归档表示工单已退出当前队列，可能是完成、被取代或停止试验；以工单验收记录为准。保留早期人工提炼的摘要和当时状态，其他条目取归档标题。查找时用完整编号（例如 TASK-215）。

## 桌面主线及早期索引补遗

用 `pnpm squad:status --sync-docs` 更新下表。空缺编号先查当前看板；不根据编号推断工单状态。

<!-- auto:archive -->
| 工单 | 主题（取自归档标题） |
| --- | --- |
| [TASK-213](./tasks/archive/TASK-213-visual-renaissance.md) | 视觉复兴专项 |
| [TASK-217](./tasks/archive/TASK-217-rust-sim-foundation.md) | Rust 模拟核地基：契约、数学库与地图生成 |
| [TASK-219](./tasks/archive/TASK-219-sim-tick-profile.md) | 模拟核每 tick 开销拆分 |
| [TASK-220](./tasks/archive/TASK-220-contract-codegen.md) | 契约自动生成：Zod 到 Rust |
| [TASK-221](./tasks/archive/TASK-221-desktop-assets.md) | 桌面资产流水线 |
| [TASK-223](./tasks/archive/TASK-223-sim-host.md) | 桌面模拟宿主 |
| [TASK-224](./tasks/archive/TASK-224-input-commands.md) | 输入与指令系统 |
| [TASK-225](./tasks/archive/TASK-225-desktop-netplay.md) | 桌面版联机：帧同步客户端 |
| [TASK-227](./tasks/archive/TASK-227-rust-toolchain-gates.md) | 把 Rust 接入验收门禁与工具链 |
| [TASK-228](./tasks/archive/TASK-228-vertex-animation-bake.md) | 单位顶点动画贴图烘焙（技术预研） |
| [TASK-229](./tasks/archive/TASK-229-port-engine-core.md) | 模拟核移植：引擎核心 |
| [TASK-230](./tasks/archive/TASK-230-port-navigation.md) | 模拟核移植：寻路与移动 |
| [TASK-231](./tasks/archive/TASK-231-port-economy-systems.md) | 模拟核移植：经济与城建 |
| [TASK-232](./tasks/archive/TASK-232-port-combat-systems.md) | 模拟核移植：战斗、攻城与野生动物 |
| [TASK-233](./tasks/archive/TASK-233-port-statecraft-systems.md) | 模拟核移植：外交、终局、胜利与文明机制 |
| [TASK-234](./tasks/archive/TASK-234-port-ai.md) | Rust AI 自主对局 |
| [TASK-235](./tasks/archive/TASK-235-fixed-rule-regression.md) | 旧规则的固定指令回归 |
| [TASK-240](./tasks/archive/TASK-240-civ-mechanics.md) | 文明通用机制模块（首批：圣盾 × 苍穹） |
| [TASK-242](./tasks/archive/TASK-242-playable-match.md) | M1 桌面版可玩一局（黑林隘道 1v1） |
| [TASK-243](./tasks/archive/TASK-243-build-efficiency.md) | 构建与协作效率工具 |
| [TASK-244](./tasks/archive/TASK-244-residents-and-workplaces.md) | 居民与工位：经济底盘 |
| [TASK-245](./tasks/archive/TASK-245-regiments.md) | 编队与看得见的克制 |
| [TASK-246](./tasks/archive/TASK-246-regions-and-limited-war.md) | 地区与有限战争 |
| [TASK-247](./tasks/archive/TASK-247-age-progress-and-first-civs.md) | 时代进度与圣盾 × 苍穹机制 |
| [TASK-248](./tasks/archive/TASK-248-modular-ai.md) | 模块化 AI 与副官托管 |
| [TASK-249](./tasks/archive/TASK-249-slice-presentation.md) | 竖切片的画面与 HUD |
| [TASK-250](./tasks/archive/TASK-250-slice-assets.md) | 竖切片补充资产 |
| [TASK-251](./tasks/archive/TASK-251-vertical-slice-closeout.md) | 竖切片收尾（247 余下部分 + 248 全部 + 竖切片验收） |
| [TASK-252](./tasks/archive/TASK-252-save-load.md) | 存档与读档 |
| [TASK-253](./tasks/archive/TASK-253-audio-foundation.md) | 音频起步：运行时、事件表与占位音 |
| [TASK-254](./tasks/archive/TASK-254-music-and-ambience.md) | 竖切片音乐与环境声 |
| [TASK-255](./tasks/archive/TASK-255-launch-maps.md) | 首发三张图：双河渡口、金盆高地、草海 |
| [TASK-256](./tasks/archive/TASK-256-hegemony-victories.md) | 胜利路线：经济称霸与外交称霸 |
| [TASK-257](./tasks/archive/TASK-257-co-rule-netplay.md) | 多人共管一个帝国（局域网联机） |
| [TASK-258](./tasks/archive/TASK-258-terrain-props.md) | 首发地图的地貌道具 |
| [TASK-259](./tasks/archive/TASK-259-ai-hegemony.md) | AI 争称霸、防称霸 |
| [TASK-260](./tasks/archive/TASK-260-long-match-speed.md) | 长局验收提速 |
| [TASK-261](./tasks/archive/TASK-261-sim-speed.md) | 模拟核单局提速 |
| [TASK-262](./tasks/archive/TASK-262-orca-speed.md) | ORCA 避障提速 |
| [TASK-263](./tasks/archive/TASK-263-slice-building-gaps.md) | 竖切片缺失建筑补模 |
| [TASK-264](./tasks/archive/TASK-264-slice-unit-gaps.md) | 竖切片缺失单位补模 |
| [TASK-265](./tasks/archive/TASK-265-endgame-audit.md) | 桌面终局审计与调参 |
| [TASK-266](./tasks/archive/TASK-266-steppe-mechanic-controls.md) | 苍穹机制的玩家操作 |
| [TASK-267](./tasks/archive/TASK-267-efficiency-sweep.md) | 效率专项：自主找瓶颈、自主优化 |
| [TASK-268](./tasks/archive/TASK-268-input-feel.md) | 操作手感：指针与应答音 |
| [TASK-269](./tasks/archive/TASK-269-army-on-authored-bases.md) | 军队换到底模上 |
| [TASK-270](./tasks/archive/TASK-270-second-civ-pair-mechanics.md) | 第二批文明的通用机制：玄曜 × 新月 |
| [TASK-271](./tasks/archive/TASK-271-second-pair-assets.md) | 玄曜 × 新月的桌面资产 |
| [TASK-272](./tasks/archive/TASK-272-third-civ-pair-mechanics.md) | 第三批文明的通用机制：霜狼 × 曦阳 |
| [TASK-273](./tasks/archive/TASK-273-fourth-civ-pair-and-endgame.md) | 终局方式诊断与第四批文明机制：紫宸 × 赤铁 |
| [TASK-274](./tasks/archive/TASK-274-civ-unit-liveries-and-next-pairs.md) | 玄曜与新月单位换装，第三、四批文明的资产 |
| [TASK-275](./tasks/archive/TASK-275-endgame-ai-and-eight-civ-balance.md) | 终局 AI 补课与八国平衡 |
| [TASK-277](./tasks/archive/TASK-277-skirmish-lobby-and-difficulty.md) | 遭遇战大厅：选文明、选对手、选难度 |
| [TASK-278](./tasks/archive/TASK-278-mechanic-looks-in-actor-view.md) | 机制外观进实体视图：俘虏可见，神殿与高炉对所有人生效 |
| [TASK-279](./tasks/archive/TASK-279-lobby-in-the-game-window.md) | 遭遇战大厅搬进游戏窗口 |
| [TASK-280](./tasks/archive/TASK-280-ironforge-identity-pass.md) | 赤铁工坊邦的身份返修 |
| [TASK-281](./tasks/archive/TASK-281-late-game-eight-times-speed.md) | 后期 8 倍速：把每 tick 工作压进 6.25 ms |
| [TASK-283](./tasks/archive/TASK-283-audit-exploits-and-softlocks.md) | 外部审计：刷资源、软锁与联机存档加固 |
| [TASK-284](./tasks/archive/TASK-284-audit-hud-and-render-fixes.md) | 外部审计：HUD、输入、渲染与音频修复（主代理） |
| [TASK-285](./tasks/archive/TASK-285-missing-models-and-music.md) | 补齐隐身实体、缺模建筑与六国音乐 |
<!-- /auto:archive -->

## 历史人工摘要

| 工单 | 主题 | 负责线 | 状态 |
| :--- | :--- | :--- | :---: |
| [TASK-001](./tasks/archive/TASK-001-pathfinding-flowfield-orca.md) | HPA* + 流场 + ORCA 避障与阵型 | Codex 1 | ✅ |
| [TASK-002](./tasks/archive/TASK-002-fair-rms-generator.md) | 四模板公平随机地图生成器（RMS） | Codex 1 | ✅ |
| [TASK-003](./tasks/archive/TASK-003-hierarchical-tactical-ai.md) | 四层不作弊战术 AI + Arena 统计 | Codex 3 | ✅ |
| [TASK-004](./tasks/archive/TASK-004-blender53-dark-feudal-asset-pack.md) | 黑暗/封建首批 24 个 Blender 5.3 模型与贴图 | Codex 2 | ✅ |
| [TASK-005](./tasks/archive/TASK-005-scene-civs-castle-assets.md) | 概念先行生态、四文明建筑、四时代 TC 与城堡包 | Codex 2 | ✅ |
| [TASK-006](./tasks/archive/TASK-006-siege-unique-units-assets.md) | 三新文明建筑、大学奇观、攻城僧侣、8 精锐与石矿/浆果重制 | Codex 2 | ✅ |
| [TASK-007](./tasks/archive/TASK-007-siege-monk-relic-sim.md) | 攻城最小射程/溅射、防卫火力、僧侣圣物与数据驱动禁限 | Codex 1 | ✅ |
| [TASK-008](./tasks/archive/TASK-008-asymmetric-civ-ai-arena.md) | 八大非对称文明自适应 AI + Round-Robin Arena | Codex 3 | ✅ |
| [TASK-009](./tasks/archive/TASK-009-aaa-ui-and-visual-art-direction.md) | 羊皮纸×墨绿 AAA UI 重构 + 3D 光影/地台/迷雾/高低坡平滑移动 | Codex 4 | ✅ |
| [TASK-010](./tasks/archive/TASK-010-sim-debug-godmode-scenarios.md) | 确定性 `debug_*` 神模式指令 + 5 大一键沙盒场景 | Codex 1 | ✅ |
| [TASK-011](./tasks/archive/TASK-011-fast-incremental-asset-pipeline.md) | Blender `--only` 极速增量构建 + 3 秒单体审片卡 | Codex 2 | ✅ |
| [TASK-012](./tasks/archive/TASK-012-fast-verify-and-visual-qa-cli.md) | 2 秒快检 `verify:fast` + 16 秒多视角视觉巡检 `qa:visual` | Codex 3 | ✅ |
| [TASK-013](./tasks/archive/TASK-013-balance-lab-and-data-lint.md) | 等造价兵种克制实验室 `balance:lab` + 数据体检 `data:lint` | Codex 1 | ✅ |
| [TASK-014](./tasks/archive/TASK-014-replay-doctor-scaffold-squad-status.md) | 录像医生 `replay:doctor` + 脚手架 `pack:scaffold` + 总控 `squad:status` | Codex 3 | ✅ |
| [TASK-015](./tasks/archive/TASK-015-refactor-sim-engine.md) | 拆解 `packages/sim/src/engine.ts` 为职责清晰的 `engine/` 模块 | Codex 1 | ✅ |
| [TASK-016](./tasks/archive/TASK-016-trebuchet-100pct-assets.md) | 补齐 `trebuchet` 巨型配重投石机，实现 40/40 (100%) 资产覆盖 | Codex 2 | ✅ |
| [TASK-017](./tasks/archive/TASK-017-split-entities-balance-and-squad-lint.md) | 拆解 `entities.ts` + 克制三角平衡修正 + `squad:status` 大文件/临时目录告警 | Codex 3 | ✅ |
| [TASK-018](./tasks/archive/TASK-018-refactor-client-main.md) | 拆解 `packages/client/src/main.ts` 为 9 个 `app/` 控制器模块 | Codex 4 | ✅ |
| [TASK-019](./tasks/archive/TASK-019-living-gather-reach-and-roles.md) | 村民贴边交互不打空气、职业角色与资源倒地状态 | Codex 1 | ✅ |
| [TASK-020](./tasks/archive/TASK-020-living-world-props-kit.md) | 6 个轻量活体世界 3D 道具（树桩、脚手架、4 类携物） | Codex 2 | ✅ |
| [TASK-021](./tasks/archive/TASK-021-wildlife-wander-and-living-sandbox.md) | 野生动物确定性温和漫游与 `eco_stress` 活体沙盒 | Codex 3 | ✅ |
| [TASK-022](./tasks/archive/TASK-022-living-world-visuals-and-renderer-slim.md) | 活体世界 3D 演出升级 + `world-renderer.ts` 瘦身清零大文件告警 | Codex 4 | ✅ |
| [TASK-023](./tasks/archive/TASK-023-m4-diplomacy-tribute-victory.md) | 动态外交三态 · 进贡 · 盟友视野 · 奇观/圣物/弑君多模式胜利 | Codex 1 | ✅ |
| [TASK-024](./tasks/archive/TASK-024-nextgen-pbr-hero-assets-remaster.md) | Blender 5.3 次世代 PBR 管线 + 8 大王牌资产精雕重制（3× 预算） | Codex 2 | ✅ |
| [TASK-025](./tasks/archive/TASK-025-m4-trade-gates-repair-bell.md) | 贸易马车/中立商驿 · 动态物价 · 城门锁定 · 修理 · 警钟 · 自动续耕 | Codex 3 | ✅ |
| [TASK-026](./tasks/archive/TASK-026-nextgen-threejs-cinematic-rendering.md) | Three.js 电影级渲染升维（PMREM IBL/Bloom/云影/3D 草浪/融地贴花） | Codex 4 | ✅ |
| [TASK-027](./tasks/archive/TASK-027-audio-music-and-foley-overhaul.md) | 次世代 Web Audio 动态中世纪配乐 + 混响母线 + 多层拟真拟音 + 音量设置 | Codex 1 | ✅ |
| [TASK-028](./tasks/archive/TASK-028-assets-wave2-m4-bespoke-and-seam-remaster.md) | 3D 资产 Wave 2：6 个 M4 专属 PBR 高模 + 4 个高反差旧资产重制 | Codex 2 | ✅ |
| [TASK-029](./tasks/archive/TASK-029-m4-frontend-diplomacy-trade-controls.md) | M4 前端实操闭环（多方大厅/外交进贡/拖拽拉墙/警钟/修理/城门/贸易/结算） | Codex 3 | ✅ |
| [TASK-030](./tasks/archive/TASK-030-vfx-polish-gates-terrain-microrelief.md) | 3D 视觉精修（精致粒子/城门开关动画/信号光柱/地形微法线/4 方小地图） | Codex 4 | ✅ |
| [TASK-031](./tasks/archive/TASK-031-m5-autopilot-tactics-and-slope-build.md) | 主控 AI 随时托管 · 陡崖禁建 · 招降/冲锋/拒马/侧背/老兵/夺羊/轰地 | Codex 1 | ✅ |
| [TASK-032](./tasks/archive/TASK-032-assets-wave3-town-and-starter-units-pbr.md) | 3D 资产 Wave 3：主城日常建筑 & 民兵/轻骑 10 件次世代 PBR 升维 | Codex 2 | ✅ |
| [TASK-033](./tasks/archive/TASK-033-m5-two-epic-maps-upgrades-and-autopilot-ui.md) | 《霜脊高地》《丝路绿洲》2 张史诗新图 · 9 项兵种升级线 · AI 托管前端闭环 | Codex 3 | ✅ |
| [TASK-034](./tasks/archive/TASK-034-building-slope-plinth-and-m5-visuals.md) | 根治不平地形建筑穿模（石砌挡土台基）· M5 战法视觉 · 雪原/沙漠增强 | Codex 4 | ✅ |
| [TASK-035](./tasks/archive/TASK-035-m6-farm-cap-influence-civ-hooks-sacred-sites.md) | 一田一农 · 采食梯度 · 空间影响圈协同 · 通用 `EffectHook` 执行器 · 神圣遗址 · 分权 AI | Codex 1 | ✅ |
| [TASK-036](./tasks/archive/TASK-036-assets-wave4-sheep-eco-midgame-buildings-sacred-site.md) | 3D 资产 Wave 4：绵羊/鹿/浆果/棕榈/农田 + 中盘四大建筑 + 神圣遗址 10 件 PBR 精雕 | Codex 2 | ✅ |
| [TASK-037](./tasks/archive/TASK-037-m6-civ-asymmetry-auto-farm-ring-co-commander-ui.md) | 8 文明规则 `hooks` 配置 · 地图神圣遗址 · 磨坊吸附农田圈 · 分权 AI 副官 UI | Codex 3 | ✅ |
| [TASK-038](./tasks/archive/TASK-038-m6-influence-rings-sacred-site-and-civ-fx.md) | 建筑空间影响圈虚环 · 神圣遗址占领圣环与进度 · 文明特效反馈 · 小地图星标 | Codex 4 | ✅ |
| [TASK-039](./tasks/archive/TASK-039-m7-age-branches-edicts-abilities-ram-garrison.md) | 时代双路线晋升 · 帝国威望与敕令 · 主动战技 · 冲车进驻加速 · 重弩/加农炮弹道 | Codex 1 | ✅ |
| [TASK-040](./tasks/archive/TASK-040-assets-wave5-new-siege-6-civ-tcs-and-late-pbr.md) | 3D 资产 Wave 5：重弩炮/加农炮 + 6 大非西欧文明主城 + 冲车/投石车/僧侣/大学 12 件 PBR | Codex 2 | ✅ |
| [TASK-041](./tasks/archive/TASK-041-m7-age-branch-ui-edicts-abilities-sfx-and-ai.md) | 时代双路线弹窗 · 威望敕令栏 · 战技 `[F]` 与冲车进驻交互 · 炮鸣号角音效 · AI 适配 | Codex 3 | ✅ |
| [TASK-042](./tasks/archive/TASK-042-m7-ability-auras-cannonball-vfx-and-edict-fx.md) | 主动战技 3D 光环 · 加农炮炽热弹道与冲击波 · 冲车满载徽记 · 敕令金光脉冲 | Codex 4 | ✅ |
| [TASK-043](./tasks/archive/TASK-043-wave6a-12-remaining-buildings-and-wonder-pbr.md) | Wave 6A：剩余全部 12 栋建筑与世界奇观次世代 PBR 精雕 | Codex 1 | ✅ |
| [TASK-044](./tasks/archive/TASK-044-wave6b-8-unique-elites-trebuchet-and-units-pbr.md) | Wave 6B：8 大文明精锐 + 巨型投石机 + 掷矛/骑射 11 件 PBR 精雕 | Codex 2 | ✅ |
| [TASK-045](./tasks/archive/TASK-045-wave6c-relic-bridge-props-and-1024px-terrain-textures.md) | Wave 6C：圣物/木桥/巨岩/野花 4 件 + 6 张 1024×1024 高清无缝地表贴图 | Codex 3 | ✅ |
| [TASK-046](./tasks/archive/TASK-046-wave6d-threejs-full-pbr-lighting-terrain-water-polish.md) | Wave 6D：Three.js 建筑有机融地土裙、1024px 微浮雕地形、水面光学与 PBR 精修 | Codex 4 | ✅ |
| [TASK-047](./tasks/archive/TASK-047-m8a-anti-clipping-physics-and-smart-ai.md) | M8A：物理防穿模引擎革命（静止软分离/贴边攻城/动物防穿）+ 智能 AI 战术内政大升级 | Codex 1 | ✅ |
| [TASK-048](./tasks/archive/TASK-048-m8a-core-10-assets-remaster-and-animal-rigs.md) | M8A：核心高频 10 大资产旗舰重制 + 动物真骨骼动画 + 资源分层子网格 | Codex 2 | ✅ |
| [TASK-049](./tasks/archive/TASK-049-m8a-age-unit-evolution-resource-fx-and-living-motion.md) | M8A：全文明 4 时代建筑蜕变 + 兵种 4 阶换装 + 资源受损重构 + 活体生物动态 | Codex 3 | ✅ |
| [TASK-050](./tasks/archive/TASK-050-m8a-cinematic-lighting-ssao-and-zero-flicker.md) | M8A：电影级光影大换血（黄金时刻/4096 阴影/SSAO/色彩分级）+ 根治地面鼓包与全层闪烁 | Codex 4 | ✅ |
| [TASK-051](./tasks/archive/TASK-051-m8b-declarative-civ-auras-petard-and-ai.md) | M8B：声明式 `buildingAura` 光环引擎 · 爆破自爆 · 步兵筑城 · 8 文明 AI 全面适配 | Codex 1 | ✅ |
| [TASK-052](./tasks/archive/TASK-052-m8b-blender-generic-buildings-and-units.md) | M8B：Blender 5.3 工厂 A（4 通用新建筑 + 6 新兵种 = 10 件 PBR `.glb`） | Codex 2 | ✅ |
| [TASK-053](./tasks/archive/TASK-053-m8b-blender-8-civ-unique-buildings.md) | M8B：Blender 5.3 工厂 B（8 大文明专属地标建筑 = 8 件 PBR `.glb`） | Codex 3 | ✅ |
| [TASK-054](./tasks/archive/TASK-054-m8b-client-build-tabs-civ-showcase-and-fx.md) | M8B：前端 4 分类建造栏 · 8 文明专属档案/科技树 · 爆破火枪视听特效 · 影响圈 | Codex 4 | ✅ |
| [TASK-055](./tasks/archive/TASK-055-m9-concept-organic-core-remaster.md) | M9A：有机核心 5 件概念驱动重制（新版 1:6 骨架） | Codex 1 | ✅ |
| [TASK-056](./tasks/archive/TASK-056-m9-concept-core-military-remaster.md) | M9A：核心主力步骑 6 件概念驱动重制（新版 1:6 骨架） | Codex 2 | ✅ |
| [TASK-057](./tasks/archive/TASK-057-m9-concept-8civ-unique-heroes-remaster.md) | M9A：8 大文明王牌英雄兵种重制（全面切换 1:6 骨架） | Codex 3 | ✅ |
| [TASK-058](./tasks/archive/TASK-058-m9-cinematic-luminous-lighting-mastery.md) | M9A：电影级通透立体白昼光影、空气透视与日光微粒 | Codex 4 | ✅ |
| [TASK-059](./tasks/archive/TASK-059-m9b-concept-map-nature-and-sacred-remaster.md) | M9B-1：地图自然资源与圣迹 8 件概念先行精雕重制 | Codex 5 | ✅ |
| [TASK-060](./tasks/archive/TASK-060-m9-webgl-renderer-performance-overhaul.md) | M9：WebGL2 渲染性能极致优化（`siege_battle` +105%） | Codex 4 | ✅ |
| [TASK-061](./tasks/archive/TASK-061-m9b-concept-siege-and-remaining-units.md) | M9B-2：剩余 13 攻城器与兵种概念精雕重制 | Codex 1 | ✅ |
| [TASK-062](./tasks/archive/TASK-062-m9b-concept-map-textures-and-props.md) | M9B-3：6×1024px 地貌贴图 + 9 件地图生态道具概念升级 | Codex 2 | ✅ |
| [TASK-063](./tasks/archive/TASK-063-m9-fluid-living-motion-runtime.md) | M9：单位与生物动作流畅度运行时大升级 | Codex 4 | ✅ |
| [TASK-064](./tasks/archive/TASK-064-m9b-natural-mines-and-lush-farm-redesign.md) | M9B-4：金矿/石矿/中世纪金浪麦田写实历史风彻底重构 | Codex 5 | ✅ |
| [TASK-065](./tasks/archive/TASK-065-m9c-concept-eco-tech-buildings.md) | M9C-1：经济/商贸/科技建筑 12 栋概念先行精雕重制 | Codex 1 | ✅ |
| [TASK-066](./tasks/archive/TASK-066-m9c-concept-mil-def-and-west-landmarks.md) | M9C-2：军事营房/城防墙塔/西欧城堡与奇观 15 栋概念重制 | Codex 2 | ✅ |
| [TASK-067](./tasks/archive/TASK-067-m9d-concept-civ-towns-and-houses.md) | M9D-1：全 8 文明主城与 6 异域民居 16 栋概念重制 | Codex 3 | ✅ |
| [TASK-068](./tasks/archive/TASK-068-m9b-map-diorama-skirt-and-riverbank-ecology.md) | M9B-5：二期性能压榨（合批/去阴影/零GC）+ 沙盘地质底座与河岸生态 | Codex 4 | ✅ |
| [TASK-069](./tasks/archive/TASK-069-m9-smart-lively-combined-arms-ai.md) | M9：智能灵动 AI 大脑进化（战略变通/动态经济/分兵协同） | Codex 5 | ✅ |
| [TASK-070](./tasks/archive/TASK-070-m9-immersion-variety-and-living-ambience.md) | M9：沉浸感多样性革命（林矿色差/农田拼布/飞鸟炊烟/多变体加载） | Codex 4 | ✅ |
| [TASK-071](./tasks/archive/TASK-071-m9-nature-and-mine-silhouette-variants.md) | M9：树种/矿脉/麦田/民居 11 件轻量多形态变体包 | Codex 1 | ✅ |
| [TASK-072](./tasks/archive/TASK-072-m9d-concept-8civ-unique-landmarks.md) | M9D-2：8 座文明专属特色地标重制（达成 101/101 全覆盖） | Codex 2 | ✅ |
| [TASK-073](./tasks/archive/TASK-073-m9-fluid-blender-unit-motion-library.md) | M9：底层骨骼动作库大升级与全军无损重注动作 | Codex 3 | ✅ |
| [TASK-074](./tasks/archive/TASK-074-dev-toolkit-turbo-batch-inspect-and-fast-qa.md) | 效率工具链涡轮提速（批量审片 + 定向 `qa:visual --only`） | Codex 5 | ✅ |
| [TASK-075](./tasks/archive/TASK-075-ai-grandmaster-diagnosis-and-autonomous-overhaul.md) | 实机对局诊断驱动的 AI 终极进化（42/42 PASS） | Codex 5 | ✅ |
| [TASK-076](./tasks/archive/TASK-076-m10a-blender-6-age-landmarks.md) | M10A：6 座时代地标建筑 Blender 5.3 高模 | Codex 1 | ✅ |
| [TASK-077](./tasks/archive/TASK-077-m10-blender-strategic-nodes-and-fort-modules.md) | M10：富矿/贸易驿站/拒马桩/3 炮塔模块 7 件高模 | Codex 2 | ✅ |
| [TASK-078](./tasks/archive/TASK-078-m10a-sim-prosperity-policies-landmarks-doctrines-trade.md) | M10A：繁荣度/经济政策/实体地标/国策学说/互斥科技/商驿/三星统帅内核 | Codex 3 | ✅ |
| [TASK-079](./tasks/archive/TASK-079-m10a-client-ui-and-visuals.md) | M10A：帝国政令面板/地标弹窗/专精科技/商车切货前端闭环 | Codex 4 | ✅ |
| [TASK-080](./tasks/archive/TASK-080-m10-numerical-engineering-and-asymmetric-balance.md) | M10：全量数值工程与非对称平衡重算（777→0 护甲泄露，24/24 达标） | Codex 3 | ✅ |
| [TASK-081](./tasks/archive/TASK-081-balance-lab-quantitative-audit.md) | 工具：`balance:lab --mode audit` 全量定量体检仪 | Codex 2 | ✅ |
| [TASK-082](./tasks/archive/TASK-082-turbo-sim-arena-parallel-and-telemetry.md) | 工具：18 核并行 `sim:arena` 压测与性能剖析引擎 | Codex 1 | ✅ |
| [TASK-083](./tasks/archive/TASK-083-sim-hotpath-perf-and-m10a-polish.md) | 模拟核热路径涡轮提速（空间网格/实体槽位/O(1) 迷雾）+ 繁荣度防刷屋 | Codex 3 | ✅ |
| [TASK-084](./tasks/archive/TASK-084-ai-mastery-of-m10a-systems.md) | AI 精通 M10A 全机制（内政/地标/国策/驿站/切货） | Codex 5 | ✅ |
| [TASK-085](./tasks/archive/TASK-085-monumental-wonder-and-hero-elites.md) | 分级预算标杆：`5×5` 纪念碑奇观 + 4 大 `hero_elite` 王牌精锐重制 | Codex 1 | ✅ |
| [TASK-086](./tasks/archive/TASK-086-parallel-balance-lab-and-replay-doctor.md) | 工具：8 核并行 `balance:lab`（9.8× 提速）+ `replay:doctor` 升级 | Codex 2 | ✅ |
| [TASK-087](./tasks/archive/TASK-087-audio-sfx-and-adaptive-bgm.md) | 录音室级物理拟音 + 7 建筑风 × 4 时代自适应 BGM 系统 | Codex 4 | ✅ |
| [TASK-088](./tasks/archive/TASK-088-functional-building-techs.md) | 20 项功能型建筑科技（伐木场/磨坊/矿场/市场/修道院/军营等全覆盖） | Codex 2 | ✅ |
| [TASK-089](./tasks/archive/TASK-089-baseline-and-personalized-civ-ai.md) | AI 基线 + 8 文明声明式个性化「扬长避短」战略档案 | Codex 5 | ✅ |
| [TASK-090](./tasks/archive/TASK-090-age-and-upgrade-visual-evolution.md) | 建筑跨时代真进化（GLB 热切换）与 6 大兵种线随科技升级视觉换装 | Codex 4 | ✅ |
| [TASK-091](./tasks/archive/TASK-091-multi-age-exotic-tcs-and-castle-buildings.md) | 8 栋跨时代城堡期建筑高模（6 异域城堡主城 + 城堡民居/兵营） | Codex 1 | ✅ |
| [TASK-092](./tasks/archive/TASK-092-f9-ai-inspector-and-evolution-sandbox.md) | `F9` 实时 AI 战略检视器 + `8×` 观战倍速 + 时代进化/M10A 对决沙盒 | Codex 2 | ✅ |
| [TASK-093](./tasks/archive/TASK-093-nav-anti-stuck-overhaul.md) | 寻路与避障终极升级（主动礼让/多角度切线滑行/10-tick脱困/群体松弛/围城分槽） | Codex 1 | ✅ |
| [TASK-094](./tasks/archive/TASK-094-epic-8p-giant-maps-and-artful-rms.md) | 8 文明同场 + 224×224 超大地图 + 高设计感山河与古驿道网 + 《山河王座》《群岛峡湾》 | Codex 2 | ✅ |
| [TASK-095](./tasks/archive/TASK-095-blender-map-landmark-props.md) | Blender 5.3.0 地图叙事地标道具 5 件（石碑/断柱残垣/崖岩/林缘灌木/石拱桥） | Codex 3 | ✅ |
| [TASK-096](./tasks/archive/TASK-096-holographic-build-ghost-scenery-and-giant-map-perf.md) | 3D 虚化全息建造预览 + 叙事道具合批 + 地表色温 + 迷雾 20× 提速 + 主页巡航镜头 | Codex 4 | ✅ |
| [TASK-097](./tasks/archive/TASK-097-ai-brain-macro-and-multiplayer-overhaul.md) | AI 大脑脱胎换骨（根治 6 大蠢病 + 市场调剂 + 多营暴兵 + 攻城终结 + 8 国择敌） | Codex 5 | ✅ |
| [TASK-098](./tasks/archive/TASK-098-aaa-home-screen-and-8civ-epic-lobby.md) | AAA 级 3D 实景巡航主页 + 8 文明史诗大厅（1v1~4v4/FFA8/64~224）+ Worker/UI 适配 | Codex 3 | ✅ |
| [TASK-099](./tasks/archive/TASK-099-8civ-signature-music-and-climax-tension.md) | 8 大文明专属旋律主题（彻底区隔圣盾与赤铁等 8 国）+ 决胜 60 秒史诗紧迫配乐 | Codex 2 | ✅ |
| [TASK-100](./tasks/archive/TASK-100-techtree-clarity-and-hud-urgency.md) | 科技树明亮度与可读性重塑 + 战斗 HUD 紧急警示层级（卡人口/闲民/决胜倒计时） | Codex 1 | ✅ |
| [TASK-101](./tasks/archive/TASK-101-battlefield-faction-readability.md) | 战场 0.5 秒阵营可读性（阵营鲜度增强 + 单位轻底圈 + 城池飘扬战旗 + 混战盾标） | Codex 4 | ✅ |
| [TASK-102](./tasks/archive/TASK-102-ai-final-minute-countdown-crisis.md) | AI 决胜时刻：读懂胜利倒计时、敌方倒计时孤注一掷反扑、己方倒计时回防死守 | Codex 5 | ✅ |
| [TASK-103](./tasks/archive/TASK-103-qa-visual-semantic-assertions.md) | `qa:visual` 语义防假绿升级（拦截结算弹窗遮挡/8 文明实景校验/启动超时隔离） | Codex 4 | ✅ |
| [TASK-104](./tasks/archive/TASK-104-arena-decisive-report-and-inspect-scale.md) | `sim:arena` 正式胜局/超时积分分离首页战报 + `assets:inspect` 实机镜头红蓝对照 | Codex 2 | ✅ |
| [TASK-105](./tasks/archive/TASK-105-m11-sim-naval-wildlife-and-monuments.md) | M11-W1 模拟核：完整海战引擎 · 运输船抢滩登陆 · 凶猛野兽生态 · `5×5` 城堡 / `7×7` 奇观 | Codex 1 | ✅ |
| [TASK-106](./tasks/archive/TASK-106-m11-extreme-maps-fish-and-wildlife-spawns.md) | M11-W1 地图：《碧海群岛》《幽邃黑林》《万矿天坑》+ 鱼群与猛兽生态刷怪 | Codex 2 | ✅ |
| [TASK-107](./tasks/archive/TASK-107-m11-blender-monuments-wildlife-and-naval-assets.md) | M11-W1 美术总厂：Blender 5.3.0 重塑 `5×5` 城堡/`7×7` 奇观 + 4 猛兽 + 2 鱼群 + 8 海战资产 | Codex 2 | ✅ |
| [TASK-108](./tasks/archive/TASK-108-m11-client-naval-rendering-ghost-and-ui.md) | M11-W1 前端与视觉：贴岸虚化预览 · 船体水波尾迹 · 希腊火特效 · 猛兽红环 · 大厅与操作 | Codex 4 | ✅ |
| [TASK-109](./tasks/archive/TASK-109-m11-ai-naval-amphibious-and-wildlife.md) | M11-W1 智能 AI：海军制海/捕鱼/跨海运输登陆 · 躲避猛兽与安全猎猪 · `5×5`/`7×7` 选址 | Codex 5 | ✅ |
| [TASK-110](./tasks/archive/TASK-110-m11w2-sim-shift-queue-batch-train-and-telemetry.md) | M11-W2 模拟核：Shift 确定性指令队列 · 批量训练 · 分资源采集统计 · 遇袭雷达事件 | Codex 1 | ✅ |
| [TASK-111](./tasks/archive/TASK-111-m11w2-five-cultural-biome-maps.md) | M11-W2 地图：五大文明特色文化地貌地图（烟雨江南/樱林古社/莱茵城堡谷/黄金沙海绿洲/英灵雪湾） | Codex 5 | ✅ |
| [TASK-112](./tasks/archive/TASK-112-m11w2-blender-cultural-flora-and-landmarks.md) | M11-W2 美术总厂：Blender 5.3.0 翠竹/绯樱 + 6 件文化地标道具（→ 160/160 GLB） | Codex 2 | ✅ |
| [TASK-113](./tasks/archive/TASK-113-m11w2-client-cultural-biomes-and-rts-controls.md) | M11-W2 前端：五大文化地貌视觉/落樱微粒/16 图大厅 + Shift 路径/小地图右键/遇袭跳转/分资源角标/×5 多营暴兵 | Codex 4 | ✅ |
| [TASK-114](./tasks/archive/TASK-114-m11w3-data-sim-expanded-roster-and-dual-uniques.md) | M11-W3 数据与模拟核：6 通用建筑兵种 + 8 文明双特色建筑 × 双特色单位/4 大海上旗舰（→ 120 实体 · 0 护甲泄露） | Codex 1 | ✅ |
| [TASK-115](./tasks/archive/TASK-115-m11w3-blender-20-expanded-roster-assets.md) | M11-W3 美术总厂：Blender 5.3.0 增量铸造 20 件新 PBR 高模与图标（→ 180/180 GLB PASS） | Codex 2 | ✅ |
| [TASK-116](./tasks/archive/TASK-116-m11w3-client-dual-uniques-and-roster-ui.md) | M11-W3 前端：双特色建筑/单位全量大厅/科技树/建造栏展示、4 大海上旗舰与风琴炮火药特效 | Codex 4 | ✅ |
| [TASK-117](./tasks/archive/TASK-117-m11w3-ai-dual-uniques-and-expanded-roster.md) | M11-W3 智能 AI：精通 8 文明双特色建筑、4 大海上旗舰自建港出舰与垃圾兵/重盾/炮兵混编 | Codex 5 | ✅ |
| [TASK-118](./tasks/archive/TASK-118_sim-engine-hotpath-turbo.md) | M12-Turbo 模拟核热路径加速：角色位掩码/死亡隔离/视线源迷雾/静态视野缓存/可选历史记录 | Codex 1 | ✅ |
| [TASK-119](./tasks/archive/TASK-119_nav-parked-movement-turbo.md) | M12-Turbo 寻路与运动加速：零分配代际停靠工作区/拥堵指数退避/避障与清扫快路径（走廊 16.4×） | Codex 2 | ✅ |
| [TASK-120](./tasks/archive/TASK-120_ai-turbo-endgame-treasury.md) | M12-Turbo AI 加速与残局/囤金根治：`SightGrid` O(1) 视野/霜狼前哨上限/市场泄金/攻城破阵与清场 | Codex 5 | ✅ |
| [TASK-121](./tasks/archive/TASK-121_batch-sim-throughput.md) | M12-Turbo 批量对战吞吐：`sim:arena --fast`/自动多核扩展/共享内核预编译 16 核 `sim:batch` | Codex 4 | ✅ |
| [TASK-122](./tasks/archive/TASK-122_sim-round2-perf-and-trade-fix.md) | M12-Turbo 二轮内核加速与漏洞封堵：根治相邻市场 127k 无限刷金/64² 动态网格/138× 视野缓存 | Codex 1 | ✅ |
| [TASK-123](./tasks/archive/TASK-123_autopilot-team-and-ai-round2.md) | M12-Turbo 托管/多方团战与 AI 二轮加速：修复 F6 托管开局与资源记忆/3v3 全图救援/国内商路间距 | Codex 5 | ✅ |
| [TASK-124](./tasks/archive/TASK-124_aoe-custom-skirmish-lobby.md) | M12-Turbo 帝国时代式自定义大厅：出生分布（同侧/交错/随机）/2–8 席位独立配置/1 号位 0 帧托管/人口与外交锁 | Codex 4 | ✅ |
| [TASK-125](./tasks/archive/TASK-125_m13-sim-tactics-seasons-analytics.md) | M13 模拟核：三选一炮塔/野战拒马/高地浅滩密林伏击/阵型取舍/动态四季冰河/经典规则/上帝视角/战后遥测与 CPU -7.3% | Codex 1 | ✅ |
| [TASK-126](./tasks/archive/TASK-126_m13-client-visuals-seasons-render-perf.md) | M13 3D 视觉与 WebGL2 提速：12 种炮塔顶装/拒马/密林隐蔽/四季 GPU 天气与河面结冰/静态零矩阵更新（均 224.0 FPS） | Codex 2 | ✅ |
| [TASK-127](./tasks/archive/TASK-127_m13-client-analytics-replay-save-lobby.md) | M13 完整对局闭环：战后 SVG 曲线与战损/真 IndexedDB 存读档与录像库/录像播放器/多国观战条/经典大厅规则/M10B UI | Codex 4 | ✅ |
| [TASK-128](./tasks/archive/TASK-128_m13-civ-balance-and-ai-mastery.md) | M13 八文明千局平衡与 AI 精通：56 局领先率 21.4%–85.7%→35.7%–64.3%、0 护甲泄露、炮塔/拒马/停战/死亡竞赛/冰河 AI | Codex 5 | ✅ |
| [TASK-129](./tasks/archive/TASK-129_m135-sim-power-rating-and-edge-fixes.md) | M13.5 模拟核：四维加权综合强度评分（批跑零开销）、停战 16 格禁建、高时代完整开局、冰封舰船安全撤出/锁冰 | Codex 1 | ✅ |
| [TASK-130](./tasks/archive/TASK-130_m135-audio-and-3d-detail-polish.md) | M13.5 音频与 3D 细节：四季/停战号角/炮塔/伏击音效、3D 集结点语义连线（零 GC）、冰封困船冻冰环（均 227.3 FPS） | Codex 2 | ✅ |
| [TASK-131](./tasks/archive/TASK-131_m135-power-scoreboard-hud-ux-autosave.md) | M13.5 核心 UI 与操控：右下实时综合强度榜（`F4`）、真实攻防/战术芯片、全局队列条、拒马拖拽、快捷键/`F1` 速查、自动存档与托管观战 | Codex 4 | ✅ |
| [TASK-132](./tasks/archive/TASK-132_m14-sim-wall-flank-callouts-flares.md) | M14 模拟核：右键拖拽拉线展阵与自动朝向/拒马、石墙城垛登兵（+1 射程/+1 高程/+3 掩体）与破墙安全跌落、5 类战况浮字事件、四向盟友信标 | Codex 1 | ✅ |
| [TASK-133](./tasks/archive/TASK-133_m14-combat-juice-wall-render-bundle-perf.md) | M14 打击感与渲染性能：Instanced 32 槽弹坑/微震屏/战况浮字、3D 拖拽展阵环与墙头弓手渲染、Vite 拆包（主入口 266.3 kB 零警告）与主战 Draw Call -52.3% | Codex 2 | ✅ |
| [TASK-134](./tasks/archive/TASK-134_m14-ally-ai-and-lockstep-server.md) | M14 盟友 AI 与联机服：盟友 AI 响应攻击/救援/要资源信号与主动战报 + 零依赖 Node 22 原生 WebSocket 确定性帧同步房间服 `tools/mp-server` | Codex 5 | ✅ |
| [TASK-135](./tasks/archive/TASK-135_m14-client-flank-flares-multiplayer.md) | M14 交互与联机客户端：拖拽拉线展阵/石墙登兵操作、四向 `Alt+F` 盟友信标、多人联机大厅与帧同步 Worker 宿主（双 Chrome 实机同步哈希验证通过） | Codex 4 | ✅ |
| [TASK-136](./tasks/archive/TASK-136_m145-fluid-living-motion-runtime.md) | M14.5 前端动作运行时：解耦攻击冷却告别慢放、物理步幅贴地、头先转垫步转身、受击 `flinch` 后仰、攻城 `fire` 接入、冲锋/拒马姿态与去克隆同步化 | Codex 4 | ✅ |
| [TASK-137](./tasks/archive/TASK-137_m145-blender-fluid-motion-library.md) | M14.5 Blender 5.3.0 全军底层骨骼动作库：攻击/劳作全身发力、战马踏步协同、解锁远程上身、RTS 俯视角强化与僧侣重制，29/29 单位无损重注（180/180 PASS） | Codex 2 | ✅ |
| [TASK-138](./tasks/archive/TASK-138_m145-ai-wall-archers-and-mp-chat.md) | M14.5 AI 石墙弓手与联机聊天服：AI 自动登墙守城/危墙撤离/总攻归队 + 房间服大厅与局内聊天/嘲讽码广播及 2s/5 条限流 | Codex 1 | ✅ |
| [TASK-139](./tasks/archive/TASK-139_m145-client-polish-vfx-picking-mp-chat.md) | M14.5 前端质感精修：盟友与石墙/修理/商路悬停修复、铁箭头白羽弓箭与独立标枪、阵亡按原时长倒地停留 1.6s、战舰横倾、活跃兵营旗帜、联机地图预览与局内聊天条 | Codex 5 | ✅ |
| [TASK-140](./tasks/archive/TASK-140_m145-predators-seat-fix-and-naval-hook.md) | M14.5 隐蔽 Bug 清零：灰狼/棕熊/雄狮/野猪 13 骨扑咬/19 骨倒地/冰河通行全解封、`world-renderer` 3 处 `ownerId===0` 清零与三色悬停环、舰炮后坐接线 | Codex 4 | ✅ |
| [TASK-141](./tasks/archive/TASK-141_m145-combat-audio-and-vfx-polish.md) | M14.5 战场视听升级：弓弩标枪放弦、狼熊狮野猪咆哮、轻重阵亡落地闷响、经典嘲讽音效 API（`11`/`14`/`21`/`30`）与近战双色火花/重骑冲锋扬尘 | Codex 3 | ✅ |
| [TASK-142](./tasks/archive/TASK-142_m146-lyria-streamed-ost-engine.md) | M14.6 流式原声引擎：`streamed-ost.ts` 清单驱动零 404 流式播放、双槽 1.8s 等功率交叉淡化、激战滞回防抖、主页序曲切歌与 Lyria 3.5 11 首真交响原声接入 | Codex 1 | ✅ |
| [TASK-143](./tasks/archive/TASK-143_m146-spatial-soundscape-and-20-foley.md) | M14.6 空间声床与高光拟音：`AmbienceBed` 四层动态环境声床（水域/城镇/火场/远景厮杀）、WaveShaper 冲击饱和质感、战舰/火枪选兵修复与 10 类新拟音 | Codex 3 | ✅ |
| [TASK-144](./tasks/archive/TASK-144_m146-spatial-audio-and-event-wiring.md) | M14.6 3D 空间化总控接线：屏幕空间声像定位器（实测 L/R 8.45× 分离）、相机四层环境声采样与冲锋/破墙/倒树/坍塌/僧侣/圣物/战技/展阵全事件联动 | Codex 4 | ✅ |
| [TASK-145](./tasks/archive/TASK-145_m146-trilingual-voice-bank-and-settings.md) | M14.6 三语真语音与设置 UI：`voice-bank.ts`（`zh`/`en`/`ja`/`off` 优先级抢占与防刷屏）+ F10 语言切换/音量滑块 + 72 条 `Gemini 3.8 Flash TTS` 战局旁白与单位/嘲讽语音 | Codex 5 | ✅ |
| [TASK-146](./tasks/archive/TASK-146-m15-wonders-east.md) | M15 东方/草原/绿洲/丛林 4 座文明专属 7×7 史诗奇观（三视图先行 · 68k–104k 面 · 2048px PBR） | Codex 1 | ✅ |
| [TASK-147](./tasks/archive/TASK-147-m15-wonders-west.md) | M15 西欧/北欧/拜占庭/赤铁 4 座文明专属 7×7 史诗奇观（三视图先行 · 72k–82k 面 · 2048px PBR） | Codex 2 | ✅ |
| [TASK-148](./tasks/archive/TASK-148-m15-highcraft-infantry.md) | M15 7 大高频/王牌步兵次世代重制（三视图先行 · 面数 4× · 1024px PBR · 柔和蒙皮与随动动作） | Codex 3 | ✅ |
| [TASK-149](./tasks/archive/TASK-149-m15-highcraft-cavalry.md) | M15 5 大核心/王牌骑兵次世代重制（三视图先行 · 解剖级战马 · 1024px PBR · 柔和蒙皮与冲锋动作） | Codex 4 | ✅ |
| [TASK-150](./tasks/archive/TASK-150-m15-civ-castles.md) | M15 八大文明专属 5×5 宏伟城堡群（三视图先行 · 35k–51k 面 · 1024px PBR，彻底告别一模通用） | Codex 5 | ✅ |
| [TASK-151](./tasks/archive/TASK-151-m15-pbr-materials-stone-wood.md) | M15-PBR：8 张 1024×1024 真写实石材与木作建筑无缝 PBR 材质球 | Codex 1 | ✅ |
| [TASK-152](./tasks/archive/TASK-152-m15-pbr-materials-metal-cloth.md) | M15-PBR：7 张 1024×1024 真写实甲胄金属与织布无缝 PBR 材质球 | Codex 2 | ✅ |
| [TASK-153](./tasks/archive/TASK-153-m15-pbr-craft-engine.md) | M15-PBR & W1.5：`pbr_craft.py` 真 PBR 贴图接入 + WebP GLB 轻量化（体积减半）+ 1:7 步兵比例返工 | Codex 4 / 3 | ✅ |
| [TASK-154](./tasks/archive/TASK-154-m15-pbr-materials-organic-luxury.md) | M15-PBR：7 张 1024×1024 真写实有机/屋顶/琉璃/鎏金材质球（22 套材质球全合流） | Codex 5 | ✅ |
| [TASK-155](./tasks/archive/TASK-155-m15-w2-town-centers.md) | M15-W2：西欧四时代城镇中心 4 栋（黑暗/封建/城堡/帝王）真 PBR 重制 | Codex 1 | ✅ |
| [TASK-156](./tasks/archive/TASK-156-m15-w2-core-buildings.md) | M15-W2：核心城防与常规建筑 7 栋（封建/城堡民居与兵营、石墙、石门、哨塔）真 PBR 重制 | Codex 2 | ✅ |
| [TASK-157](./tasks/archive/TASK-157-m15-w2-highcraft-infantry-w2.md) | M15-W2：步兵二梯队 7 员 1:7 真 PBR 重制（含 `m15_infantry_w2_gear.py` 拆薄清零大文件告警） | Codex 3 | ✅ |
| [TASK-158](./tasks/archive/TASK-158-m15-w2-highcraft-cavalry-w2.md) | M15-W2：骑兵与骆驼二梯队 5 员 1:7 真 PBR 重制 | Codex 4 | ✅ |
| [TASK-159](./tasks/archive/TASK-159-m15-w2-siege-engines.md) | M15-W2：全 6 大攻城器械真 PBR 重制 | Codex 5 | ✅ |
| [TASK-160](./tasks/archive/TASK-160-ui-command-deck-and-selection-overhaul.md) | M16：底栏左下联排一体化重构 · 指令卡修复 · 战术分组与高轮廓 6 图标 · 增量 DOM 与队列点消 | Codex 2 | ✅ |
| [TASK-161](./tasks/archive/TASK-161-ui-topbar-alerts-tooltip-and-input-perf.md) | M16：顶栏降噪 · 遇袭警报与战报独立分轨防重叠 · 国力榜视觉克制 · Tooltip 与输入零回流 | Codex 5 | ✅ |
| [TASK-162](./tasks/archive/TASK-162-ui-lobby-and-home-screen-polish.md) | M16：遭遇战大厅防腰斩与表单精修 · 首页快战上下文与手绘全景 · 战役样式表去重合并 | Codex 4 | ✅ |
| [TASK-163](./tasks/archive/TASK-163-ui-techtree-settings-and-design-tokens.md) | M16：科技树高密度双列重组与筛选搜索 · 设置滑块 `--val` 修复 · 双主题令牌校准 | Codex 1 | ✅ |
| [TASK-164](./tasks/archive/TASK-164-turbo-qa-visual-speedup.md) | M16.5：`qa:visual` 3× 极速重塑（热身页签复用 + CDP 动态窄屏缩放 + 双页并发） | Codex 2 | ✅ |
| [TASK-165](./tasks/archive/TASK-165-turbo-asset-validator-and-parallel-build.md) | M16.5：`assets:validate` 20× 流式头校验 + `assets:build --jobs` 多核并发调度 | Codex 1 | ✅ |
| [TASK-166](./tasks/archive/TASK-166-turbo-squad-status-and-data-lint.md) | M16.5：`squad:status` 10× 提速与 `--json` + `data:lint` 瘦身 | Codex 4 | ✅ |
| [TASK-167](./tasks/archive/TASK-167-turbo-verify-hub-and-fast-checks.md) | M16.5：智能并发验收中枢（`verify:smart` / `verify` / `verify:full` / `accept`）+ `fast-vitest` & `client` 编译提速 | Codex 5 | ✅ |
| [TASK-168](./tasks/archive/TASK-168-m17-mp-server-host-reconnect-pipeline.md) | M17：联机中继服重塑（房主权威主控 · 30s 宽限与确定性重连 · 2 回合管线与自适应步长 · 单端口 `mp:host`） | Codex 1 | ✅ |
| [TASK-169](./tasks/archive/TASK-169-m17-lockstep-worker-smoothing-catchup.md) | M17：帧同步 Worker 升级（20Hz 平滑分帧播放 · 重连极速追帧 · 暂停/倍速与防分叉自检） | Codex 2 | ✅ |
| [TASK-170](./tasks/archive/TASK-170-m17-client-net-pipeline-reconnect-control.md) | M17：客户端网络层与会话控制（2 回合管线 · 自动退避重连 · 局内房主控速暂停 · 邀请链接与 Desync 导出） | Codex 4 | ✅ |
| [TASK-171](./tasks/archive/TASK-171-m17-mp-lobby-host-ui-and-chat-polish.md) | M17：联机大厅房主主控 UI · 一键邀请链接与重连入口 · 局内聊天融合精修 | Codex 5 | ✅ |
| [TASK-172](./tasks/archive/TASK-172-m18-prosperous-economy-and-epic-army-pacing.md) | M18：繁荣帝国经济节奏与宏大军团数值重塑（丰饶矿林/高效采集/10 人口屋/快训爆兵/顺滑升代） | Codex 3 | ✅ |
| [TASK-173](./tasks/archive/TASK-173-m18-age-evolution-new-buildings.md) | M18：跨时代建筑演进补完 — 10 座全新城堡/帝王时代主力建筑（三视图先行 · 真 PBR + WebP） | Codex 1 | ✅ |
| [TASK-174](./tasks/archive/TASK-174-m18-core-eco-tech-buildings-pbr-remaster.md) | M18：核心高频旧建筑精雕翻新 — 13 栋经济/军事/科技常规建筑真 PBR + WebP 重制 | Codex 2 | ✅ |
| [TASK-175](./tasks/archive/TASK-175-m18-legacy-units-and-naval-pbr-remaster.md) | M18：全军残余 16 件旧单位与战舰真 PBR + WebP 精雕翻新（1:7 成年英雄比例） | Codex 4 | ✅ |
| [TASK-176](./tasks/archive/TASK-176-m18-batch-legacy-pbr-webp-upgrade.md) | M18：全库剩余旧资产一键真 PBR 材质增强 + WebP 轻量化大一统管线（205/205 100% WebP） | Codex 5 | ✅ |
| [TASK-177](./tasks/archive/TASK-177-m18-fish-school-3d-remodel.md) | M18：鱼群 3D 模型重塑（移除惨白静态圆环 · 自然比例水下回游银鱼/深海鱼群） | Codex 3 | ✅ |
| [TASK-178](./tasks/archive/TASK-178-m18w2-exotic-dark-tcs-and-houses.md) | M18-W2：六大异域文明黑暗主城与黑暗民居高精几何重塑（12 栋 · 22k–48k 面 · 真 PBR+WebP） | Codex 1 | ✅ |
| [TASK-179](./tasks/archive/TASK-179-m18w2-exotic-castle-tcs-and-age-landmarks.md) | M18-W2：六大异域城堡主城与六座时代晋升地标高精几何重塑（12 栋 · 34k–74k 面 · 真 PBR+WebP） | Codex 2 | ✅ |
| [TASK-180](./tasks/archive/TASK-180-m18w2-m8b-civ-landmarks-and-generic-buildings.md) | M18-W2：八文明第 1 专属地标与 M8B 四通用建筑高精几何重塑（12 栋 · 30k–49k 面 · 真 PBR+WebP） | Codex 3 | ✅ |
| [TASK-181](./tasks/archive/TASK-181-m18w2-m11w3-roster-buildings-highcraft.md) | M18-W2：八文明第 2 专属建筑与 M11-W3 扩编三建筑高精几何重塑（11 栋 · 28k–37k 面 · 真 PBR+WebP） | Codex 4 | ✅ |
| [TASK-182](./tasks/archive/TASK-182-m18w2-harbor-frontier-and-wildlife-highcraft.md) | M18-W2：港口海防、前线木防/商驿与四大野生猛兽高精几何重塑（12 件 · 4 猛兽保 13 骨 4 动作） | Codex 5 | ✅ |
| [TASK-183](./tasks/archive/TASK-183-m19-vram-texture-dedup-and-gpu-warmup.md) | M19：帧率断崖与顿挫根治（A 线：贴图 VRAM 指纹去重 · 包围盒预缓存 · 分帧 GPU 预热） | Codex 1 | ✅ |
| [TASK-184](./tasks/archive/TASK-184-m19-shadow-cadence-and-zero-hitch-perf-governor.md) | M19：帧率断崖与顿挫根治（B 线：阴影刷新节流 · 零重建动态稳帧 · 消灭 Shader/RT 顿挫） | Codex 2 | ✅ |
| [TASK-185](./tasks/archive/TASK-185-m19-universal-production-rally-points.md) | M19：全生产建筑集结点完整闭环（按钮入口 · 智能集结行为 · 3D 语义旗线） | Codex 3 | ✅ |
| [TASK-186](./tasks/archive/TASK-186-m19-rmb-camera-pan-and-dynamic-rts-cursors.md) | M19：按住鼠标右键拖动视角 + 全情境 RTS 动态预览光标系统（含拾取零 GC 重构） | Codex 4 | ✅ |
| [TASK-187](./tasks/archive/TASK-187-m19-save-load-slots-quicksave-and-restore-polish.md) | M19：存档与读档系统全面完善（槽位命名覆盖 · 快存快读 · 进度条还原 · 相机编队保留 · 首页续玩） | Codex 5 | ✅ |
| [TASK-188](./tasks/archive/TASK-188-m20-deep-fps-shadow-proxy-and-streaming.md) | M20：性能终极大优化（空闲贴图预热 · 建筑阴影代理降面 90% · 分时代流式懒加载 · 164–234 FPS） | Codex 1 | ✅ |
| [TASK-189](./tasks/archive/TASK-189-m20-glb-draco-compression-pipeline.md) | M20：全库 214 模型 Draco 几何压缩瘦身管线（801 MB → 252 MB · 几何 -84.5%） | Codex 2 | ✅ |
| [TASK-190](./tasks/archive/TASK-190-m20-booming-ai-balance-and-gdd-sync.md) | M20：M18 新经济下后期大兵团 AI 压测优化 · 8 文明平衡校准 · GDD 数值同步 | Codex 3 | ✅ |
| [TASK-191](./tasks/archive/TASK-191-m20-cultural-military-buildings-pack.md) | M20：非西欧三大文化圈常规军事建筑外观分化（东亚/沙漠/北欧草原 9 座高模 · 205 → 214 GLB） | Codex 4 | ✅ |
| [TASK-192](./tasks/archive/TASK-192-m20-micro-polish-advisor-and-desktop-app.md) | M20：RTS 微操终极补完 · 施工白模美化 · 5 分钟幕僚轻引导 · Windows 桌面一键封装 | Codex 5 | ✅ |
| [TASK-193](./tasks/archive/TASK-193.md) | M21：大后期帧率稳定性与 1% Low 防断崖优化（Worker 快照合并/死亡零编译/阴影代理扩容/建筑缓存/零回流 HUD 与村民负重条） | Codex 1 | ✅ |
| [TASK-194](./tasks/archive/TASK-194.md) | M21：下一代智能 AI 全面升级 · 宗师托管平权修复（4/4 压制敌方标准）· 盟友联军总攻/补缺/抢修协同与外交 UI | Codex 2 | ✅ |
| [TASK-195](./tasks/archive/TASK-195.md) | M21：权威 `MapDocument.bridges` 深河地形 · HPA* 过桥优先寻路 · 拱桥高程贴合 · 三型高精桥梁 2D 三视图重制 | Codex 3 | ✅ |
| [TASK-196](./tasks/archive/TASK-196.md) | M21：村民负重 `10→15→25→33` 升级链 · 营地完工自动交仓 · `(N+2)/3` 多人协作曲线 · 全建筑与地标建造时长重标 | Codex 4 | ✅ |
| [TASK-197](./tasks/archive/TASK-197.md) | M21：八文明非对称深化 · 4 大新战术兵种（塔盾卫士/战垒工兵/赭衣掌旗医官/火铳龙骑）2D 三视图高模 · 16 项互斥与文明专属科技 | Codex 5 | ✅ |
| [TASK-198](./tasks/archive/TASK-198.md) | M22：4v4 极限大军团模拟核 2×–3× 性能突破（野生动物分槽调度、`queryRadiusInto` 零分配热路径、ORCA 静止快路径） | Codex 1 | ✅ |
| [TASK-199](./tasks/archive/TASK-199.md) | M22：M21 兵种失衡修复 · 八文明黑暗发育校准 · AI 全量拥抱 M21 新兵种与负重/专属科技 | Codex 2 | ✅ |
| [TASK-200](./tasks/archive/TASK-200.md) | M22：全 16 图桥梁几何精修（消零超长桥与旱桥穿陆）+ 384 单位帝王大战压测沙盒 `epic_late_war` | Codex 3 | ✅ |
| [TASK-201](./tasks/archive/TASK-201.md) | M22：400 单位极限同屏 `1% Low FPS` 稳帧优化 · 3 个超 800 行文件微拆 · `qa:visual` 帧稳遥测升级 | Codex 4 | ✅ |
| [TASK-202](./tasks/archive/TASK-202.md) | M22：战场史诗烟火氛围 · 石墙/木墙合批角墩 `wall-bastions.ts` · 桥梁引道水纹与城镇融地精修 | Codex 5 | ✅ |
| [TASK-203](./tasks/archive/TASK-203.md) | M23：Sim Core & Nav 抗算力爆炸与大后期 CPU 加速（空间桶/零分配热路径/O(1) 反隐/炮塔空间哈希） | Codex 1 | ✅ |
| [TASK-204](./tasks/archive/TASK-204.md) | M23：全功能型建筑科技树大拓展（50 项声明式科技 + 独立 SVG 图标 + 零护甲泄露，→ 161 科技） | Codex 2 | ✅ |
| [TASK-205](./tasks/archive/TASK-205.md) | M23：8 人局 AI 反算力爆炸优化（`AISpatialIndex`/场缓存）+ 100% 数据驱动全建筑科技自适应研发 | Codex 3 | ✅ |
| [TASK-206](./tasks/archive/TASK-206.md) | M23：开局预加载与着色器全预热 · 静态阴影缓存与代理扩覆盖 · 远距 LOD 与骨骼减传 · Worker 快照瘦身 | Codex 4 | ✅ |
| [TASK-207](./tasks/archive/TASK-207.md) | M23：重度与冗余 VFX 剪枝 · Post-FX / 河面反射 / 草海 / 粒子 / 贴花 / 小地图 / 城墙堡墩 GPU 减负 | Codex 5 | ✅ |
| [TASK-208](./tasks/archive/TASK-208.md) | M24 模拟核静默失效机制激活、战局漏洞清零与玩法完整性修复 | Codex 1 | ✅ |
| [TASK-209](./tasks/archive/TASK-209.md) | M24 RTS 操控闭环、全建筑驻军交互、HUD/科技树与战后/录像 UX 升级 | Codex 2 | ✅ |
| [TASK-210](./tasks/archive/TASK-210.md) | M24 数据平衡/标签漏洞修复、海事与宗教国策学说扩编、全 16 图 RMS 认证 | Codex 3 | ✅ |
| [TASK-211](./tasks/archive/TASK-211.md) | M24 联机安全与终局/重连加固、存档/录像兼容与防丢失、Web Audio 复音池与桌面打包 | Codex 4 | ✅ |
| [TASK-212](./tasks/archive/TASK-212.md) | M24 非西欧 11 座文化建筑（2D 三视图→Blender 5.3）、火药进化、巨石迷雾与 WebGL 清理 | Codex 5 | ✅ |
| [TASK-214](./tasks/archive/TASK-214.md) | HUD 图标重绘：五套 372 个 Glyph v2 实心剪影（建筑 / 单位 / 控件 / 身份 / 科技）与审片导出工具 | 主代理 | ✅ |
| [TASK-216](./tasks/archive/TASK-216.md) | 终局机制：厌战、议和、称臣、投降与藩属自立（模拟核、AI、编年史、终局审计） | Codex 4 | ✅ |
| [TASK-222](./tasks/archive/TASK-222-style-exploration.md) | 新画风第一轮：青绿舆图、微缩沙盘、氛围写实（均否决，确立文化中性原则） | Codex | ✅ |
| [TASK-236](./tasks/archive/TASK-236-style-round-two.md) | 新画风第二轮：电影感微缩写实，定稿北极星图 | Codex | ✅ |
| [TASK-215](./tasks/archive/TASK-215-surface-detail-pilot.md) | 建筑表面细节试点（旧引擎）：技术达标但默认缩放下收益很小，不推广；技术并入新资产标准流程 | Codex | ✅ |
