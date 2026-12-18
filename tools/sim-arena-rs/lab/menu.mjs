// Double-click entry for the desktop project. CLI and launcher share the
// same queue, fixtures and single rolling report. No daemon or web server.
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { createInterface } from 'node:readline/promises';
import { fileURLToPath } from 'node:url';
import { desktopRegistry } from './cases.mjs';

const root = fileURLToPath(new URL('../../../', import.meta.url));
const report = join(root, 'tmp/sim-lab/latest.html');
const io = createInterface({input:process.stdin,output:process.stdout});
const ask = async prompt => (await io.question(prompt)).trim();

async function customPair() {
  const civs=JSON.parse(readFileSync(desktopRegistry(root),'utf8')).civilizations;
  console.log(civs.map((c,i)=>(i+1)+' '+c.displayName).join('   '));
  const get = async (prompt,fallback) => {
    const value = (await ask(prompt)) || fallback;
    if (!/^\d+$/.test(value) || !civs[+value-1]) throw Error('请选择列表中的文明编号');
    return civs[+value-1].id;
  };
  const first=await get('甲方编号 [1]：','1');
  const second=await get('乙方编号 [2]：','2');
  const seed=await ask('地图种子 [1207]：') || '1207';
  return ['duel','--civs',first+','+second,'--seed',seed,'--profile'];
}

async function select() {
  console.log('\n  演武台   /   代号：帝国\n');
  console.log('  1   快测开局     黑林、双河各换边，四局各打五分钟');
  console.log('  2   护市守渡     七种打法，逐局回放校验');
  console.log('  3   双图长局     圣盾 vs 苍穹，四局换边，统计各阶段耗时');
  console.log('  4   自选对手     指定两个文明和种子，双图换边');
  console.log('  5   跳进实机     进入护送局 2:35，暂停观察，按 P 继续');
  console.log('  6   上份战报     不重新模拟');
  console.log('  0   退出\n');
  switch(await ask('选择 [1]：')) {
    case '0': return null;
    case '': case '1': return ['quick','--check'];
    case '2': return ['ford','--verify','--check'];
    case '3': return ['duel','--profile'];
    case '4': return customPair();
    case '5': return ['ford','--case','escort','--at','02:35','--focus','43,46','--zoom','16'];
    case '6': return [];
    default: throw Error('请输入 0 到 6');
  }
}

function run(args) {
  if (!args) return;
  if (args.length) {
    console.log('pnpm sim:lab '+args.join(' '));
    const child=spawnSync(process.execPath,[join(import.meta.dirname,'run.mjs'),...args],
      {cwd:root,stdio:'inherit',windowsHide:true});
    if (child.error) throw child.error;
    if (child.status!==0) throw Error('本次试验没有通过，请看上方原因');
    if (args.includes('--at')) return;
  }
  if (!existsSync(report)) throw Error('还没有战报，请先跑一轮');
  console.log(report);
  if (process.platform==='win32') {
    const open=spawnSync('explorer.exe',[report],{windowsHide:true,stdio:'ignore'});
    if (open.error) throw open.error;
  }
}

try {
  const args=await select();
  io.close();
  run(args);
} catch (error) {
  console.error('演武台：'+error.message);
  process.exitCode=1;
} finally {
  io.close();
}
