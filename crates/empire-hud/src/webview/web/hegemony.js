import { visibleFronts } from './fronts.js';
import { seatTitle } from './court.js';
import { closeSheet, openSheet, rulesHeading, toggleRules } from './sheets.js';
import { engraving } from './engraving.js';
import { seal } from './heraldry.js';
import { victoryArt } from './victory-art.js';
import { account, bindCaption, duration, mark, spoils, standards } from './victory-marks.js';
import { fmt } from './realm-parts.js';
import { battleStanding, province as units, timeAt, ticksPerSecond, controlReport, guardPosts, tradeBreak, tradeAdvice, counterFlag, rallyRange, tradeLead, raceCounter, clockGroups, dialAction, directRange, trader, lastWatch, underPeace } from './race-reading.js';

// Public deadlines and private standing for the three timed victory routes.
// A chip beside the crown fills two hairlines with this seat's standing; a banner under the bar names the
// clock closest to running out (the browser client's #victory-countdown, ported); the chip or the banner
// opens a ledger with the targets, the seat's standing and every running clock.
//
// In: state.hegemonyProgress = { economy: { guardedTradeRoutes, wealth, heldTicks }, diplomacy:
//       { controlledRegionMilli?, controlledRegions, totalRegions, heldTicks? } } and state.hegemony = { canTrade?, targets: { routes, wealth,
//       economyHold, regionPermille, diplomacyHold, leadDecay?, councilTick? }, clocks: [{ playerId, civ, relation: own|ally|enemy,
//       economy?, diplomacy?, battle? }] }, clocks in ticks left. A map without hegemony sends neither.

const ROUTE = { battle: '战场征服', economy: '经济称霸', diplomacy: '领土称霸' };
const WHO = { own: '我方', ally: '盟友', enemy: '敌方' };
const leaderTitle = (state, row) =>
  seatTitle(state.diplomacy, row.playerId, row.civ || WHO[row.relation], WHO[row.relation]);
const HINT = {
  own: '守住到期即胜。',
  ally: '只有固定同队才能同胜，临时结盟不算。',
  enemy: { battle: '夺旗追平，战场计时立即清零，战功保留。', economy: '袭扰其商路或压低其库存可以打断。', diplomacy: '夺回其控制的地区可以打断。' },
};

const share = (have, need) => (need > 0 ? Math.min(1, Math.max(0, have / need)) : 0);

// A near miss (e.g. 13,999 / 14,000) must never be labelled 100%.
const progress = ratio => ratio >= 1 ? 100 : Math.min(99, Math.round(ratio * 100));
const controlRace = t => t.regionPermille && t.diplomacyHold && !t.routes && !t.wealth;
// A missing capture report can mean fog, not a free point.
const openPoint = r => r.capture && r.controllerPlayerId == null && r.ownerPlayerId == null;
const openTradePost = r => openPoint(r) && r.values.some(v => v.kind === 'trade_chokepoint');

// The banner and the embassy must agree on the leading clock, including ties.
export function hegemonyClocks(state) {
  const rows = [];
  if (state?.outcome) return rows;
  for (const c of state?.hegemony?.clocks ?? []) {
    for (const route of ['battle', 'economy', 'diplomacy']) {
      if (Number.isFinite(c[route])) rows.push({ ...c, route, left: c[route] });
    }
  }
  return rows.sort((a, b) => a.left - b.left || Number(b.route === 'battle') - Number(a.route === 'battle') || a.playerId - b.playerId || Number(a.route === 'diplomacy') - Number(b.route === 'diplomacy'));
}

export function createHegemony({ esc, send, onLayout, sectors = () => [] }) {
  const $ = id => document.getElementById(id);
  const chip = $('hegemony-chip'), banner = $('victory-countdown'), ledger = $('hegemony-ledger');
  ledger.insertAdjacentHTML('afterbegin', rulesHeading('霸业'));
  const content = ledger.querySelector('.sheet-scroll');
  const caption = bindCaption(ledger);
  for (const route of ledger.querySelectorAll('.heg-route')) {
    route.insertAdjacentHTML('afterbegin', victoryArt[route.dataset.route]);
  }
  // Keep a pressed map link alive as the treasury and clock tick independently.
  const section = selector => {
    const node = ledger.querySelector(selector);
    const picture = node.querySelector('.heg-art');
    const body = picture ? document.createElement('div') : node;
    if (picture) node.append(body);
    let previous;
    return html => {
      if (html === previous) return;
      const key = node.querySelector(':focus')?.dataset;
      const focus = key?.cart != null ? `[data-cart="${key.cart}"]` : key?.region != null ? `[data-region="${key.region}"]`
        : key?.scout != null ? `[data-scout="${key.scout}"]` : key?.mark ? `[data-mark="${key.mark}"]` : null;
      node.hidden = !html;
      body.innerHTML = html;
      previous = html;
      if (focus != null) node.querySelector(focus)?.focus({ preventScroll: true });
      return true;
    };
  };
  const economyRoute = ledger.querySelector('[data-route="economy"]');
  const updateBattle = section('[data-route="battle"]');
  const updateBudget = section('.heg-budget');
  const updateWatch = section('.heg-watch');
  const updateDiplomacy = section('[data-route="diplomacy"]');
  const updateClocks = section('.heg-clocks');
  let timers = [], bannerFace, bannerClock, retreatUntil = 0;
  let state = null;
  const clockOf = ticks => timeAt(ticks, state, true);
  const elapsed = ticks => timeAt(ticks, state);

  function standing() {
    const t = state.hegemony.targets ?? {}, p = state.hegemonyProgress;
    const routes = p?.economy.guardedTradeRoutes ?? 0, wealth = p?.economy.wealth ?? 0;
    const total = p?.diplomacy.totalRegions ?? 0;
    // Old snapshots carried only whole regions. All new views use exactly
    // the same thousandths and denominator as the simulation.
    const held = p?.diplomacy.controlledRegionMilli ?? (p?.diplomacy.controlledRegions ?? 0) * 1000;
    const needRegions = total * (t.regionPermille ?? 0);
    // A tie can fill both control quotas without earning either seat any time.
    // Only banked credit measures progress. The projected clock includes future acceleration.
    const bank = p?.diplomacy.heldTicks ?? 0;
    const convened = t.councilTick && state.tick >= t.councilTick;
    // The race and hostile clocks are public. Only our own advice depends on the roster.
    const noCaravan = !!t.routes && state.hegemony.canTrade === false;
    // Capture is absent in fog. Only a completed leg of our own cart
    // marks a post, not every unguarded province that we control.
    const gap = !noCaravan && routes < t.routes && !state.matchEnded && !state.outcome && !state.defeated
      ? state.regions?.find(r => r.capture?.tradeGuarded === false) : undefined;
    return {
      t, routes, wealth, held, total, needRegions, bank, convened, noCaravan, gap,
      economy: t.routes || t.wealth ? Math.min(t.routes ? share(routes, t.routes) : 1,
        t.wealth ? share(wealth, t.wealth) : 1) : 0,
      diplomacy: t.leadDecay ? share(bank, t.diplomacyHold) : share(held, needRegions),
    };
  }

  function renderChip(s, rows) {
    chip.style.setProperty('--economy', String(s.economy));
    chip.style.setProperty('--diplomacy', String(s.diplomacy));
    const tone = rows[0]?.relation ?? '';
    if (chip.dataset.tone !== tone) chip.dataset.tone = tone;
    const economy = s.noCaravan ? '无商车' : `经济 ${progress(s.economy)}%`;
    const army = s.t.battle ? ` · 战功 ${state.raceReading?.battle?.points ?? 0}/${s.t.battle.target}` : '';
    const label = `霸业${army} · ${economy} · 控地 ${progress(s.diplomacy)}%`;
    if (chip.getAttribute('aria-label') !== label) chip.setAttribute('aria-label', label);
  }

  function renderBanner(rows, { t, gap, noCaravan, convened, held, needRegions }) {
    const first = rows[0], TPS = ticksPerSecond(state);
    const urgent = first?.relation === 'enemy' && first.left <= 60 * TPS;
    const final = String(urgent && first.left <= 15 * TPS);
    if (banner.dataset.urgent !== String(urgent)) banner.dataset.urgent = String(urgent);
    if (banner.dataset.final !== final) banner.dataset.final = final;
    if (urgent) banner.style.setProperty('--remaining', String(Math.max(0, first.left) / (60 * TPS)));
    const watching = state.observing || state.review;
    if (!first && watching) { banner.hidden = true; return; }
    if (!first && state.tick < retreatUntil && !state.matchEnded && !state.outcome && !state.defeated) {
      banner.hidden = false;
      if (banner.dataset.tone !== '') banner.dataset.tone = '';
      const html = `${flag}<span id="victory-objective">对手计时中断</span><small>进度逐步回退 · 继续守旗</small>`;
      if (bannerFace !== html) { bannerFace = html; banner.innerHTML = html; bannerClock = null; }
      return;
    }
    if (!first && gap) {
      // The linked right-hand alert (or the escort path) already names this
      // post. Reserve the central dial for a countdown, not a second alarm.
      if (state.diplomacy && gap.captureTile) { banner.hidden = true; return; }
      banner.hidden = false;
      if (banner.dataset.tone !== '') banner.dataset.tone = '';
      const html = `${caravan}<span id="victory-objective">护商 · ${esc(gap.name)}</span><small class="missing-watch">${gap.controllerPlayerId === state.playerId ? '旗下缺守军' : '先夺回商路旗'}</small>`;
      if (bannerFace !== html) { bannerFace = html; banner.innerHTML = html; bannerClock = null; }
      return;
    }
    if (!first) {
      // A visible trade crossing offers a second opening. Explored land
      // alone never tells us whether there are soldiers on its flag.
      const playing = !state.outcome && !state.matchEnded && !state.defeated;
      const trade = !noCaravan && t.routes && t.economyHold;
      const control = controlRace(t) || (noCaravan && t.regionPermille && t.diplomacyHold);
      const open = playing && (trade || control)
        ? (state.regions ?? []).filter(trade ? openTradePost : openPoint) : [];
      if (playing && !state.trial && open.length !== 1 && held > 1000 && held < needRegions && sectors().length) {
        banner.hidden = false;
        if (banner.dataset.tone !== '') banner.dataset.tone = '';
        const html = `${flag}<span id="victory-objective">控地还差 ${units(needRegions-held)} 区</span><small>派兵探查「?」牧场</small>`;
        if (bannerFace !== html) { bannerFace = html; banner.innerHTML = html; bannerClock = null; }
        return;
      }
      banner.toggleAttribute('hidden', open.length !== 1 || !!state.trial);
      if (!banner.hidden) {
        if (banner.dataset.tone !== '') banner.dataset.tone = '';
        const goal = t.leadDecay ? (convened ? '领先进度 ×2' : '争取领先') : `守住 ${t.regionPermille / 10}% 地区`;
        const html = trade
          ? `${caravan}<span id="victory-objective">护商 · ${esc(open[0].name)}</span><small>驻军守旗，商车通行</small>`
          : `${flag}<span id="victory-objective">争夺${esc(open[0].name)}</span><small>驻军夺旗 · ${goal}</small>`;
        if (bannerFace !== html) { bannerFace = html; banner.innerHTML = html; bannerClock = null; }
      }
      return;
    }
    banner.hidden = false;
    if (banner.dataset.tone !== first.relation) banner.dataset.tone = first.relation;
    const realm = state.diplomacy?.seats?.find(c => c.playerId === first.playerId);
    const crest = realm?.civId ?? state.diplomacy?.rivals?.find(c => c.playerId === first.playerId)?.civId
      ?? (first.playerId === state.playerId ? state.civId : undefined);
    const who = leaderTitle(state, first);
    const sameFront = first.route !== 'economy' && first.relation === 'enemy' && state.diplomacy
      && !state.trial ? visibleFronts(state)[0] : undefined;
    const move = raceCounter(state, first, sameFront);
    const target = urgent && move?.name && counterFlag(state, first);
    const march = target && state.hegemony.march?.[target.id];
    // Straight line to the flag centre, not an ETA or a claim that
    // entering the capture radius sooner is impossible.
    const late = march && march[0] > Math.ceil(first.left / TPS);
    const title = move?.name ? ` title="${esc(move.verb + move.name)}"` : '';
    const reply = move ? `<small class="missing-watch"${title}>${esc(late ? `旗心直线 ${march[0]} 秒 · 换近军` : dialAction(move, first.route))}</small>` : '';
    const nextRace = rows[1];
    const second = nextRace ? (nextRace.playerId === first.playerId ? '' : leaderTitle(state, nextRace) + ' · ')
      + ROUTE[nextRace.route] + (rows.length > 2 ? ' 等 ' + (rows.length - 1) + ' 项' : '') : '';
    const more = reply + (second ? `<small class="also-running">另有：${esc(second)}</small>` : '');
    const task = controlRace(t) && first.route === 'diplomacy'
      ? (watching || first.relation === 'enemy' ? '控地领先' : '守住领地') : ROUTE[first.route];
    // At 8x the seconds change eight times a second. Keep the SVG seal,
    // shadows and labels mounted until the actual leading clock changes.
    const face = JSON.stringify([crest, who, task, more]);
    if (face !== bannerFace) {
      bannerFace = face;
      banner.innerHTML = `${crest ? seal(crest, 24) : ''}<span id="victory-objective" title="${esc(who)}">${esc(who)}</span>
      <small>${task}</small><time id="victory-clock"></time>${more}`;
      bannerClock = banner.querySelector('time');
    }
    const text = clockOf(first.left);
    if (bannerClock.textContent !== text) bannerClock.textContent = text;
  }

  const caravan = engraving('units', 'trade_cart'), treasury = engraving('buildings', 'treasury_vault');
  const flag = engraving('controls', 'rally');
  function survey(total) {
    if (!total || state.trial || state.observing || state.review) return '';
    const known = state.regions?.length ?? 0;
    if (known >= total) return '';
    const flanks = sectors();
    const links = flanks.map(s =>
      `<button type="button" data-scout="${s.id}" title="${esc(s.label)} · 仅定位搜索方向">${engraving('controls','compass')}${esc(s.label)} ↗</button>`).join('');
    const explored = mark('known', `探明 ${known}/${total} 处旗位 · 派斥候探查迷雾`,
      engraving('controls','vision') + `${known}/${total}`);
    return `<div class="heg-frontier heg-survey">${explored}${links}</div>`;
  }

  function frontier(rows, linked) {
    const me = state.playerId;
    const rival = rows.find(r => r.relation === 'enemy' && r.route !== 'economy')?.playerId;
    const links = (state.regions ?? []).flatMap((r, i) => {
      if (me == null || linked.has(r)) return [];
      if (openPoint(r)) {
        return [{ priority: 1, html:
          `<button type="button" data-region="${i}" title="定位到${esc(r.name)}">${esc(r.name)}<span>${r.capture.contested ? '争夺中' : '无主'} ↗</span></button>` }];
      }
      if (r.controllerPlayerId == null) return [];
      const own = r.controllerPlayerId === me;
      const lost = !own && r.ownerPlayerId === me;
      const threat = r.controllerPlayerId === rival;
      const occupation = own && r.occupiedValuePermille != null;
      if (!lost && !threat && !occupation) return [];
      const label = !r.capture ? state.observing || state.review ? '旧报' : '旧报 · 复探' : lost ? '失地' : threat ? '对手控制' : `占领 ${units(r.occupiedValuePermille)} 区`;
      return [{ priority: lost ? 0 : threat ? 1 : 2, html:
        `<button type="button" data-region="${i}" title="定位到${esc(r.name)}">${esc(r.name)}<span>${label} ↗</span></button>` }];
    });
    const nearby = links.sort((a, b) => a.priority - b.priority).slice(0, 2);
    return nearby.length ? `<div class="heg-frontier">${nearby.map(r => r.html).join('')}</div>` : '';
  }

  function tradeCounter(row, linked, watching) {
    const best = tradeLead(state, row, linked);
    const cart = trader(state, row);
    const intercept = cart ? `<button type="button" data-cart="${cart.id}" data-seat="${row.playerId}" title="仅定位眼前的商车。按选中军队直线估算，不含车的后续移动、绕行和交战。">
      发现商车<span>${watching ? '定位' : underPeace(state, row) ? '和平 · 查看' : '定位拦截'}${directRange(cart.march)} ↗</span></button>` : '';
    if (!best) return intercept;
    const { i, r, market } = best;
    linked.add(r);
    const search = (watching || underPeace(state, row) ? '' : '侦察') + (market ? '商驿' : '关口');
    return intercept + `<button type="button" data-region="${i}" title="查看旗位，寻找过往商车。不是已确认的商路。">${esc(r.name)}<span>${search}${r.capture ? '' : '（旧报）'}${rallyRange(state, r)} ↗</span></button>`;
  }

  // Only known flag positions; a stale report calls for scouting, not a
  // promise that a hidden unit will still be there.
  function counter(row, linked, watching) {
    const g = counterFlag(state, row);
    if (!g) return tradeCounter(row, linked, watching);
    const home = g.ownerPlayerId === state.playerId;
    const priority = g.capture?.tradeGuarded === false;
    const task = !g.capture ? (watching ? '旧报' : '旧报 · 复探')
      : watching ? (priority ? '商路旗' : '控制中') : underPeace(state, row) ? '和平 · 查看'
      : priority ? (home ? '收复商路旗' : '夺取商路旗')
      : home ? '收复本土' : '争夺旗位';
    return `<button type="button" data-region="${state.regions.indexOf(g)}" title="按选中军队的基础速度与直线距离估算，不含绕路和战斗。">
      ${esc(g.name)}<span>${task}${rallyRange(state, g)} ↗</span></button>`;
  }

  function renderLedger(s, rows) {
    if (ledger.hidden || ledger.querySelector('button:active')) return;
    const { t, gap } = s;
    const watching = state.observing || state.review;
    const route = (key, body, hold) => {
      const timer = duration(key, clockOf(hold), key === 'diplomacy' && t.leadDecay);
      return `<div class="heg-route-head"><h3>${ROUTE[key]}</h3>${timer}</div>${body}`;
    };
    const queued = state.raceReading?.queueTicks > 0;
    const posts = guardPosts(state);
    const interruption = tradeBreak(state);
    const adviceAtFlag = gap?.controllerPlayerId === state.playerId ? '派兵到商路旗旁坚守。' : '夺下商路旗后，留兵驻守。';
    const guidance = watching ? '' : gap ? adviceAtFlag
      : queued ? '商车短停，计时暂停。超过一秒会重新计时。'
      : s.routes < t.routes ? tradeAdvice(state.raceReading)
      : s.wealth < t.wealth ? `库存还差 ${fmt(t.wealth - s.wealth)}，留足资源。`
      : '保持通商，支出后库存也要达标。';
    const warning = queued ? '商车短停 · 暂停计时' : '';
    const alternate = t.regionPermille ? '夺旗控地，截击敌方商车。' : '截击敌方商车，打断通商。';
    const economy = s.noCaravan
      ? `<div class="heg-route-head"><h3>${ROUTE.economy}</h3><span>无商车</span></div>`
        + (watching ? '' : `<p class="heg-guide sheet-rule">${alternate}</p>`)
      : t.routes || t.wealth ? route('economy',
      `<div class="heg-accounts">${t.routes ? account('caravan', caravan, '受护商路', s.routes, t.routes) : ''}
        ${t.wealth ? account('stock', treasury, '四种库存合计', s.wealth, t.wealth) : ''}</div>
       ${warning ? `<p class="heg-warning">${warning}</p>` : ''}${interruption ? `<p class="heg-interruption">${interruption}</p>` : ''}<p class="heg-guide sheet-rule">${guidance}</p>`,
      t.economyHold) : '';
    const advice = state.regions?.some(r => r.occupiedValuePermille != null && r.occupiedValuePermille < 1000)
      ? '占领地折算，签约割让后计全额。'
      : watching ? '驻守旗下且无敌军时才能占领。' : '排除敌军，驻守旗下。路过不算占领。';
    const active = rows.some(r => r.route === 'diplomacy' && r.relation === 'own');
    const council = !t.councilTick ? '' : s.convened ? '会盟中，领先时进度翻倍'
      : clockOf(t.councilTick) + ' 会盟后，领先时进度翻倍';
    const claim = '持平回退，丢掉领先或跌破门槛回退更快。';
    const control = t.leadDecay ? `${advice}${claim}`
      : `本国与藩属合计。${advice}`;
    const adviceFor = r => underPeace(state, r) ? '目前和平，先调兵警戒。' : r.route === 'diplomacy' && t.leadDecay
      ? '夺旗追平，敌方进度逐步回退，不会立刻清零。' : HINT.enemy[r.route];
    // A known flag and a possible trading post can be the same place.
    // Reserve the confirmed flag first, irrespective of which clock leads.
    const linked = new Set(rows.map(r => counterFlag(state, r)).filter(Boolean));
    const cost = !watching && lastWatch(state);
    const running = rows.length ? `<ul>${clockGroups(rows).map(group => {
      const [r] = group;
      const seat = state.diplomacy?.seats?.find(c => c.playerId === r.playerId);
      const civ = r.playerId === state.playerId ? state.civId : seat?.civId
        ?? state.diplomacy?.rivals?.find(c => c.playerId === r.playerId)?.civId;
      const name = leaderTitle(state, r);
      const hints = new Set(group.map(race => race.relation === 'enemy' ? adviceFor(race) : HINT[race.relation]));
      const clocks = group.map(({route}) => {
        const icon = route === 'battle' ? engraving('controls','swords') : route === 'diplomacy' ? flag : t.routes ? caravan : treasury;
        return `<span>${icon}${ROUTE[route]}</span><time title="保持当前条件，最快称霸所需时间"></time>`;
      }).join('');
      return `<li data-tone="${r.relation}">
        <div class="heg-runner">${seal(civ, 34)}<b>${esc(name)}</b>${clocks}</div>
        ${watching ? '' : `<p class="sheet-rule">${[...hints].join('')}</p>`}
        ${[...new Set(group.map(race => counter(race, linked, watching)))].join('')}</li>`;
    }).join('')}</ul>${cost ? `<p class="heg-warning">${esc(cost)}</p>` : ''}` : '<p class="heg-quiet sheet-rule">任一路线倒计时结束，即可称霸。</p>';
    const repair = posts.filter(p => !linked.has(state.regions[p.index])).map(p => {
      linked.add(state.regions[p.index]);
      return `<button type="button" data-region="${p.index}" data-staffed="${p.guarded}">
        ${esc(p.name)}<span>${p.text} ↗</span></button>`;
    }).join('') + (state.raceReading?.unconfirmedPost && (gap || queued || s.routes >= t.routes)
      ? `<p class="heg-guide">部分路段失去视野${watching ? '。' : '，派斥候复查。'}</p>` : '');
    const { quota, status, met } = controlReport(state, s, active);
    const diplomacy = t.regionPermille ? route('diplomacy', standards(s, status) +
      `<p class="heg-guide sheet-rule">旗权 ${units(s.held)}/${s.total} 区 · ${t.regionPermille/10}% · ${met || quota}。${status}。${control}${council ? '<br>' + council : ''}</p>` +
      frontier(rows, linked) + survey(s.total), t.diplomacyHold) : '';
    const rule = t.battle;
    const battle = rule && battleStanding(rule, state.raceReading?.battle, s.held, s.total);
    if (battle) {
      updateBattle(route('battle',
        spoils(rule, state.raceReading?.battle, s.held, s.total) +
        `<p class="heg-guide sheet-rule">${battle.record}<br>旗权 ${units(s.held)}/${units(rule.regionPermille * s.total)} 区。须歼敌，并夺敌旗或攻毁已完工的军事、武装建筑（含城镇中心）。每面敌旗只计一次。追平或跌破旗权线重新计时。</p>`,
        rule.holdTicks));
    } else updateBattle('');
    economyRoute.hidden = !economy;
    updateBudget(economy);
    // A deposit between mouse-down and mouse-up must not remove the map link.
    updateWatch(repair);
    updateDiplomacy(diplomacy);
    const credit = ledger.querySelector('.heg-credit');
    if (credit && credit.textContent !== elapsed(s.bank)) credit.textContent = elapsed(s.bank);
    const enemy = rows.find(row => row.relation === 'enemy');
    caption(watching ? '' : enemy ? adviceFor(enemy) : gap ? adviceAtFlag
      : battle?.next ?? (t.regionPermille ? status : guidance));
    // A ticking clock must not replace the reconnaissance button mid-click.
    if (updateClocks(running)) timers = ledger.querySelectorAll('.heg-clocks time');
    timers.forEach((node, i) => {
      const value = clockOf(rows[i].left);
      if (node.textContent !== value) node.textContent = value;
    });
  }

  function toggle(open = ledger.hidden) {
    ledger.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) {
      render(state);
      // The alarm should open on the deadline, not below a scroll fold.
      // Don't move controls under a pressed pointer when new clocks start.
      const deadlines = ledger.querySelector('.heg-clocks');
      if (timers.length) content.prepend(deadlines);
      else content.append(deadlines);
      content.scrollTop = 0;
      openSheet(ledger, chip);
    }
    onLayout();
  }
  chip.addEventListener('click', () => toggle());
  banner.addEventListener('click', () => toggle(true));
  ledger.addEventListener('click', e => {
    if (e.target.closest('[data-disclose]')) return toggleRules(ledger, onLayout);
    if (e.target.closest('[data-close]')) return closeSheet(ledger, chip, toggle);
    const scout = e.target.closest('button[data-scout]')?.dataset.scout;
    if (scout) {
      const sector = sectors().find(s => s.id === scout);
      if (!sector) return render(state);
      send({ type: 'jump', x: sector.x, y: sector.y });
      toggle(false);
      return;
    }
    const seen = e.target.closest('button[data-cart]')?.dataset;
    if (seen) {
      const row = hegemonyClocks(state).find(r => r.playerId === Number(seen.seat) && r.route === 'economy');
      const cart = row && trader(state, row, Number(seen.cart));
      if (!cart) return render(state);
      send({ type: 'jump', x: cart.x / 1000, y: cart.y / 1000 });
      toggle(false);
      return;
    }
    const button = e.target.closest('button[data-region]');
    if (!button) return;
    const r = state.regions[Number(button.dataset.region)];
    if (!r) return;
    send({ type: 'jump', x: r.captureTile.x + .5, y: r.captureTile.y + .5 });
    toggle(false);
  });
  document.addEventListener('pointerdown', e => {
    if (!ledger.hidden && !e.target.closest('#hegemony-ledger, #hegemony-chip, #victory-countdown, #hud-alert-stack, #terms-card')) toggle(false);
  });

  function render(next) {
    const rows = hegemonyClocks(next);
    if (!state || !next?.hegemony?.targets?.leadDecay || state.playerId !== next.playerId
      || next.tick < state.tick || next.trial || next.observing || next.review || rows.length) {
      retreatUntil = 0;
    } else if (state.hegemony?.clocks?.some(c => c.relation === 'enemy' && Number.isFinite(c.diplomacy))) {
      retreatUntil = next.tick + 12 * ticksPerSecond(next);
    }
    state = next;
    const on = !!state?.hegemony?.targets;
    chip.toggleAttribute('hidden', !on);
    if (!on) { banner.toggleAttribute('hidden', true); if (!ledger.hidden) toggle(false); return; }
    const s = standing();
    renderChip(s, rows);
    renderBanner(rows, s);
    renderLedger(s, rows);
  }

  return { render, close: () => { if (!ledger.hidden) toggle(false); }, isOpen: () => !ledger.hidden };
}
