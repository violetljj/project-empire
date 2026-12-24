import test from 'node:test';
import assert from 'node:assert/strict';
import { searchSectors, discovery } from '../../crates/empire-hud/src/webview/web/field-compass.js';
import { highlights } from '../../crates/empire-hud/src/webview/web/journal.js';
import { flagRecap } from '../../crates/empire-hud/src/webview/web/flag-recap.js';
import { altarQueue } from '../../crates/empire-hud/src/webview/web/realm-start.js';
import { outcomeText } from '../../crates/empire-hud/src/webview/web/chronicle.js';

const map = { regionIds: ['home-0', 'back_meadow-0', 'back_meadow-1'], w: 88, h: 88 };
const home = { id: 'home-0', name: '西北林地', capture: {}, controllerPlayerId: 0 };
const west = { id: 'back_meadow-0', name: '西麓牧场', capture: {} };
test('the two bearings depend only on the public opening, never generated geography', () => {
  const sectors = searchSectors(map, [home]);
  assert.equal(sectors.length, 2);
  assert.deepEqual(searchSectors({...map, regions: 'changed', terrain: 'changed'}, [home]), sectors);
  assert.deepEqual(searchSectors(map, [home, { ...west, capture: undefined }]), sectors.slice(1));
  assert.deepEqual(searchSectors({ w:88, h:88 }, []), []);
});
test('new flag dispatches do not repeat on fog return or claim an unseen post', () => {
  const remembered = { ...west, capture: undefined };
  assert.equal(discovery([], [home]), '');
  assert.equal(discovery([home], [home, remembered]), '');
  assert.equal(discovery([home, remembered], [home, west]), '');
  assert.match(discovery([home], [home, west]), /西麓牧场.*驻兵夺旗/);
  assert.doesNotMatch(discovery([home], [home, {...west, controllerPlayerId:0}]), /无主/);
});
test('a late recapture belongs beside the loss and enemy lead, not after the result', () => {
  const outcome = { reason:'diplomatic_hegemony', result:'defeat', tick:29010 };
  const entries = [{tick:25000,kind:'enemyLead'}, {tick:27380,kind:'defended'},
    {tick:28320,kind:'lost',at:[17500,15500]}, {tick:28683,kind:'gained',at:[17500,15500]}];
  assert.deepEqual(highlights(entries,outcome).map(e=>e.kind), ['enemyLead','lost','gained']);
  assert.deepEqual(highlights(entries,{...outcome,tick:28500}).map(e=>e.kind), ['enemyLead','defended','lost']);
  entries.at(-1).at = [0,0];
  assert.deepEqual(highlights(entries,outcome).map(e=>e.kind), ['enemyLead','defended','lost']);
  const state = { outcome, regions:[home], hegemonyProgress:{diplomacy:{controlledRegionMilli:1500,totalRegions:5}} };
  assert.match(outcomeText(state), /1.5 区.*4 处旗位未探明/);
  assert.doesNotMatch(outcomeText({...state,observing:true}), /未探明/);
});

test('the result diagram separates remembered flags and suppresses live matches', () => {
  const state = { outcome:{reason:'diplomatic_hegemony'}, matchEnded:true, playerId:0, regions:[
    {...home, captureTile:{x:17,y:15}},
    {...west, captureTile:{x:6,y:48}, capture:undefined, controllerPlayerId:1},
  ] };
  const result = flagRecap(state,map);
  assert.match(result, /class="other" fill="none"/);
  assert.match(result, /class="own" fill="currentColor"/);
  assert.equal(result.match(/>\?<\/text>/g)?.length,1);
  assert.equal(flagRecap({...state,matchEnded:false},map),'');
  assert.equal(flagRecap({...state,observing:true},map),'');
});

test('a busy altar names its own queue, never another producer', () => {
  const s = { selection:[{entityId:22}], productionQueue:[{buildingId:22},{buildingId:12},{buildingId:22}] };
  assert.match(altarQueue(s), /清空.*剩 2 项/);
  assert.equal(altarQueue(s,55), '');
  assert.equal(altarQueue({}), '');
});

test('the last capture starting the winning lead survives later unrelated exchanges', () => {
  const outcome = {reason:'diplomatic_hegemony',result:'victory',tick:18375};
  const events = [{tick:1520,kind:'receded'}, {tick:1720,kind:'lead'}, {tick:1720,kind:'gained'},
    {tick:10760,kind:'gained'}, {tick:12220,kind:'defended'}];
  assert.deepEqual(highlights(events,outcome), [events[0],events[2],events[4]]);
});
