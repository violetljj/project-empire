// Host snapshots, not a second selection. A roster repaint only ever reads
// these hints; the game still resolves the action and its recipients.
export const reading = { field: {}, shortcuts: {} };

export function binding(action, fallback) {
  const code = reading.shortcuts[action] || fallback;
  return ({ Semicolon: ';', Quote: "'", Minus: '−', Equal: '=' })[code] ?? code.replace(/^Key/, '');
}

export function orderKey(action) {
  if (action.id === 'order/stop') return binding('stop', 'S');
  if (action.id === 'target/patrol') return binding('patrol', 'J');
  return action.hotkey;
}

// The field wire is in stance order, not the display order of the fan.
const stanceIds = ['stance/stand_ground', 'stance/aggressive', 'stance/defensive', 'stance/no_attack'];
export function stanceSize(action, counts) {
  return counts?.[stanceIds.indexOf(action)] ?? 0;
}

export function stances(counts) {
  const names = ['坚守', '追击', '防御', '停火'];
  return (counts ?? []).map((n, i) => n ? names[i] + ' ' + n : '').filter(Boolean);
}

export function guardNames({ guard, guardAlso }) {
  return guard ? [guard, ...(guardAlso ?? [])] : [];
}

// #orders-dock covers the entire viewport so its top is always zero. Anchor
// to the painted panel even when a build row or a second rank appears.
export function placeStrip(strip) {
  const anchor = document.getElementById('command-panel');
  const zoom = strip.currentCSSZoom || 1;
  const fan = anchor.querySelector('.order-fan:not([hidden])');
  const top = anchor.hidden ? innerHeight - 145 * zoom : (fan ?? anchor).getBoundingClientRect().top;
  const bottom = Math.max(8, (innerHeight - top) / zoom + 10);
  strip.style.bottom = bottom + 'px';
}
