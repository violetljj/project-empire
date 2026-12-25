// Deposits, not the derivative of the treasury. Loaded games have no
// earlier samples: the first minute reports the actual observed interval.
const signed = n => n > 0 ? '+' + n : String(n);
const fields = [
  ['route', '商车回款', 0], ['same', '', 1], ['cross', '', 2],
  ['tax', '住宅税'], ['spotIn', '现货流入'], ['spotOut', '现货支出'],
  ['build', '地基支出'], ['other', '其他净额'], ['net', '库存净变'],
];
const failure = { market: '市场已不可用', stock: '货物不足', gold: '黄金不足', lot: '数量须为整手', goods: '不可交易' };

// Per-resource receipts, not an estimate from straight-line distance. A
// route between two markets in one district can visit another along the way.
export function routeRows(line) {
  if (!line?.route) return [];
  const total = ['商车回款', line.route], e = line.endpoints;
  if (!e) return [total];
  const same = e.sameCount && ['两端同区 ' + e.sameCount + ' 笔', line.route - e.crossAmount];
  const cross = e.crossCount && ['两端异区 ' + e.crossCount + ' 笔', e.crossAmount];
  if (same && cross) return [total, same, cross];
  if (same || cross) total[0] += ' · ' + (same || cross)[0];
  return [total];
}

// Receipts describe the price at execution, not a re-quote in this frame.
export function settlementText(sale, names) {
  const goods = names[sale.resource] ?? '货物';
  const verb = sale.action === 'buy' ? '买' : '卖';
  const why = failure[sale.reason] ?? '条件已变化';
  if (!sale.units) return `${verb}${goods}未成交 · ${why}`;
  const charges = sale.tax ? ` · 税 ${sale.tax}` : '';
  const cap = sale.spread ? ` · 限价差 ${sale.spread}` : '';
  const partial = sale.reason ? ` · 余单${why}` : '';
  return `${verb}${goods} ${Math.abs(sale.units)} · ${signed(sale.gold)} 金${charges}${cap}${partial}`;
}

export function createStock({ resources, hudIcon, put, toast }) {
  let before, seat, seen = 0;
  const cells = Object.entries(resources).map(([key, name]) => {
    const cell = document.querySelector(`[data-res-cell="${key}"]`);
    const detail = 'balance-' + key;
    cell.tabIndex = 0;
    cell.setAttribute('aria-describedby', `res-${key} ${detail}`);
    cell.insertAdjacentHTML('beforeend', `<span class="income" aria-hidden="true">
      <span class="income-rate"></span><span class="income-workers">${hudIcon('idle')}<b></b></span></span>
      <span class="store-note" id="${detail}" role="tooltip">
        <strong>采集${name}</strong><small></small><b></b>
        <span>采集村民</span><small>含运送及留岗</small><span class="store-crew"></span></span>`);
    const note = cell.querySelector('.store-note');
    const rows = fields.map(([id, heading, trip]) => {
      const label = document.createElement('span'), number = document.createElement('span');
      label.className = 'balance-row';
      number.className = 'balance-value';
      if (trip) label.classList.add('balance-part');
      label.textContent = heading;
      note.append(label, number);
      return { id, label, number, trip };
    });
    const last = document.createElement('small');
    last.className = 'balance-orders';
    note.append(last);
    return { key, cell, rows, last, rate: cell.querySelector('.income-rate'), count: cell.querySelector('.income-workers b'),
      total: note.querySelector('b'), crew: note.querySelector('.store-crew'), interval: note.querySelector('small') };
  });
  return function renderStock({ harvest, tick, playerId, observing }) {
    const reset = playerId !== seat || tick < before;
    if (reset || !harvest?.sales?.length) seen = 0;
    before = tick;
    seat = playerId;
    const sales = observing ? [] : (harvest?.sales ?? []);
    const fresh = sales.filter(r => r.id > seen);
    if (fresh.length) {
      const latest = fresh.at(-1);
      seen = latest.id;
      const prefix = fresh.length > 1 ? `现货 ${fresh.length} 笔，末笔` : '现货 · ';
      if (!reset) toast?.(prefix + settlementText(latest, resources), latest.reason ? 'warn' : 'info');
    }
    const elapsed = Math.floor((harvest?.observedMs ?? 0) / 1000);
    const full = elapsed >= 60;
    const totalCrew = cells.reduce((sum, { key }) => sum + (harvest?.workers?.[key] ?? 0), 0);
    for (const { key, cell, rows, last, rate, count, total, crew, interval } of cells) {
      const deposits = harvest?.lastMinute?.[key];
      const workers = harvest?.workers?.[key];
      const known = deposits != null && elapsed > 0;
      const kind = !known ? 'pending' : full ? 'minute' : 'partial';
      if (cell.dataset.interval !== kind) cell.dataset.interval = kind;
      // All four totals share the sampling interval printed in the open note.
      // Repeating it under each stock crowds out the workers on short samples.
      put(rate, known ? `+${deposits}` : '—');
      put(count, workers == null ? '—' : String(workers));
      cell.toggleAttribute('data-staffed', workers > 0);
      if (workers > 0) {
        const share = Math.round(workers * 1000 / totalCrew) / 10 + '%';
        if (cell.style.getPropertyValue('--share') !== share) cell.style.setProperty('--share', share);
      }
      put(crew, `${workers ?? '—'} 人`);
      put(total, known ? '+' + deposits : '—');
      put(interval, known ? `${full ? '最近 60' : '已记录 ' + elapsed} 秒`
        : deposits == null ? '暂无记录' : '等待首笔交货');
      const line = harvest?.flow?.[key];
      const trips = line?.route ? routeRows(line) : null;
      for (const { id, label, number, trip } of rows) {
        const value = trip != null ? trips?.[trip]?.[1]
          : id === 'spotIn' ? line?.spotIn ?? Math.max(0, line?.spot ?? 0)
          : id === 'spotOut' ? line?.spotOut ?? Math.min(0, line?.spot ?? 0) : line?.[id];
        const show = known && line && (id === 'net' || value);
        label.toggleAttribute('hidden', !show);
        number.toggleAttribute('hidden', !show);
        if (show) {
          if (trip != null) put(label, trips[trip][0]);
          put(number, signed(value));
        }
      }
      const recent = sales.filter(r => key === 'gold' || r.resource === key).slice(-3);
      last.toggleAttribute('hidden', !recent.length);
      if (recent.length) put(last, recent.map(r => settlementText(r, resources)).join('\n'));
    }
  };
}
