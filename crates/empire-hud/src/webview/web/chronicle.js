// The last page of a campaign. The host owns the result and the totals; there
// is no invented score, rank, comparison to hidden opponents or animated counter.
import { flagRecap } from './flag-recap.js';
import { civName } from './court.js';
import { engraving } from './engraving.js';
import { medal } from './field-icons.js';
import { seal } from './heraldry.js';
import { sprig } from './sheets.js';
import { journalPanel } from './journal.js';
import { ticksPerSecond, timeAt } from './race-reading.js';
import { chapterPanel } from './chapter-recap.js';
import { createVariations } from './next-campaign.js';

const REASON = {
  victory: {
    challenge: '守住了风磨渡。',
    challenge_timeout: '对手未能在限时内完成目标。',
    conquest: '征服胜利',
    battlefield_conquest: '战场征服 · 我方战功达标，并守住了旗权领先。',
    vassalage: '其余在场阵营已称臣。',
    surrender: '对方投降。',
    wonder: '我方奇观达成胜利条件。',
    relic: '我方守住圣物直至期满。',
    sacred_sites: '我方守住全部圣地直至期满。',
    regicide: '敌方君主阵亡。',
    economic_hegemony: '经济称霸 · 库存与商路持续达标。',
    diplomatic_hegemony: '领土称霸 · 我方控地进度达标。',
  },
  defeat: {
    challenge: '对手完成了挑战。',
    challenge_timeout: '时间已到，挑战未完成。',
    conquest: '对方取得征服胜利。',
    battlefield_conquest: '战场征服 · 对手战功达标，并守住了旗权领先。',
    vassalage: '我方成为藩属，胜利归宗主一方。',
    surrender: '我方投降。',
    wonder: '敌方奇观达成胜利条件。',
    relic: '敌方守住圣物直至期满。',
    sacred_sites: '敌方守住圣地直至期满。',
    regicide: '我方君主阵亡。',
    economic_hegemony: '经济称霸 · 对手的库存与商路先达标。',
    diplomatic_hegemony: '领土称霸 · 对手的控地进度先达标。',
  },
};

const RESOURCES = [['food', '食物'], ['wood', '木材'], ['gold', '黄金'], ['stone', '石材']];
const sumFormat = new Intl.NumberFormat('zh-CN');

// Keep real individual zeroes ("no losses" is meaningful), but don't
// spend a whole row on a blank ledger after an immediate resignation.
export function emptyResignation({ outcome, trial, summary }) {
  return !trial && outcome?.reason === 'surrender' && !!summary
    && RESOURCES.every(([id]) => summary.resourcesCollected?.[id] === 0)
    && [summary.unitsTrained, summary.unitsLost, summary.buildingsBuilt, summary.buildingsLost]
      .every(value => value === 0);
}

export function outcomeText(state) {
  const { outcome, raceReading } = state;
  if (outcome.reason === 'conquest' && outcome.result === 'defeat' && !state.matchEnded) {
    return '我方退出战局，其他势力仍在交战。';
  }
  if (outcome.reason === 'diplomatic_hegemony' && outcome.result === 'victory'
    && raceReading?.vassalMilli > 0 && state.hegemony?.clocks?.some(c =>
      c.playerId === state.playerId && c.diplomacy === 0)) {
    return `领土称霸 · 控地进度达标，藩属贡献了 ${raceReading.vassalMilli / 1000} 区旗权。`;
  }
  const battle = raceReading?.battle;
  if (outcome.reason === 'battlefield_conquest' && outcome.result === 'victory' && battle &&
    state.hegemony?.clocks?.some(c => c.playerId === state.playerId && c.battle === 0)) {
    return `战场征服 · 歼敌 ${battle.troops}，破营 ${battle.buildings}，夺旗 ${battle.flags}。以 ${battle.points} 战功守住旗权领先。`;
  }
  const summary = REASON[outcome.result]?.[outcome.reason] ?? '本局已结束。';
  const control = state.hegemonyProgress?.diplomacy;
  if (outcome.reason === 'diplomatic_hegemony' && outcome.result === 'defeat'
    && control?.controlledRegionMilli != null && state.regions && !state.observing) {
    const unknown = Math.max(0, control.totalRegions - state.regions.length);
    return summary + `我方终局旗权 ${control.controlledRegionMilli / 1000} 区`
      + (unknown ? `，还有 ${unknown} 处旗位未探明。` : '。');
  }
  return summary;
}

export function createChronicle({ survey, put, putHtml, onOrder, send, onLayout, review }) {
  const $ = id => document.getElementById(id);
  const panel = $('match-end'), chip = $('match-end-chip');
  const title = $('match-end-title'), reason = $('match-end-reason'), ledger = $('match-end-ledger');
  const watch = $('match-end-watch'), exit = $('match-end-exit');
  const watchLabel = watch.firstChild;
  watch.insertAdjacentHTML('afterbegin', engraving('controls', 'vision'));
  watch.insertAdjacentHTML('beforeend', '<kbd>Esc</kbd>');
  exit.insertAdjacentHTML('afterbegin', engraving('controls', 'lobby'));
  const rematch = document.createElement('div');
  rematch.className = 'chronicle-rematch';
  rematch.innerHTML = [
    ['again', 'patrol', '原局重赛', '原种子、原席位与难度'],
    ['swap', 'trade', '换边重赛', '沿用原种子，交换开局位置'],
    ['reroll', 'dice', '换种子', '保留文明与难度，换一个种子'],
  ].map(([id, mark, label, detail]) => `<button type="button" data-id="match/${id}"
    aria-label="${label}" data-ink="${label} · ${detail}">${engraving('controls', mark)}</button>`).join('');
  exit.before(rematch);
  const variations = createVariations(panel, rematch, onLayout);
  const retry = document.createElement('button');
  retry.type = 'button';
  retry.dataset.id = 'match/chapter';
  retry.innerHTML = engraving('controls', 'patrol') + '再试本章';
  retry.hidden = true;
  exit.before(retry);
  const study = document.createElement('button');
  study.id = 'match-end-review';
  study.type = 'button';
  study.innerHTML = engraving('controls', 'techTab') + '复盘练习';
  study.addEventListener('click', () => { show(true); review(); });
  exit.before(study);
  chip.setAttribute('aria-controls', panel.id);
  chip.setAttribute('aria-haspopup', 'dialog');
  panel.setAttribute('aria-describedby', reason.id);
  const front = document.createElement('header');
  front.className = 'chronicle-front';
  title.before(front);
  front.innerHTML = `<div class="chronicle-line">
    <span class="chronicle-seal"></span>
    <span class="chronicle-scribe"></span>
    <span class="chronicle-place"></span>
    <time data-ink="对局时长"></time>
  </div>`;
  const headline = document.createElement('div');
  headline.className = 'chronicle-headline';
  headline.append(title);
  headline.insertAdjacentHTML('beforeend', sprig);
  const flags = document.createElement('div');
  flags.className = 'flag-recap';
  front.append(headline, reason, flags);
  const stats = document.createElement('div');
  stats.className = 'chronicle-stats';
  ledger.before(stats);
  stats.append(ledger);
  ledger.insertAdjacentHTML('afterend', '<dl class="chronicle-stores" id="chronicle-stores" aria-label="各项采集量"></dl>');
  // The map caption can arrive after the last simulation snapshot.
  const map = $('map-name'), place = front.querySelector('.chronicle-place');
  const caption = () => {
    const name = map.textContent.replace(/\s*#\d+$/, '').trim();
    put(place, name === '战场舆图' ? '' : name);
  };
  new MutationObserver(caption).observe(map, { childList: true });
  caption();
  const crest = front.querySelector('.chronicle-seal');
  const scribe = front.querySelector('.chronicle-scribe'), time = front.querySelector('time');
  const stores = stats.querySelector('.chronicle-stores');
  let lastTotals;
  function writeTotals(summary) {
    const collected = summary?.resourcesCollected;
    const amounts = RESOURCES.map(([key]) => collected?.[key]);
    const key = [...amounts, summary?.unitsTrained, summary?.unitsLost,
      summary?.buildingsBuilt, summary?.buildingsLost].join('/');
    if (lastTotals === key && !ledger.hasAttribute('aria-label')) return;
    ledger.removeAttribute('aria-label');
    lastTotals = key;
    const total = amounts.every(Number.isFinite) ? amounts.reduce((a, b) => a + b, 0) : null;
    const cell = (name, n, mark, resource = false) => !Number.isFinite(n) ? '' :
      `<div data-ink="${name}" tabindex="0"><dt aria-label="${name}">${resource ? engraving('controls', mark) : medal(mark) + name}</dt>
        <dd>${sumFormat.format(n)}</dd></div>`;
    putHtml(ledger, cell('采集总量', total, 'market')
      + cell('训练单位', summary?.unitsTrained, 'army') + cell('损失单位', summary?.unitsLost, 'banner')
      + cell('建成建筑', summary?.buildingsBuilt, 'homes') + cell('损失建筑', summary?.buildingsLost, 'ruin'));
    putHtml(stores, total === 0 ? '' : RESOURCES.map(([id, name], i) =>
      cell(name, amounts[i], id, true)).join(''));
  }

  const journal = journalPanel(panel, { send, watch: () => show(true), onLayout });
  const totals = chapterPanel(stats, ledger, writeTotals, putHtml, onLayout);
  let state, dismissedAt = null, network = false;
  function render(next) {
    state = next;
    journal(state);
    rematch.toggleAttribute('hidden', network || !state.rematch);
    retry.toggleAttribute('hidden', network || state.observing || !state.trial?.id);
    study.toggleAttribute('hidden', network || !review || !!state.observing);
    const outcome = state?.review ? null : state?.outcome;
    variations(outcome && !rematch.hidden && !state.observing ? state : null);
    if (!outcome) {
      dismissedAt = null;
      if (!panel.hidden) panel.hidden = true;
      if (!chip.hidden) chip.hidden = true;
      return;
    }
    const dismissed = dismissedAt === outcome.tick;
    const opening = panel.hidden && !dismissed;
    const won = outcome.result === 'victory';
    const result = won ? 'victory' : 'defeat';
    const word = won ? '胜利' : '败北';
    if (chip.dataset.result !== result) chip.dataset.result = result;
    put(chip, `${word} · 查看战报`);
    if (chip.hidden !== !dismissed) chip.hidden = !dismissed;
    if (panel.hidden !== dismissed) panel.hidden = dismissed;
    if (dismissed) return;

    if (panel.dataset.result !== result) panel.dataset.result = result;
    putHtml(crest, seal(state.civId, 48));
    put(scribe, (state.practice ? '练习 · ' : '') + civName(state));
    const tps = ticksPerSecond(state);
    put(time, timeAt(outcome.tick ?? state.tick, state));
    put(title, word);
    put(watchLabel, state.matchEnded ? '查看战场' : '继续观战');
    const trial = state.trial;
    const timed = trial && ['challenge', 'challenge_timeout'].includes(outcome.reason);
    if (timed) {
      const label = trial.needsRoute ? '累计护商' : '连续驻守';
      const credit = Math.floor(trial.held / tps), target = Math.ceil(trial.target / tps);
      put(reason, (won ? trial.title : '时间已到') + '　' + label + ' ' + credit + ' / ' + target + ' 秒');
    } else put(reason, outcomeText(state));
    putHtml(flags, flagRecap(state, survey?.()));
    stats.hidden = emptyResignation(state);
    if (!stats.hidden) totals(state);
    if (opening) {
      panel.scrollTop = 0;
      watch.focus({ preventScroll: true });
    }
  }
  const show = watching => {
    if (!state?.outcome) return;
    dismissedAt = watching ? state.outcome.tick : null;
    render(state);
    if (watching) chip.focus({ preventScroll: true });
    onLayout();
  };
  watch.addEventListener('click', () => show(true));
  chip.addEventListener('click', () => show(false));
  panel.addEventListener('keydown', e => {
    if (e.key === 'Tab' || e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault();
      const keys = [...panel.querySelectorAll('button:not(:disabled), [tabindex="0"]')].filter(b => b.getClientRects().length);
      const step = e.shiftKey || e.key === 'ArrowLeft' ? -1 : 1;
      keys[(keys.indexOf(e.target) + step + keys.length) % keys.length]?.focus();
    }
    if (e.repeat && e.key === 'Enter') e.preventDefault();
  });
  chip.addEventListener('keydown', e => { if (e.repeat && e.key === 'Enter') e.preventDefault(); });
  panel.addEventListener('click', onOrder);
  return { render, multiplayer(active) {
    network = active;
    rematch.hidden = network || !state?.rematch;
    variations(!rematch.hidden && state?.outcome && !state.observing && !state.review ? state : null);
    retry.hidden = network || state?.observing || !state?.trial?.id;
    study.hidden = network || !review || !state || state.observing;
  } };
}
