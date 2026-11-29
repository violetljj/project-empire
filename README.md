<div align="center">

# 《代号：帝国 (Project Empire)》

**以文明发展为底色 · 以动态战争为核心 · 以多国博弈为灵魂的历史沙盘 3D RTS**

*A Deterministic 3D Historical Sandbox RTS — Civilization Building, Dynamic Warfare & Multi-Nation Geopolitics in the Browser.*

[![TypeScript](https://img.shields.io/badge/TypeScript-5.8%20Strict-3178C6?logo=typescript&logoColor=white)](./tsconfig.base.json)
[![Three.js](https://img.shields.io/badge/Renderer-Three.js%20WebGL2-000000?logo=three.js&logoColor=white)](./packages/client)
[![Deterministic Sim](https://img.shields.io/badge/Simulation-100%25%20Deterministic%20Integer-2F855A)](./packages/sim)
[![Blender 5.3](https://img.shields.io/badge/3D%20Pipeline-Blender%205.3%20%2B%20Draco-E87D0D?logo=blender&logoColor=white)](./packages/assets-gen)
[![Node](https://img.shields.io/badge/Node-%3E%3D22.0-339933?logo=node.js&logoColor=white)](./package.json)
[![pnpm](https://img.shields.io/badge/pnpm-11.3-F69220?logo=pnpm&logoColor=white)](./package.json)

<br />

<img src="./docs/media/hero-home.png" alt="代号：帝国 主界面" width="100%" />

</div>

---

## 项目简介

**《代号：帝国 (Project Empire)》** 是一款基于 **TypeScript + Web Worker + Three.js** 打造的高拓展性 2.5D/3D 俯视角历史即时战略（RTS）游戏。它在同一套 100% 确定性无头模拟核之上，同时支持两种共享规则的核心体验：

- **经典征服（Classic Conquest）**：对称开局、紧凑节奏，致敬经典《帝国时代》式的资源运营、兵种克制、时代地标抉择与微操较量。
- **帝国沙盘（Empire Sandbox）**：多国乱世混战、自由纵横外交、四季严冬冰封渡河、三层指挥战役军令、AI 长期战略意图、观战随时「御驾亲征 / 退居观战」与全自动「帝国编年史」。

| 规模与工程指标 | 现状 |
| :--- | :--- |
| **非对称历史文明** | **8 大文明**（独立建筑风格、专属兵种/地标、独特经济与外交性格） |
| **随机战场模板** | **16 张地图**（经典战场 / 极端地形 / 文明风貌，含高低坡、浅滩、冰封渡口、商道驿站、圣地与富矿） |
| **3D 资产与视听** | **229 套 Blender 5.3 制作 `.glb` 模型与 2D 图标**（Draco 压缩 + 时代外观演进）、**27 首定制配乐**、多语种语音 |
| **策略内容深度** | **161 项声明式科技**、4 时代分支地标、3 项双刃剑帝国敕令、4 项经济国策、4 项帝国信条 |
| **核心性能与质量** | **240 FPS** 实机流畅渲染、零运行时着色器卡顿（`--strict-shaders 0/0/0/0`）、**1156+ 自动化测试**全绿 |

---

## 实机画廊

<table>
  <tr>
    <td width="50%">
      <img src="./docs/media/battle-twin-bridges.png" alt="帝王双桥大规模会战" />
      <p align="center"><sub><b>帝王时代双桥决战</b> · 冲锋、炮火、城防与大规模兵团交锋</sub></p>
    </td>
    <td width="50%">
      <img src="./docs/media/lobby-dual-mode.png" alt="经典征服与帝国沙盘双模式大厅" />
      <p align="center"><sub><b>经典征服 / 帝国沙盘双模式大厅</b> · 八大文明与实时地图预览</sub></p>
    </td>
  </tr>
  <tr>
    <td colspan="2">
      <img src="./docs/media/settlement-opening.png" alt="开局建设、战役军令与史册交互" />
      <p align="center"><sub><b>开局建设与战场交互</b> · 战役军令、帝国史册、国策/外交与退居观战一键切换</sub></p>
    </td>
  </tr>
</table>

---

## 核心玩法亮点

### 1. 三层指挥体系 & AI 长期战略意图
- **自由切换指挥层级**：你既可以做**君主**（定国策、签外交、颁敕令），也可以做**将军**（在地图或小地图划出战区下达「夺取驻守 / 袭扰经济 / 牵制佯攻 / 固守防区」四类战役军令，设定避开城堡与战损撤退线，一键联动军团副官执行），更能随时作为**战术指挥官**接管部队拉扯、包抄与集火。
- **AI 长期战略意图（1 个底层撑 4 个体验）**：AI 拥有可持续 **90–180 秒** 的显式战略意图（目标 + 判断依据 + 止损备选方案），严格遵守战争迷雾诚实，同时服务于 AI 自主战役、观战栏实时解说（点击可跳镜）、己方副官一句话汇报与战后编年史。
- **战场预备队与立体交锋**：无花哨士气条，依托高地、冲锋、拒马、城墙登城、正面缠斗侧背夹击加成、残血脱离保护与高难度 AI **25–30% 机动预备队**，让部署与时机胜过无脑平推。

### 2. 活的动态世界与多国纵横外交
- **四季轮转 × 严冬破冰奇袭**：春夏秋冬动态更替；严冬河流浅滩封冻，天然防线失效，AI 会主动抓住冰封窗口派遣骑兵踏冰奇袭敌岸经济点并在融冰前收兵。
- **6 性格动态外交图谱**：8 大文明配置独立外交性格（雄心扩张 / 秩序守护 / 见风使舵 / 商道务实 / 睚眦必报 / 均势纵横）。多国混战中 AI 会组建反霸同盟、危局拉盟、响应玩家的真实进贡与结盟示好；外交面板与观战栏实时呈现列国合纵连横关系。
- **强取舍的双刃剑治国**：帝国敕令、经济国策与帝国信条全部自带真实代价（而非“冷却到了就点”的纯增益），每一步选择都是国家发展路线的取舍。

### 3. 把历史与情感刻进地图
- **古典战场地名**：重大血战、城塞陷落、商道劫掠与冬战渡口会自动在地图与已探索小地图上刻下古典中文地名（如「赤原古战场」「冰河渡口」），严格位于 `stateHash` 之外、零性能损耗。
- **功勋军团档案 & 帝国首堡铭刻**：达到老兵 2 阶或屡立战功的部队自动授勋名号，各势力首座城堡铭刻「帝国首堡」，记录参战数、斩敌数与战绩卷轴；选中详情卡直接可见，阵亡或陷落时自动载入挽歌史册。
- **局内「帝国史册」& 终局「帝国编年史」**：对局中随时翻阅大事记与英灵名录，点击任意带坐标纪事一键跳镜定位。

### 4. 沙盘导演模式与多人锁步联机
- **一键剧本开局**：内置「六国乱世」「乱世中局（无头快进 4 分钟直达中期交锋）」「诸侯演武（纯观战）」「乱世求存」及对称 1v1 / 2v2 预设。
- **观战 ↔ 御驾亲征 ↔ 退居观战**：观战任意对局时可一键「御驾亲征」接管任意存活 AI 国家，也可随时「退居观战」将国家交还 AI 托管。
- **锁步联机与确定性录像**：内置轻量 WebSocket 锁步联机服、自动滚动存档与可跳帧录像回放系统。

---

## 八大非对称历史文明

| 文明 | English Name | 核心特色 |
| :--- | :--- | :--- |
| **圣盾王国** | Kingdom of Aegis | 骑士修会堂向周边农田征收什一税产金，烽火一燃，铁骑出城。 |
| **苍穹汗国** | Khanate of the Steppe | 大汗敖包育羊，弓骑疾驰；摧毁敌方建筑掠得粮金，并为附近骑兵补给疗伤。 |
| **玄曜皇朝** | Xuanyao Dynasty | 六村起家，司天观星台汇聚宫城百业收税，连弩齐发横扫战场。 |
| **新月商邦** | Crescent Sultanate | 绿洲大巴扎接通商路，商队收益 +40% 且返程额外带回 28 食物，市场基础税仅 5%，快驼护航。 |
| **霜狼公国** | Jarldom of Frostwolf | 英灵长厅激发战歌狂潮，步兵可直接构筑前线兵营与哨塔，以战养战。 |
| **紫宸拜占庭** | Aurelian Empire | 城堡时代低价扩建蓄水网络，水池覆盖内训练反制兵获返还，城防脱战后加速自修。 |
| **曦阳神国** | Dominion of Solaris | 无骑兵却有神速鹰羽斥候与猎豹武士，太阳神金字塔源源生发帝国威望。 |
| **赤铁工坊邦** | Ironforge Guild | 蒸汽鼓风高炉联锁矿场与兵工，城堡时代即可部署火绳枪与爆破奇兵。 |

---

## 快速开始

### 环境要求
- **Node.js** `>= 22.0.0`
- **pnpm** `>= 10.0.0`（推荐 `pnpm@11.3.0`）

### 安装与启动

```bash
# 1. 克隆仓库
git clone https://github.com/violetljj/project-empire.git
cd project-empire

# 2. 安装依赖
pnpm install

# 3. 启动本地开发服（默认 http://127.0.0.1:5173/）
pnpm dev
```

### 多人联机与桌面端启动

```bash
# 启动锁步联机服务器
pnpm mp:server

# 先构建前端，再一键托管静态页 + 联机服
pnpm build
pnpm mp:host

# 桌面端窗口模式运行
pnpm desktop:run
```

### 常用局内快捷键
- **`F6`**：开启 / 关闭 AI 副官托管（支持全权 / 只托内政 / 只托军团）
- **`F4`**：展开 / 收起国力榜或观战总览
- **`F9`**：呼出神模式沙盒调试台（可秒切内置阅兵场、高低坡、帝王双桥决战等沙盒场景）
- **`Space`**：镜头回到城镇中心（录像模式下为播放 / 暂停）
- **`Ctrl + 1~9` / `1~9`**：编队与快速选队

---

## 架构与工程规范

仓库采用严格单向依赖（DAG）的 pnpm Monorepo 架构，模拟核与渲染层彻底解耦：

```text
@empire/contracts   零内部依赖 · 纯 TypeScript 类型 + Zod Schema 契约
        ▲
@empire/math        定点整数数学 (1 tile = 1000 milli-tiles) · SeededRng · 空间索引 · 确定性哈希
        ▲
@empire/data        声明式内容包 (ContentPack) · 文明/兵种/科技/国策/地图注册表编译
        ▲
@empire/sim         100% 无头确定性模拟核 · HPA*/流场/ORCA 寻路 · 四层智能 AI（零 DOM/WebGL 依赖）
        ▲
@empire/client      Vite + Three.js WebGL2 渲染 · Web Worker 宿主 · 战争迷雾 · HUD · 音效与配乐
```

### 六条工程红线
1. **100% 确定性模拟**：`packages/math` 与 `packages/sim` 严禁 `Math.random()` / `Date.now()`，全部采用 32 位定点数与 `SeededRng`，相同种子与指令逐 tick `stateHash` 完全一致。
2. **零硬编码内容分支**：严禁在 `packages/sim` 写 `if (civId === ...)`，文明差异与科技均通过声明式 `StatModifier`、`EffectHook` 与 `ArmorClasses` 驱动。
3. **契约先行**：所有跨包通信与录像结构均先在 `@empire/contracts` 定义并经 Zod 校验。
4. **战争迷雾诚实**：所有 AI 与渲染快照严格只读取经战争迷雾过滤后的 `PlayerView`，绝不作弊窥视未探索区域。
5. **资产优雅降级**：3D `.glb` 与贴图通过 `manifest.json` 解析，缺失时自动降级占位而不阻塞运行。
6. **TypeScript 严格模式**：全仓启用 `strict: true` 与 `noUncheckedIndexedAccess: true`。

### 常用开发与验收命令

| 命令 | 用途 |
| :--- | :--- |
| `pnpm verify:fast` | 秒级类型检查 + 核心冒烟快测（日常改码必跑） |
| `pnpm verify` | 全量门禁：`typecheck` / `test:fast` / `sim:arena` / `assets:validate` / `data:lint` / `squad:status` / `build:vite` |
| `pnpm qa:visual` | 自动化 Chrome 实机巡检（`1280×800` + `1024×768`，0 报错 / 0 溢出断言 + 帧率采样） |
| `pnpm sim:arena --matches 2 --ticks 600` | 无头多局确定性仿真与重放哈希一致性校验 |
| `pnpm balance:lab --mode matchups --budget 1000` | 等造价兵种对撞克制热力表与文明发育曲线分析 |
| `pnpm assets:build` / `pnpm assets:validate` | Blender 5.3 资产构建管线与 `.glb` 合同校验 |

---

## 文档索引

- 工程宪法与协作规范：[AGENTS.md](./AGENTS.md)
- 玩法与数值总设：[docs/GDD.md](./docs/GDD.md)
- 技术架构与拓展规范：[docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)
- 极速开发与调试工具手册：[docs/DEV_TOOLKIT.md](./docs/DEV_TOOLKIT.md)
- 美术与 Blender 5.3 资产管线：[docs/ASSET_PIPELINE.md](./docs/ASSET_PIPELINE.md)
- 项目总控看板与里程碑：[docs/PROJECT_BOARD.md](./docs/PROJECT_BOARD.md)
