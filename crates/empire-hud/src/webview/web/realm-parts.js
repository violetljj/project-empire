// The civilisation ledger's sections (realm.js), one per mechanic, each returning markup or ''.
// The lead section of a civilisation is its instrument and draws larger: the ward map, the sun dial,
// the production line, the mercenary contracts, the fame horn or the subversion tally.
// In: m = state.mechanics, r = state.civMechanics (the civilisation's rules), names = state.names,
//     places = state.places (entity id → [x, y] tiles). Rows that can jump carry data-jump="x,y".

const TICKS = 20;
export const fmt = n => String(Number(n ?? 0));
export const clock = ticks => { const s = Math.max(0, Math.ceil(ticks / TICKS)); return `${String(Math.floor(s / 60)).padStart(2, '0')}:${String(s % 60).padStart(2, '0')}`; };
const pct = bps => `${bps > 0 ? '+' : ''}${Math.round(bps / 100)}%`;
const RES = { food: '食', wood: '木', gold: '金', stone: '石' };
const bundle = b => Object.entries(b ?? {}).filter(([, v]) => v > 0).map(([k, v]) => `${RES[k] ?? k} ${fmt(v)}`).join(' · ');

export const TAG = { house: '房屋', market: '市场', barracks: '兵营', ward_workshop: '坊区作坊', ward_drill: '校场', ward_arsenal: '坊区武库' };
export const COMBO = { artisan_quarter: '匠作坊', garrison_quarter: '营坊' };
const PHASE = { dawn: ['黎明', 'var(--brass)'], noon: ['正午', 'var(--gold)'], dusk: ['黄昏', 'var(--alert)'], night: ['长夜', 'var(--cool)'] };
const FOUNDRY = { waiting_ore: ['等矿', 'warn'], waiting_charcoal: ['缺木材', 'warn'], smelting: ['熔炼', 'ok'], ready: ['出炉', 'ok'] };
const RAIL = { no_track: ['未接轨', 'stop'], to_mine: ['回矿', 'ok'], to_foundry: ['运矿', 'ok'], depleted: ['矿竭', 'stop'], no_cart: ['等待配车', 'warn'] };
const SUBVERT = { truce: '买停战', defect: '收买倒戈', recruit_building: '收编据点', buy_ally: '买通盟友', free_vassal: '赎回藩属' };

export function createParts({ esc, icon, names, frontage }) {
  const name = id => esc(names()[id] ?? id);
  const jump = (places, id) => { const p = places?.[id]; return p ? ` data-jump="${p[0].toFixed(1)},${p[1].toFixed(1)}"` : ''; };
  const head = (title, aside = '') => `<header class="rl-head"><h3>${title}</h3>${aside ? `<span>${aside}</span>` : ''}</header>`;
  const stat = (label, value) => `<div><dt>${label}</dt><dd>${value}</dd></div>`;

  // ── 玄曜: the ward map, each 12-tile block a cell laid out where it stands ─────────────────────────
  function wards(m, r, places, lead) {
    const list = m.wards, rule = r?.ward;
    if (!list || !rule) return '';
    const size = rule.gridSizeTiles;
    const complete = w => w.combinations.some(c => c.matchedTags.length === c.requiredTags.length);
    const done = list.filter(complete).length;
    let map = '';
    if (list.length === 1) {
      const ward = list[0];
      const centre = `${ward.tileX + size / 2},${ward.tileY + size / 2}`;
      map = `<button type="button" class="rl-single" data-jump="${centre}">
        <span>坊区　<b>${ward.buildingCount}</b> 座建筑 ↗</span><span>成坊 <b>${done}</b>/1</span></button>`;
    } else if (list.length) {
      const xs = list.map(w => w.tileX / size), ys = list.map(w => w.tileY / size);
      const x0 = Math.min(...xs), y0 = Math.min(...ys);
      const cols = Math.min(7, Math.max(...xs) - x0 + 1), rows = Math.min(5, Math.max(...ys) - y0 + 1);
      const cells = list.filter(w => w.tileX / size - x0 < cols && w.tileY / size - y0 < rows).map(w => {
        const combos = w.combinations.map(c => `<span class="rl-pips" title="${esc(COMBO[c.id] ?? c.id)}">${c.requiredTags.map(t => `<i class="${c.matchedTags.includes(t) ? 'on' : ''}"></i>`).join('')}</span>`).join('');
        const centre = `${w.tileX + size / 2},${w.tileY + size / 2}`;
        return `<button type="button" class="rl-ward${complete(w) ? ' done' : ''}" data-jump="${centre}" style="grid-column:${w.tileX / size - x0 + 1};grid-row:${w.tileY / size - y0 + 1}"
          title="${complete(w) ? '成坊' : '未成坊'} · ${w.buildingCount} 座建筑"><b>${w.buildingCount}</b>${combos}</button>`;
      }).join('');
      map = `<div class="rl-wardmap" style="--cols:${cols};--rows:${rows}">${cells}</div>`;
    }
    const piece = (tag, key) => {
      const label = esc(names()[tag] ?? TAG[tag] ?? tag);
      return `<span role="img" aria-label="${label}" tabindex="0" data-piece="${key}">
        ${frontage(tag)}<small aria-hidden="true">${label}</small></span>`;
    };
    const legend = rule.combinations.map((c, i) => `<li><b>${esc(COMBO[c.id] ?? c.id)}</b>
      <span class="rl-recipe">${c.requiredTags.map((t,j) => piece(t, i + '-' + j)).join('')}</span>
      <em>${[c.gatherBonusBps && `采集 ${pct(c.gatherBonusBps)}`, c.productionBonusBps && `生产 ${pct(c.productionBonusBps)}`].filter(Boolean).join('，')}</em></li>`).join('');
    const officials = m.officials ?? [];
    const tax = officials.reduce((n, o) => n + o.taxCollected, 0);
    const levy = `官吏每 ${clock(rule.taxIntervalTicks)} 收税，每座 ${rule.taxPerBuilding} 金，每组另加 ${rule.taxPerCombination} 金`;
    const onDuty = officials.filter(o => o.targetEntityId != null).length;
    return `<section class="rl-sec${lead ? ' lead' : ''}">${list.length === 1 ? '' : head('坊区', `成坊 <b>${done}</b>/${list.length}`)}
      ${map || '<p class="rl-quiet">尚无坊区</p>'}
      <p class="rl-quiet sheet-rule">在同一 ${size}×${size} 格坊区内建齐一组，即可获得加成。</p>
      <ul class="rl-legend">${legend}</ul>
      <p class="rl-levy"><span>${icon('units','ward_official')}${officials.length ? `官吏在岗 <b>${onDuty}/${officials.length}</b>` : '未训练官吏'}</span>
        <span>累计税收 ${icon('controls','gold')}<b>${fmt(tax)}</b></span></p>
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
    const chips = list.map((g, i) => `<button type="button" class="rl-chip"${jump(places, g.entityIds[0])}>网 ${i + 1}<b>${g.entityIds.length}</b></button>`).join('');
    const compact = m.wards != null;
    const network = list.length ? `${list.length} 张网 · ${nodes} 个节点` : '未连接';
    const title = compact ? icon('controls','techTree') + '建筑联网' : '建筑联网';
    return `<section class="rl-sec">${head(title, network)}
      ${chips ? `<div class="rl-chips">${chips}</div>` : ''}
      ${compact || !chips ? `<p class="rl-quiet sheet-rule">同类建筑相距不超过 ${rule.linkRadiusTiles} 格即可自动联网。</p>` : ''}
      ${gifts ? `<p class="rl-foot sheet-rule">${gifts}。</p>` : ''}</section>`;
  }

  // ── 新月: the mercenary contracts on the market table ────────────────────────────────────────────
  function mercenary(m, r, places, lead) {
    const market = m.mercenary;
    if (!market) return '';
    const period = r?.mercenary?.refreshTicks ?? 1;
    const cards = market.offers.map(o => `<li><b>${fmt(o.goldCost)}<small> 金</small></b>
      <span>${o.units.map(u => `${name(u.unitDefId)}<i>×${u.count}</i>`).join('<br>')}</span></li>`).join('');
    return `<section class="rl-sec${lead ? ' lead' : ''}">${head('雇佣市场', `第 ${market.round + 1} 轮 · ${clock(market.ticksUntilRefresh)} 后换约`)}
      <div class="rl-refresh" style="--left:${(market.ticksUntilRefresh / period).toFixed(3)}"></div>
      ${cards ? `<ul class="rl-contracts">${cards}</ul>` : '<p class="rl-quiet">市场完工后开始挂出契约。</p>'}
      <p class="rl-foot">选中市场雇佣，契约到期整批更换。</p></section>`;
  }

  // ── 霜狼: fame, the hero's price, landings ───────────────────────────────────────────────────────
  function fame(m, r, places, lead) {
    const f = m.fame, rule = r?.fame;
    if (!f) return '';
    const cost = rule?.heroFameCost ?? 0;
    const hero = rule ? `<div class="rl-meter" style="--fill:${Math.min(1, f.balance / Math.max(1, cost)).toFixed(3)}"><span>召唤${name(rule.heroDefId)}</span><b>${f.balance >= cost ? '名望已够' : `还差 ${fmt(cost - f.balance)}`}</b></div>` : '';
    const landing = m.landingCount != null ? `<p class="rl-line">长船登陆 <b>${fmt(m.landingCount)}</b> 次${m.landingBuffs?.length ? `，<b>${m.landingBuffs.length}</b> 人正借登陆冲势` : ''}。</p>` : '';
    return `<section class="rl-sec${lead ? ' lead' : ''}">${head('名望', `累计 ${fmt(f.earned)}`)}
      <p class="rl-figure"><b>${fmt(f.balance)}</b><span>可用名望</span></p>${hero}
      <dl class="rl-stats">${stat('袭掠', fmt(f.raidCount))}${stat('英雄事迹', fmt(f.heroDeeds))}</dl>${landing}</section>`;
  }

  function veterans(m, r, places) {
    const list = m.veterans, rule = r?.veterancy;
    if (!list || !rule) return '';
    const ranks = rule.rankNames.map((label, i) => ({ label, count: list.filter(v => v.rank === i).length, need: i ? rule.thresholds[i - 1] : 0 }));
    const most = Math.max(1, ...ranks.map(k => k.count));
    const ladder = ranks.map(k => `<li style="--h:${(k.count / most).toFixed(3)}"><i></i><b>${k.count}</b><span>${esc(k.label)}</span><small>${k.need ? `参战 ${k.need}` : '新兵'}</small></li>`).join('');
    const named = [...list].filter(v => v.rank > 0).sort((a, b) => b.rank - a.rank || b.participations - a.participations).slice(0, 4)
      .map(v => `<li><button type="button"${jump(places, v.entityId)}><span>${esc(v.name ?? `#${v.entityId}`)}</span><em>${esc(rule.rankNames[v.rank] ?? '')}</em><b>${v.participations} 战</b></button></li>`).join('');
    return `<section class="rl-sec">${head('老兵', `${list.filter(v => v.rank > 0).length} 人有军阶`)}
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
      return arc(a0 + 1.5, a1 - 1.5, PHASE[p.id]?.[1] ?? 'var(--gold)', p.id === now.id);
    }).join('');
    const angle = from / total * 360;
    const current = phases.find(p => p.id === now.id);
    const list = phases.map(p => `<li class="${p.id === now.id ? 'now' : ''}" style="--phase:${PHASE[p.id]?.[1] ?? 'var(--gold)'}"><span>${PHASE[p.id]?.[0] ?? esc(p.id)}</span><b>献祭 ×${(p.tributeDurationBps / 10000).toFixed(1)}</b></li>`).join('');
    return `<section class="rl-sec${lead ? ' lead' : ''}">${head('日相', `${clock(now.remainingTicks)} 后入${PHASE[next(phases, now.id)]?.[0] ?? '下一相'}`)}
      <div class="rl-sun"><svg viewBox="-60 -60 120 120" aria-hidden="true">${arcs}
        <line class="needle" x1="0" y1="0" x2="${(Math.sin(angle * Math.PI / 180) * 46).toFixed(2)}" y2="${(-Math.cos(angle * Math.PI / 180) * 46).toFixed(2)}"/><circle class="hub" r="3.5"/></svg>
        <div><p class="rl-figure"><b>${PHASE[now.id]?.[0] ?? esc(now.id)}</b><span>献祭用时 ×${((current?.tributeDurationBps ?? 10000) / 10000).toFixed(1)}</span></p><ul class="rl-phases">${list}</ul></div></div>
      <p class="rl-foot">神殿加层的用时随日相伸缩：正午最快，长夜最慢。</p></section>`;
  }
  const next = (phases, id) => phases[(phases.findIndex(p => p.id === id) + 1) % phases.length]?.id;
  function arc(a0, a1, ink, on) {
    const p = a => [Math.sin(a * Math.PI / 180) * 50, -Math.cos(a * Math.PI / 180) * 50].map(v => v.toFixed(2)).join(' ');
    return `<path class="${on ? 'on' : ''}" style="--phase:${ink}" d="M ${p(a0)} A 50 50 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${p(a1)}"/>`;
  }

  function captives(m, r, places) {
    const list = m.captives, totals = m.captureTotals;
    if (!list && !totals) return '';
    const held = (list ?? []).filter(c => c.status === 'held').length, led = (list ?? []).filter(c => c.status === 'escorting').length;
    return `<section class="rl-sec">${head('俘虏', `押送 ${led} · 关押 ${held}`)}
      <dl class="rl-stats">${stat('擒获', fmt(totals?.captured))}${stat('献上', fmt(totals?.delivered))}${stat('被救走', fmt(totals?.rescued))}${stat('换物资', fmt(totals?.redeemed))}${stat('劳役', fmt(totals?.laborers))}</dl>
      <p class="rl-foot">敌兵生命低于 ${Math.round((r?.capture?.hpThresholdBps ?? 2000) / 100)}% 时可被擒；选中神殿处置关押的俘虏。</p></section>`;
  }

  function temples(m, r, places) {
    const list = m.temples, stages = r?.stagedBuilding?.stages;
    if (!list || !stages) return '';
    const rows = list.map(t => {
      const pips = stages.map((_, i) => `<i class="${i < t.level ? 'on' : t.remainingTicks != null && i === t.level ? 'rising' : ''}"></i>`).join('');
      const step = stages[t.level];
      const note = t.remainingTicks != null ? `加层中，${clock(t.remainingTicks)}` : step ? `下一层：俘虏 ${step.captives} · ${bundle(step.resources)}` : '已建到顶层';
      return `<li><button type="button"${jump(places, t.entityId)}><span class="rl-tiers">${pips}</span><em>${note}</em></button></li>`;
    }).join('');
    return `<section class="rl-sec">${head('阶梯神殿', `${list.length} 座`)}${rows ? `<ul class="rl-rows">${rows}</ul>` : '<p class="rl-quiet">建起神殿后，用俘虏与物资一层层加高。</p>'}</section>`;
  }

  // ── 紫宸: subversion, theme districts, the walls' tier ───────────────────────────────────────────
  function subvert(m, r, places, lead) {
    const s = m.subvert;
    if (!s) return '';
    const quotes = s.quotes.slice(0, 5).map(q => `<li><span>${SUBVERT[q.mode] ?? esc(q.mode)}</span><b>${fmt(q.goldCost)}<small> 金</small></b></li>`).join('');
    return `<section class="rl-sec${lead ? ' lead' : ''}">${head('收买', `已出手 ${fmt(s.uses)} 次`)}
      <dl class="rl-stats wide">${stat('倒戈', fmt(s.defections))}${stat('买来停战', fmt(s.truces))}</dl>
      ${quotes ? `<ul class="rl-quotes">${quotes}</ul>` : '<p class="rl-quiet">眼下没有可收买的目标。选中敌军、雇佣兵或中立据点即可出价。</p>'}</section>`;
  }

  function districts(m, r, places) {
    const list = m.districts, rule = r?.district;
    if (!list || !rule) return '';
    const rows = list.map(d => `<li><button type="button"${jump(places, d.entityId)}><span>军区驻所</span>
      <em>${d.entityIds.length ? `已征 ${d.entityIds.length} 人在役` : `可征${name(d.unitDefId)} ${rule.unitCount} 名 · ${bundle(d.cost)}`}</em></button></li>`).join('');
    const f = r?.fortification, tier = m.fortificationTier;
    const walls = tier == null || !f ? '' : tier > 0
      ? `<p class="rl-line">城防 <b>第 ${tier} 级</b>：城墙、城门与塔楼生命 ${pct(f.hpPctPerAge * 100 * tier)}，护甲 +${f.armorPerAge * tier}。</p>`
      : `<p class="rl-line">城防尚未加固：每晋升一个时代，城墙、城门与塔楼生命 ${pct(f.hpPctPerAge * 100)}，护甲 +${f.armorPerAge}。</p>`;
    return `<section class="rl-sec">${head('军区', `已征召 ${fmt(m.districtLevies)} 次`)}
      ${rows ? `<ul class="rl-rows">${rows}</ul>` : '<p class="rl-quiet">建起军区驻所，就能就地征召本地兵。</p>'}${walls}
      <p class="rl-foot">本地兵出了驻所 ${rule.radiusTiles} 格，攻击 ${pct(-rule.outsideAttackBps)}。</p></section>`;
  }

  // ── 赤铁: the production line from mine to armoury ──────────────────────────────────────────────
  function chain(m, r, places, lead) {
    const c = m.chain;
    if (!c) return '';
    const rails = m.rails ?? [];
    const running = rails.filter(x => RAIL[x.status]?.[1] === 'ok').length;
    const hot = c.foundries.filter(f => FOUNDRY[f.status]?.[1] === 'ok').length;
    const tone = (ok, all) => !all ? 'stop' : ok === all ? 'ok' : ok ? 'warn' : 'stop';
    const stations = [['矿场', `${fmt(rails.reduce((n, x) => n + x.cargo, 0))} 在途`, tone(running, rails.length)],
      ['木轨', `${running}/${rails.length} 在跑`, tone(running, rails.length)],
      ['炉坊', `${hot}/${c.foundries.length} 开炉`, tone(hot, c.foundries.length)],
      ['军械坊', `${fmt(c.arms)} 甲械`, c.arms > 0 ? 'ok' : 'warn']];
    const line = stations.map(([label, figure, t]) => `<li data-tone="${t}"><i></i><span>${label}</span><b>${figure}</b></li>`).join('');
    const furnaces = c.foundries.map(f => `<li><button type="button"${jump(places, f.entityId)}><span>炉坊</span>
      <em data-tone="${FOUNDRY[f.status]?.[1] ?? 'warn'}">${FOUNDRY[f.status]?.[0] ?? esc(f.status)}${f.connectedArmory ? '' : ' · 未连军械坊'}</em><b>矿 ${f.ore} · 械 ${f.arms}</b></button></li>`).join('');
    const tracks = rails.map(x => `<li><button type="button"${jump(places, x.buildingId)}><span>木轨</span>
      <em data-tone="${RAIL[x.status]?.[1] ?? 'warn'}">${RAIL[x.status]?.[0] ?? esc(x.status)}</em><b>载矿 ${x.cargo}</b></button></li>`).join('');
    return `<section class="rl-sec${lead ? ' lead' : ''}">${head('加工链')}
      <ol class="rl-line-diagram">${line}</ol>
      <dl class="rl-stats">${stat('出炉', fmt(c.produced))}${stat('入库', fmt(c.delivered))}${stat('耗用', fmt(c.spent))}${stat('换装', fmt(c.refitted))}</dl>
      ${furnaces || tracks ? `<ul class="rl-rows">${furnaces}${tracks}</ul>` : ''}
      <p class="rl-foot">木轨逐格相连，斜角不通。接通矿脉即配车。行会军械坊须与炉坊共边，甲械才能入库。</p></section>`;
  }

  function workshop(m, r) {
    const p = m.patents, recipes = r?.refit?.recipes ?? [];
    if (!p && !recipes.length) return '';
    const rows = recipes.map(x => `<li><span>${name(x.fromDefId)} → ${name(x.toDefId)}</span><b>甲械 ${x.arms}${bundle(x.resources) ? ` · ${bundle(x.resources)}` : ''}</b></li>`).join('');
    return `<section class="rl-sec">${head('专利与换装', p ? `已研发 ${fmt(p.researched)} 项` : '')}
      ${p ? `<dl class="rl-stats wide">${stat('可用专利', fmt(p.balance))}${stat('累计专利', fmt(p.earned))}</dl>` : ''}
      ${rows ? `<ul class="rl-quotes">${rows}</ul><p class="rl-foot">选中行会军械坊旁的士兵查看换装选项${m.refits?.length ? `，当前有 ${m.refits.length} 项` : ''}。</p>` : ''}</section>`;
  }

  return { wards, networks, mercenary, fame, veterans, solar, captives, temples, subvert, districts, chain, workshop };
}
