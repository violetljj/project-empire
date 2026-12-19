# Zod 契约生成

先在仓库根目录执行 `pnpm install`。契约源在 `packages/contracts/src`，生成器读取这里的 Zod 3 定义、写出 Draft 7 JSON Schema，再生成 Rust serde 类型。

```powershell
pnpm contracts:gen
pnpm contracts:gen --check
node tools/job-lock/cli.mjs run --name contract-types --resource light -- pnpm exec tsc -p tools/contract-gen/tsconfig.json
node tools/job-lock/cli.mjs run --name contract-rt --resource compile -- pnpm exec tsx --tsconfig tools/contract-gen/tsconfig.json tools/contract-gen/src/roundtrip.ts
node tools/job-lock/cli.mjs run --name contract-test --resource compile -- cargo test -p empire-contracts --example contract-roundtrip --jobs 8
```

只想确认是否同步时直接跑 `pnpm contracts:gen --check`，不要先生成。它只读比较 [JSON Schema](./contracts.schema.json) 和 [Rust 绑定](../../crates/empire-contracts/src/generated/)。源文件摘要也参与比较，因此 Zod 的自定义校验函数发生变化时需要重新生成。生成代码从 `empire_contracts::generated` 导入。

改动定义后，检查生成差异和手写适配，随源文件一起提交。往返脚本内部调用 Cargo，因此上例在脚本外层排一次编译队列。另按[仓库验收规则](../../AGENTS.md#3-按改动选验证)验证实际改动的 crate。

- `type` 判别字段映射为 serde 内部标记枚举。可选字段以 `Option` 保留缺省语义，Zod 默认值在反序列化时补齐。
- 定点坐标使用 `i32`，tick 和 FNV-1a 哈希使用 `u32`，种子使用 `i64` 覆盖 JS 安全整数范围。Zod 的连续值仍映射为 `f64`，例如画面比例和联机时间戳。
- `RenderSnapshot.fogGrid` 读写 `JSON.stringify(Uint8Array)` 的数字键对象，在 Rust 中用 `Vec<u8>` 表示。任意内容参数由 `serde_json::Value` 承载。
- 长度、数值范围和跨字段校验由契约源定义。Rust serde 覆盖 JSON 形状与类型，接入方应在相应边界执行语义检查。

往返命令把浏览器真实录像、模拟快照与事件、基础内容包、资产清单和联机测试消息的原始 JSON 送入 Rust。逐字段比较以 TypeScript 经 Zod 解析后的 JSON 为准，这样补齐的默认值和跳过的既有未知字段与浏览器入口一致。
