// Realms, regions and terms (TASK-249 segment 3, main agent). The browser client's diplomacy roster and
// endgame-terms card (diplomacy-modal.ts, endgame-terms.ts), cut to the desktop's regional stakes:
// - a "列国" chip by the menu buttons opens a sheet: every other realm with its stance, war weariness and
//   power against ours, the four terms when at war, and the map's regions with owner and capture progress;
// - terms sent to us arrive as a card under the bar, region by region, with the time left to answer;
// - a region of ours being taken, or one we are taking, shows as a strip in the alert stack;
// - an occupation (control without title, GDD §0.6) wears both inks: the holder's and the title's,
//   alternating, as on the minimap and the ground. Its row says whose it is, the discounted share and
//   the reclaim under way; terms that would sign it over say what the signature gains.
//
// In: state.diplomacy = { weariness, power, overlordId?, locked, seats: [{ playerId, civ }], rivals: [{ playerId,
//       civId, civ, relation: war|peace|ally|vassal|overlord, weariness, power, defeated, overlordId? }],
//       offers: [{ id, from, civId, kind: peace|vassalage|surrender, theyYield, cede?: [regionId],
//       tribute?: [{ regionId, gold, seconds }], ratePct?, expiresTick }] },
//     state.regions = [{ id, name, captureTile: {x, y}, values: [{ kind }], ownerPlayerId?, controllerPlayerId?,
//       occupiedValuePermille?, capture?: { playerId?, progressPermille, contested } }],
//     state.actions with ids terms/{offerId}/{true|false} and terms/{playerId}/{peace|vassal|demand|yield|declare}.
// Out: {type:'action', actionId} and {type:'jump', x, y} in tiles.

const TPS = 20;
const OFFER_SECONDS = 30;   // GDD §1.1: terms lapse after 30 s
const RELATION = { war: '交战', peace: '和平', ally: '同盟', vassal: '我方藩属', overlord: '我方宗主' };
const VALUE = { core_resource: '核心资源', strategic_pass: '要冲', rich_mine: '富矿', trade_chokepoint: '商路关口',
  neutral_city: '中立名城', sacred_site: '圣地' };
const PROPOSALS = [
  ['peace', '议和', '双方停战 8 分钟'],
  ['vassal', '索取称臣', '对方成为我方藩属，随我征伐并上缴收入'],
  ['demand', '劝降', '对方投降，国祚终结'],
  ['yield', '请降', '我方投降，对局以失败结束'],
];
// Team inks by seat, as on the minimap.
export const TEAM = ['#2b6cb0', '#c53030', '#2f855a', '#d69e2e', '#00a3c4', '#805ad5', '#718096', '#dd6b20'];

const fmt = n => Number(n ?? 0).toLocaleString('zh-CN');
/** Held by force: someone controls it, someone else holds the title. */
export const occupied = g => g.ownerPlayerId != null && g.controllerPlayerId != null && g.ownerPlayerId !== g.controllerPlayerId;
const share = g => Math.round((g.occupiedValuePermille ?? 1000) / 10);
// A capture under way, by what it does: a title holder taking back an occupation, a march on someone's
// region, or troops settling an unheld one. "占领中" itself is kept for an occupation that has happened.
const verb = g => occupied(g) && g.capture.playerId === g.ownerPlayerId ? '收回'
  : (g.controllerPlayerId ?? g.ownerPlayerId) == null ? '进驻' : '攻占';

export function createDiplomacy({ esc, send, crest, onLayout }) {
  const $ = id => document.getElementById(id);
  const chip = $('realms-chip'), sheet = $('realms-sheet'), card = $('terms-card'), strips = $('capture-strips');
  let state = null;
  let shownOffer = 0, answered = new Set();

  const dip = () => state?.diplomacy;
  const seatName = id => id === state?.playerId ? '我方' : dip()?.seats.find(s => s.playerId === id)?.civ ?? `席位 ${id + 1}`;
  const regionName = id => state?.regions?.find(r => r.id === id)?.name ?? '某地区';
  const action = id => (state?.actions ?? []).find(a => a.id === id);

  // ── The sheet ────────────────────────────────────────────────────────────────────────────────────────
  // War weariness on the hegemony ledger's ten-cell scale; power as a tug of war, ours in gold from the
  // left, theirs in their ink from the right, the seam where the balance sits.
  const weariness = w => `<div class="realm-line"><span>厌战</span><span class="realm-cells${w >= 60 ? ' high' : ''}">${
    Array.from({ length: 10 }, (_, i) => `<i${i < Math.round(w / 10) ? ' class="on"' : ''}></i>`).join('')}</span><b>${w}</b></div>`;
  const balance = (ours, theirs) => `<div class="realm-line"><span>国力</span><span class="realm-scale"
      style="--ours:${(ours / Math.max(1, ours + theirs)).toFixed(3)}"><b>${fmt(ours)}</b><i></i><b>${fmt(theirs)}</b></span></div>`;

  // First click opens a choice. Keep "cancel" under the pointer so an
  // accidental double-click cannot restart a war. Prices and power can
  // refresh the roster while the player is deciding.
  let declaring = null;
  function declaration(r) {
    const a = action(`terms/${r.playerId}/declare`);
    if (!a) return '';
    if (!a.enabled) return `<button type="button" disabled>${esc(a.label)}</button>`;
    if (declaring !== a.id) {
      return `<button type="button" data-declare="${esc(a.id)}" aria-label="${esc(a.label)}">宣战</button>`;
    }
    return `<button type="button" data-withdraw>取消</button>
      <button type="button" class="grave" data-id="${esc(a.id)}" aria-label="确认${esc(a.label)}">确认宣战</button>`;
  }

  function rivalRow(r) {
    const ink = TEAM[r.playerId % TEAM.length];
    const buttons = r.relation === 'war' && !r.defeated ? PROPOSALS.map(([key, label, tip]) => {
      const a = action(`terms/${r.playerId}/${key}`);
      return a ? `<button type="button" data-id="${esc(a.id)}"${a.enabled ? '' : ' disabled'} title="${esc(tip)}"${key === 'yield' ? ' class="grave"' : ''}>${label}</button>` : '';
    }).join('') : r.relation === 'peace' && !r.defeated ? declaration(r) : '';
    return `<li data-relation="${r.relation}"${r.defeated ? ' data-defeated=""' : ''} style="--ink:${ink}">
      <span class="realm-crest">${crest(r.civId)}</span>
      <div class="realm-head"><h3>${esc(r.civ)}</h3><span class="realm-tag">${r.defeated ? '已覆灭' : RELATION[r.relation] ?? ''}</span></div>
      ${r.defeated ? '' : weariness(r.weariness) + balance(dip().power, r.power)}
      ${buttons ? (r.relation === 'war' ? realmStakes(r.playerId) : '') + `<div class="realm-terms">${buttons}</div>` : ''}</li>`;
  }

  // What terms with this realm would move: its regions our troops hold go to us under fealty (or
  // surrender), ours its troops hold go to it if we sue for peace. Occupation keeps a discounted share
  // and needs a garrison; a signature turns it into full title.
  function realmStakes(rival) {
    const me = state.playerId, regions = state?.regions ?? [];
    const gains = regions.filter(g => g.ownerPlayerId === rival && g.controllerPlayerId === me);
    const losses = regions.filter(g => g.ownerPlayerId === me && g.controllerPlayerId === rival);
    if (!gains.length && !losses.length) return '';
    const chip = (g, note) => `<span class="stake">${esc(g.name)}<i>${note}</i></span>`;
    return `<dl class="terms-stakes realm-stakes">
      ${gains.length ? `<div><dt>称臣可得</dt><dd>${gains.map(g => chip(g, share(g) < 100 ? `现产出 ${share(g)}%` : '我军占着')).join('')}</dd></div>` : ''}
      ${losses.length ? `<div><dt>议和须让</dt><dd>${losses.map(g => chip(g, '已被对方占着')).join('')}</dd></div>` : ''}
      ${gains.length ? '<p class="stakes-gain">签约后归属一并转来：产出恢复全额，不必再驻军。</p>' : ''}</dl>`;
  }

  function regionRow(g) {
    const me = state.playerId;
    const held = g.controllerPlayerId ?? g.ownerPlayerId;
    const occ = occupied(g);
    const ink = held == null ? 'transparent' : TEAM[held % TEAM.length];
    const values = (g.values ?? []).map(v => VALUE[v.kind]).filter(Boolean);
    const cap = g.capture && g.capture.progressPermille > 0 ? g.capture : null;
    const reclaim = cap && occ && cap.playerId === g.ownerPlayerId;
    const taking = cap ? (cap.contested ? '争夺中' : `${seatName(cap.playerId)}${verb(g)}中`) : '';
    // Whose title it is, what the holder draws from it, and what happens if the holder walks away.
    const note = !occ ? '' : `<span class="region-occupied">归${esc(seatName(g.ownerPlayerId))}所有${
      share(g) < 100 ? `，占领方产出与计分 ${share(g)}%` : ''}${g.ownerPlayerId === me && !reclaim ? '，敌军一撤便自动收回' : ''}</span>`;
    return `<li><button type="button" data-jump="${g.captureTile.x},${g.captureTile.y}" style="--ink:${ink}${
        occ ? `;--title:${TEAM[g.ownerPlayerId % TEAM.length]}` : ''}"${occ ? ' data-occupied=""' : ''}>
      <span class="region-name">${esc(g.name)}</span><span class="region-values">${values.map(esc).join('、')}</span>
      <span class="region-owner"${held === me ? ' data-ours=""' : ''}>${held == null ? '无主' : esc(seatName(held)) + (occ ? '占领中' : '')}</span>
      ${note}
      ${cap ? `<span class="region-take"${cap.playerId === me ? ' data-ours=""' : ''}>${esc(taking)} ${Math.round(cap.progressPermille / 10)}%</span>
        <span class="region-meter" style="--fill:${(cap.progressPermille / 1000).toFixed(3)};--take:${cap.playerId == null ? 'var(--ui-ink-2)' : TEAM[cap.playerId % TEAM.length]}"></span>` : ''}
    </button></li>`;
  }

  function renderSheet() {
    if (sheet.hidden) return;
    const d = dip();
    const rivals = (d?.rivals ?? []).slice().sort((a, b) => (a.defeated - b.defeated) || (a.relation === 'war' ? -1 : 0) - (b.relation === 'war' ? -1 : 0));
    const lord = d?.overlordId != null ? `　宗主：${esc(seatName(d.overlordId))}` : '';
    const regions = state?.regions ?? [];
    const html = `<header><h2>列国</h2><p>我方厌战 ${d?.weariness ?? 0}　国力 ${fmt(d?.power)}${lord}${d?.locked ? '　外交锁定，仅可劝降或请降' : ''}</p></header>
      <ul class="realm-list">${rivals.map(rivalRow).join('')}</ul>
      ${regions.length ? `<section class="region-list"><h3>地区</h3><ul>${regions.map(regionRow).join('')}</ul></section>` : ''}`;
    if (sheet.dataset.html !== html) { sheet.dataset.html = html; sheet.innerHTML = html; }
  }

  function toggle(open = sheet.hidden) {
    declaring = null;
    sheet.hidden = !open;
    chip.setAttribute('aria-expanded', String(open));
    if (open) renderSheet();
    onLayout();
  }
  chip.addEventListener('click', () => toggle());
  document.addEventListener('pointerdown', e => {
    // Closing on pointerdown would move the report away before its click.
    if (sheet.hidden || e.target.closest('#hud-alert-stack')) return;
    if (!e.target.closest('#realms-sheet, #realms-chip')) toggle(false);
  });
  sheet.addEventListener('click', e => {
    const jump = e.target.closest('[data-jump]');
    if (jump) { const [x, y] = jump.dataset.jump.split(',').map(Number); send({ type: 'jump', x: x + .5, y: y + .5 }); return; }
    const button = e.target.closest('button');
    if (!button || button.disabled) return;
    const { declare, id } = button.dataset;
    if (declare || button.hasAttribute('data-withdraw')) {
      declaring = declare || null;
      renderSheet();
      return;
    }
    if (!id || !action(id)?.enabled || (id.endsWith('/declare') && declaring !== id)) return;
    declaring = null;
    send({ type: 'action', actionId: id });
    renderSheet();
  });

  // ── Terms sent to us ─────────────────────────────────────────────────────────────────────────────────
  function headline(o, who) {
    switch (o.kind) {
      case 'peace': return o.theyYield ? `${who}遣使求和` : `${who}提议停战`;
      case 'vassalage': return o.theyYield ? `${who}愿奉我为宗主` : `${who}要求我方称臣`;
      default: return o.theyYield ? `${who}请降` : `${who}劝我方投降`;
    }
  }
  function body(o) {
    switch (o.kind) {
      case 'peace': return '双方停战 8 分钟，期内不能再次宣战。';
      case 'vassalage': return o.theyYield ? `对方与我结盟、随我征伐，收入的 ${o.ratePct ?? 15}% 上缴我方。`
        : `我方成为对方藩属，随其征伐，收入的 ${o.ratePct ?? 15}% 上缴对方。`;
      default: return o.theyYield ? '对方势力就此灭亡，其库存归我。' : '我方势力就此灭亡，对局以失败结束。';
    }
  }
  // The regional stakes, said from the side that gives them up.
  // An occupied region changing title is mostly a signature: say so on each one.
  function stakes(o) {
    const giver = o.theyYield ? '对方' : '我方';
    const taker = o.theyYield ? state.playerId : o.from;
    const rows = [];
    let gain = false;
    const ceded = id => {
      const g = state?.regions?.find(r => r.id === id);
      const held = g && occupied(g) && g.controllerPlayerId === taker;
      gain ||= held && o.theyYield;
      const note = !held ? '' : o.theyYield ? (share(g) < 100 ? `现产出 ${share(g)}%` : '我军占着') : '已被对方占着';
      return `<span class="stake">${esc(regionName(id))}${note ? `<i>${note}</i>` : ''}</span>`;
    };
    if (o.cede?.length) rows.push(`<div><dt>${giver}割让</dt><dd>${o.cede.map(ceded).join('')}</dd></div>`);
    if (o.tribute?.length) rows.push(`<div><dt>${giver}纳贡</dt><dd>${o.tribute.map(t =>
      `<span class="stake">${esc(regionName(t.regionId))}<i>每 ${t.seconds} 秒 ${fmt(t.gold)} 金</i></span>`).join('')}</dd></div>`);
    if (gain) rows.push('<p class="stakes-gain">签约后归属一并转来：产出恢复全额，不必再驻军。</p>');
    return rows.length ? `<dl class="terms-stakes">${rows.join('')}</dl>` : '';
  }

  function renderCard() {
    const offers = (dip()?.offers ?? []).filter(o => !answered.has(o.id)).sort((a, b) => b.id - a.id);
    const o = state?.outcome || state?.defeated ? null : offers[0];
    if (offers.length) chip.dataset.pending = ''; else delete chip.dataset.pending;
    if (!o) {
      if (!card.hidden) { card.hidden = true; shownOffer = 0; onLayout(); }
      return;
    }
    const left = Math.max(0, (o.expiresTick - (state.tick ?? 0)) / TPS);
    if (o.id !== shownOffer) {
      shownOffer = o.id;
      const who = dip().rivals.find(r => r.playerId === o.from)?.civ ?? '他国';
      card.dataset.tone = o.theyYield ? 'favour' : 'threat';
      card.style.setProperty('--ink', TEAM[o.from % TEAM.length]);
      // The lit answer is the one that keeps our standing: accept a yielding rival, refuse a threat.
      const [yes, no] = o.theyYield ? ['接受', '拒绝'] : ['屈从', '断然拒绝'];
      card.innerHTML = `<div class="terms-seal"><span class="realm-crest">${crest(o.civId)}</span><time></time></div>
        <div class="terms-letter"><h2 id="terms-card-title">${esc(headline(o, who))}</h2>
        <p class="terms-text">${body(o)}</p>${stakes(o)}
        <div class="terms-foot">
          <button type="button" data-answer="true"${o.theyYield ? ' class="lit"' : ''}>${yes}</button>
          <button type="button" data-answer="false"${o.theyYield ? '' : ' class="lit"'}>${no}</button>
          <small class="terms-more"></small>
        </div></div>`;
      card.hidden = false;
      onLayout();
    }
    card.style.setProperty('--left', Math.min(1, left / OFFER_SECONDS).toFixed(3));
    card.querySelector('time').textContent = `${Math.ceil(left)} 秒`;
    card.querySelector('.terms-more').textContent = offers.length > 1 ? `另有 ${offers.length - 1} 份条款待答复` : '';
  }
  card.addEventListener('click', e => {
    const b = e.target.closest('button[data-answer]');
    if (!b || !shownOffer) return;
    send({ type: 'action', actionId: `terms/${shownOffer}/${b.dataset.answer}` });
    answered.add(shownOffer);
    shownOffer = 0;
    renderCard();
  });

  // ── Regions changing hands: ours being taken first, then ours to take ─────────────────────────────────
  function renderStrips() {
    const me = state?.playerId;
    // What is at stake is control: an occupation of ours slipping back counts as a loss, and our own
    // title coming home as a gain.
    const live = (state?.regions ?? []).filter(g => g.capture?.progressPermille > 0 && !state?.outcome).map(g => {
      const mine = (g.controllerPlayerId ?? g.ownerPlayerId) === me;
      const ours = g.capture.playerId === me;
      return mine && !ours ? { g, tone: 'loss', text: verb(g) === '收回' ? `${g.name} 正被收回` : `${g.name} 告急` }
        : ours ? { g, tone: 'gain', text: `${verb(g)} ${g.name}` } : null;
    }).filter(Boolean).sort((a, b) => (a.tone === 'loss' ? -1 : 1) - (b.tone === 'loss' ? -1 : 1)).slice(0, 2);
    const html = live.map(({ g, tone, text }) => `<button type="button" class="capture-strip hit" data-tone="${tone}"
        data-jump="${g.captureTile.x},${g.captureTile.y}" style="--fill:${(g.capture.progressPermille / 1000).toFixed(3)}">
        <span>${esc(text)}</span><b>${g.capture.contested ? '争夺中' : `${Math.round(g.capture.progressPermille / 10)}%`}</b></button>`).join('');
    if (strips.dataset.html !== html) { strips.dataset.html = html; strips.innerHTML = html; onLayout(); }
  }
  strips.addEventListener('click', e => {
    const b = e.target.closest('[data-jump]');
    if (b) { const [x, y] = b.dataset.jump.split(',').map(Number); send({ type: 'jump', x: x + .5, y: y + .5 }); }
  });

  return {
    render(next) {
      if (state?.playerId !== next?.playerId) declaring = null;
      state = next;
      if (declaring && !action(declaring)?.enabled) declaring = null;
      chip.hidden = !dip();
      if (!dip()) { card.hidden = true; if (!sheet.hidden) toggle(false); return; }
      const live = new Set(dip().offers.map(o => o.id));
      answered = new Set([...answered].filter(id => live.has(id)));
      renderSheet();
      renderCard();
      renderStrips();
    },
    close: () => { if (!sheet.hidden) toggle(false); },
    isOpen: () => !sheet.hidden,
  };
}
