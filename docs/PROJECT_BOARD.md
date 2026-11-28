# 《代号：帝国 (Project Empire)》项目总控看板 (PROJECT BOARD)

> 本文件是整个仓库的**唯一实时进度看板**：记录里程碑进展、已归档工单、当前待办/进行中工单、技术债（超大文件拆解计划）与自动化平衡预警。每次里程碑验收提交后必须同步更新。

---

## 1. 里程碑全景状态

| 里程碑 | 主题 | 状态 | 关键验收指标 |
| :--- | :--- | :---: | :--- |
| **M0** | Monorepo 骨架、契约、确定性内核、基础 3D 渲染 | ✅ 已完成 (`d004ad1`) | 5 包 DAG、定点数学、基础建造采集 |
| **M1** | HPA*/流场/ORCA 寻路、24 个 Blender 5.3 模型、微操与音效 | ✅ 已完成 (`10c358b`) | 210 人过门不卡死、骨骼动画、4 贴图地形 |
| **M2** | 8 大非对称文明、44 科技、公平 RMS、4 层 AI、46 个精品模型 | ✅ 已完成 (`e59c3cf`) | 100×128² 地图认证、35/35 单测、46 GLB |
| **M3** | 攻城/僧侣/圣物、67 模型、AAA 羊皮纸×墨绿 UI、高低坡平滑移动 + 全套极速复用工具链 | ✅ 已完成 (`3fe321c`) | **67/67 GLB PASS**、**80+ 单测全绿**、`qa:visual` 7/7 零报错 **193 FPS**、10 个复用工具 |
| **M3.5** | **反屎山结构重构 & 首批平衡修正**（拆解 3 个超千行上帝文件 + 补齐 `trebuchet` 资产 + 修复长枪兵/弓手平衡 + `squad:status` 大文件告警） | ✅ 已完成 (`0e88af6`) | **68/68 GLB PASS**、**85/85 单测全绿**、`data:lint --strict` **40/40 (100%)** 0 警告、`qa:visual` **196.3 FPS**、克制三角 0 失衡告警 |
| **M3.8** | **活体世界交互与表现细节 + 朱漆鎏金 UI 升级**（村民贴边不打空气、树木倾倒留树桩/矿脉塌缩/动物侧卧/温和漫游、村民职业外观与携物、真脚手架建造、建筑 4 阶战损坍塌、受击白闪与完整死亡动画、Opus 朱漆鎏金 UI + `world-renderer.ts` 瘦身） | ✅ 已完成 (本轮合并) | **74/74 GLB PASS**、**93/93 单测全绿**、**大文件告警 0**、`data:lint --strict` 0 警告、`qa:visual` **7/7 PASS (115–240 FPS)** |
| **M4A** | **双核起飞：次世代 3D 视觉标杆 + 帝国核心后端骨架**（3× 面数预算解锁 + `pbr_craft.py` + 8 大王牌精雕重制 + PMREM IBL/Bloom/云影/3D 草浪/融地贴花；动态外交三态/进贡/盟友视野/奇观圣物弑君胜利；贸易马车/中立商驿/动态物价/木门石门锁定/修理/警钟/自动续耕） | ✅ 已完成 (本轮归档) | **104/104 单测全绿**、**80/80 GLB PASS**、`data:lint --strict` **46/46 (100%)** 0 警告、`qa:visual` **8/8 PASS (132–238 FPS)**、**大文件告警 0** |
| **M4B** | **M4 前端实操闭环 · 史诗动态配乐拟音 · 3D 资产 Wave 2 齐平**（多方 1v1/2v2/FFA/弑君大厅 + 外交进贡面板 + 拖拽拉墙 + 警钟/修理/城门/贸易/续耕 + 战报与战后结算；Web Audio 动态中世纪配乐与多层物理拟音；6 个 M4 专属 PBR 高模 + 4 个高反差旧资产重制 + 精致粒子/地形微法线/城门动效） | ✅ 已完成 (本轮归档) | **104/104 单测全绿**、**80/80 GLB PASS**、`data:lint --strict` **46/46 (100%)** 0 警告、`qa:visual` **8/8 PASS (122–234 FPS)**、**大文件告警 0** |
| **M5** | **AI 托管观摩 · 大兵团战法 · 建筑防穿模 · 两张史诗新图 · 3D 资产 Wave 3**（主控 F6 随时 AI 托管/接管；建筑陡崖禁建 + 自适应石砌挡土台基彻底根治穿模悬空；僧侣招降/跨时代兵种升级线/骑兵冲锋/长矛拒马/侧背增伤/老兵升星/斥候夺羊/攻城轰地；《霜脊高地》与《丝路绿洲》新图；主城建筑与步骑 10 件 PBR 升维） | ✅ 已完成 (本轮归档) | **113/113 单测全绿**、**80/80 GLB PASS**、**53 科技 · 6 地图**、`data:lint --strict` 0 警告、`qa:visual` **8/8 PASS (115–232 FPS)**、**大文件告警 0** |
| **M6** | **深度经济协同 · 一田一农 · 八文明规则级异化 · 神圣遗址 · 3D 资产 Wave 4**（农田严格 1/1 单农与磨坊自动吸附；空间影响圈邻接协同/城堡烽火网；通用 `EffectHook` 执行器激活 8 文明规则差异；神圣遗址僧侣占领产金与全占倒计时；分权 AI 副官全权/内政/军团；绵羊/鹿/浆果/棕榈/农田/铁匠铺/市场/修道院/攻城厂/遗址 10 件 PBR 精雕；修复多航点寻路拥堵死锁） | ✅ 已完成 (本轮归档) | **119/119 单测全绿**、**81/81 GLB PASS**、**55 实体 · 53 科技 · 8 文明**、`data:lint --strict` **47/47 (100.0%)** 0 警告、`qa:visual` **8/8 PASS (116–238 FPS · 均 194.3 FPS)**、**大文件告警 0** |
| **M7** | **时代双路线抉择 · 帝国威望与敕令 · 主动战技 · 冲车进驻 · 反攻城/加农炮 · 3D 资产 Wave 5**（封建/城堡/帝王 2 选 1 战略路线、威望累积与 3 大限时帝国敕令、盾墙/急行/齐射主动战技 `[F]`、冲车进驻 4 步兵加速加伤、重型扭力弩炮 & 重型加农炮 + 火药弹道爆炸与炮鸣号角音效；6 大非西欧文明主城 + 2 新攻城器 + 4 后期资产 12 件次世代 PBR 升维；AI 停滞工地自动续建 + 停靠泊位防撞增强） | ✅ 已完成 (本轮归档) | **125/125 单测全绿**、**83/83 GLB PASS（累计 50 件次世代 PBR）**、**57 实体 · 53 科技 · 8 文明**、`data:lint --strict` **49/49 (100.0%)** 0 警告、`qa:visual` **8/8 PASS · 0 报错 · 0px 溢出**、**大文件告警 0** |
| **Wave 6** | **全库 100% 次世代 PBR 资产大一统 + 建筑自然融地渲染升级**（剩余 27 件建筑/精锐/投石机/道具 PBR 精雕 → 全库 **83/83 (100%)** 次世代齐平；6 张 **1024×1024** 高清无缝地表；Three.js 有机 FBM 融地土裙、接触阴影 AO、微浮雕地形与水面日照倒影） | ✅ 已完成 (本轮归档) | **125/125 单测全绿**、**83/83 GLB PASS (100% PBR 齐平)**、**6 张 1024px 地表**、`data:lint --strict` **49/49 (100.0%)**、`qa:visual` **全场景 0 报错**、**大文件告警 0** |
| **M8A** | **画质与体验质变：电影级光影(SSAO/黄金时刻) · 零闪烁 · 4 时代建筑/4 阶兵种蜕变 · 资源受损重构 · 防穿模 · 活体动态 · 核心 10 模型重制 · 智能 AI**（33° 黄金时刻 + 4096 阴影 + WebGL2 深度图 SSAO/色彩分级；消除建筑地面鼓包与全层 Z-fighting 闪烁；全 8 文明建筑 4 时代演化 + 兵种 4 阶可视换装；分层矿脉/摘果/锯木资源受损重构；单位/动物骨骼活体微动；静止单位软分离 + 近战/冲车贴边攻城 + 动物防穿建筑；AI 经济重平衡/多 TC/修城/齐推/主动战技；10 大高频核心资产旗舰重制） | ✅ 已完成 (本轮归档) | **136/136 单测全绿**、**83/83 GLB PASS**、`data:lint --strict` **49/49 (100.0%)**、`qa:visual` **8/8 PASS (124–236 FPS · 0 报错 · 0px 溢出)**、**大文件告警 0** |
| **M8B** | **8 大文明规则级大分化 · 经济/科技/军事/防御 4 新通用建筑 · 6 新兵种 · 8 座文明专属特色建筑 · 7 新科技**（全套声明式 `buildingAura` 光环/联网缩放/生羊/威望/国内商贸、爆破自爆、霜狼步兵筑城、4 分类建造栏、大厅/科技树 8 文明全展示、AI 全面适配、18 件新 PBR `.glb` 与极速同步工具 `assets:sync`） | ✅ 已完成 (`56483f7`) | **147 单测(`verify:fast`+M8B 11/11 全绿)**、**101/101 GLB PASS**、**75 实体 · 60 科技 · 8 文明**、`data:lint --strict` **67/67 (100.0%)**、`qa:visual` **5/5 PASS (均 202.8 FPS)**、**大文件告警 0** |
| **M9** | **全库 101 模型 + 全部地图资产「2D 概念三视图先行 → Blender 5.3.0 精雕重制」+ 电影级通透光影 + WebGL2 性能翻倍 + 活体多样性 + AI 诊断大进化**（M9A→M9D 全覆盖 + 11 件轻量多形态变体 + 流体动作运行时/底层骨骼动作库 + 200+ FPS 渲染合批） | ✅ 已完成 (本轮归档) | **101/101 全库概念重制 + 11 变体**、`qa:visual` **206–212 FPS**（`siege_battle` +105%）、AI 实战 42/42 PASS、大文件告警 0 |
| **M10A** | **帝国深度内政/经济/数值工程/音频/视觉进化/个性 AI/多核工具链全景升级**（城镇繁荣度/经济政策/实体地标晋升/国策学说/互斥科技/富矿驿站/三星统帅；全量数值重算清零 777 护甲泄露；20 项功能型建筑科技；8 文明「扬长避短」个性 AI；7 档分级多边形预算 + `5×5` 奇观 + 4 英雄 + 8 城堡期新建筑；录音室级 SFX & 自适应 BGM；建筑/兵种跨时代真视觉进化；按住滚轮 360° 自由转视角；18 核 `sim:arena` & 8 核 `balance:lab` & `F9` AI 检视器） | ✅ 已完成 (`0152679`) | **133/133 GLB PASS**、**84 实体 · 88 科技 · 8 文明**、`data:lint --strict` **74/74 (100%) 0 警告**、`balance:lab --mode audit` **0 护甲泄露 · 24/24 时代达标**、`sim:arena` **18,512 ticks/s**、大文件告警 0 |
| **M10.5** | **丝滑寻路 · 3D 虚化建造 · 8 国 224² 史诗山河 · AAA 3D 主页 · AI 大脑与决胜倒计时 · 战场 0.5s 可读性 · 8 国旋律 · 语义质检升级**（主动礼让/切线滑行/10-tick 脱困/224² `<3ms`；双通道 3D 全息虚化建筑预览 + 拖拽拉墙预览；8 文明同场 + 224×224 古驿道网 + 《山河王座》《群岛峡湾》2 新图 + 5 件地图叙事地标道具；实时 3D 巡航主页 + 1v1~4v4/FFA8 大厅；根治 AI 6 大宏操病并接入决胜 60 秒孤注一掷反扑/回防；8 文明独立主题旋律与决胜配乐；科技树提亮与 HUD 紧急警示；0.5s 战场阵营战旗/轻底圈/盾标；`qa:visual` 语义防假绿 + `sim:arena` 正式胜局/超时领先分离 + `assets:inspect` 实机镜头蓝红对照） | ✅ 已完成 (本轮合并) | **297/297 单测 + 16/16 QA 单测全绿**、**138/138 GLB PASS**、`data:lint --strict` **74/74 (100%) 0 警告**、`qa:visual` **8/8 语义全绿 (均 ~200 FPS · 0 报错 · 0px 溢出)**、15 分钟宗师 AI 9:40 上城堡 43 兵零屯金、大文件/临时目录告警 0 |
| **M10B** | **军事与城防战术深度**（高地射程+1 / 浅滩渡河惩罚 / 树林伏击隐蔽；城堡/箭塔三选一炮塔升级【沸油/扭力弩/加农炮塔】；野战拒马桩；阵列战术取舍；AI 精通 M10B 战术） | ✅ 已并入 M13 完成 | 复用了预置 `turret_{boiling_oil,springald,cannon}.glb` 与 `field_stakes.glb` |
| **M11-W1** | **巨构建筑体量 · 凶猛中立生态 · 完整海战大支柱 · 3 张大胆差异化地图**（`5×5` 城堡 / `7×7` 奇观重塑；灰狼/棕熊/雄狮/狂暴野猪/惊逃鹿；贴岸码头/海防炮台/6 战舰/鱼群/跨海运输船登陆/希腊火；《碧海群岛》《幽邃黑林》《万矿天坑》；海军与野兽 AI） | ✅ 已完成 (本轮合并) | **364/364 单测全绿 (51 文件)**、**152/152 GLB PASS**、**98 实体 · 91 科技 · 11 地图**、`data:lint --strict` **85/85 (100%)** 0 警告、`qa:visual` **9/9 PASS (均 166.8 FPS · 0 报错)**、大文件/临时目录告警 0 |
| **M11-W2** | **五大文明特色文化地貌地图 + P0 RTS 硬核手感升级**（中式《烟雨江南》/日式《樱林古社》/欧式《莱茵城堡谷》/沙漠《黄金沙海绿洲》/北欧《英灵雪湾》+ 翠竹林/绯樱树/牌坊/鸟居/石灯笼/方尖碑/符文石/竹桥 8 件 PBR 资产；Shift 队列+3D 金色路径、小地图右键行军与遇袭红波 `Tab` 跳转、顶栏各资源人数角标、`Shift×5` 批量训练与多建筑均衡队列、16 图分组大厅） | ✅ 已完成 (本轮合并) | **400/400 单测全绿 (53 文件)**、**160/160 GLB PASS**、**100 实体 · 91 科技 · 16 地图**、`data:lint --strict` **85/85 (100%)** 0 警告、`qa:visual` **7/7 PASS (均 163.8 FPS · 0 报错 · 0px 溢出)**、大文件/临时目录告警 0 |
| **M11-W3** | **通用兵种建筑扩充 + 8 文明双特色建筑 × 双特色单位/旗舰**（前线军帐/帝国国库/重型棱堡 + 重盾剑士/重戟禁卫/轻翼骠骑；全 8 国升格双特色建筑 + 皇家重长弓/风琴火炮/维京长船/郑和宝船/新月帆船/拜占庭德罗蒙 4 大海上旗舰；20 件新 PBR 高模 → 180 GLB） | ✅ 已完成 (本轮合并) | **437/437 单测全绿 (55 文件)**、**180/180 GLB PASS**、**120 实体 · 91 科技 · 16 地图**、`data:lint --strict` **105/105 (100%)** 0 警告、`balance:lab --mode audit` **0 护甲泄露 · 24/24 达标**、`qa:visual` **9/9 PASS (均 206.7 FPS · 0 报错 · 0px 溢出)**、大文件/临时目录告警 0 |
| **M12-Turbo** | **模拟核/寻路/AI/批量压测极限提速 · 残局囤金与刷钱漏洞清零 · F6 托管与 3v3 救援修复 · 帝国时代式自定义遭遇战大厅**（增量角色位掩码/静态资源缓存/64² 动态空间网格/零 GC 停靠寻路/AI 视线栅格与共享编译 16 核批跑；根治新月相邻市场 127k 无限刷金漏洞与霜狼 30 前哨卡时代；修复主控 F6 托管与多方救援半径；支持交错/同侧/随机出生分布、2–8 席位独立文明/难度/队伍、1 号位 0 帧即托管、人口上限与外交锁定） | ✅ 已完成 (`fd585b3`) | **476/476 单测全绿 (62 文件)**、**长局提速 2.07×–2.10× / 128² 后期提速 3.5×–5.2×**、**1,000 局 RTS 批跑 22.75s (52,749 ticks/s)**、100% 确定性重放通过、`data:lint --strict` **105/105 (100%)**、`qa:visual` **6/6 PASS (均 212.1 FPS · 0 报错 · 0px 溢出)**、大文件/临时目录告警 0 |
| **M13** | **M10B 立体战术与炮塔 · 动态四季冰河封冻 · 战后曲线/录像播放器/IndexedDB 存读档/多国观战条 · 8 文明千局平衡 · 渲染与模拟再提速 · 快慢分层测试**（箭塔/城堡三选一沸油/扭力弩/加农 3D 炮塔、野战拒马桩反骑、高地 `+1` 射程/浅滩惩罚/O(1) 密林伏击/阵型取舍；春夏秋冬 GPU 粒子与霜冬窄河冰封通行/安全解冻；起始时代/资源/探索/停战期规则；战后 SVG 时间轴与战损表、真 IndexedDB 存读档与确定性录像播放器、多国观战条；8 文明 56 局领先率由 `21.4%–85.7%` 收敛至 `35.7%–64.3%`；模拟核 CPU 再降 7.3% + 渲染 224.0 FPS + 秒级 `test:fast`） | ✅ 已完成 (`e09c985`) | **506/506 单测全绿 (68 文件)**、`data:lint --strict` **106/106 (100%)**、`balance:lab --mode audit` **0 护甲泄露 · 24/24 达标**、`qa:visual` **6/6 PASS (均 224.0 FPS · 0 报错 · 0px 溢出)**、大文件/临时目录告警 0 |
| **M13.5** | **实时全文明综合强度榜 · M13 边界精修 · 沉浸音频与 3D 集结线 · RTS 操控最后一公里**（右下实时全文明加权综合强度榜 `F4`【经济/军事/科技/疆域四维加权 + 团战总分条】；停战 16 格禁建防偷家、高时代开局补齐村民/建筑/前代科技、霜冬冰封舰船安全撤出或锁冰；四季/停战战号/炮塔/伏击音效 + 3D 集结点语义连线；真实基础攻+特攻显示 + 高地/隐蔽/涉水/拒马/阵型/季节战术 Buff 芯片；左侧全局生产队列条、拒马拖拽拉线、`,` 闲置军事 / `Shift+1..9` / `P` / `Ctrl+S` / `F1` 速查、5 分钟自动存档与托管上帝观战） | ✅ 已完成 (`c64bae0`) | **512/512 单测全绿**（`test:fast` 358/358 + `ai-m13-adaptation` 8/8）、确定性重放通过、`qa:visual` **6/6 PASS (均 227.3 FPS · 0 报错 · 0px 溢出)**、大文件/临时目录告警 0 |
| **M14** | **史诗战场打击感与石墙登兵 · 右键拖拽展阵 · 盟友 AI 信号协同 · 确定性帧同步多人联机 · 前端拆包与 Draw Call 减半**（右键拖拽 `≥1.5` 格 3D 展阵展开并自动朝前/长矛拒马；石墙城垛可驻 2 名步弓手享 `+1` 射程/`+1` 高程/`+3` 掩体穿防并实机站上墙头、破墙安全跌落与碎石；Instanced 32 槽弹坑/减动效微震屏/5 类战况浮字；四向 `Alt+F` 盟友信标与 AI 协攻/回防/200 进贡/中文回信；零依赖 Node 22 原生 WebSocket 帧同步房间服 `pnpm mp:server`【2–8 席、3-tick 帧步、防冒充、状态哈希校验、断线 AI 无缝接管】与双 Chrome 实机联机大厅；Vite 分包主入口 **1.5 MB → 266.3 kB** 清零 500 kB 警告，主战场 Draw Call **403.3 → 192.2 (-52.3%)**） | ✅ 已完成 (`7852dd1`) | **`test:fast` 389/389 全绿 (59 文件)**、`data:lint --strict` **106/106 (100%)** 0 警告、`sim:arena` **100% 确定性重放通过**、双 Chrome 实机帧同步哈希完全一致、`qa:visual` **7/7 PASS（常规 6 场均 219.7 FPS · 主战 192.2 draws · 0 报错 · 0px 溢出）**、大文件/临时目录告警 0 |
| **M14.5** | **全军单位动作脱胎换骨 · 猛兽全骨骼解封 · 联机席位与盟友悬停修复 · 战场视听与联机聊天全线精修**（前端 `LivingMotion` 解耦攻击冷却告别慢放/物理步幅贴地/头先转垫步转身/受击 `flinch` 后仰/攻城 `fire`/冲锋压低与拒马姿态；Blender 5.3.0 全军 **29/29** 单位无损重注【骑士攻击 `6→21` 骨/965 帧、步兵村民 `5→11` 骨、弓手 `7→14` 骨、僧侣 `35→675` 帧，48Hz 实测脚底误差 `<0.04mm`、弓弦 `<0.005mm`】；灰狼/棕熊/雄狮/野猪 13 骨扑咬/19 骨倒地/冰河通行全解封；清零 `world-renderer`/建筑/存档非 0 号位硬编码；修复 2v2/3v3 盟友红字误标并补石墙登兵/修理/商路悬停提示；铁箭头白羽弓箭与独立标枪、阵亡按原时长倒地并战场停留 1.6s、战舰转向横倾与齐射后坐、活跃兵营旗帜加宽 16%；AI 自动登石墙城垛与危墙撤离；弓弩标枪放弦/猛兽咆哮/倒地沉响/经典嘲讽音效与双色钢刃火花/重骑扬尘；联机大厅地图预览与 `Enter` 快捷聊天/嘲讽条） | ✅ 已完成 (`5c4ca28`) | **`test:fast` 435/435 全绿 (63 文件 · 9.57s)**、**180/180 GLB PASS**、`data:lint --strict` **106/106 (100%)** 0 警告、`sim:arena` **100% 确定性重放通过**、`qa:visual` **7/7 PASS（常规 6 场均 220.7 FPS · 主战 230.0 FPS / 190.3 draws · 0 报错 · 0px 溢出）**、大文件/临时目录告警 0 |
| **M14.6** | **史诗级视听大满贯 & M14.6.5 交互精修：Lyria 3.5 真交响 OST 11 首 + 四层空间环境声床 + 20+ 高光拟音 + 中/英/日 330 条古装正剧男女分轨语音 + 女村民 3D 高模 + 四标签真实设置与调音浮窗 + 朱漆鎏金过场幕布**（Google Flow Music `Lyria 3.5` 11 首交响原声与 `streamed-ost.ts` 激战滞回防抖；`AmbienceBed` 四层动态环境声床与 3D 8.45× 空间声像；Vertex AI `gemini-3.8-flash-tts` 7 位古装正剧沉稳声线生成 **330 条（每语 110 条）**男女严格分轨语音并按村民 ID 奇偶确定性绑定女村民 `villager_female.glb`；观战势力与强度榜二合一；顶栏音量升级活体四滑块调音浮窗 + 齿轮图标 + F10 四标签真实引擎设置面板 + 全局朱漆鎏金加载幕布） | ✅ 已完成 (`809f6d7`) | **`test:fast` 476/476 全绿**、**181/181 GLB PASS**、**11 首 Lyria OST + 330/330 三语分轨配音**、`data:lint --strict` **106/106 (100%)**、`qa:visual` **8/8 PASS · 0 报错 · 0px 溢出**、大文件/临时目录告警 0 |
| **M14.7** | **视觉/地形/生态/配乐四维升维：27 首 8 文明三部曲交响配乐 + 生态化 RMS 资源分布 + 反平铺岩层崖壁与自然融地 + 鎏金珐琅 UI 图标与排版精修**（Flow Music `Lyria 3.5` 为全部 8 文明各扩编至 3 首专属配乐【开篇/盛世/远征，共 **27 首 / 71.91 MB / -16 LUFS**】+ `StreamedOst` 清单自动发现多曲轮播与不打断当前曲的时代偏好；16 张地图统一生态栖息约束 `habitat.ts`【浆果零落岩/路/坡、树木零落裸岩/道路、矿脉沿岩带/山麓配不规则碎石过渡裙、开局公平与采集可达性 48/48 全通过】；地表连续旋转反平铺草皮、纹理高度错落过渡、三平面岩层崖壁、单次实例化树根落叶/浆果腐殖土/金矿矿屑/石矿碎砾贴合与建筑城墙底缘土渍着色；全面升级主界面/大厅/科技树/顶栏/命令栏字体层级与多色鎏金钢刃珐琅徽章图标） | ✅ 已完成 (`271550a`) | **`test:fast` 518/518 全绿 (70 文件 · 12.32s)**、**16 图×3 种子生态 48/48 零违规**、**27 首 Lyria 3.5 OST**、`data:lint --strict` **106/106 (100%)**、`sim:arena` **2/2 100% 确定性**、`qa:visual` **8/8 PASS（均 185.0 FPS · 常规 6 场 195.2 FPS · 主战 164 draws · 0 报错 · 0px 溢出）**、大文件/临时目录告警 0 |
| **M15-W1** | **次世代高精建模大跃升 + 八文明专属奇观/城堡大分化 + 世界级光色/材质/生态融合重构**（大幅放宽全档位多边形预算【步兵 `15k` / 骑兵 `26k` / 精锐 `36k` / 常规建筑 `45k` / 城堡 `80k` / 奇观 `130k`】并升级 `pbr_craft.py` 至 `1024px/2048px` 高清 PBR、深层腔体 AO 与曲率高光；解锁第 8 独立建筑风格 `ironforge_guild`；5 条 Codex 桌面线程按「制作级 2D 三视图先行 → Blender 5.3 精雕 + 1024/2048px PBR + 柔和蒙皮与动作 → 双图自检」一次铸造 **8 座文明专属 7×7 史诗奇观（68k–104k 面）+ 8 座文明专属 5×5 宏伟城堡（35k–51k 面）+ 12 大旗舰步骑（12k–34k 面）**；前端消除紫岩碎石与斑马岩壁、移除奇观误贴白方块与阵营色 `flatShading`/荧光自发光、注入织布微法线、高对比度影棚云带 HDR 天空 IBL、全模型世界空间微风化与粗糙度反差着色器、统一写实橄榄绿大地色域、平坦地表纯视觉柔和微起伏、生态簇群岩灌林缘与双层贴地接触软影 AO） | ✅ 已完成 (`4d7f72b`) | **195/195 GLB PASS**、**518/518 单测全绿 (70 文件 · 11.30s)**、`data:lint --strict` **106/106 (100%)**、`pnpm build` 9/9 通过、`qa:visual` **全绿 · 0 报错 · 0px 溢出**、大文件/临时目录告警 0 |
| **M15-PBR / W1.5** | **真实写实 PBR 材质库 + WebP 轻量化 + 1:7 成年英雄比例 + 近战贴身修复 + AAA 启动页与软影/动态云雾升级**（22 张 1024×1024 真写实无缝 PBR 材质球与法线/粗糙度自动推导，GLB 内嵌贴图切 WebP 体积减半 `40%–55%`，M15-W1 全部 28 件旗舰模型重烘接通真 PBR 彻底去塑料感；全步兵修正至 `1:6.8–1:7.4` 成年英雄比例并采用闭面盔/兜帽/柔和脸面告别大头娃娃；近战攻击距离紧贴目标表面彻底根治“隔空打空气”；手绘油画级黄金时刻全景 `#boot-splash` 启动页与全局加载幕布；升级 `PCFSoftShadowMap` 3072px 暖阳冷影软阴影 + SSAO 强化 + 三层域扭曲缓慢流动体积云战争迷雾与 140ms 柔和开雾 + 修复 `meadow-grass` 绿丝拉扯缺陷） | ✅ 已完成 (本轮合并) | **195/195 GLB PASS**、**520+ 单测全绿**、`data:lint --strict` **106/106 (100%)**、`sim:arena` **2/2 100% 确定性** |
| **M15-W2** | **全主力建筑/步骑/攻城 29 件真 PBR + WebP + 1:7 精雕大替换 + 羊群/舰船防穿模与低配机帧率治理**（西欧四时代主城 4 栋 + 民居/兵营/石墙/石门/哨塔 7 栋 + 步兵二梯队 7 员 + 骑兵/骆驼二梯队 5 员 + 全 6 种攻城器械 2D 三视图先行高精重制；拆薄 `gen_m15_highcraft_infantry_w2.py` 至 502 行清零大文件告警；羊群同心环槽与确定性防穿模分离 + 舰船靠岸/海面船距解耦；`PerfGovernor` 低配机自适应画质治理 + 修复 1.5× DPR 过采样使 `siege_battle` 由 15.8 FPS 升至 150–212 FPS） | ✅ 已完成 (本轮合并) | **195/195 GLB PASS**、**大文件告警 0**、羊群防穿模单测全绿、`sim:arena` **100% 确定性** |
| **M16** | **UI 视觉质感与前端交互全面重塑**（手绘玄曜水门全景秒开首页；底栏左下联排一体化消除 134px 割裂 + 醒目语义状态条 + 根治指令卡右偏/锁卡占 `Q`/每 tick 重建 DOM 吞点击 + 战术「行动指令/部队阵形」分组与极简高轮廓 6 图标 + 队列点消 `cancel_train` 与多选分队筛选/分色血条；右上角遇袭警报与战报独立分轨零重叠 + 国力榜收敛 + 顶栏 0 采集降噪与 1024×768 清晰可读 + Tooltip 缩放修正与输入零回流；遭遇战大厅表单质感追平立绘且彻底消除右栏腰斩；文明科技树双列压缩消灭 4 行空洞 + 筛选胶囊/即时搜索/结构化检视栏；修复设置滑块 `--val` 冻结 50% Bug；清零 3 组重复补丁 CSS） | ✅ 已完成 (本轮合并) | `qa:visual` **7/7 PASS（150–236 FPS · 0 报错 · 0px 溢出）**、`command-panel` **13/13 单测全绿** |
| **M16.5** | **验收与自动化工具链极速化（Turbo）**（`qa:visual` 热身页签复用 + CDP 动态窄屏缩放 + 双页并发提速；`assets:validate` 仅读 GLB 20B 头 + JSON Chunk 16 并发提速 **13.8× (297ms)** 与 `assets:build --jobs` 多核调度；`squad:status` 跳过重资产目录 32 并发提速 **13.4× (0.29s)** + `--json`；统一并发门禁中枢 `verify:smart` / `verify` / `verify:full` / `accept` + `fast-vitest` 多线程与 `client` 编译去重，`pnpm verify` 7 门禁由 ~120s 压至 **17.7s**） | ✅ 已完成 (`03cc868`) | **`pnpm verify` 7/7 PASS (17.7s)**、`squad:status` **0.12s**、`assets:validate` **0.35s**、`data:lint` **0.39s**、**大文件告警 0 · 临时目录告警 0** |
| **M17** | **开箱即用联机系统全面重塑（启动内置 `/mp` 中继 · 房主权威主控 · 断线重连追帧 · 2 回合管线与 20Hz 平滑同步 · 单端口 `pnpm mp:host`）**（Vite 启动即自动拉起 `:8787` 中继并同源代理 `/mp`；房主独占规则/席位扩缩容/锁队/踢人/移交/局内暂停调速/强制 AI 接管；30s 断线宽限暂停 + 服务端确定性注入 AI 接管 + `sessionStorage` 刷新自动重连与快进追帧；2 回合输入流水线 + 自适应 RTT 步进 + Worker 20Hz 平滑分帧；`?room=` 一键邀请链接与失步录像导出） | ✅ 已完成 (本轮合并) | **联机单测 3 文件 `26/26` PASS**、`pnpm verify` **7/7 PASS (17.4s)**、`qa:visual` **8/8 零报错** |
| **M18** | **繁荣帝国与 1–2h 长局经济重塑 · 10 座跨时代建筑演进 · 鱼群重塑与全库 205 模型 100% 真 PBR + WebP 大一统**（4 村民开局/10 人口屋/矿林 2.2×–3× 扩容/采集 +45%/快训提速 30%/顺滑升代；新增 10 座城堡/帝王时代主力建筑 `195→205`；高精翻新 13 栋核心高频建筑 + 16 件旧单位与全 10 艘战舰；彻底重做近海/深海鱼群告别惨白静态圆环并升级有机双层水波着色器；全库批量完成真 PBR 材质增强与 WebP 轻量化；顺手修复步兵指令栏 `#vil-build-tabs` 误显裁切） | ✅ 已完成 (`e2edb7f`) | **`205/205` GLB 100% WebP（`0` 旧 PNG · 贴图 `-95.4 MB / -37.6%`）**、`balance:lab` **0 护甲泄露**、`qa:visual` **8/8 PASS (156–236 FPS)**、大文件/临时目录告警 **0** |
| **M18-W2** | **全库剩余 59 件旧建筑/地标/城防/猛兽 100% 高模几何精雕齐平（205/205 零低模死角）**（6 异域黑暗主城 `39k–48k` + 6 异域民居 `22k–29k` / 6 异域城堡主城 `51k–55k` + 6 时代地标 `34k–74k` / 8 文明第 1 专属地标 `38k–49k` + 4 M8B 建筑 `30k–36k` / 8 文明第 2 专属建筑与 3 M11-W3 建筑 `28k–37k` / 港口 `42k`·海防 `37k`·商驿 `40k–41k`·木墙木门哨站拒马 + 4 大猛兽 `8k–10.2k` 保 13 骨 4 动作；全员 2D 三视图先行 + 真 PBR + WebP） | ✅ 已完成 (`ae66464`) | **全库 `205/205` 100% WebP（`0` PNG · `0` 低模建筑死角）**、`pnpm verify` **7/7 PASS (13.27s)**、`qa:visual` **9/9 PASS (154–238 FPS · 0 报错)**、大文件/临时目录告警 **0** |
| **M19** | **高模时代稳帧降顿挫第一阶段 + RTS 操控闭环 + 存读档完善 + 旁白降噪**（205 模型内嵌贴图 VRAM 指纹去重 + 原型包围盒 `cachedBounds` 缓存 + 分帧 GPU 预热；阴影视锥扩边与拖屏节流 + 零 RT 销毁重建稳帧器；全生产建筑直观「设置集结点」按钮与采集/助建/修理/贸易/登船登墙/进攻智能集结 + 多色 3D 集结旗线；按住鼠标右键平滑拖视角 + 15+ 暗金高辨识 SVG 动态预览光标 + 拾取零 GC 零重排；存读档自定义命名/覆盖/改名/分类筛选、`F5`/`F8`/`Ctrl+L`、长局恢复进度条、相机编队还原与首页一键续玩；常规旁白 22s 全局冷静期与默认 62% 音量降噪；Vitest 跳过内置联机中继消除 10s 退出挂起） | ✅ 已完成 (`6f9f0cc`) | **M19 专项单测 7 文件 `114/114` PASS (6.15s)**、`pnpm verify` **7/7 PASS (17.23s)**、`qa:visual` **8/8 PASS (0 报错 · 0px 溢出)**、`world-renderer` 735 行 / `session-controller` 736 行 · **大文件告警 0** |
| **M20** | **性能终极大优化 + 全库 214 模型 Draco 几何压缩瘦身 + 新经济 AI 平衡 + 微操/施工美化/轻引导 + 3 文化军事建筑 + Windows 桌面一键封装**（时间预算空闲贴图预热 + 高模建筑 12–60 面阴影代理降面 85%–95% + 分时代流式懒加载 + 混战骨骼分级降频；全库 214 GLB 100% Draco 几何压缩 `801MB → 252MB (-68.5%)`、几何部分 `623MB → 96.6MB (-84.5%)`；M18 新经济多 TC/多营并发爆兵 AI 压测优化与 `docs/GDD.md` 同步；新增东亚/沙漠/北欧草原 9 座高模常规军事建筑 `205 → 214`；指令栏补齐战斗姿态与巡逻按钮、根治施工白块感、新建 5 步可折叠帝国幕僚轻引导、以及自带 Node 运行时的独立 Windows 桌面打包与开黑启动器 `pnpm desktop:run` / `pnpm desktop:package`） | ✅ 已完成 (`d2d8002`) | **`214/214` 100% WebP + 100% Draco (`252.13 MB`)**、`qa:visual` **9/9 PASS（`main 164` / `age_evolution 135` / `siege_battle 162` / `civ_parade 188` / `narrow 234 FPS`，较上版暴涨 `2.5×–3.9×`）**、`balance:lab` **0 护甲泄露**、`pnpm verify` **7/7 PASS (16.75s)**、大文件/临时目录告警 **0** |
| **M21** | **五大系统级体验革命：大后期稳帧防断崖 · 下一代智能 AI/宗师托管平权/盟友深度协同 · 真深河与跨河桥梁寻路/3D 重制 · 村民负重交付科技链与建造时长科学重标 · 八文明深度非对称与 4 新战术兵种/16 互斥与专属科技**（Worker 快照合并与死亡零 Shader 编译/阴影代理扩容/建筑网格缓存/HUD 零强制回流根治大后期个位数顿挫；重构 AI 宏观节奏/战损评估/围攻判断并彻底修复地标耗时、封建爆兵与托管自动续耕使宗师托管 4/4 碾压敌方标准；盟友 H-hour 联军总攻、精准补缺进贡、主动回防抢修与外交指令 UI；权威 `MapDocument.bridges` 深河阻断 + HPA* 过桥优先寻路 + 拱桥高程贴合 + 石拱/重木/东方红栏三型桥梁 2D 三视图高精重制；村民负重 `10→15→25→33` 升级链（独轮车/双轮重车/粮篓/木橇/矿车）+ 轮滑脚手架 + 营地完工自动交仓 + `(N+2)/3` 多人协作递减曲线 + 全建筑/地标建造时长重标至经典帝国 0.55×–0.65× 节奏；新增塔盾卫士/战垒工兵/赭衣掌旗医官/火铳龙骑 4 战术兵种 2D 三视图高模 + 16 项互斥/文明专属科技与全库 `111/111` 独立 SVG 图标） | ✅ 已完成 (本轮合并) | **`218/218` 100% WebP + 100% Draco (`260.0 MB`)**、**125 实体 · 111 科技 · 8 文明**、`data:lint` **110/110 (100%) 0 警告**、`balance:lab` **0 护甲泄露**、宗师托管 vs 敌方标准 **4/4 全胜/4.4×压制且重放哈希 100% 一致**、`qa:visual` **9/9 PASS（均 205.4 FPS · 0 报错 · 0px 溢出）**、`pnpm verify` **7/7 PASS (19.24s)**、临时目录告警 **0**（3 临界文件 801–817 行列入技术债跟踪） |
| **M22** | **4v4 极限大军团模拟核 2×–3× 提速 · M21 兵种/黑暗发育校准与 AI 全量采纳 · 全 16 图桥梁几何精修与 `epic_late_war` 400 人压测沙盒 · 1% Low 稳帧与 3 大文件微拆 · 战场烟火/石墙角墩/实机热修**（野生动物确定性低频调度与 `SpatialHashGrid.queryRadiusInto` 零分配热路径/ORCA 静止快路径；校准 `pavise_warden` 与 `carbine_dragoon` 失衡、修平拜占庭蓄水池/苍穹汗国黑暗发育鸿沟并驱动 AI 采纳医官/火铳龙骑与负重科技；收束莱茵/英灵雪湾/樱林桥梁跨度清零旱桥穿陆并新增 384 单位 `epic_late_war` 大桥会战沙盒；`qa:visual` 升级 `1% Low FPS` / `P99 ms` 遥测、视锥骨骼降频与锁定 `renderScale: 1`；全图合批石墙垛口/木墙堡柱角墩 `wall-bastions.ts`、桥头引道/入水波痕、城镇地景融地与战火余烬；同步实机验收修复城墙/城门/桥梁阻挡碰撞、UI 面板布局与拆除反馈） | ✅ 已完成 (本轮合并) | **`pnpm verify` 7/7 PASS (21.41s)**、`qa:visual --extra-scenarios epic_late_war` **7/7 PASS（均 194.7 FPS · `main` 234 / `epic_late_war` 38.9 FPS & 1% Low 20.0 FPS · 0 报错 · 0px 溢出）**、`balance:lab --mode audit` **0 护甲泄露**、`sim:arena` **2/2 100% 确定性通过**、`squad:status` **大文件告警 0（`asset-manager` 667 / `session-controller` 705 / `world-renderer` 684 行）· 临时目录告警 0** |
| **M23** | **全架构抗算力爆炸性能优化 · 开局全预热与静影/LOD/VFX 渲染大减负 · 50 项全功能建筑科技深化与 100% 数据驱动 AI**（模拟核与寻路空间桶/零分配热路径/O(1) 视野反隐/炮塔空间哈希与按需重算消除 8 人 224² 算力爆炸；8 国 AI `AISpatialIndex`/视野与搬运场缓存及零硬编码发现全建筑科技并守护双线暴民节奏；56 座非城墙功能建筑补齐 50 项声明式科技 + 独立 SVG 图标 + 科技树地标分支；开局加载帘背后模型/纹理/Shader 全预热 + 静态方向光阴影缓存与代理扩覆盖 + 远距 LOD/冻结骨骼与 Worker 增量快照瘦身；SelectiveBloom/SSAO/河面反射/草海减面分块/粒子/贴花/小地图/城墙堡墩 GPU 减负，全程保持 `renderScale: 1`） | ✅ 已完成 (本轮提交) | **`pnpm verify` 7/7 PASS (26.55s)**、`qa:visual --extra-scenarios epic_late_war` **7/7 PASS（均 202.0 FPS · `epic_late_war` 38.9 → 50.8 FPS / 1% Low 18.5 FPS / P99 41.6 → 29.3 ms / draws 1,366.8 → 655.6 [-52.0%] · `techtree` 1% Low 31.4 → 176.5 FPS · 0 报错 · 0px 溢出）**、**224² 8 人 640 单位模拟 4.03 ms/tick**、**161 科技（含 50 项建筑科技）**、`balance:lab --mode audit` **0 护甲泄露**、`sim:arena` **2/2 100% 确定性通过**、`squad:status` **大文件告警 0 · 临时目录告警 0** |

---

## 2. 当前活跃工单（`docs/tasks/`）

> ✅ 当前全部里程碑工单（`TASK-001`–`TASK-207`）均已验收归档，工作区零遗留活跃工单。

### 资产库总览（✅ 全库 **218/218 GLB (100% WebP · 100% Draco · 260.0 MB)** + **22 套 1024px 写实 PBR 材质球** + **6 张 1024px 地表** + **218 图标** + **27 首 Lyria 3.5 原声 OST** + **330 条三语真语音** 100% 校验通过）
- **7 档分级多边形预算金字塔（`ASSET_TRI_BUDGETS` · M15）**：`resource (2.8k/4.5k)` · `infantry (9k/15k)` · `cavalry_siege (16k/26k)` · `hero_elite (22k/36k)` · `building_standard (26k/45k)` · `building_landmark (48k/80k)` · `building_monument (80k/130k)`；
- **全库覆盖**：基础核心与 8 文明建筑/单位（101）+ 轻量自然/民居多形态变体（11）+ M10 地标/富矿/驿站/拒马/3 炮塔（13）+ 8 栋跨时代城堡期建筑高模（8）+ 5 件地图叙事地标道具（5）+ M11-W1 猛兽/鱼群/码头/海防炮台/6 战舰（14）+ M11-W2 翠竹林/绯樱树与 6 件文化地标道具（8）+ M11-W3 扩编通用建筑兵种/8 国第 2 专属建筑/4 大海上旗舰/长弓与风琴炮（20）+ M14.6 女村民（1）+ M15-W1 七座异域文明专属 5×5 城堡与七座异域文明专属 7×7 奇观（14）+ M18 十座全新城堡/帝王时代演化建筑（10）+ M20 东亚/沙漠/北欧草原九座文化军事建筑（9）+ M21 四大新战术兵种【塔盾卫士/战垒工兵/赭衣掌旗医官/火铳龙骑】（4，另含三型高精桥梁原地重制）= **218/218 GLB**。

---

## 3. 技术债与反“屎山”追踪清单

| 优先级 | 目标文件 / 问题 | 现状指标 | 状态 / 计划 |
| :---: | :--- | :---: | :--- |
| **P0** | `packages/data/src/packs/base/entities.ts` | ~~1,811 行~~ → 已拆为 7 个领域模块 | ✅ M3.5 清零 (`d48f268`) |
| **P0** | `packages/client/src/main.ts` | ~~1,679 行~~ → 已拆为 9 个 `app/` 控制器 | ✅ M3.5 清零 (`b9657da`) |
| **P0** | `packages/sim/src/engine.ts` | ~~1,301 行~~ → 已拆为 `engine/` 7 个核心模块 | ✅ M3.5 清零 (`0e88af6`) |
| **P1** | `trebuchet` 3D 模型与图标缺口 | `data:lint --strict` **40/40 (100.0%)** | ✅ M3.5 清零 (`0e88af6`) |
| **P1** | 长枪兵/弓箭手基础数值失衡 | `balance:lab` 4/6 兵种矩阵 **0 失衡告警** | ✅ M3.5 清零 (`d48f268`) |
| **P2** | `tools/squad-status` 反屎山自动体检 | 自动扫描 `>800 行` 源码与临时目录残留 | ✅ M3.5 清零 (`d48f268`) |
| **P1** | `packages/client/src/render/world-renderer.ts` | ~~946 行~~ → ~~801 行~~ → **684 行**（M22 拆出辅助模块） | ✅ M22 清零（<710 行） |
| **P1** | `packages/client/src/assets/asset-manager.ts` & `app/session-controller.ts` | ~~817 / 802 行~~ → **667 / 705 行**（M22 拆出 `model-prototype.ts` / `session-assets.ts` / `snapshot-events.ts`） | ✅ M22 清零（大文件告警 0） |
| **P1** | `packages/assets-gen/blender/gen_m15_highcraft_infantry_w2.py` | ~~891 行~~ → 拆出 `m15_infantry_w2_gear.py` (395 行) 后主脚本 **502 行** | ✅ M16.5 清零（大文件告警 0） |
| **P2** | 临界大文件观察区（`750–800` 行） | `techs.ts` (784)、`gen_m8b_generic_pack.py` (783)、`gen_m15_highcraft_cavalry_w2.py` (753)、`terrain-builder.ts` (752) | 👀 禁止继续堆积新功能，后续改动优先拆出独立子模块 |
| **P2** | 未进入 M15-W1/W2 的残余旧建筑与地标 PBR 齐平 | 全库 **205/205 (100%)** 真 PBR+WebP 且所有建筑/地标/单位/战舰/猛兽 100% 达高模预算（0 低模死角） | ✅ M18-W2 彻底清零 |

---

## 4. 已归档工单总览（`docs/tasks/archive/`）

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
