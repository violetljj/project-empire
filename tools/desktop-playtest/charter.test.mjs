import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { branchGifts, branchVista, paintVista, recommendWard } from '../../crates/empire-hud/src/webview/web/charter-vista.js';
import { realmDemos } from '../../crates/empire-hud/src/webview/web/realm-demo.js';
import { createParts } from '../../crates/empire-hud/src/webview/web/realm-parts.js';

const pack = JSON.parse(readFileSync(new URL('../../packages/data/src/packs/desktop/content.json', import.meta.url), 'utf8'));
const civs = pack.triggers.find(t => t.id === 'desktop_civilization_mechanics').actions[0].params.civilizations;
const demos = realmDemos({ age: 'dark' });

test('each desktop mechanic has its own opening picture; absent data produces no speculative guide', () => {
  const pictures = new Set();
  for (const [civId, { mechanics }] of Object.entries(civs)) {
    const state = { civId, age: 'dark', civMechanics: mechanics, mechanics: {} };
    const picture = branchVista(state);
    assert.match(picture, /<svg class="charter-strip" role="img"/, civId);
    assert.doesNotMatch(picture, /undefined|NaN|null/, civId);
    pictures.add(picture.match(/data-vista="([^"]+)"/)[1]);
  }
  assert.equal(pictures.size, 8);
  assert.equal(branchVista({}), '');
  assert.equal(branchVista({ civMechanics: {} }), '');
});

test('a ward has to complete its own recipe even if a neighbouring ward has the missing shop', () => {
  const state = structuredClone(demos['demo-xuanyao']);
  const { ward, combo } = recommendWard(state.mechanics.wards);
  assert.equal(ward.tileX, 24);
  assert.equal(ward.tileY, 12);
  assert.match(branchVista(state), /缺作坊/);
  const military = branchVista(state, { ward, combo: ward.combinations[1] });
  assert.match(military, /缺兵营.*缺校场.*缺武库/);
  assert.doesNotMatch(military, /作坊/);
  combo.matchedTags.push('ward_workshop');
  assert.doesNotMatch(branchVista(state, { ward, combo }), /<text[^>]*>缺|class="absent"/);
});

test('earned and spendable fame are distinct from the points credited to the next age', () => {
  const state = demos['demo-nordic'];
  const drawing = branchVista(state, 'age');
  assert.match(drawing, /累计 49</);
  assert.match(drawing, /可用 17</);
  assert.doesNotMatch(drawing, /(?:累计|可用) 31/);
});

test('industry is not the age condition: show the mine route in the realm and patents in the age ledger', () => {
  const state = structuredClone(demos['demo-ironforge']);
  const works = branchVista(state);
  assert.match(works, /data-vista="works"/);
  assert.match(works, /class="haul"/);
  state.mechanics.rails[0].status = 'no_track';
  assert.doesNotMatch(branchVista(state), /class="haul"/);
  assert.match(branchVista(state, 'age'), /data-vista="patent"/);
});

test('opening the solar ledger rounds the dial and the countdown to the match tick rate', () => {
  const state = demos['demo-solar'];
  const { solar } = createParts({ context: () => ({ tps: 30 }), esc: String });
  const dial = solar(state.mechanics, state.civMechanics);
  // 980 ticks elapsed in the 2400-tick cycle; 32 full seconds at this rate.
  assert.match(dial, /<g transform="rotate\(144\)">/);
  assert.match(dial, /00:08/);
});

test('only reveal the named rewards of the branch being considered', () => {
  const state = { civId: 'aegis_kingdom', civMechanics: civs.aegis_kingdom.mechanics,
    names: { templar_paladin: '<骑士>', royal_longbowman: '长弓手' } };
  const gifts = id => branchGifts(state, 'castle', id, v => v.replace('<', '&lt;').replace('>', '&gt;'));
  assert.match(gifts('knightly_order'), /<svg.*&lt;骑士&gt;/s);
  assert.doesNotMatch(gifts('knightly_order'), /长弓手|<骑士>|jousting_arena/);
  assert.equal(gifts('missing'), '');
});

test('live timers leave a journey mounted; a new subject replaces it, then absence clears it', () => {
  const writes = [];
  const mount = { set innerHTML(html) { writes.push(html); } };
  const state = demos['demo-crescent'];
  paintVista(mount, state);
  paintVista(mount, { ...state, tick: 99 });
  paintVista(mount, demos['demo-solar']);
  paintVista(mount, null);
  assert.equal(writes.length, 3);
  assert.match(writes[0], /data-vista="gold"/);
  assert.match(writes[1], /data-vista="tribute"/);
  assert.equal(writes[2], '');
});

test('first-contact pictures distinguish a mounted archer from a ranged formation and a ship', () => {
  const figure = (...encounter) => branchVista({}, { encounter });
  assert.match(figure('ranged'), /data-vista="flank"/);
  assert.match(figure('ranged', 'cavalry'), /data-vista="screen"/);
  assert.match(figure('naval', 'ranged'), /data-vista="inland"/);
  assert.match(figure('siege', 'naval'), /data-vista="flank"/);
});
