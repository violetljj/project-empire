// Deposits, not the derivative of the treasury. Loaded games have no
// earlier samples: the first minute reports the actual observed interval.
export function createStock({ resources, hudIcon, put }) {
  const cells = Object.entries(resources).map(([key, name]) => {
    const cell = document.querySelector(`[data-res-cell="${key}"]`);
    const detail = 'balance-' + key;
    cell.tabIndex = 0;
    cell.setAttribute('aria-describedby', `res-${key} ${detail}`);
    cell.insertAdjacentHTML('beforeend', `<span class="income" aria-hidden="true">
      <span class="income-rate"></span><span class="income-workers">${hudIcon('idle')}<b></b></span></span>
      <span class="store-note" id="${detail}" role="tooltip">
        <strong>${name}入库</strong><small></small><b></b>
        <span>采集村民</span><small>含运送及留岗</small><span class="store-crew"></span></span>`);
    const note = cell.querySelector('.store-note');
    return { key, cell, rate: cell.querySelector('.income-rate'), count: cell.querySelector('.income-workers b'),
      total: note.querySelector('b'), crew: note.querySelector('.store-crew'), interval: note.querySelector('small') };
  });
  return function renderStock({ harvest }) {
    const elapsed = Math.floor((harvest?.observedMs ?? 0) / 1000);
    const full = elapsed >= 60;
    for (const { key, cell, rate, count, total, crew, interval } of cells) {
      const deposits = harvest?.lastMinute?.[key];
      const workers = harvest?.workers?.[key];
      const known = deposits != null && elapsed > 0;
      const kind = !known ? 'pending' : full ? 'minute' : 'partial';
      if (cell.dataset.interval !== kind) cell.dataset.interval = kind;
      // All four totals share the sampling interval printed in the open note.
      // Repeating it under each stock crowds out the workers on short samples.
      put(rate, known ? `+${deposits}` : '—');
      put(count, workers == null ? '—' : String(workers));
      put(crew, `${workers ?? '—'} 人`);
      put(total, known ? '+' + deposits : '—');
      put(interval, known ? `${full ? '最近 60' : '已记录 ' + elapsed} 秒`
        : deposits == null ? '暂无记录' : '等待首笔交货');
    }
  };
}
