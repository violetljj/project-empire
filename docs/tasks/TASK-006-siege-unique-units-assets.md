# TASK-006：攻城器械 + 中后期兵种 + 四文明专属精锐兵种 + 奇观 3D 资产包

- **指派方向**：Codex（3D 建模与美术总监 — 紧随 `TASK-005` 之后派发）
- **目标环境**：本机 **Blender 5.3.0**
- **文件写权限边界**：仅修改 `packages/assets-gen/**` 与 `packages/client/public/assets/**`。

## 1. 清单（均带标准动画轨 `idle/walk/attack/death` + `MAT_TEAM_COLOR` + `128×128` 图标）
1. **攻城与支援单位**：
   * `battering_ram`（木顶铁头攻城冲车）
   * `mangonel`（轮式投石车，抛臂击发动画）
   * `trebuchet`（巨型配重投石机）
   * `monk`（圣袍手杖僧侣）
   * `skirmisher`（圆盾投矛手）
   * `cavalry_archer`（复合弓骑射手）
2. **四大文明城堡专属精锐兵种**：
   * `templar_paladin`（圣盾王国：披甲重马 + 十字纹章骑枪）
   * `steppe_mangudai`（苍穹汗国：毛皮战盔 + 草原战马反曲弓骑）
   * `repeater_crossbowman`（玄曜皇朝：重甲连弩兵与木匣连弩）
   * `imperial_camel`（新月商邦：披甲双峰/单峰战驼 + 弯刀）
3. **帝王时代奇观与大学**：
   * `university_west_europe_castle`（`3×3`）
   * `wonder_west_europe_imperial`（`4×4`，宏伟金顶大教堂奇观，面数 ≤ 6,500 tris）

## 2. 验收标准
`pnpm assets:build && pnpm assets:validate && pnpm typecheck` 全绿通过。
