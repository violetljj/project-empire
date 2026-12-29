import assert from 'node:assert/strict';
import test from 'node:test';
import { tradeReceipt } from '../../crates/empire-hud/src/webview/web/duties.js';
import { createEstimate, shortages, sitePlan } from '../../crates/empire-hud/src/webview/web/street.js';
import { subjectMark, siteMark } from '../../crates/empire-hud/src/webview/web/field-filigree.js';
import { levyRing, ringMatrix } from '../../crates/empire-hud/src/webview/web/field-halo.js';
import { realmDemos } from '../../crates/empire-hud/src/webview/web/realm-demo.js';

const demos = realmDemos({ playerId:0, age:'dark' });

test('the gold workshop only completes an artisan quarter in the correct ward', () => {
  const state = demos['demo-xuanyao'];
  const site = { building:'ward_workshop', point:[27,14], size:[2,2], tags:['ward_workshop'] };
  const mark = siteMark(state,site);
  assert.equal(mark.hint,'+25%');
  assert.match(mark.art,/ff-gain/);
  assert.equal(mark.art.match(/ff-built/g).length,2);
  assert.equal(mark.art.match(/ff-new/g).length,1);
  const away = siteMark(state, {...site,point:[39,27]});
  assert.equal(away.art.match(/ff-missing/g).length,2);
  assert.doesNotMatch(away.hint, /%/);
  // The west ward is already full. Even a centre on the boundary belongs to it.
  assert.equal(siteMark(state, {...site,point:[24,14]}),undefined);
  assert.equal(siteMark(state, {...site,issue:'blocked'}),undefined);
});

test('marks distinguish fuel, ore and stored arms without inferring a delivery', () => {
  const mine = { entityId:902,ownerId:0,defId:'bellows_foundry' };
  const s = structuredClone(demos['demo-ironforge']);
  const foundry = s.mechanics.chain.foundries[1];
  s.selection = [mine];
  assert.equal(subjectMark(s).hint,'缺矿');
  foundry.status = 'waiting_charcoal';
  assert.equal(subjectMark(s).hint,'缺木');
  foundry.status = 'ready';
  assert.equal(subjectMark(s).label,'原料备齐');
  foundry.arms = 2;
  assert.equal(subjectMark(s).hint,'缺军械坊');
  for (const selection of [[{...mine,ownerId:1}],[{...mine,buildPermille:999}],[mine,mine],[]])
    assert.equal(subjectMark({...s,selection}),undefined);
  s.selection = [{...mine,entityId:19}];
  s.mechanics.pastures = [{pastureId:19,capacity:13,livestockCount:9}];
  const herd = subjectMark(s);
  assert.equal(herd.art.match(/<i /g).length,13);
  assert.equal(herd.art.match(/filled/g).length,9);
});

test('home radius follows just the selected local district; a degenerate camera clears it', () => {
  const state = {...demos['demo-aurelian'],selection:[{ownerId:0,entityId:811}]};
  assert.deepEqual(levyRing(state),[26,30,8]);
  assert.equal(levyRing({...state,observing:true}),undefined);
  assert.equal(levyRing(state,{building:'theme_barracks',point:[27,14],issue:'funds'}),undefined);
  assert.equal(levyRing({...state,selection:[...state.selection,{ownerId:0,entityId:802}]}),undefined);
  assert.equal(ringMatrix(Array(8).fill(0),[10,5,2]),undefined);
  const matrix = ringMatrix([0,0,200,0,200,100,0,100],[10,5,2]);
  assert.deepEqual(matrix.map(v=>v+0),[.1,0,0,.2,.5,.5]);
});

test('barter reads both sides of one lot from this market, not another one or a fixed amount', () => {
  const buy = { id: 'exchange/3/buy/wood', enabled: true, cost: { gold: 103 } };
  const sell = { id: 'exchange/3/sell/wood', enabled: true, cost: { wood: 75 } };
  const elsewhere = { id: 'exchange/9/sell/wood', enabled: true, cost: { wood: 100 } };
  const state = { actions: [buy, elsewhere, sell], marketBid: { wood: 82 }, resources: { wood: 120, gold: 161 } };
  const read = action => tradeReceipt(action, state, { wood: '木材', gold: '黄金' }, () => '还差 53 黄金');
  assert.match(read(buy), /103 黄金 换 75 木材.*预计库存　黄金 58　木材 195/s);
  assert.match(read(sell), /75 木材 换 82 黄金.*预计库存　木材 45　黄金 243/s);
  state.resources.gold = 50;
  assert.match(read({ ...buy, enabled: false }), /还差 53 黄金/);
  assert.doesNotMatch(read({ ...buy, enabled: false }), /预计库存|barter-after/);
  state.actions.pop();
  assert.equal(read(buy), '');
});

test('a roof deficit disappears as soon as covered, even if a different requirement still blocks the site', () => {
  const site = { enabled: false, cost: { wood: 175, stone: 100 } };
  assert.deepEqual(shortages(site, { wood: 125, stone: 99 }), [['wood', 50], ['stone', 1]]);
  assert.deepEqual(shortages(site, { wood: 175, stone: 100 }), []);
  assert.deepEqual(shortages({ ...site, enabled: true }, { wood: 0, stone: 0 }), []);
});

test('R diagrams offer only the local plan; an arcade has two open lanes, not two solid rotations', () => {
  const site = { id: 'build/market' };
  const plot = { buildingDefId: 'market', tilesX: 3, tilesY: 3 };
  const state = { civMechanics: { buildingPlots: [plot] } };
  assert.equal(sitePlan(site, {}, String), '');
  assert.equal(sitePlan(site, state, String), '');
  plot.arcadeWidth = 4;
  const arcade = sitePlan(site, state, String);
  assert.equal(arcade.match(/<svg/g).length, 3);
  assert.equal(arcade.match(/h8v8h-8Z/g).length, 9 + 6 + 6);
  assert.match(arcade, /rotate\(90\).*中间 2 格敌我通行/s);
  delete plot.arcadeWidth;
  plot.tilesY = 4;
  const turn = sitePlan(site, state, String);
  assert.equal(turn.match(/<svg/g).length, 2);
  assert.match(turn, /3×4/);
  assert.doesNotMatch(turn, /通行/);
});

test('wheel quote shows a proportional shortfall without mutating an affordable single order', t => {
  const stores = ['wood', 'stone'].map(resCell => ({
    dataset: { resCell }, getAttribute: () => resCell,
    classList: { remove() {}, toggle() {} },
  }));
  const previous = Object.getOwnPropertyDescriptor(globalThis, 'document');
  t.after(() => {
    if (previous) Object.defineProperty(globalThis, 'document', previous);
    else delete globalThis.document;
  });
  globalThis.document = { querySelectorAll: () => stores };
  let wheel;
  const card = { addEventListener(_, fn) { wheel = fn; } };
  const { quote, clear } = createEstimate({ card, hudIcon: String, esc: String, refresh() {} });
  const site = Object.freeze({ id: 'build/market', label: '建造市场', enabled: true, cost: { wood: 175 } });
  const state = { resources: Object.freeze({ wood: 175, stone: 100 }) };
  assert.match(quote(site, state), /--paid:100%/);
  wheel({ target: { closest: () => ({ hasAttribute: () => true }) }, deltaY: -120, preventDefault() {} });
  assert.match(quote(site, state), /试算 × 2.*--paid:50%.*差 175/s);
  assert.equal(stores[0].dataset.after, '差 175');
  clear();
  assert.equal(stores[0].dataset.after, undefined);
  assert.match(quote(site, state), /--paid:100%/);
});
