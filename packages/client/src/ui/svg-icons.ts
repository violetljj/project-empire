/**
 * Crisp inline vector glyphs & 8-civilization heraldic crests for the
 * Imperial Slate & Burnished Gold HUD (zero OS emoji fallback inconsistency).
 */

export type HudIconKey =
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

const HUD_SVG_MAP: Record<HudIconKey, string> = {
  food: `<svg viewBox="0 0 32 32" fill="none" stroke-linejoin="round"><path d="m6 29 16-24M11 23l13-18" stroke="#986b37" stroke-width="2"/><g fill="#e3b959" stroke="#845d30" stroke-width=".8"><path d="M11 21c-5-1-6-6-4-10 4 2 6 6 4 10Zm4-6c-4-2-5-7-3-11 4 3 5 6 3 11Zm4-5c-2-2-1-5 2-9 2 3 1 6-2 9ZM12 22c6 1 10-1 13-6-6-1-10 1-13 6Zm4-7c6 0 10-2 12-7-6 1-9 3-12 7Z"/></g><path d="m7 27 6-8m7-5 5-4" stroke="#f5d993" stroke-width="1.3"/></svg>`,
  wood: `<svg viewBox="0 0 32 32" stroke="#533b26" stroke-linejoin="round"><path fill="#be8a58" d="m4 16 13-9q4-1 6 3t-1 6L9 23z"/><path fill="#795637" d="m7 20 15-10 2 2-15 11z"/><path fill="#b9824c" d="m12 20 13-9q4-1 5 4l-1 3-13 10z"/><path fill="#9e7046" d="m6 14 14-10q3-1 5 2t0 6l-14 9z"/><g fill="#dab07a"><ellipse cx="7" cy="20" rx="4.3" ry="5" transform="rotate(-30 7 20)"/><ellipse cx="15" cy="24" rx="4" ry="4.7" transform="rotate(-30 15 24)"/><ellipse cx="10" cy="16" rx="4.1" ry="4.8" transform="rotate(-30 10 16)"/></g><path fill="none" stroke="#9b6d45" d="M9 14q3-1 3 3m2 5q2-1 3 2m-12-5q2-1 3 2"/></svg>`,
  gold: `<svg viewBox="0 0 32 32" stroke="#745423" stroke-width="1" stroke-linejoin="round"><path fill="#ab782b" d="m2 21 6-10 10-2 2 9-8 8Z"/><path fill="#e5b854" d="m2 21 7-7 7-1-4 10z"/><path fill="#ffe094" d="m8 11 10-2-2 4-7 1z"/><path fill="#946024" d="m13 22 8-14 7 3 2 7-7 7z"/><path fill="#f0c15d" d="m17 22 5-10 5 1-4 11z"/><path fill="#ffe4a0" d="m21 8 7 3-1 2-5-1z"/><path fill="#c49643" d="m8 25 5-6 9 1-1 6-10 2z"/><path fill="#f5d585" d="m13 19 9 1-4 3-9 2z"/></svg>`,
  stone: `<svg viewBox="0 0 32 32" stroke="#515648" stroke-width="1" stroke-linejoin="round"><path fill="#a5a69a" d="m2 21 4-10 10-4 7 4 1 10-9 6z"/><path fill="#d6d2bf" d="m6 11 10-4 7 4-10 6z"/><path fill="#858c80" d="m2 21 4-10 7 6 2 10z"/><path fill="#797e74" d="m18 23 4-8 6-1 3 7-5 5z"/><path fill="#bbbfb0" d="m22 15 6-1 3 7-6-2z"/></svg>`,
  pop: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M6 12a6 6 0 0 1 12 0v5l-2.5 2v-4H8.5v4L6 17v-5Z" fill="currentColor" fill-opacity="0.2"/><path d="M12 6v7M9 11.5h6"/></svg>`,
  idle: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M18 15H6l1.4-2.1A7 7 0 0 0 8.5 9V8a3.5 3.5 0 0 1 7 0v1a7 7 0 0 0 1.1 3.9L18 15Z" fill="currentColor" fill-opacity="0.2"/><path d="M10.2 18a2 2 0 0 0 3.6 0"/></svg>`,
  techTree: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M6 4h11a2 2 0 0 1 2 2v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2Z" fill="currentColor" fill-opacity="0.14"/><path d="M8 9h7M8 13h7M8 17h4"/></svg>`,
  lobby: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 19L19 5M14 5h5v5"/><path d="M19 19L5 5M10 5H5v5"/><path d="M7 17l-2 2M17 17l2 2"/></svg>`,
  soundOn: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="4,9 9,9 14,5 14,19 9,15 4,15" fill="currentColor" fill-opacity="0.22"/><path d="M17.5 8.5a5 5 0 0 1 0 7M20 6a8.5 8.5 0 0 1 0 12"/></svg>`,
  soundOff: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><polygon points="4,9 9,9 14,5 14,19 9,15 4,15" fill="currentColor" fill-opacity="0.18"/><path d="M17 9l4 6M21 9l-4 6"/></svg>`,
  pause: `<svg viewBox="0 0 24 24" fill="currentColor"><rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/></svg>`,
  home: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="M4 10h16v9H4z" fill="currentColor" fill-opacity="0.18"/><path d="M4 10V6h3v2h3V6h4v2h3V6h3v4"/><path d="M10 19v-5h4v5"/></svg>`,
  dice: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="3" fill="currentColor" fill-opacity="0.16"/><circle cx="9" cy="9" r="1.1" fill="currentColor"/><circle cx="15" cy="9" r="1.1" fill="currentColor"/><circle cx="12" cy="12" r="1.1" fill="currentColor"/><circle cx="9" cy="15" r="1.1" fill="currentColor"/><circle cx="15" cy="15" r="1.1" fill="currentColor"/></svg>`,
  close: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>`,
  sword: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 4.5L20 4l-.5 5.5-8.5 8.5-5-5 8.5-8.5Z" fill="currentColor" fill-opacity="0.2"/><path d="M5 15l4 4M4 20l3-3"/></svg>`,
  shield: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3Z" fill="currentColor" fill-opacity="0.2"/></svg>`,
  pierceShield: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3Z" fill="currentColor" fill-opacity="0.15"/><path d="M7 17L17 7M14 7h3v3"/></svg>`,
  speed: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 14h10M6 9h12M8 19h8"/><path d="M16 6l4 3-4 3"/></svg>`,
  carry: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M6 8h12l1 11H5L6 8Z" fill="currentColor" fill-opacity="0.2"/><path d="M9 8a3 3 0 0 1 6 0"/></svg>`,
  stop: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="8,3 16,3 21,8 21,16 16,21 8,21 3,16 3,8" fill="currentColor" fill-opacity="0.2"/><path d="M9 9l6 6M15 9l-6 6"/></svg>`,
  attackMove: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M5 19L18 6M13 6h5v5"/><path d="M6 9l5 5M4 16l4 4"/></svg>`,
  formationBox: `<svg viewBox="0 0 24 24" fill="currentColor"><rect x="4" y="4" width="4" height="4" rx="1"/><rect x="10" y="4" width="4" height="4" rx="1"/><rect x="16" y="4" width="4" height="4" rx="1"/><rect x="4" y="10" width="4" height="4" rx="1"/><rect x="10" y="10" width="4" height="4" rx="1"/><rect x="16" y="10" width="4" height="4" rx="1"/><rect x="4" y="16" width="4" height="4" rx="1"/><rect x="10" y="16" width="4" height="4" rx="1"/><rect x="16" y="16" width="4" height="4" rx="1"/></svg>`,
  formationStaggered: `<svg viewBox="0 0 24 24" fill="currentColor"><circle cx="6" cy="6" r="2"/><circle cx="14" cy="6" r="2"/><circle cx="10" cy="12" r="2"/><circle cx="18" cy="12" r="2"/><circle cx="6" cy="18" r="2"/><circle cx="14" cy="18" r="2"/></svg>`,
  formationFlank: `<svg viewBox="0 0 24 24" fill="currentColor"><rect x="3" y="5" width="4" height="4" rx="1"/><rect x="3" y="11" width="4" height="4" rx="1"/><rect x="3" y="16" width="4" height="4" rx="1"/><rect x="17" y="5" width="4" height="4" rx="1"/><rect x="17" y="11" width="4" height="4" rx="1"/><rect x="17" y="16" width="4" height="4" rx="1"/><circle cx="12" cy="12" r="2"/></svg>`,
  ageUp: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 18h16l-1-8-4.5 3.5L12 5l-2.5 8.5L5 10l-1 8Z" fill="currentColor" fill-opacity="0.24"/></svg>`,
  research: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="6" fill="currentColor" fill-opacity="0.18"/><path d="M15.5 15.5L20 20M11 8v6M8 11h6"/></svg>`,
  ecoTab: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11l8-6 8 6v8H4z" fill="currentColor" fill-opacity="0.18"/><path d="M10 19v-5h4v5"/></svg>`,
  milTab: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3Z" fill="currentColor" fill-opacity="0.18"/><path d="M9 15l6-6M9 9l6 6"/></svg>`,
  compass: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="9"/><polygon points="12,5 14.5,12 12,11 9.5,12" fill="currentColor"/></svg>`,
  palette: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3a9 9 0 1 0 0 18c1.4 0 2-1 1.6-2.1-.5-1.3.3-2.4 1.7-2.4H18a3 3 0 0 0 3-3C21 7.5 17 3 12 3Z" fill="currentColor" fill-opacity="0.16"/><circle cx="7.5" cy="11" r="1.2" fill="currentColor"/><circle cx="10.5" cy="7" r="1.2" fill="currentColor"/><circle cx="15" cy="7.5" r="1.2" fill="currentColor"/></svg>`,
  gear: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4Z" fill="currentColor" fill-opacity="0.18"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09a1.65 1.65 0 0 0 1.51-1 1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33h.08a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82v.08a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/></svg>`,
};

export function hudIcon(key: HudIconKey, className = 'hud-svg'): string {
  return `<span class="${className}" aria-hidden="true">${HUD_SVG_MAP[key]}</span>`;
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
