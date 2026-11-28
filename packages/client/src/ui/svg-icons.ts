/**
 * Crisp inline vector glyphs & 8-civilization heraldic crests for the
 * Imperial Slate & Burnished Gold HUD (zero OS emoji fallback inconsistency).
 */
import type { EntityDef, TechDef } from '@empire/contracts';
import { fieldIcons } from './field-icon-art.js';
import { fieldStatusIcons } from './field-status-art.js';

export type TechIconKey = 'techWeapons' | 'techArmor' | 'techEconomy' | 'techMining' | 'techFortification' | 'techNaval' | 'techImperial'
  | 'techLoom' | 'techWheelbarrow' | 'techHandCart';

const toolIcons = new Map<string, TechIconKey>([
  ['loom', 'techLoom'], ['wheelbarrow', 'techWheelbarrow'], ['hand_cart', 'techHandCart'],
]);

/** Classify by what the research changes, including named targets from content packs. */
export function techIconKey(tech: TechDef, entities: ReadonlyMap<string, EntityDef>, unique = false): TechIconKey {
  const tool = toolIcons.get(tech.id);
  if (tool) return tool;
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
  if (tech.modifiers.length && tech.modifiers.every(m =>
    m.stat === 'gatherer.gatherPerTickMilli.gold' || m.stat === 'gatherer.gatherPerTickMilli.stone')) return 'techMining';
  if (changes('gatherer.') || changes('resourceNode.') || targets.has('trade') || targets.has('farm')) return 'techEconomy';
  if (targets.has('defense') || targets.has('wall') || targets.has('building') && changes('health.')) return 'techFortification';
  if (changes('combat.') || tech.hooks.some(h => h.event === 'onAttackHit' || h.params.enableBallistics)) return 'techWeapons';
  if (changes('health.armorByClass.')) return 'techArmor';
  if (targets.has('villager') || targets.has('economic') || changes('cost.')) return 'techEconomy';
  if (targets.has('military')) return 'techWeapons';
  return 'techImperial';
}

export type HudIconKey =
  | keyof typeof fieldStatusIcons
  | TechIconKey
  | 'multiplayer' | 'archives' | 'codex' | 'parade' | 'policy' | 'diplomacy'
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
  | 'statAtk'
  | 'statRange'
  | 'shield'
  | 'pierceShield'
  | 'speed'
  | 'carry'
  | 'stop'
  | 'attackMove'
  | 'attackGround'
  | 'formationBox'
  | 'formationStaggered'
  | 'formationFlank'
  | 'ageUp'
  | 'research'
  | 'ecoTab'
  | 'techTab'
  | 'milTab'
  | 'stopTab'
  | 'helpBar'
  | 'lobbyBar'
  | 'gearBar'
  | 'boltSmall'
  | 'compass'
  | 'palette'
  | 'gear';

const gilt = 'url(#badge-paint-gold)';
const glaze = 'url(#badge-paint-glaze)';
const steel = 'url(#badge-paint-steel)';

function enamel(art: string, light: string, dark: string): string {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" stroke-linecap="round" stroke-linejoin="round">
    <defs>
      <linearGradient id="badge-paint-gold" x2="75%" y2="95%"><stop stop-color="#f1d9a5"/><stop offset=".44" stop-color="#c9a570"/><stop offset="1" stop-color="#997548"/></linearGradient>
      <linearGradient id="badge-paint-steel" x2="75%" y2="95%"><stop stop-color="#e5e8dc"/><stop offset=".4" stop-color="#acb9b4"/><stop offset="1" stop-color="#556565"/></linearGradient>
      <linearGradient id="badge-paint-glaze" x2="66%" y2="100%"><stop stop-color="${light}"/><stop offset="1" stop-color="${dark}"/></linearGradient>
    </defs>
    <g fill="${gilt}" stroke="#503b28" stroke-width="1.12">${art}</g>
  </svg>`;
}

// A light blade face, dark fuller and wrapped grip read even at toolbar size.
const swordArt = `<path fill="${steel}" d="m9 20 12-14 8-4-3 9-13 13z"/>
  <path fill="#f8f6de" stroke="none" d="M11 20 23 7l4-3-2 4-13 14z"/>
  <path d="m6 19 2-2 8 8-2 2-3-2-5 6-4-3 6-6z"/>
  <path stroke="#6d3f2c" stroke-width="2.5" d="m5 27 3-3"/>`;
const axeArt = `<path fill="#985b33" d="m5 8 2-2 20 20-3 2z"/>
  <path fill="${steel}" d="m5 5 4 1 2-2 5 8-5 3-3-5-4-3z"/>`;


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
  ageUp: enamel(`<path fill="${glaze}" d="M4 29V17l7-4v5h10v-5l7 4v12z"/>
    <path d="M12 24v-9H7l9-12 9 12h-5v9z"/><path fill="#ffedac" stroke="none" d="m16 6-6 8h5v8h1z"/>
    <path d="M4 25h24v4H4z"/>`, '#9fa89b', '#54665d'),
  research: enamel(`<path fill="#e6d09b" d="m3 12 16-7 9 15-19 10q0-4-6-18z"/>
    <path fill="#b08b62" d="m3 12 15-7q3-1 4 2l-16 8q-1-3-3-3z"/>
    <path fill="none" stroke="#9b805a" d="m8 18 8-4m-7 7 4-2"/>
    <path fill="${steel}" d="m21 8-2 17-2 4 0-6 2-16zm0 1 7 13 1 5-4-4-6-13z"/>
    <circle cx="20" cy="7" r="3.2"/><circle cx="20" cy="7" r="1.1" fill="#326b6b" stroke="none"/>`, '#518781', '#235356'),
  techWeapons: enamel(`<path fill="#ba8c5f" d="m6 14.6 11-9.2 2.2 2.9-10.9 9z"/>
    <path fill="${steel}" d="m13 5.8 4.1-3.6 7.7 7.2-4.1 3.9z"/><path stroke="none" fill="#e5e8dc" d="m14.6 5.8 2.4-2 5 4.8-2.6 1.7z"/>
    <path fill="${steel}" d="M2 16.4h11l2-2.2h14.5v5.1l-5.5 1.9-3.3 3.6 1.4 2.3 4.4 1.1.4 2H9v-2l4-1.5 1-3.6-3.5-2.7L5 19z"/>
    <path stroke="none" fill="#d7dccb" d="m4.6 17.1 9.4.1 1.4-2h13l-1 2.6H14.5l-2.2 1z"/>
    <path fill="none" stroke="#b6976c" d="m15.8 25.6 3.3-.2"/>`, '#a8564c', '#602b34'),
  techArmor: enamel(`<path fill="${steel}" d="m3 8 4-5.6L12 3q3.8 5 8 0l5 .2 4 5.2-4 5.2-2.2 10.5-6.9 6-7.4-5.8L6.8 14z"/>
    <path fill="#d0d8c9" stroke="none" d="m7.8 4 3.4.1q2.4 3.7 4.7 4.4v15.6l-5.4-3.3L8.7 12l-3-3.5z"/>
    <path fill="none" stroke="#d3af7a" stroke-width="2.2" d="m9.6 21.3 6.4 4 6.2-4"/>
    <path fill="none" stroke="#526263" stroke-width="1.6" d="m9.8 12.7 3.5 2m5.2-.1 4-2.3"/>`, '#547a93', '#283d57'),
  techEconomy: enamel(`<path fill="${steel}" d="M13.7 5.8 16 2l2.2 3.8-.9 18.7 5.4 3.3v2.3H9.5v-2.4l5.1-3.1z"/>
    <path fill="none" stroke="#d1b683" stroke-width="1.75" d="m6.8 9-4.5 9.8m4.5-9.6 4.7 9.5m13.3-10 4.7 9.6m-4.7-9.6-4.7 9.8"/>
    <path d="M1.2 18h11.4q-1 5.5-5.7 5.5T1.2 18zm18.1 0h11.5q-.7 5.4-5.7 5.4T19.3 18zM5 6.8l11-2.1 11 2.1-.1 2.7-10.8-1.9L5.1 9.4z"/>
    <path fill="none" stroke="#f3dfb1" d="M2.6 18.9h7.3m11.2 0h7.8M6 7.6l7.2-1.3"/>`, '#66865b', '#2f5241'),
  // Open warp threads, a half-woven cloth roll and a shuttle across the wooden uprights.
  techLoom: enamel(`<path fill="#805337" d="m5 4 3-.5 1.5 22-2 4-3 .5 1.4-6zM24 3l3 1 1 21 2 4-3.4.5-2.5-3z"/>
    <path fill="#b67e4b" d="m3 4 23-2 3 2-.1 2.5-24 2z"/>
    <path fill="none" stroke="#f4dfb3" stroke-width="1.7" d="m9.5 7 .6 11m3.7-11.4.6 11m3.7-11.3.6 11m3.6-11.4.7 11"/>
    <path fill="${glaze}" d="m8 15 15.6-1.3.8 11.6-15.6 1.2z"/>
    <path fill="none" stroke="#b5ddd0" stroke-width="1.4" d="m10 21 12.1-1m-12 3.6 11.8-1"/>
    <path fill="#c39158" d="m5 25 21-1.6 1.6 1.4-.5 2.2-21.4 1.4-1.2-1.8z"/>
    <path fill="#d29a64" d="m4 19.8 1.3-3 19.8-5.2 4 .6-2.6 2.7-19.4 5.1z"/>
    <path fill="#be7157" stroke="#ffe0a3" stroke-width="1.2" d="m13 15.2 4.8-1.3 1 2.7-4.8 1.3z"/>`, '#659f96', '#295858'),
  // A single large front wheel and two open handles keep the barrow legible beside the heavy cart.
  techWheelbarrow: enamel(`<path fill="none" stroke="#d4aa70" stroke-width="2.8" d="m10 18 13-5 6.5-4m-22 12 17-5 5.9-3.7"/>
    <path fill="none" stroke="#a67a4c" stroke-width="2.5" d="m17.5 19 2 6.8h2.5"/>
    <path fill="#9c6545" d="M2.5 10.8 20 13l3-2.2-4.8 9.6-9.5.2z"/>
    <path fill="#bf9460" d="m2.5 10.8 14.9-2.4 5.6 2.4-4.7 3.3z"/>
    <path fill="${glaze}" d="m5.4 10.6 1.1-4.1 5.7-1.3 3.1 2.8.2 3.1z"/>
    <path fill="none" stroke="#e4b373" stroke-width="1.3" d="m8 16.1 10.4 1.2"/>
    <circle cx="8.6" cy="23.3" r="5.9" fill="#543d2d" stroke="#e1b77e" stroke-width="1.7"/>
    <path fill="none" stroke="#c69766" stroke-width="1.4" d="M8.6 18.8v9m-3.9-6.8 7.8 4.5m-7.8 0 7.8-4.5"/>
    <circle cx="8.6" cy="23.3" r="1.65" fill="${steel}"/>`, '#96afa0', '#536f62'),
  techHandCart: enamel(`<path fill="none" stroke="#d3a36b" stroke-width="2.5" d="m18 19 12-7.4"/>
    <path fill="#b98853" d="M3 11 23 9l2 11-22 2z"/>
    <path fill="#936245" d="m3 14 20-1.8.8 7.4L4 21.7z"/>
    <path fill="${glaze}" d="m4.3 11.4.2-6L12.3 4l2 6.7zm11.2-1.1-.8-5.7 6.7-1.2 1.6 6z"/>
    <path fill="none" stroke="#e4c88c" stroke-width="1.1" d="m8.6 4.7 1.2 5.9m8.3-6.4 1.4 5.4M5 16.7l17.8-1.5"/>
    <g fill="#594335" stroke="#dfb780" stroke-width="1.5"><circle cx="8.2" cy="23.4" r="4.9"/><circle cx="21.1" cy="22.3" r="4.9"/></g>
    <path fill="none" stroke="#c7a171" stroke-width="1.35" d="m8.2 19.8 0 7.3m-3.2-5.5 6.4 3.7m9.7-6.7v7.3m-3.2-5.5 6.4 3.7"/>
    <g fill="${steel}"><circle cx="8.2" cy="23.4" r="1.35"/><circle cx="21.1" cy="22.3" r="1.35"/></g>`, '#b9a488', '#806a57'),
  techMining: enamel(`<path fill="${steel}" d="m14 18 8-3 7 5-2 7-12 1-5-5z"/>
    <path d="m5 22 7-3 5 5-4 5H5l-3-3z"/>
    <path fill="#996746" d="m6 22-2-2L19 5l2 2z"/>
    <path fill="${steel}" d="M11 3q11-1 17 12l-8-6-3-1-4-2z"/>
    <path fill="none" stroke="#ffe29c" d="m5 24 5-2m7-2 5-2"/>`, '#b58c5d', '#645040'),
  techFortification: enamel(`<path fill="${steel}" d="M2 5.4h5.8v5h4.3v-5h7.5v5h4.3v-5h6.2v22.2H2z"/>
    <path fill="#d2d7c6" stroke="none" d="M3 6.3h3.6v5.3h6.5V6.3h4.7v7H3z"/>
    <path fill="none" stroke="#687271" stroke-width="1.7" d="M2.8 17h26.4M3 22.7h26.2m-21-5.5v5.3m13-5.3v5.1m-7.3.5v4.4"/>
    <path d="M1.5 26.5h29v2.1h-29z"/>`, '#b8885e', '#614735'),
  techNaval: enamel(`<circle cx="16" cy="5.1" r="3.5" fill="none" stroke="#e9cd94" stroke-width="2.6"/>
    <path d="M14.3 8h3.4v3.6h4.7v2.9h-4.7v10.1q3.7-1 7.4-6.2l-3.4-.5 6.6-5.3 1.3 8.6-2.3-1Q23.2 27.8 16 30 8.7 27.8 4.7 20.2l-2.2 1.1 1.3-8.5 6.5 5.1-3.5.8q3 4.7 7.5 6v-10h-4.8v-3.1h4.8z"/>
    <path fill="none" stroke="#f5dfad" stroke-width="1.4" d="M15.4 10v13M4.6 16.1l2.9 6.2"/>`, '#478c90', '#224b60'),
  techImperial: enamel(`<path d="m2.1 9.7 8.8 5.4L16 3l5.3 12.1 8.9-5.4-3.7 15H5.9z"/>
    <path fill="${glaze}" d="M5.2 23h21.7v4.7H5.2z"/><path d="M5.1 27.1h21.8v2.3H5.1z"/>
    <path fill="#a94c56" stroke="#ffdc8a" stroke-width="1.4" d="m16 13 3.3 4.3-3.3 4.4-3.2-4.4z"/>
    <path fill="none" stroke="#f5dfae" d="m4.6 12 2.5 8.7m8.4-14-3.2 8"/>`, '#926477', '#55334d'),
};

const HUD_SVG_MAP: Record<HudIconKey, string> = {
  ...HERALDIC_ICONS,
  ...fieldIcons,
  ...fieldStatusIcons,
  food: `<svg viewBox="0 0 32 32" fill="none" stroke-linejoin="round"><path d="m6 29 16-24M11 23l13-18" stroke="#986b37" stroke-width="2"/><g fill="#e3b959" stroke="#845d30" stroke-width=".8"><path d="M11 21c-5-1-6-6-4-10 4 2 6 6 4 10Zm4-6c-4-2-5-7-3-11 4 3 5 6 3 11Zm4-5c-2-2-1-5 2-9 2 3 1 6-2 9ZM12 22c6 1 10-1 13-6-6-1-10 1-13 6Zm4-7c6 0 10-2 12-7-6 1-9 3-12 7Z"/></g><path d="m7 27 6-8m7-5 5-4" stroke="#f5d993" stroke-width="1.3"/></svg>`,
  wood: `<svg viewBox="0 0 32 32" stroke="#533b26" stroke-linejoin="round"><path fill="#be8a58" d="m4 16 13-9q4-1 6 3t-1 6L9 23z"/><path fill="#795637" d="m7 20 15-10 2 2-15 11z"/><path fill="#b9824c" d="m12 20 13-9q4-1 5 4l-1 3-13 10z"/><path fill="#9e7046" d="m6 14 14-10q3-1 5 2t0 6l-14 9z"/><g fill="#dab07a"><ellipse cx="7" cy="20" rx="4.3" ry="5" transform="rotate(-30 7 20)"/><ellipse cx="15" cy="24" rx="4" ry="4.7" transform="rotate(-30 15 24)"/><ellipse cx="10" cy="16" rx="4.1" ry="4.8" transform="rotate(-30 10 16)"/></g><path fill="none" stroke="#9b6d45" d="M9 14q3-1 3 3m2 5q2-1 3 2m-12-5q2-1 3 2"/></svg>`,
  gold: `<svg viewBox="0 0 32 32" stroke="#745423" stroke-width="1" stroke-linejoin="round"><path fill="#ab782b" d="m2 21 6-10 10-2 2 9-8 8Z"/><path fill="#e5b854" d="m2 21 7-7 7-1-4 10z"/><path fill="#ffe094" d="m8 11 10-2-2 4-7 1z"/><path fill="#946024" d="m13 22 8-14 7 3 2 7-7 7z"/><path fill="#f0c15d" d="m17 22 5-10 5 1-4 11z"/><path fill="#ffe4a0" d="m21 8 7 3-1 2-5-1z"/><path fill="#c49643" d="m8 25 5-6 9 1-1 6-10 2z"/><path fill="#f5d585" d="m13 19 9 1-4 3-9 2z"/></svg>`,
  stone: `<svg viewBox="0 0 32 32" stroke="#515648" stroke-width="1" stroke-linejoin="round"><path fill="#a5a69a" d="m2 21 4-10 10-4 7 4 1 10-9 6z"/><path fill="#d6d2bf" d="m6 11 10-4 7 4-10 6z"/><path fill="#858c80" d="m2 21 4-10 7 6 2 10z"/><path fill="#797e74" d="m18 23 4-8 6-1 3 7-5 5z"/><path fill="#bbbfb0" d="m22 15 6-1 3 7-6-2z"/></svg>`,
};

let iconInstance = 0;
export function hudIcon(key: HudIconKey, className = 'hud-svg', instance?: string): string {
  // Inline gradients share the document ID space, including icons in hidden dialogs.
  const markup = HUD_SVG_MAP[key];
  const svg = markup.includes('badge-paint-') ? markup.replaceAll('badge-paint-', `hud-${instance ?? ++iconInstance}-`) : markup;
  return `<span class="${className}" aria-hidden="true">${svg}</span>`;
}

const crestCells = new Map<string, readonly [number, number]>([
  ['aegis_kingdom', [0, 0]], ['steppe_khanate', [1, 0]],
  ['xuanyao_dynasty', [2, 0]], ['crescent_sultanate', [3, 0]],
  ['frostwolf_jarldom', [0, 1]], ['aurelian_empire', [1, 1]],
  ['solaris_dominion', [2, 1]], ['ironforge_guild', [3, 1]],
]);

export function getCivCrestSvg(civId: string, className = 'civ-crest-svg'): string {
  const cell = crestCells.get(civId);
  const artwork = cell
    ? `<svg viewBox="${cell[0] * 96} ${cell[1] * 96} 96 96"><image width="384" height="192" href="/assets/ui/civilization-heraldry.webp"/></svg>`
    : '<svg viewBox="0 0 32 32"><path d="M4 5h24v10c0 7-7 12-12 15C11 27 4 22 4 15z" fill="#444247" stroke="#c7b48a" stroke-width="2"/></svg>';
  return `<span class="${className}" aria-hidden="true">${artwork}</span>`;
}
