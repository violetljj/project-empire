# TASK-171：M17 联机大厅房主主控 UI · 邀请链接与重连入口 · 局内聊天融合精修

> **负责线**：Codex 5  
> **所属里程碑**：M17（联网联机体验全面升级）  
> **前置契约**：`@empire/contracts`（`packages/contracts/src/multiplayer.ts`）已由主控锁定并编译完成。  
> **核心目标**：全面重塑多人联机大厅的房主主控体验与 M16 同级视觉质感：清晰区分房主与队员权限（锁定项一眼可读且防误操作）、补齐房主改席位/踢人/移交房主/队伍锁与同步策略控件、支持一键复制邀请链接与断线会话一键恢复，并让局内聊天条与 M16 新底栏和谐共存。

---

## 1. 严格文件写入边界（零重叠红线）

仅允许修改以下文件，**严禁触碰边界外任何文件**（特别是 `packages/contracts/`、`tools/mp-server/`、`packages/client/src/worker/`、`packages/client/src/net/`、`packages/client/src/app/`）：

- `packages/client/src/ui/multiplayer-lobby.ts`（注意精简模块化，严禁超过 `800` 行，建议 `≤ 560` 行）
- `packages/client/src/ui/multiplayer-lobby.css`
- `packages/client/src/ui/mp-chat-bar.ts`
- `packages/client/src/ui/mp-chat-bar.css`

### 跨模块接口约定（与 `TASK-170` 严格对齐）
- 保持 `RoomActions` 签名：`connect(address: string, request: EntryRequest)`（`EntryRequest` 扩展支持 `'create_room' | 'join_room' | 'reconnect_room'`）、`send(message: ClientNetMessage)`、`leave()`。
- 保留 `#mp-code-input` 与 `#mp-address` 两个输入框 ID，以便 `TASK-170` 在 URL 邀请链接直达时自动预填！
- 读取 `sessionStorage.getItem('empire.mp.session')`（JSON 格式 `{ address, roomCode, seatIndex, reconnectToken, playerName, savedAt }`）以渲染「恢复中断对局」入口。

---

## 2. 必须实现的五大核心能力

### 2.1 P0：房主主控权与队员只读锁态的直观可视化（`multiplayer-lobby.ts` + `.css`）
1. **房主身份标识与规则区权限分界**：
   - 在房间头部与规则区标题清晰标注当前权限身份：**房主**显示鎏金徽章「♛ 房主主控」，**队员**显示沉稳青灰徽章「成员视图 · 规则与队伍由房主控制」；
   - 规则区 `#mp-rules` 对房主默认清晰可用（且不再默认折叠得难以发现核心项），对非房主队员全部规则控件禁用并呈现优雅的只读信息态（不再显得像坏掉的灰框）。
2. **完整的房主房间治理控件（仅房主可见/可用）**：
   - **动态调整房间席位数（`2–8 席`）**：在房间顶部或席位标题旁增加仅房主可用的席位数量选择器（触发 `resize_room`）；
   - **新增 M17 规则开关**（纳入规则配置面板）：
     - `lockTeams`（`房主分配队伍`，默认开启）
     - `adaptiveSync`（`自适应延迟同步`，默认开启）
     - `reconnectGraceSec`（`断线等待宽限`：关闭 0s / 15s / 30s / 60s）
   - **席位级主控**：
     - 当 `room.config.lockTeams !== false` 时，**仅房主可修改任何席位的 `team`（包括其他真人席位！）**，非房主自己的 `team` 下拉框锁定只读并给出提示「由房主统一分配队伍」；
     - 当 `room.config.lockTeams === false` 时，队员可自由调整自己的 `team`；
     - 非房主队员始终可以修改**自己的 `civId`** 和点击「准备就绪 / 取消准备」；
     - 在其他真人席位右侧，仅对房主显示紧凑的操作按钮：**「设为房主」**（发 `transfer_host`）与 **「请出」**（发 `kick_seat`）。
3. **每席位实时延迟（`seat.rttMs`）与掉线徽标**：
   - 在真人席位副标题中显示实时 ping（如 `24 ms`，绿/琥珀/红三档语义色）以及断线状态，方便房主开局前一眼确认全员网络健康。

### 2.2 P0：一键复制邀请链接 + 同源智能默认服务器地址 + 断线重连入口
1. **智能默认服务器地址**：
   - 若 `localStorage` 未保存过自定义地址：当页面运行在非 `5173` 开发端口（即通过 `pnpm mp:host` 或公网反向代理访问）时，自动推导同源 WebSocket 地址 `${location.protocol === 'https:' ? 'wss:' : 'ws:'}//${location.host}`；开发态 `5173` 端口保持默认 `ws://127.0.0.1:8787`。
2. **房间码 + 一键复制邀请链接**：
   - 房间头部保留点击房间码复制 6 位码，并新增一颗醒目的**「复制邀请链接」**按钮：
     - 若房间服与当前网页同源，生成极简链接 `${location.origin}${location.pathname}?room=${roomCode}`；
     - 若房间服独立部署，生成 `${location.origin}${location.pathname}?room=${roomCode}&mp=${encodeURIComponent(address)}`；
     - 点击复制到剪贴板并给出清晰反馈「邀请链接已复制，朋友点开即可入房」。
3. **恢复中断对局卡片**：
   - 打开 `#mp-entry` 入口视图时，检查 `sessionStorage.getItem('empire.mp.session')`（30 分钟内有效）：若存在未清理的断线会话，在入口顶部展示醒目的鎏金提示卡：「检测到未结束的联机对局（房间 `XXXXXX` · `玩家名`）」+ **「立即重连」**（调用 `actions.connect(address, { type: 'reconnect_room', roomCode, reconnectToken })`）+ 「忽略」按钮（清除缓存）。

### 2.3 P1：大厅视觉质感对齐 M16 + 局内聊天条底栏和谐适配
1. **`multiplayer-lobby.css` 全面对齐 M16 设计语言**：
   - 采用沉稳暗漆平面 + 克制青铜细线 + 仅主操作（创建/开始/房主徽章）用鎏金强调；清晰的中文字号层级（标题 `14px`、控件 `12.5–13px`、次要状态 `11.5px`）；确保 `1280×800` 与 `1024×768` 下弹窗 **0px 溢出**、零元素截断。
2. **`mp-chat-bar.ts` / `mp-chat-bar.css` 适配 M16 新一体化底栏**：
   - 检查 `MpChatBar` 挂载在 `#orders-dock` 上的定位，确保与 M16 新的左下联排 `#selection-panel` + `#command-panel` **绝不重叠遮挡**（稳妥停泊在 `#orders-dock` 正上方左缘）；
   - 新增 `showSystem(text, tone?)` 轻方法支持在局内聊天流中以柔和暗金/提醒色展示断线/重连/暂停/移交房主系统消息。

---

## 3. 验收命令与汇报要求

```powershell
pnpm typecheck
pnpm --filter @empire/client build:vite
pnpm qa:visual --only home,main,narrow --fast
```
完成后简洁汇报修改文件、权限控制与 UI 细节变更，以及验证结果。
