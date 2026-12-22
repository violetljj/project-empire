'use strict';
// Offline, read-only. This compares installed bytes with the shipped manifest;
// it cannot establish the authenticity of the download or the right to publish.
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const base = path.resolve(__dirname, '..');
const digest = data => createHash('sha256').update(data).digest('hex');
const fingerprint = /^[0-9a-f]{64}$/;

function member(name) {
  if (/[:\\\u0000-\u001f]/.test(name) || !name || name.length > 400) throw Error('文件名不合法');
  let current = base;
  const parts = name.split('/');
  for (const part of parts) {
    if (!part || /[ .]$/.test(part)) throw Error('文件名不合法');
    current = path.join(current, part);
    if (fs.lstatSync(current).isSymbolicLink()) throw Error('不检查指向其他目录的链接');
  }
  if (!fs.lstatSync(current).isFile()) throw Error('不是普通文件');
  return current;
}

async function examine(name, row) {
  let file;
  try { file = member(name); } catch { return '缺少、链接或不可访问'; }
  try {
    if (fs.statSync(file).size !== row.bytes) return '大小不符';
    const hash = createHash('sha256');
    for await (const block of fs.createReadStream(file, { highWaterMark: 1024 * 1024 })) hash.update(block);
    if (hash.digest('hex') !== row.sha256) return '内容有变化';
  } catch { return '无法完整读取'; }
}

async function check() {
  const meta = JSON.parse(fs.readFileSync(member('support/version.json'), 'utf8'));
  const data = fs.readFileSync(member('support/inventory.json'));
  if (meta.schema !== 1 || digest(data) !== meta.payloadSha256) throw Error('清单指纹不符');
  const index = JSON.parse(data.toString('utf8'));
  if (index.schema !== 1 || !index.items || !fingerprint.test(meta.executableSha256)
      || index.items['empire-client.exe']?.sha256 !== meta.executableSha256) throw Error('版本不一致');
  const items = Object.entries(index.items);
  if (items.length !== meta.files || items.some(([, row]) =>
    !fingerprint.test(row.sha256) || !Number.isSafeInteger(row.bytes) || row.bytes <= 0)) throw Error('无效的文件记录');
  console.log('代号：帝国 · 检查安装　' + items.length + ' 个文件');
  console.log('只核对安装文件，不读取存档，不会连接网络。');
  let done = 0, count = 0;
  const queue = items.values();
  async function worker() {
    for (const [name, row] of queue) {
      const note = await examine(name, row);
      if (note && ++count <= 24) console.log(note + '：' + name.replace(/[\u0000-\u001f]/g, ''));
      if (++done % 500 === 0) console.log('已检查 ' + done + ' / ' + items.length);
    }
  }
  await Promise.all(Array.from({ length: 4 }, worker));
  if (count) {
    console.log('有 ' + count + ' 项异常。请把原版 ZIP 完整解压到新的目录，不要覆盖存档。');
    process.exitCode = 1;
  } else {
    console.log('核对完毕。' + done + ' 项大小及 SHA-256 均与随包清单一致。');
  }
}

check().catch(() => {
  console.error('安装清单不完整、无法读取或与版本不符。请重新解压完整的 ZIP。');
  process.exitCode = 2;
});
