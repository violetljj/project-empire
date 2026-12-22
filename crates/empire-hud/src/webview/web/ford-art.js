// The hall has room for embroidered standards; in the field a single
// flag changes its silhouette as the post changes hands.
const symbols = {
  hearthford_watch: `
    <path d="M3 22h3V11h2v3h3v-3h3v3h3v-3h2v10q5-2 10 0V11h2v3h3v-3h3v3h3v-3h2v11h3v12h-5v-4a4 4 0 0 0-8 0v4h-2v-5a6 6 0 0 0-12 0v5h-2v-4a4 4 0 0 0-8 0v4H3z"/>
    <path fill="var(--seam)" d="M11 22v-4q1-2 2 0v4zm24 0v-4q1-2 2 0v4z"/>
    <path d="M23 18V3h1l9 3.5-8 3V18zM4 37q5-3 10 0t10 0 10 0 10 0v2q-5-3-10 0t-10 0-10 0-10 0z"/>`,
  hearthford_relief: `
    <path d="M2 11h6l4 9h32l-4 11H14L6 14H2zm10 7 4-8h8V6h9l6 12h-4l-3-4h-7l-2-3h-5l-3 7z"/>
    <path fill="none" stroke="currentColor" stroke-width="2.6" d="M25 35a6 6 0 1 0-12 0 6 6 0 1 0 12 0zm16 0a6 6 0 1 0-12 0 6 6 0 1 0 12 0zM7 31h4m14 4h4"/>
    <path fill="var(--seam)" d="M16 23h2v5h-2zm6 0h2v5h-2zm6 0h2v5h-2zm6 0h2v5h-2z"/>`,
  hearthford_push: `
    <path d="m16 6 3-4 3 4-2 3v25l-3 3V9zm6 4c7-3 10 6 22 3l-6 6 4 5c-8 2-14-6-20-3z"/>
    <path d="m3 41 11-9v5l9-7v5l10-8v6l8-5 5 13zM5 15l7 3-3-5h5L9 7z"/>`,
};
export function standard(id) {
  const icon = symbols[id] ?? symbols.hearthford_watch;
  return `<svg class="ford-flag" aria-hidden="true" viewBox="0 0 54 71" fill="currentColor">
    <path fill="var(--seam)" d="M4 6h46v48L27 68 4 54z"/>
    <path fill="#f7dea0" opacity=".065" d="M5 7h22v60L5 54z"/>
    <path d="M5 6v48l22 13 22-13V6M9 10v42l18 10.6L45 52V10" fill="none" stroke="currentColor" stroke-width="1.1" opacity=".85"/>
    <path d="M0 6 3 3l3 2h42l3-2 3 3-3 3-3-2H6L3 9zM23 55l4-3 4 3-4 3z"/>
    <g transform="translate(8.3 13) scale(.78)">${icon}</g>
  </svg>`;
}

export const sandglass = `<svg class="sandglass" aria-hidden="true" viewBox="0 0 16 20" fill="none" stroke="currentColor" stroke-width="1.35" stroke-linecap="round" stroke-linejoin="round">
  <path d="M2 2h12M2 18h12M4 2v3c0 3 3 3 3 5s-3 2-3 5v3m8-16v3c0 3-3 3-3 5s3 2 3 5v3"/>
  <path fill="currentColor" stroke="none" d="m5 5 3 3 3-3zm3 8 3 3H5z"/>
</svg>`;

export function stationMark() {
  return `<svg class="post-flag" viewBox="0 0 32 32" aria-hidden="true" stroke="currentColor"
    fill="none" stroke-linejoin="round" stroke-linecap="round" stroke-width="2.4">
    <path d="M6 3v26M2 29h9"/>
    <path class="cloth" d="M7 6c8-6 12 4 22-1v14c-10 5-14-5-22 1z"/>
    <path class="torn" d="M7 6c8-5 12 4 22-1l-6 8 6 6c-9 4-14-4-22 1z"/>
  </svg>`;
}
