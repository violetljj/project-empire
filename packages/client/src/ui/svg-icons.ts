/**
 * Crisp inline vector glyphs & 8-civilization heraldic crests for the
 * Imperial Slate & Burnished Gold HUD (zero OS emoji fallback inconsistency).
 */
import type { EntityDef, TechDef } from '@empire/contracts';

export type TechIconKey = 'techWeapons' | 'techArmor' | 'techEconomy' | 'techFortification' | 'techNaval' | 'techImperial';

/** Classify by what the research changes, including named targets from content packs. */
export function techIconKey(tech: TechDef, entities: ReadonlyMap<string, EntityDef>, unique = false): TechIconKey {
  if (unique) return 'techImperial';
  const targets = new Set<string>();
  const addTarget = (id: string) => { for (const tag of entities.get(id)?.tags ?? []) targets.add(tag); };
  for (const { target } of tech.modifiers) {
    for (const tag of target.tags ?? []) targets.add(tag);
    for (const id of target.defIds ?? []) addTarget(id);
  }
  for (const id of tech.unlocksEntityIds) addTarget(id);
  if (tech.replacesEntity) addTarget(tech.replacesEntity.toId);
  if (targets.has('naval') || targets.has('ship') || tech.researchedAtIds.some(id => entities.get(id)?.tags.includes('dock'))) return 'techNaval';
  const changes = (prefix: string) => tech.modifiers.some(m => m.stat.startsWith(prefix));
  if (changes('gatherer.') || changes('resourceNode.') || targets.has('trade') || targets.has('farm')) return 'techEconomy';
  if (targets.has('defense') || targets.has('wall') || targets.has('building') && changes('health.')) return 'techFortification';
  if (changes('combat.') || tech.hooks.some(h => h.event === 'onAttackHit' || h.params.enableBallistics)) return 'techWeapons';
  if (changes('health.armorByClass.')) return 'techArmor';
  if (targets.has('villager') || targets.has('economic') || changes('cost.')) return 'techEconomy';
  if (targets.has('military')) return 'techWeapons';
  return 'techImperial';
}

export type HudIconKey =
  | TechIconKey
  | 'multiplayer' | 'archives' | 'codex' | 'parade'
  | 'food'
  | 'wood'
  | 'gold'
  | 'stone'
  | 'pop'
  | 'idle'
  | 'techTree'
  | 'lobby'
  | 'soundOn'
  | 'soundOff'
  | 'pause'
  | 'home'
  | 'dice'
  | 'close'
  | 'sword'
  | 'shield'
  | 'pierceShield'
  | 'speed'
  | 'carry'
  | 'stop'
  | 'attackMove'
  | 'formationBox'
  | 'formationStaggered'
  | 'formationFlank'
  | 'ageUp'
  | 'research'
  | 'ecoTab'
  | 'milTab'
  | 'compass'
  | 'palette'
  | 'gear';

const gilt = 'url(#badge-paint-gold)';
const glaze = 'url(#badge-paint-glaze)';
const steel = 'url(#badge-paint-steel)';

function enamel(art: string, light: string, dark: string, tablet = false): string {
  const frame = tablet ? `<path fill="${gilt}" d="m8 2 15 0 7 6v15l-6 7H8l-6-6V9z"/>
    <path fill="${glaze}" d="M9 4h13l6 5v13l-5 6H9l-5-5V10z"/>
    <path stroke="#fff0bf" fill="none" opacity=".54" d="M5 15v-5l5-5h9"/>` : '';
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" stroke-linecap="round" stroke-linejoin="round">
    <defs>
      <linearGradient id="badge-paint-gold" x2="75%" y2="95%"><stop stop-color="#fff3b6"/><stop offset=".32" stop-color="#e5b96c"/><stop offset=".55" stop-color="#98602d"/><stop offset=".77" stop-color="#eac283"/><stop offset="1" stop-color="#95622f"/></linearGradient>
      <linearGradient id="badge-paint-steel" x2="90%" y2="95%"><stop stop-color="#fafbef"/><stop offset=".38" stop-color="#b8ced0"/><stop offset=".53" stop-color="#708894"/><stop offset="1" stop-color="#475966"/></linearGradient>
      <linearGradient id="badge-paint-glaze" x2="66%" y2="100%"><stop stop-color="${light}"/><stop offset="1" stop-color="${dark}"/></linearGradient>
    </defs>
    <g fill="${gilt}" stroke="#503b28" stroke-width="1.12">${frame}${art}</g>
  </svg>`;
}

// A light blade face, dark fuller and wrapped grip read even at toolbar size.
const swordArt = `<path fill="${steel}" d="m9 20 12-14 8-4-3 9-13 13z"/>
  <path fill="#f8f6de" stroke="none" d="M11 20 23 7l4-3-2 4-13 14z"/>
  <path d="m6 19 2-2 8 8-2 2-3-2-5 6-4-3 6-6z"/>
  <path stroke="#6d3f2c" stroke-width="2.5" d="m5 27 3-3"/>`;
const axeArt = `<path fill="#985b33" d="m5 8 2-2 20 20-3 2z"/>
  <path fill="${steel}" d="m5 5 4 1 2-2 5 8-5 3-3-5-4-3z"/>`;

function formation(rows: ReadonlyArray<readonly [number, number]>, guide: string): string {
  const marks = rows.map(([x, y]) => `<g transform="translate(${x} ${y})">
    <path d="m-3.4-2.8 3.4-1 3.4 1v3Q3 3 0 4.5-3 3-3.4.2z"/>
    <path fill="${glaze}" stroke="none" d="m-.1-2 2.3.6V.2q-.3 1.6-2.3 2.9z"/></g>`).join('');
  return enamel(`<path fill="none" stroke="#b38b53" stroke-width="1" opacity=".72" d="${guide}"/>${marks}`, '#699999', '#245657');
}

const HERALDIC_ICONS = {
  sword: enamel(swordArt, '#b45240', '#661f23'),
  lobby: enamel(axeArt + swordArt, '#bb5d47', '#672c25'),
  multiplayer: enamel(`<path fill="#873b39" stroke="#d5b076" stroke-width="1.65" d="m3 6 9-4 8 4v7q0 7-8 12-9-5-9-12z"/>
    <path fill="#f6ca87" stroke="none" d="m6 7 5-2v12Q7 14 6 10z"/>
    <path d="m11 10 9-4 10 4v7q0 8-10 13-9-5-9-13z"/>
    <path fill="${glaze}" d="m13.5 12 6.5-3 7.4 3v5q0 6-7.4 10-6.5-4-6.5-10z"/>
    <path fill="#f5dd96" stroke="none" d="m20 12 3 5-3 7-3-7z"/>`, '#3c9ca0', '#183e52'),
  archives: enamel(`<path fill="#d0ac76" d="m3 8 13-4 10 19-14 5z"/>
    <path fill="#efdaad" d="m3 8 12-4 2 4-12 4q-4 1-3-2z"/>
    <path fill="${glaze}" d="M12 6h14q0 5-4 8l-2 2 2 2q4 3 4 8H12q0-5 4-8l2-2-2-2q-4-3-4-8z"/>
    <path fill="#f3c56e" stroke="none" d="m15 10 8 0-4 5zM14 24l5-5 5 5z"/>
    <path d="M10 4h18v3H10zM10 25h18v3H10z"/><path fill="none" stroke="#fff0c8" d="M11 5h12m-9 3q0 3 2 5"/>`, '#b9e3d2', '#467271'),
  codex: enamel(`<path fill="#7c3d30" d="m2 7 12-2 2 2 3-2 11 2v19l-12-1-2 3-3-2-11 1z"/>
    <path fill="#ead4a0" d="M4 5q7-2 12 2v17q-5-4-12-2z"/>
    <path fill="#f7e7bc" d="M16 7q5-5 12-4v18q-7-1-12 3z"/>
    <path fill="none" stroke="#a88251" d="M6 9q4-.5 7 1M6 13q4-.5 7 1m6-2 6-2m-6 6 6-2"/>
    <path fill="${glaze}" d="m21 5 3-.8V15l-1.5-1-1.5 2z"/>`, '#b1573f', '#702c2a'),
  parade: enamel(`<path fill="${glaze}" d="M5 14Q1 6 10 3q10-5 17 4l-5-1 4 4-7-2-8 6z"/>
    <path fill="#f7a174" stroke="none" d="M5 9q3-7 12-6-7 1-10 7z"/>
    <path d="M6 18q0-11 11-11 9 1 9 12l-4 2-1 8-5-4-4 3-5-4 2-6z"/>
    <path fill="${steel}" d="M8 17q0-7 7-9l1 8z"/>
    <path fill="#263538" d="m9 18 8-1 8 1-3 3-3 1-1 5-2-3-1-5-5 2z"/>
    <path d="m7 16 10-2 10 3-1 2-10-1-9 2z"/>`, '#d36748', '#78232a'),
  gear: enamel(`<path d="m13 2 6 0 1 4 3 1 3-2 4 5-3 3 .5 3 3.5 2-2 6-4-1-3 2-1 4h-6l-1-4-3-1-4 2-3-5 3-3v-3l-4-2 2-6 4 .5 3-2z"/>
    <circle cx="16" cy="16" r="8" fill="${glaze}" stroke="#e4c187"/>
    <circle cx="16" cy="16" r="4.4" fill="#273638" stroke="#dab27a" stroke-width="1.6"/>
    <path d="M8 14q1-6 7-7" fill="none" stroke="#fff1b6"/>`, '#749092', '#37484c'),
  idle: enamel(`<circle cx="16" cy="5" r="2.5"/><circle cx="16" cy="24.5" r="3.8" fill="#ad6540"/>
    <path d="M4 23q4-4 4-8 0-8 7-9h2q7 1 7 9 0 4 4 8l-3 2H7z"/>
    <path fill="#915123" stroke="none" d="M20 9q4 6 1 12h4q-3-4-3-7z"/>
    <path d="M7 22q9-2 18 0M11 15q0-4 3-6" fill="none" stroke="#ffe4a0" stroke-width="1.6"/>`, '#bd7a3a', '#70422e'),
  stop: enamel(`<path d="M10 2h12l8 8v12l-8 8H10l-8-8V10z"/>
    <path fill="${glaze}" d="M11 5h10l6 6v10l-6 6H11l-6-6V11z"/>
    <path fill="#f6dba0" d="M12 21 8 16q-.6-2 1.3-2l3 2.3V10q0-2.2 2-1.4l.6 5.3V8q1-2 2-.6l.5 6.2.5-4.6q1.1-1.4 2 .2v5l.6-2.8q1.4-.9 2 .6l-.5 7.5-3.4 4.1h-5z"/>`, '#bf5a49', '#6a292d'),
  attackMove: enamel(`<path fill="${glaze}" stroke="#f3c887" d="M2 12h10l3-4 1 7-4 5H5l4-4H2z"/>${swordArt}`, '#d26c49', '#8b3028'),
  formationBox: formation([[7,7],[16,7],[25,7],[7,16],[16,16],[25,16],[7,25],[16,25],[25,25]], 'M7 7h18v18H7z'),
  formationStaggered: formation([[6,7],[19,7],[13,16],[26,16],[6,25],[19,25]], 'm6 7 7 9-7 9m13-18 7 9-7 9'),
  formationFlank: formation([[6,5],[6,14],[9,23],[26,5],[26,14],[23,23],[16,27]], 'M6 5v9q0 10 10 13 10-3 10-13V5'),
  ageUp: enamel(`<path fill="${glaze}" d="M4 29V17l7-4v5h10v-5l7 4v12z"/>
    <path d="M12 24v-9H7l9-12 9 12h-5v9z"/><path fill="#ffedac" stroke="none" d="m16 6-6 8h5v8h1z"/>
    <path d="M4 25h24v4H4z"/>`, '#9fa89b', '#54665d'),
  research: enamel(`<path fill="#e6d09b" d="m3 12 16-7 9 15-19 10q0-4-6-18z"/>
    <path fill="#b08b62" d="m3 12 15-7q3-1 4 2l-16 8q-1-3-3-3z"/>
    <path fill="none" stroke="#9b805a" d="m8 18 8-4m-7 7 4-2"/>
    <path fill="${steel}" d="m21 8-2 17-2 4 0-6 2-16zm0 1 7 13 1 5-4-4-6-13z"/>
    <circle cx="20" cy="7" r="3.2"/><circle cx="20" cy="7" r="1.1" fill="#326b6b" stroke="none"/>`, '#518781', '#235356'),
  techWeapons: enamel(`<g transform="translate(2.4 2.3) scale(.85)">${axeArt}${swordArt}</g>`, '#a8564c', '#602b34', true),
  techArmor: enamel(`<path d="m7 9 9-4 9 4v7q-1 6-9 11-8-5-9-11z"/>
    <path fill="${steel}" d="m9.5 10.5 6.5-3 6.5 3V16q0 4-6.5 8-6.5-4-6.5-8z"/>
    <path fill="#d7e7df" stroke="none" d="m11 11 4.6-2V22Q11 19 11 16z"/>
    <path d="M15 9h2v5h4v2h-4v6h-2v-6h-4v-2h4z"/>`, '#547a93', '#283d57', true),
  techEconomy: enamel(`<path fill="none" stroke="#efd593" stroke-width="1.7" d="m9 25 12-18"/>
    <path d="M12 21q-6-1-5-7 6 1 5 7zm3-5q-6-1-5-7 5 1 5 7zm3-5q-2-4 3-7 1 4-3 7zm-5 10q3-5 10-4-3 6-10 4zm4-6q3-5 9-5-2 6-9 5z"/>`, '#66865b', '#2f5241', true),
  techFortification: enamel(`<path fill="${steel}" d="M8 8h4v3h2V8h4v3h2V8h4v7l-2 2 1 7 2 2H7l2-2 1-7-2-2z"/>
    <path d="M8 13h16v2H8zm1 11h14v2H9z"/><path fill="#343e40" d="M14 24v-4q2-4 4 0v4z"/>
    <path stroke="#e6dbbf" d="M12 16v4"/>`, '#b8885e', '#614735', true),
  techNaval: enamel(`<circle cx="16" cy="8" r="2.8" fill="none" stroke="#f5da91" stroke-width="2.1"/>
    <path d="M14.6 11h2.8v3h3.8v2.1h-3.8v6q4-1 5-4l-2-.6 4.8-3 .5 6.6-1.8-1Q22 25 16 27q-6-2-8-7l-1.8 1 .5-6.6 4.8 3-2 .6q1 3 5 4v-6h-3.8V14h3.8z"/>
    <path fill="none" stroke="#edf9e3" d="M15.5 12v8"/>`, '#478c90', '#224b60', true),
  techImperial: enamel(`<path d="m6 12 6 4 4-9 4 9 6-4-3 11H9z"/>
    <path d="M9 22h14v3H9z"/><path fill="#a94c56" stroke="#ffdc8a" d="m16 15 2 3-2 3-2-3z"/>
    <g fill="#f6dfa3"><circle cx="6.4" cy="11.5" r="1.2"/><circle cx="16" cy="7" r="1.2"/><circle cx="25.6" cy="11.5" r="1.2"/></g>`, '#926477', '#55334d', true),
};

const HUD_SVG_MAP: Record<HudIconKey, string> = {
  ...HERALDIC_ICONS,
  food: `<svg viewBox="0 0 32 32" fill="none" stroke-linejoin="round"><path d="m6 29 16-24M11 23l13-18" stroke="#986b37" stroke-width="2"/><g fill="#e3b959" stroke="#845d30" stroke-width=".8"><path d="M11 21c-5-1-6-6-4-10 4 2 6 6 4 10Zm4-6c-4-2-5-7-3-11 4 3 5 6 3 11Zm4-5c-2-2-1-5 2-9 2 3 1 6-2 9ZM12 22c6 1 10-1 13-6-6-1-10 1-13 6Zm4-7c6 0 10-2 12-7-6 1-9 3-12 7Z"/></g><path d="m7 27 6-8m7-5 5-4" stroke="#f5d993" stroke-width="1.3"/></svg>`,
  wood: `<svg viewBox="0 0 32 32" stroke="#533b26" stroke-linejoin="round"><path fill="#be8a58" d="m4 16 13-9q4-1 6 3t-1 6L9 23z"/><path fill="#795637" d="m7 20 15-10 2 2-15 11z"/><path fill="#b9824c" d="m12 20 13-9q4-1 5 4l-1 3-13 10z"/><path fill="#9e7046" d="m6 14 14-10q3-1 5 2t0 6l-14 9z"/><g fill="#dab07a"><ellipse cx="7" cy="20" rx="4.3" ry="5" transform="rotate(-30 7 20)"/><ellipse cx="15" cy="24" rx="4" ry="4.7" transform="rotate(-30 15 24)"/><ellipse cx="10" cy="16" rx="4.1" ry="4.8" transform="rotate(-30 10 16)"/></g><path fill="none" stroke="#9b6d45" d="M9 14q3-1 3 3m2 5q2-1 3 2m-12-5q2-1 3 2"/></svg>`,
  gold: `<svg viewBox="0 0 32 32" stroke="#745423" stroke-width="1" stroke-linejoin="round"><path fill="#ab782b" d="m2 21 6-10 10-2 2 9-8 8Z"/><path fill="#e5b854" d="m2 21 7-7 7-1-4 10z"/><path fill="#ffe094" d="m8 11 10-2-2 4-7 1z"/><path fill="#946024" d="m13 22 8-14 7 3 2 7-7 7z"/><path fill="#f0c15d" d="m17 22 5-10 5 1-4 11z"/><path fill="#ffe4a0" d="m21 8 7 3-1 2-5-1z"/><path fill="#c49643" d="m8 25 5-6 9 1-1 6-10 2z"/><path fill="#f5d585" d="m13 19 9 1-4 3-9 2z"/></svg>`,
  stone: `<svg viewBox="0 0 32 32" stroke="#515648" stroke-width="1" stroke-linejoin="round"><path fill="#a5a69a" d="m2 21 4-10 10-4 7 4 1 10-9 6z"/><path fill="#d6d2bf" d="m6 11 10-4 7 4-10 6z"/><path fill="#858c80" d="m2 21 4-10 7 6 2 10z"/><path fill="#797e74" d="m18 23 4-8 6-1 3 7-5 5z"/><path fill="#bbbfb0" d="m22 15 6-1 3 7-6-2z"/></svg>`,
  pop: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M6 12a6 6 0 0 1 12 0v5l-2.5 2v-4H8.5v4L6 17v-5Z" fill="currentColor" fill-opacity="0.2"/><path d="M12 6v7M9 11.5h6"/></svg>`,
  techTree: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 4h11a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z" fill="currentColor" fill-opacity="0.14"/><path d="M8 9h7M8 13h7M8 17h4"/></svg>`,
  soundOn: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="4,9 9,9 14,5 14,19 9,15 4,15" fill="currentColor" fill-opacity="0.22"/><path d="M17.5 8.5a5 5 0 0 1 0 7M20 6a8.5 8.5 0 0 1 0 12"/></svg>`,
  soundOff: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="4,9 9,9 14,5 14,19 9,15 4,15" fill="currentColor" fill-opacity="0.18"/><path d="M17 9l4 6M21 9l-4 6"/></svg>`,
  pause: `<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>`,
  home: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10h16v9H4z" fill="currentColor" fill-opacity="0.18"/><path d="M4 10V6h3v2h3V6h4v2h3V6h3v4"/><path d="M10 19v-5h4v5"/></svg>`,
  dice: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="3" fill="currentColor" fill-opacity="0.16"/><circle cx="9" cy="9" r="1.1" fill="currentColor"/><circle cx="15" cy="9" r="1.1" fill="currentColor"/><circle cx="12" cy="12" r="1.1" fill="currentColor"/><circle cx="9" cy="15" r="1.1" fill="currentColor"/><circle cx="15" cy="15" r="1.1" fill="currentColor"/></svg>`,
  close: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>`,
  shield: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3Z" fill="currentColor" fill-opacity="0.2"/></svg>`,
  pierceShield: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3Z" fill="currentColor" fill-opacity="0.15"/><path d="M7 17L17 7M14 7h3v3"/></svg>`,
  speed: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 14h10M6 9h12M8 19h8"/><path d="M16 6l4 3-4 3"/></svg>`,
  carry: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8h12l1 11H5L6 8Z" fill="currentColor" fill-opacity="0.2"/><path d="M9 8a3 3 0 0 1 6 0"/></svg>`,
  ecoTab: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11l8-6 8 6v8H4z" fill="currentColor" fill-opacity="0.18"/><path d="M10 19v-5h4v5"/></svg>`,
  milTab: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3Z" fill="currentColor" fill-opacity="0.18"/><path d="M9 15l6-6M9 9l6 6"/></svg>`,
  compass: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="9"/><polygon points="12,5 14.5,12 12,11 9.5,12" fill="currentColor"/></svg>`,
  palette: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a9 9 0 1 0 0 18c1.4 0 2-1 1.6-2.1-.5-1.3.3-2.4 1.7-2.4H18a3 3 0 0 0 3-3C21 7.5 17 3 12 3Z" fill="currentColor" fill-opacity="0.16"/><circle cx="7.5" cy="11" r="1.2" fill="currentColor"/><circle cx="10.5" cy="7" r="1.2" fill="currentColor"/><circle cx="15" cy="7.5" r="1.2" fill="currentColor"/></svg>`,
};

let iconInstance = 0;
export function hudIcon(key: HudIconKey, className = 'hud-svg'): string {
  // Inline gradients share the document ID space, including icons in hidden dialogs.
  const markup = HUD_SVG_MAP[key];
  const svg = markup.includes('badge-paint-') ? markup.replaceAll('badge-paint-', `hud-${++iconInstance}-`) : markup;
  return `<span class="${className}" aria-hidden="true">${svg}</span>`;
}

const CIV_CREST_MAP: Record<string, string> = {
  aegis_kingdom: `<svg viewBox="0 0 32 32"><defs><linearGradient id="cg-ae" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#3b82f6"/><stop offset="100%" stop-color="#1e3a8a"/></linearGradient></defs><path d="M16 3L27 7v8c0 6.5-4.5 11.4-11 14C9.5 26.4 5 21.5 5 15V7l11-4Z" fill="url(#cg-ae)" stroke="#e2b857" stroke-width="1.8"/><path d="M16 7v16M10 13h12" stroke="#f6e3a8" stroke-width="2.4" stroke-linecap="round"/></svg>`,
  steppe_khanate: `<svg viewBox="0 0 32 32"><defs><linearGradient id="cg-st" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#d97706"/><stop offset="100%" stop-color="#78350f"/></linearGradient></defs><circle cx="16" cy="16" r="12.5" fill="url(#cg-st)" stroke="#e2b857" stroke-width="1.8"/><path d="M11 8c4.5 4 4.5 12 0 16" fill="none" stroke="#fef3c7" stroke-width="2.2" stroke-linecap="round"/><path d="M10 16h13M19 13l4 3-4 3" fill="none" stroke="#fef3c7" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  xuanyao_dynasty: `<svg viewBox="0 0 32 32"><defs><linearGradient id="cg-xy" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#dc2626"/><stop offset="100%" stop-color="#7f1d1d"/></linearGradient></defs><polygon points="16,3 27,9.5 27,22.5 16,29 5,22.5 5,9.5" fill="url(#cg-xy)" stroke="#e2b857" stroke-width="1.8"/><circle cx="16" cy="16" r="5" fill="none" stroke="#fde68a" stroke-width="1.8"/><path d="M16 7v4M16 21v4M7 16h4M21 16h4" stroke="#fde68a" stroke-width="1.8" stroke-linecap="round"/></svg>`,
  crescent_sultanate: `<svg viewBox="0 0 32 32"><defs><linearGradient id="cg-cs" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#10b981"/><stop offset="100%" stop-color="#064e3b"/></linearGradient></defs><circle cx="16" cy="16" r="12.5" fill="url(#cg-cs)" stroke="#e2b857" stroke-width="1.8"/><path d="M18.5 9.5a7 7 0 1 0 0 13 5.6 5.6 0 1 1 0-13Z" fill="#fde68a"/><polygon points="21,13 22,15.3 24.5,15.5 22.5,17 23.1,19.5 21,18.2 18.9,19.5 19.5,17 17.5,15.5 20,15.3" fill="#fde68a"/></svg>`,
  frostwolf_jarldom: `<svg viewBox="0 0 32 32"><defs><linearGradient id="cg-fw" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0284c7"/><stop offset="100%" stop-color="#0f172a"/></linearGradient></defs><circle cx="16" cy="16" r="12.5" fill="url(#cg-fw)" stroke="#bae6fd" stroke-width="1.8"/><path d="M16 7l-6 15 6-4 6 4-6-15Z" fill="#e0f2fe" fill-opacity="0.25" stroke="#e0f2fe" stroke-width="1.6" stroke-linejoin="round"/><path d="M9 11l14 10M23 11L9 21" stroke="#7dd3fc" stroke-width="1.5" stroke-linecap="round"/></svg>`,
  aurelian_empire: `<svg viewBox="0 0 32 32"><defs><linearGradient id="cg-au" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#9333ea"/><stop offset="100%" stop-color="#4c1d95"/></linearGradient></defs><path d="M16 3L27 7v8c0 6.5-4.5 11.4-11 14C9.5 26.4 5 21.5 5 15V7l11-4Z" fill="url(#cg-au)" stroke="#e2b857" stroke-width="1.8"/><path d="M16 8l-3 5h6l-3-5ZM10 13c0 5 2.5 8 6 9.5 3.5-1.5 6-4.5 6-9.5l-4 3-2-3-2 3-4-3Z" fill="#fde68a"/></svg>`,
  solaris_dominion: `<svg viewBox="0 0 32 32"><defs><linearGradient id="cg-so" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#eab308"/><stop offset="100%" stop-color="#713f12"/></linearGradient></defs><polygon points="16,2.5 20,7 26,6 25,12 29.5,16 25,20 26,26 20,25 16,29.5 12,25 6,26 7,20 2.5,16 7,12 6,6 12,7" fill="url(#cg-so)" stroke="#fef08a" stroke-width="1.4"/><circle cx="16" cy="16" r="5.5" fill="#7c2d12" stroke="#fef08a" stroke-width="1.6"/><circle cx="16" cy="16" r="2.2" fill="#fef08a"/></svg>`,
  ironforge_guild: `<svg viewBox="0 0 32 32"><defs><linearGradient id="cg-ir" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#ea580c"/><stop offset="100%" stop-color="#431407"/></linearGradient></defs><rect x="5" y="5" width="22" height="22" rx="4" fill="url(#cg-ir)" stroke="#e2b857" stroke-width="1.8"/><path d="M9 12h14l-2 4h-3v5h-4v-5h-3l-2-4Z" fill="#fde68a"/></svg>`,
};

export function getCivCrestSvg(civId: string, className = 'civ-crest-svg'): string {
  const svg =
    CIV_CREST_MAP[civId] ??
    `<svg viewBox="0 0 32 32"><circle cx="16" cy="16" r="12" fill="#334155" stroke="#e2b857" stroke-width="1.8"/></svg>`;
  return `<span class="${className}" aria-hidden="true">${svg}</span>`;
}
