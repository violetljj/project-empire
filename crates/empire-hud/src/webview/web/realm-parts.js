// The civilisation ledger's sections (realm.js), one per mechanic, each returning markup or ''.
// The lead section of a civilisation is its instrument and draws larger: the ward map, the sun dial,
// the production line, the mercenary contracts, the fame horn or the subversion tally.
// In: m = state.mechanics, r = state.civMechanics (the civilisation's rules), names = state.names,
//     places = state.places (entity id → [x, y] tiles). Rows that can jump carry data-jump="x,y".

import { timeAt, ticksPerSecond } from './race-reading.js';
import { medal } from './field-icons.js';

export const fmt = n => String(Number(n ?? 0));
export const clock = (ticks, state) => timeAt(ticks, state, true);
export const elapsed = (ticks, state) => timeAt(ticks, state);
const pct = bps => `${bps > 0 ? '+' : ''}${Math.round(bps / 100)}%`;
const RES = { food: '食', wood: '木', gold: '金', stone: '石' };
const measures = {
  袭掠: 'swords', 英雄事迹: 'laurel', 长船登陆: 'ford',
  擒获: 'aim', 献上: 'ageUp', 被救走: 'retreat', 换物资: 'trade', 劳役: 'idle',
  倒戈: 'lowerFlag', 停战: 'cease', 出炉: 'rebuild', 入库: 'unload', 耗用: 'sword', 换装: 'shield',
};

export const TAG = { house: '房屋', market: '市场', barracks: '兵营', ward_workshop: '坊区作坊', ward_drill: '校场', ward_arsenal: '坊区武库', ward_drum: '巡坊鼓楼' };
export const COMBO = { artisan_quarter: '匠作坊', garrison_quarter: '营坊', drum_watch: '巡鼓坊' };
const PHASE = { dawn: '黎明', noon: '正午', dusk: '黄昏', night: '长夜' };
const FOUNDRY = { waiting_ore: ['等矿', 'warn'], waiting_charcoal: ['缺木材', 'warn'], smelting: ['熔炼', 'ok'], ready: ['出炉', 'ok'] };
const RAIL = { no_track: ['未接轨', 'stop'], to_mine: ['回矿', 'ok'], to_foundry: ['运矿', 'ok'], depleted: ['矿竭', 'stop'], no_cart: ['等待配车', 'warn'] };
const SUBVERT = { truce: '买停战', defect: '收买倒戈', recruit_building: '收编据点', buy_ally: '买通盟友', free_vassal: '赎回藩属' };

// The base cap is not a cap on combinations or on actual income. An
// official has to reach the district, not just have a target there.
export function wardReadout(ward, limit) {
  const capped = Number.isSafeInteger(limit) && limit > 0;
  if (!ward) return capped ? '每坊最多计 ' + limit + ' 座' : '组合另计';
  const n = ward.buildingCount;
  if (!n) return '暂无计税建筑';
  if (!capped) return n + ' 座建筑';
  return n > limit ? `${limit} 座计税 · ${n - limit} 座超额` : `计税 ${n}/${limit} 座`;
}

export function createParts({ esc, icon, names, frontage, context = () => null }) {
  const name = id => esc(names()[id] ?? id);
  const jump = (places, id) => { const p = places?.[id]; return p ? ` data-jump="${p[0].toFixed(1)},${p[1].toFixed(1)}"` : ' disabled'; };
  const head = (title, aside = '', art) => `<header class="rl-head${art ? ' illustrated' : ''}">${art ? medal(art) : ''}<h3>${title}</h3>${aside ? `<span>${aside}</span>` : ''}</header>`;
  const mark = (id, label, value, focusable = false) => `<span class="rl-mark"${focusable ? ' tabindex="0"' : ''} aria-label="${label} ${value}" data-ink="${label}">${icon('controls',id)}<strong>${value}</strong></span>`;
  const cost = b => Object.entries(b ?? {}).filter(([, n]) => n > 0).map(([id, n]) =>
    `<span class="rl-cost" data-ink="${esc(RES[id] ?? id)}" aria-label="${esc(RES[id] ?? id)} ${fmt(n)}">${icon('controls',id)}${fmt(n)}</span>`).join('');
  const stat = (label, value) => `<div data-ink="${label}" tabindex="0"><dt aria-label="${label}">${icon('controls',measures[label])}<span class="sheet-rule">${label}</span></dt><dd>${value}</dd></div>`;

  // ── 玄曜: the ward map, each 12-tile block a cell laid out where it stands ─────────────────────────
  function wards(m, r, places, lead) {
    const list = m.wards, rule = r?.ward;
    if (!list || !rule) return '';
    const size = rule.gridSizeTiles;
    const limit = context()?.settlement?.wardLimit;
    const complete = w => w.combinations.some(c => c.matchedTags.length === c.requiredTags.length);
    const done = list.filter(complete).length;
    const building = tag => esc(names()[tag] ?? TAG[tag] ?? tag);
    const describe = ward => {
      const needs = ward.combinations.map(c => {
        const missing = c.requiredTags.filter(tag => !c.matchedTags.includes(tag)).map(building);
        return `${esc(COMBO[c.id] ?? c.id)}${missing.length ? '缺' + missing.join('、') : '已成坊'}`;
      });
      return `定位坊区，${wardReadout(ward, limit)}。${needs.join('，')}`;
    };
    let map = '';
    if (list.length === 1) {
      const ward = list[0];
      const centre = `${ward.tileX + size / 2},${ward.tileY + size / 2}`;
      map = `<button type="button" class="rl-single" data-ward="0" data-jump="${centre}" aria-label="${describe(ward)}">
        <span>${icon('controls','home')}<b>${ward.buildingCount}</b>${icon('controls','locate')}</span><span>成坊 <b>${done}</b>/1</span></button>`;
    } else if (list.length) {
      const xs = list.map(w => w.tileX / size), ys = list.map(w => w.tileY / size);
      const x0 = Math.min(...xs), y0 = Math.min(...ys);
      const cols = Math.max(...xs) - x0 + 1, rows = Math.max(...ys) - y0 + 1;
      const cells = list.map((w, index) => {
        const combos = w.combinations.map(c => `<span class="rl-pips" aria-hidden="true">${c.requiredTags.map(t => `<i class="${c.matchedTags.includes(t) ? 'on' : ''}"></i>`).join('')}</span>`).join('');
        const centre = `${w.tileX + size / 2},${w.tileY + size / 2}`;
        return `<button type="button" data-ward="${index}" class="rl-ward${complete(w) ? ' done' : ''}" data-jump="${centre}" style="grid-column:${w.tileX / size - x0 + 1};grid-row:${w.tileY / size - y0 + 1}"
          aria-label="${describe(w)}"><b>${w.buildingCount}</b>${combos}</button>`;
      }).join('');
      map = `<div class="rl-wardmap" style="--cols:${cols};--rows:${rows}">${cells}</div>`;
    }
    const legend = rule.combinations.map((c, i) => {
      const bonus = [c.gatherBonusBps && `采集 ${pct(c.gatherBonusBps)}`,
        c.productionBonusBps && `生产 ${pct(c.productionBonusBps)}`].filter(Boolean).join('，');
      const label = esc(COMBO[c.id] ?? c.id);
      const recipe = c.requiredTags.map(building).join('、');
      return `<li><button type="button" data-recipe="${i}" data-ink="${recipe}" aria-label="${label}，${recipe}">
        <b>${label}</b><span class="rl-pips">${c.requiredTags.map(() => '<i></i>').join('')}</span>
        <em>${bonus}</em></button></li>`;
    }).join('');
    const officials = m.officials ?? [];
    const tax = officials.reduce((n, o) => n + o.taxCollected, 0);
    const levy = `官吏每 ${clock(rule.taxIntervalTicks, context())} 巡税，到场才收。每座 ${rule.taxPerBuilding} 金，每个完整组合另加 ${rule.taxPerCombination} 金`;
    const onDuty = officials.filter(o => o.targetEntityId != null).length;
    return `<section class="rl-sec${lead ? ' lead' : ''}">${list.length === 1 ? '' : head('坊区', `成坊 <b>${done}</b>/${list.length}`)}
      ${map || '<p class="rl-quiet">尚无坊区</p>'}
      <p class="rl-tally"><span>同坊 ${size} × ${size} 格</span><b data-ward-tally>${wardReadout(list.length === 1 ? list[0] : null, limit)}</b></p>
      <p class="rl-quiet sheet-rule">墙、门、农田不计税。每类只算一项。拆掉最后一座配套建筑就失去加成。</p>
      <div class="ward-plan"></div>
      <ul class="rl-legend">${legend}</ul>
      <p class="rl-levy"><span tabindex="0" data-ink="有巡坊目标的官吏 / 官吏总数">${icon('units','ward_official')}${officials.length ? `<b>${onDuty}/${officials.length}</b>` : '暂无官吏'}</span>
        <span tabindex="0" data-ink="现任官吏累计收税">${icon('controls','gold')}<b>${fmt(tax)}</b></span></p>
      <p class="rl-foot sheet-rule">${levy}。</p></section>`;
  }

  // ── Linked buildings: walls, markets or cisterns ─────────────────────────────────────────────────
  function networks(m, r, places) {
    const list = m.networks, rule = r?.network;
    if (!list || !rule) return '';
    const nodes = list.reduce((n, g) => n + g.entityIds.length, 0);
    const gifts = [rule.tradeBonusPerNodeBps && `每个节点商队收益 ${pct(rule.tradeBonusPerNodeBps)}`,
      rule.sharedVision && '网内共享视野', rule.serviceRadiusTiles && `${rule.serviceRadiusTiles} 格内每秒修复 ${rule.repairHpPerSecond ?? 0} 点，训练返还 ${pct(rule.trainingRefundBps ?? 0)}`]
      .filter(Boolean).join('；');
    const point = (g, label) => {
      const target = jump(places, g.entityIds[0]);
      return target ? `<button type="button" class="rl-chip"${target}>${label}</button>` : label;
    };
    const summary = list.length > 1 ? `${list.length} 张网 · ${nodes} 座`
      : list.length ? point(list[0], `${nodes} 座相连`) : '未连接';
    const links = list.length > 1 ? list.map((g, i) => point(g, `${i + 1} 号网 · ${g.entityIds.length} 座`)).join('') : '';
    return `<section class="rl-sec">${head(icon('controls','techTree') + '建筑联网', summary)}
      ${links ? `<div class="rl-chips">${links}</div>` : ''}
      <p class="rl-quiet sheet-rule">同类建筑相距不超过 ${rule.linkRadiusTiles} 格即可自动联网。</p>
      ${gifts ? `<p class="rl-foot sheet-rule">${gifts}。</p>` : ''}</section>`;
  }

  // ── 新月: the mercenary contracts on the market table ────────────────────────────────────────────
  function mercenary(m, r, places, lead) {
    const market = m.mercenary;
    if (!market && !r?.mercenary) return '';
    const period = r?.mercenary?.refreshTicks || 1;
    const cards = market?.offers.map(o => `<li>
      <span class="rl-hire">${o.units.map(u => `<span>${icon('units',u.unitDefId)}${name(u.unitDefId)}<i>×${u.count}</i></span>`).join('')}</span>
      <b>${cost({gold:o.goldCost})}</b></li>`).join('');
    const aside = cards ? `第 ${market.round + 1} 轮 · ${clock(market.ticksUntilRefresh, context())} 后换约` : '暂无契约';
    return `<section class="rl-sec${lead ? ' lead' : ''}">${head('雇佣市场', aside, 'market')}
      ${cards ? `<div class="rl-refresh" style="--left:${(market.ticksUntilRefresh / period).toFixed(3)}"></div>
        <ul class="rl-contracts">${cards}</ul>` : '<p class="rl-quiet">先建市场，招募雇佣兵。</p>'}
      <p class="rl-foot sheet-rule">选中市场雇佣，契约到期整批更换。</p></section>`;
  }

  // ── 霜狼: fame, the hero's price, landings ───────────────────────────────────────────────────────
  function fame(m, r, places, lead) {
    const f = m.fame, rule = r?.fame;
    if (!f) return '';
    const target = rule?.heroFameCost ?? 0;
    const hero = rule ? `<div class="rl-meter" style="--fill:${Math.min(1, f.balance / Math.max(1, target)).toFixed(3)}">
      <span>召唤${name(rule.heroDefId)} · ${fmt(target)}</span><b>${f.balance >= target ? '名望已足' : `还差 ${fmt(target - f.balance)}`}</b></div>` : '';
    const landing = m.landingCount != null ? stat('长船登陆', fmt(m.landingCount)) : '';
    const gain = rule?.raidCooldownTicks > 0 && rule.raidPoints > 0
      ? `同一处冷却 ${clock(rule.raidCooldownTicks, context())}，期满再打伤才计分，修好不重置。击杀敌军 +${fmt(rule.unitKillPoints)}，摧毁建筑 +${fmt(rule.buildingKillPoints)}，英雄击杀另加 ${fmt(rule.heroDeedPoints)}。`
      : '袭掠、击杀或完成英雄事迹可获得名望。';
    const surge = m.landingBuffs?.length ? `<p class="rl-line">${m.landingBuffs.length} 人正借登陆冲势</p>` : '';
    return `<section class="rl-sec${lead ? ' lead' : ''}">
      ${hero || head(`可用 <b>${fmt(f.balance)}</b>`, `累计 ${fmt(f.earned)}`)}
      <p class="rl-foot sheet-rule">${gain}</p>
      <dl class="rl-stats${f.raidCount || f.heroDeeds || m.landingCount ? '' : ' sheet-rule'}">${stat('袭掠', fmt(f.raidCount))}${stat('英雄事迹', fmt(f.heroDeeds))}${landing}</dl>${surge}</section>`;
  }

  function veterans(m, r, places) {
    const list = m.veterans, rule = r?.veterancy;
    if (!list || !rule) return '';
    const ranks = rule.rankNames.map((label, i) => ({ label, count: list.filter(v => v.rank === i).length, need: i ? rule.thresholds[i - 1] : 0 }));
    const ladder = ranks.map((k, i) => `<li class="${k.count ? 'present' : ''}">
      <svg viewBox="0 0 36 32" aria-hidden="true">${Array.from({length:i + 1}, (_, j) =>
        `<path transform="translate(0 ${(i - j) * 6})" d="M4 9 18 2 32 9V13L18 6 4 13Z"/>`).join('')}</svg>
      <span>${esc(k.label)}</span><b>${k.count}</b><small class="sheet-rule">${k.need ? `参战 ${k.need}` : '新兵'}</small></li>`).join('');
    const named = [...list].filter(v => v.rank > 0).sort((a, b) => b.rank - a.rank || b.participations - a.participations).slice(0, 4)
      .map(v => `<li><button type="button"${jump(places, v.entityId)}><span>${esc(v.name ?? `#${v.entityId}`)}</span><em>${esc(rule.rankNames[v.rank] ?? '')}</em><b>${v.participations} 战</b></button></li>`).join('');
    return `<section class="rl-sec">${head('军阶', `老兵 ${list.filter(v => v.rank > 0).length} 人`, 'army')}
      <ol class="rl-ladder">${ladder}</ol>${named ? `<ul class="rl-rows">${named}</ul>` : ''}</section>`;
  }

  // ── 曦阳: the sun dial, the captives, the temple's tiers ─────────────────────────────────────────
  function solar(m, r, places, lead) {
    const now = m.solarPhase, phases = r?.solarCycle?.phases;
    if (!now || !phases?.length) return '';
    const total = phases.reduce((n, p) => n + p.durationTicks, 0);
    let at = 0, from = 0;
    const arcs = phases.map(p => {
      const a0 = at / total * 360, a1 = (at + p.durationTicks) / total * 360;
      if (p.id === now.id) from = at + p.durationTicks - now.remainingTicks;
      at += p.durationTicks;
      return arc(a0 + 1.5, a1 - 1.5, p.id === now.id);
    }).join('');
    const tps = ticksPerSecond(context());
    const angle = Math.floor(from / tps) * tps / total * 360;
    const current = phases.find(p => p.id === now.id);
    const list = phases.map(p => `<li class="${p.id === now.id ? 'now' : ''}"><span>${PHASE[p.id] ?? esc(p.id)}</span>
        <b>×${(p.tributeDurationBps / 10000).toFixed(1)}</b></li>`).join('');
    const ticks = Array.from({length: 48}, (_, i) =>
      `<path transform="rotate(${i*7.5})" d="M0 -43v${i%4 ? 3 : 7}"/>`).join('');
    return `<section class="rl-sec${lead ? ' lead' : ''}">
      <div class="rl-sun"><svg viewBox="-56 -56 112 112" aria-hidden="true">${arcs}
        <g class="hours">${ticks}</g><g transform="rotate(${angle})">
        <path class="needle" d="M0-48 2 2 0 14-2 2Z"/><path class="jewel" d="M0-54 4-49 0-44-4-49Z"/></g>
        <circle class="hub" r="3.5"/></svg>
        <div>${head(PHASE[now.id] ?? esc(now.id), `${clock(now.remainingTicks, context())} 后转入${PHASE[next(phases, now.id)] ?? '下一相'}`)}
          <p class="rl-figure"><span>献祭用时</span><b>×${((current?.tributeDurationBps ?? 10000) / 10000).toFixed(1)}</b></p>
          <ol class="rl-phases sheet-rule">${list}</ol>
        </div></div>
      <p class="rl-foot sheet-rule">用俘虏和物资为神殿加层以晋升时代，日相决定献祭用时。</p></section>`;
  }
  const next = (phases, id) => phases[(phases.findIndex(p => p.id === id) + 1) % phases.length]?.id;
  function arc(a0, a1, on) {
    const p = a => [Math.sin(a * Math.PI / 180) * 50, -Math.cos(a * Math.PI / 180) * 50].map(v => v.toFixed(2)).join(' ');
    return `<path class="phase${on ? ' on' : ''}" d="M ${p(a0)} A 50 50 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${p(a1)}"/>`;
  }

  function captives(m, r, places) {
    const list = m.captives, totals = m.captureTotals;
    if (!list && !totals) return '';
    const held = (list ?? []).filter(c => c.status === 'held').length, led = (list ?? []).filter(c => c.status === 'escorting').length;
    return `<section class="rl-sec">${head(icon('units','solar_captive_laborer') + '俘虏', mark('follow', '押送', led, true) + mark('garrison', '关押', held, true))}
      <dl class="rl-stats${totals?.captured || totals?.delivered ? '' : ' sheet-rule'}">${stat('擒获', fmt(totals?.captured))}${stat('献上', fmt(totals?.delivered))}${stat('被救走', fmt(totals?.rescued))}${stat('换物资', fmt(totals?.redeemed))}${stat('劳役', fmt(totals?.laborers))}</dl>
      <p class="rl-foot sheet-rule">敌兵生命低于 ${Math.round((r?.capture?.hpThresholdBps ?? 2000) / 100)}% 时可被擒；选中神殿处置关押的俘虏。</p></section>`;
  }

  function temples(m, r, places) {
    const list = m.temples, stages = r?.stagedBuilding?.stages;
    if (!list || !stages) return '';
    const rows = list.map(t => {
      const pips = stages.map((_, i) => `<i class="${i < t.level ? 'on' : t.remainingTicks != null && i === t.level ? 'rising' : ''}"></i>`).join('');
      const step = stages[t.level];
      const note = t.remainingTicks != null ? `加层中，${clock(t.remainingTicks, context())}` : step ? `下一层 ${mark('pop','需要俘虏',fmt(step.captives))}${cost(step.resources)}` : '已建到顶层';
      return `<li><button type="button"${jump(places, t.entityId)}><span class="rl-tiers">${pips}</span><em>${note}</em></button></li>`;
    }).join('');
    return `<section class="rl-sec">${head(frontage(r.stagedBuilding.buildingDefId) + '阶梯神殿', list.length ? `${list.length} 座` : '未建造')}${rows ? `<ul class="rl-rows">${rows}</ul>` : ''}</section>`;
  }

  // ── 紫宸: subversion, theme districts, the walls' tier ───────────────────────────────────────────
  function subvert(m, r, places, lead) {
    const s = m.subvert;
    if (!s) return '';
    const quotes = s.quotes.slice(0, 5).map(q => `<li><span>${SUBVERT[q.mode] ?? esc(q.mode)}</span><b>${cost({gold:q.goldCost})}</b></li>`).join('');
    return `<section class="rl-sec${lead ? ' lead' : ''}">${head('收买', `已出手 ${fmt(s.uses)} 次`, 'scroll')}
      ${quotes ? `<ul class="rl-quotes">${quotes}</ul>` : '<p class="rl-quiet">选择敌军、雇佣兵或中立据点出价。</p>'}
      <dl class="rl-stats${s.uses ? '' : ' sheet-rule'}">${stat('倒戈', fmt(s.defections))}${stat('停战', fmt(s.truces))}</dl></section>`;
  }

  function districts(m, r, places) {
    const list = m.districts, rule = r?.district;
    if (!list || !rule) return '';
    const rows = list.map(d => `<li><button type="button"${jump(places, d.entityId)}><span>军区驻所</span>
      <em>${d.entityIds.length ? `在役 ${d.entityIds.length}` : `可征${name(d.unitDefId)} ×${rule.unitCount} ${cost(d.cost)}`}</em></button></li>`).join('');
    const f = r?.fortification, tier = m.fortificationTier;
    const walls = tier == null || !f ? '' : `<section class="rl-sec">
      ${head(frontage('stone_wall') + '城防', tier > 0
        ? mark('garrison', '城防生命', pct(f.hpPctPerAge * 100 * tier), true) + mark('shield','护甲', '+' + f.armorPerAge*tier, true) : '尚未加固')}
      <p class="rl-foot sheet-rule">每升一个时代，城墙、城门和塔楼生命 ${pct(f.hpPctPerAge * 100)}，护甲 +${f.armorPerAge}。</p></section>`;
    return `<section class="rl-sec">${head(frontage(rule.buildingDefIds?.[0] ?? 'theme_barracks') + '军区', list.length ? `已征召 ${fmt(m.districtLevies)} 次` : '未建驻所')}
      ${rows ? `<ul class="rl-rows">${rows}</ul>` : ''}
      <p class="rl-foot sheet-rule">本地兵守驻所。超出本驻所 ${rule.radiusTiles} 格或失去驻所，伤害按 ${Math.round(rule.outsideAttackBps / 100)}% 计算。远处夺旗另派常备军。</p></section>${walls}`;
  }

  // ── 赤铁: the production line from mine to armoury ──────────────────────────────────────────────
  function chain(m, r, places, lead) {
    const c = m.chain;
    if (!c) return '';
    const rails = m.rails ?? [];
    const running = rails.filter(x => RAIL[x.status]?.[1] === 'ok').length;
    const hot = c.foundries.filter(f => FOUNDRY[f.status]?.[1] === 'ok').length;
    const cargo = rails.reduce((n, x) => n + x.cargo, 0);
    const tone = (ok, all) => !all ? 'idle' : ok === all ? 'ok' : 'warn';
    const stations = [
      ['矿脉', rails.length ? `在途 ${fmt(cargo)}` : '未接轨', tone(running, rails.length)],
      ['木轨', rails.length ? `${running}/${rails.length} 运输` : '未铺设', tone(running, rails.length)],
      ['炉坊', c.foundries.length ? `${hot}/${c.foundries.length} 开炉` : '未建造', tone(hot, c.foundries.length)],
      ['军械坊', `甲械 ${fmt(c.arms)}`, c.arms > 0 ? 'ok' : 'idle']];
    const line = stations.map(([label, figure, t]) =>
      `<li data-tone="${t}" aria-label="${label}，${figure}"><b>${figure}</b></li>`).join('');
    const furnaces = c.foundries.map(f => `<li><button type="button"${jump(places, f.entityId)}><span>炉坊</span>
      <em data-tone="${FOUNDRY[f.status]?.[1] ?? 'warn'}">${FOUNDRY[f.status]?.[0] ?? esc(f.status)}${f.connectedArmory ? '' : ' · 未连军械坊'}</em><b>${mark('stone','矿石',fmt(f.ore))}${mark('shield','甲械',fmt(f.arms))}</b></button></li>`).join('');
    const tracks = rails.map(x => `<li><button type="button"${jump(places, x.buildingId)}><span>木轨</span>
      <em data-tone="${RAIL[x.status]?.[1] ?? 'warn'}">${RAIL[x.status]?.[0] ?? esc(x.status)}</em><b>${mark('stone','载矿',fmt(x.cargo))}</b></button></li>`).join('');
    return `<section class="rl-sec${lead ? ' lead' : ''}">
      <ol class="rl-line-diagram">${line}</ol>
      <dl class="rl-stats${c.produced || c.delivered || c.spent || c.refitted ? '' : ' sheet-rule'}">${stat('出炉', fmt(c.produced))}${stat('入库', fmt(c.delivered))}${stat('耗用', fmt(c.spent))}${stat('换装', fmt(c.refitted))}</dl>
      ${furnaces || tracks ? `<ul class="rl-rows">${furnaces}${tracks}</ul>` : ''}
      <p class="rl-foot sheet-rule">木轨逐格相连，斜角不通。接通矿脉即配车。行会军械坊须与炉坊共边，甲械才能入库。</p></section>`;
  }

  function workshop(m, r) {
    const p = m.patents, recipes = r?.refit?.recipes ?? [];
    if (!p && !recipes.length) return '';
    const rows = recipes.map(x => `<li><span>${name(x.fromDefId)} → ${name(x.toDefId)}</span>
      <b>${mark('shield','甲械',fmt(x.arms))}${cost(x.resources)}</b></li>`).join('');
    return `<section class="rl-sec">${head('专利',p ? mark('scroll','可用专利',fmt(p.balance),true) + mark('research','已研发',fmt(p.researched),true) : '', 'book')}
      ${p ? `<p class="rl-foot sheet-rule">累计获得 ${fmt(p.earned)} 项专利。</p>` : ''}</section>
      ${rows ? `<section class="rl-sec">${head('换装', m.refits?.length ? `${m.refits.length} 项可用` : '')}
        <ul class="rl-quotes refits">${rows}</ul>
        <p class="rl-foot sheet-rule">选中行会军械坊旁的士兵，查看换装选项。</p></section>` : ''}`;
  }

  return { wards, networks, mercenary, fame, veterans, solar, captives, temples, subvert, districts, chain, workshop };
}
