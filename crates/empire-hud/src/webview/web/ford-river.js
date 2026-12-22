// A two-colour woodcut of the crossing, not an illustration of a
// playable route. The washed edges leave the name and back key legible.
export const river = `<svg class="ford-river" viewBox="0 -10 780 158" preserveAspectRatio="xMidYMid meet" aria-hidden="true">
  <defs>
    <radialGradient id="ford-sky" cx="64%" cy="62%" r="52%" gradientTransform="translate(0 -1.12) scale(1 2.8)">
      <stop stop-color="#fed391"/><stop offset=".42" stop-color="#ac8761"/>
      <stop offset=".76" stop-color="#536067"/><stop offset="1" stop-color="#192e41"/>
    </radialGradient>
    <linearGradient id="ford-fall">
      <stop stop-color="#101e2e"/><stop offset=".19" stop-color="#101e2e" stop-opacity=".95"/>
      <stop offset=".48" stop-color="#1a2e3e" stop-opacity="0"/><stop offset=".78" stop-color="#182b3e" stop-opacity=".06"/>
      <stop offset="1" stop-color="#101e2e" stop-opacity=".9"/>
    </linearGradient>
    <linearGradient id="ford-water" x2="0" y2="1">
      <stop stop-color="#b39166"/><stop offset=".38" stop-color="#626761"/>
      <stop offset="1" stop-color="#152739"/>
    </linearGradient>
    <path id="ford-pine" d="M0 0l-4 13 2-1-5 12 4-2-7 13 4-2-6 10 11-2v13h2V41l10 2-6-11 4 2-6-12 4 2-5-12 2 1z"/>
    <g id="ford-town">
      <path d="M0 0v-11l7-8 9 8v-6l9-11h6l5 7v-10h4v13l5 6 7-5 6 6v-8l6-6 7 6v10l7-4 5 4V0z"/>
      <path d="M16-16l9-12h6l-8 12zm42-3 6-6 7 6zM4-9h2v3H4zm23-4h2v4h-2zm12 4h2v3h-2zm23-7h2v4h-2z" fill="#ecc685"/>
    </g>
    <g id="ford-sail" stroke="#1a2a37" stroke-width="1">
      <path d="M-1-4V-33l-6-14h5l4 13L1-4z" fill="#223444"/>
      <path d="M-4-31v-14m-2 7 5-2m-4 6 5-2" fill="none" stroke="#bd9e73" stroke-width=".85"/>
    </g>
  </defs>
  <path fill="url(#ford-sky)" d="M0-10H780V148H0z"/>
  <circle cx="475" cy="69" r="38" fill="#ffdda0" opacity=".45"/>
  <circle cx="475" cy="69" r="31" fill="#ffe5ae"/>
  <path fill="#fff0c7" opacity=".46" d="M353 54l43-4 31 1 10-2 33 2h-42l-34 4zm53 3h42l-26 2zm92 4 23-2 23-3-9 3 32-2-31 5z"/>
  <path fill="#827967" d="m110 86 154-68 22 16 8-9 14 10 19-4 57 30 10-2 20 8 16-6 53 21 33-16 18-3 10-12 33-12 12-16 6 5 42-18 24 17 42-9 78 40v55H110z"/>
  <path fill="#f9d693" opacity=".54" d="m577 39 12-16 6 5 42-18-19 13 5-1-24 15 7-9-18 10 3-8zM317 34l10-3 44 25-29-10 6-1-19-8z"/>
  <path fill="#485158" d="m0 64 243-32 55 5 34 15 18 2 66 28 69 11 73-13 108-50 114 8v99H0z"/>
  <path fill="#354855" d="m224 82 82-28 42 30 99 12 115-2 100-40 56-5 75-1v68H217z"/>
  <path fill="url(#ford-water)" d="M0 94h780v54H0z"/>
  <path fill="#fed69a" opacity=".72" d="M419 99h75l-19 2h-52zm21 5 67-1-49 3zm-2 4 78-1-46 3h-43zm-19 4h51l-39 2zm30 3 32-2h33l-12 2zm-16 3h43l-50 3zm-10 7 55-1-29 3zm12 5h41l-18 2zm-21 7 36-1-28 3zm60-17 38 1h-42z"/>
  <g fill="#213744"><use href="#ford-town" transform="translate(317 95) scale(.8)"/>
    <use href="#ford-town" transform="translate(582 89) scale(.84)"/>
    <path d="M572 83h-21l4-20 7-11 6 11zM594 92v-33l6-12 5 12v33z"/>
  </g>
  <g fill="#162a39">
    <use href="#ford-pine" transform="translate(640 32) scale(1.36)"/>
    <use href="#ford-pine" transform="translate(622 42) scale(.85)"/>
    <use href="#ford-pine" transform="translate(312 41) scale(1.27)"/>
    <use href="#ford-pine" transform="translate(339 56) scale(.87)"/>
    <path d="M503 83h32l54 2 47-7 20-21 20 5 36-30 80 4v150H598l-70-38 69-3-17-6 9-4-48-3 12-2 48-1-16-4-45-7 18-6-28-3-9-5-29-7z"/>
    <path d="m523 87 6-45 8-8 8 8 6 45z"/>
    <path fill="#facd86" d="M530 45l7-10 2 8h-7l-4 36h-2zm6 15h2v7h-2zm-4 14h3v9h-3z"/>
    <g transform="translate(537 45) rotate(30) scale(.80)">
      <use href="#ford-sail"/><use href="#ford-sail" transform="rotate(90)"/>
      <use href="#ford-sail" transform="rotate(180)"/><use href="#ford-sail" transform="rotate(270)"/>
      <circle r="3.4" fill="#edc888"/>
    </g>
    <path d="M351 97V80l56-4q42-9 86 1l32 3v16h-12a13 13 0 0 0-26 0h-7a30 19 0 0 0-60 0h-7a15 13 0 0 0-30 0z"/>
    <path fill="#e6b671" d="M375 78q76-16 143 0v2q-67-14-143 0zm45 18a30 19 0 0 1 60 0h-3a30 20 0 0 0-57 0z"/>
    <path d="M387 80V52h17v28zm-3-28 12-17 12 17zM493 80V61h11v19zm-2-19 7-11 9 11z"/>
    <path fill="#ffd780" d="M389 54h2v19h-2zm6 5h3v7h-3zm102 6h2v5h-2zM389 43l7-8-12 17h3z"/>
    <path d="M395 39V22h1v17z"/>
    <path d="M396 22q9-4 19 1l-5 3 6 3q-12-3-20 0z" fill="#883924"/>
    <path d="M0 148V-5l199 8 32 28 16-3 65 57 52 2 33 13-52 2 21 7 34 4-21 1-27 6 72 8-48 3-19 8 56 3 30 6z"/>
    <use href="#ford-pine" transform="translate(280 26) scale(1.9)"/><use href="#ford-pine" transform="translate(306 58) scale(1.35)"/><use href="#ford-pine" transform="translate(642 37) scale(1.36)"/><use href="#ford-pine" transform="translate(664 5) scale(2.2)"/>
    <path d="M471 118h39l-7 6h-24zM489 116V89l-16 26zM491 115V95l12 19z"/>
    <path fill="#e6b671" d="m473 115 15-20-6 19z"/>
  </g>
  <path d="M421 38q6-2 9 3 1-5 8-6-6 2-8 9-5-5-9-6m-11-4q5-1 7 1 0-3 5-4-4 2-4 6zM446 25l5 1q1-4 6-4l-6 6z" fill="#213744"/>
  <path fill="url(#ford-fall)" d="M0-10H780V148H0z"/>
</svg>`;
