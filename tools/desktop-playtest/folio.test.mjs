import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stories } from '../../crates/empire-hud/src/webview/web/folio-stories.js';
import { tableau } from '../../crates/empire-hud/src/webview/web/folio-games.js';
import { warrior } from '../../crates/empire-hud/src/webview/web/folio-warrior.js';

const read = file => JSON.parse(readFileSync(new URL('../../'+file, import.meta.url),'utf8'));
const base = read('crates/empire-client/src/host/registry.generated.json');
const pack = read('packages/data/src/packs/desktop/content.json');
const civs = pack.triggers.find(t => t.id === 'desktop_civilization_mechanics').actions[0].params.civilizations;
const defs = new Map([...base.entities,...pack.entities].map(e=>[e.id,e.displayName]));
const rules = id => civs[id].mechanics;

test('every playable country has a unique, named portrait, route and reversible scene', () => {
  const portraits = new Set();
  for (const { id } of base.civilizations) {
    const {unit:[model,name],path} = stories[id];
    assert.equal(defs.get(model),name);
    assert.ok(path.length > 1 && path.every(([key,label,tip])=>key && label && tip));
    const ink = warrior(model);
    assert.match(ink, /^<svg/);
    portraits.add(ink);
    const a = tableau(id,false), b = tableau(id,true);
    assert.match(a.scene,/data-trial/);
    assert.doesNotMatch(b.scene,/data-trial/);
    assert.match(b.note,/data-trial/);
    assert.notEqual(a.note,b.note);
    assert.notEqual(a.scene.split('</svg>')[0],b.scene.split('</svg>')[0]);
    assert.doesNotMatch([a.note,b.note,a.scene,b.scene,ink].join(''),/undefined|NaN|<image\b/);
    assert.deepEqual(tableau(id,false),a);
  }
  assert.equal(portraits.size,base.civilizations.length);
});

test('illustrated gains agree with the desktop content pack', () => {
  const labels = id => tableau(id,true).note.replace(/<[^>]+>/g,' ').replace(/\s+/g,' ');
  const sheep = rules('steppe_khanate').herd.pastures.find(x=>x.livestockDefId==='steppe_herd_sheep');
  assert.ok(labels('steppe_khanate').includes('+'+sheep.foodPerAnimal));
  const contract = rules('crescent_sultanate').mercenary.pool.find(c=>c.id==='pike_screen');
  assert.ok(labels('crescent_sultanate').includes(String(300-contract.goldCost)));
  assert.ok(labels('crescent_sultanate').includes('× '+contract.units[0].count));
  const wolf = rules('frostwolf_jarldom');
  assert.ok(labels('frostwolf_jarldom').includes(String(8+wolf.fame.raidPoints)));
  const ward = rules('xuanyao_dynasty').ward.combinations.find(c=>c.id==='artisan_quarter');
  for(const [id,bps] of [
    ['aegis_kingdom',rules('aegis_kingdom').estate.gatherBonusBps],
    ['xuanyao_dynasty',ward.gatherBonusBps],
    ['ironforge_guild',rules('ironforge_guild').chain.adjacencyBonusBps]
  ]) assert.ok(labels(id).includes((100+bps/100)+'%'));
});
