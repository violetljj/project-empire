import { stamp } from './field-icon-art.js';

// Battlefield conditions use the physical object that caused the effect.
export const fieldStatusIcons = {
  prestige: stamp(`<path d="m9 17-3 12 6-3 3 4 2-12m-1 0 3 12 3-4 5 2-4-12" fill="#a0594c"/>
    <path d="m16 2 4 2 5 1 1 4 3 5-3 5-1 4-5 1-4 2-4-2-5-1-1-4-3-5 3-5 1-4 5-1z"/>
    <circle cx="16" cy="14" r="7.7" fill="#617b73" stroke="#f1d9a5"/>
    <path d="m10 11 4 2 2-5 2 5 4-2-2 7h-8z" fill="#eacb8d"/>`),
  signalPin: stamp(`<ellipse cx="16" cy="26" rx="11" ry="3" fill="#685847"/>
    <path d="M16 26C13 20 7 15 7 10a9 9 0 1 1 18 0c0 6-6 12-9 16Z" fill="var(--pin-face, #ad6652)"/>
    <path d="M9 10a7 7 0 0 1 6-7" fill="none" stroke="#f1c28e" stroke-width="2"/>
    <circle cx="16" cy="10" r="3" fill="#ebd4a3"/>`),
  formationLine: stamp(`<path d="M2 22h28v4H2z" fill="#8b7050"/>
    <path d="M3 11h6v7H3zm10 0h6v7h-6zm10 0h6v7h-6z" fill="#c9a570"/>
    <path d="M4 12h4m6 0h4m6 0h4" fill="none" stroke="#f1d9a5" stroke-width="1.5"/>`),
  highGround: stamp(`<path d="M2 26 11 9l3 5 6-12 11 24Z" fill="#8d9990"/>
    <path d="m20 3 1 12-5-2 4-10Zm-9 7 2 9-5-3Z" fill="#e9e5ca" stroke="none"/>
    <path d="m20 11 9 14H11z" fill="#657470" stroke="none"/>`),
  forestCover: stamp(`<path d="m15 2 11 11-5 1 8 7-10 1v7h-5v-7H5l7-8-5 1z" fill="#82977b"/>
    <path d="m15 3 2 9-7 2 4-5zM16 13l1 7-10 1 6-6z" fill="#b4bf90" stroke="none"/>
    <path d="m19 22-2 6h-2v-6z" fill="#947453" stroke="none"/>`),
  ford: stamp(`<path d="M2 13q4-5 8-1t9 0 11 0v4q-5-3-10 1t-10-1-8 1z" fill="#9fafaa"/>
    <path d="M2 22q4-5 8-1t9 0 11 0v4q-5-3-10 1t-10-1-8 1z" fill="#708e93"/>
    <path d="M3 13q4-4 8-1m10 0q4-3 8 0" fill="none" stroke="#e0e3ca" stroke-width="1.3"/>`),
  fieldStakes: stamp(`<path d="m3 27 4-16 4-6 1 8-5 15zm9 0L17 8l4-6 1 9-6 17zm10-1 3-12 4-6v8l-3 12z" fill="#b3976c"/>
    <path d="m8 12 3-6v6zm10-3 3-6v7zm8 6 3-6-1 7z" fill="#f0d8ac" stroke="none"/>
    <path d="m2 20 28-3v4L2 24z" fill="#786548"/>`),
  icebound: stamp(`<path d="m2 18 16-3 12 3-5 6-16 1z" fill="#947851"/>
    <path d="m9 14 8-10v10zm9 0V3l7 10z" fill="#d7c6a0"/>
    <path d="m2 26 6-4 7 5-6 4zm11-1 9-3 9 3-6 5z" fill="#a7c4ca"/>
    <path d="m14 25 9-2 5 2-7 1z" fill="#e2e8da" stroke="none"/>`),
  frost: stamp(`<path d="M16 3v25M5 9l22 13M5 23l22-14M12 5l4 4 4-4m-8 21 4-4 4 4M5 14l5-2-1-5m13 18 1-5 5-2m-17 7-1-5-5-2m18-11 1 5 5 2" fill="none" stroke="#839a9d" stroke-width="3"/>
    <path d="M16 3v23M5 9l20 12M5 23 26 10" fill="none" stroke="#d3e2dd" stroke-width="1.5"/>`),
} as const;
