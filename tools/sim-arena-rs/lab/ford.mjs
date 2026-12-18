// A clean checkout has no dist/. Keep one 5 KiB playable map fixture, not a
// second content pack, client build, or full registry. Use the local town when
// present. An explicitly selected config must never silently fall back.
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmdirSync, unlinkSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { join } from 'node:path';
import { desktopRegistry } from './cases.mjs';

export function fordFixture(root) {
  const map = gunzipSync(readFileSync(new URL('ford.json.gz', import.meta.url)));
  const id = JSON.parse(map).map.templateId;
  const content = JSON.parse(readFileSync(desktopRegistry(root)));
  const pack = JSON.parse(readFileSync(join(root,'packages/data/src/packs/desktop/content.json')));
  const local = pack.triggers.find(t=>t.id==='desktop_limited_war');
  const rule = local.actions.find(a=>a.type==='limited_war').params;
  // LivingWard's timed bridge / guarded commerce race, scoped to this map.
  rule.maps[id].limitedWar = {
    captureTicks:100, captureRadiusTiles:3, regionLossWeariness:20, tributeGold:30, tributeIntervalTicks:400,
    hegemony:{ minRegionPermille:600, diplomaticHoldTicks:7800,
      economy:{ minGuardedTradeRoutes:1, minWealth:4900, holdTicks:2000 } },
  };
  content.triggers=content.triggers.filter(t=>t.id!==local.id).concat(local);
  return [map, JSON.stringify(content)];
}

// Own the temporary files in the outer process: interactive inspection releases
// the worker queue before the client opens the registry. No global cache.
export async function withFord(root, opts, task) {
  if (opts.mode!=='ford' || opts.config || process.env.EMPIRE_LAB_FORD ||
      existsSync(join(root,'dist/hearthford/LivingWard/convoy.json'))) return task();
  const [map, content] = fordFixture(root);
  mkdirSync(opts.out,{recursive:true});
  const dir=mkdtempSync(join(opts.out,'ford-'));
  const config=join(dir,'convoy.json'), registry=join(dir,'convoy.registry.json');
  try {
    writeFileSync(config,map);
    writeFileSync(registry,content);
    process.env.EMPIRE_LAB_FORD=dir;
    return await task();
  } finally {
    delete process.env.EMPIRE_LAB_FORD;
    for (const path of [config,registry]) if(existsSync(path)) unlinkSync(path);
    rmdirSync(dir);
  }
}
