// All the gold work uses the same two dies: the split lozenge and a tapered
// lance. Only the large pieces carry the secondary engraved lines.
const reflect = (side, width) => side + `<g transform="translate(${width} 0) scale(-1 1)">${side}</g>`;
const ring = (n, mark) => Array.from({ length:n }, (_, i) =>
  `<g transform="rotate(${360 * i/n})">${typeof mark === 'function' ? mark(i) : mark}</g>`).join('');

export const compass = `<svg viewBox="-53 -53 106 106" fill="none" aria-hidden="true">
  <circle r="35" stroke="currentColor" opacity=".8"/>
  <circle r="30" stroke="currentColor" opacity=".5"/>
  ${ring(48, i => i%6 ? `<path stroke="currentColor" d="M0 35v${i%3 ? 3 : 6}"/>` : '')}
  ${ring(4, '<path transform="rotate(45)" fill="currentColor" opacity=".68" d="M0 33 7 7H-7Z"/>')}
  ${ring(4, '<path d="M0 49 9 9 0 0-9 9Z" stroke="currentColor" stroke-width="2" fill="var(--night)"/><path fill="currentColor" d="M0 49 9 9 0 0Z"/>')}
  <circle r="5" fill="currentColor"/>
</svg>`;

// The two crests in a duel face across the same blades as the two armies.
export const blades = `<svg class="clash" viewBox="0 0 60 60" aria-hidden="true" fill="currentColor">
  ${reflect(`<path d="M6 5 15 9 45 40 40 44 10 14Z"/>
    <path d="M7 6 43 42 41 43 11 14Z" fill="var(--night)" opacity=".42"/>
    <path d="M34 48 48 34 52 35 35 52ZM44 46l2-2 7 7-2 2Z"/>
    <path d="M49 54l5-5 3 5-3 3Z"/>`,60)}
</svg>`;

// On the edge of the illuminated field, a tiny cut of the vanguard.
// The wind is behind the riders, so the lean reads in the direction of play.
const rider = `<path d="M13 37C12 33 5 34 1 30Q8 31 13 32L19 35C25 29 37 38 44 32L49 26L47 26Q51 22 56 23L59 20L59 24L68 30L66 33L57 30L55 38L52 41L63 39L71 47L71 50L67 48L66 46L61 43L55 46L62 51L72 51L75 55L62 54L48 48Q40 52 29 45L26 50L21 50L13 59H8L19 47L21 41L15 46L4 44L1 47L2 42L12 43L17 37L10 40L3 38Z"/>
  <path d="M28 35L34 24L38 20L38 18L35 17L38 12L42 11L46 16L44 16L44 20L40 21L39 24L44 29L51 28L51 31L43 32L38 29L37 35L29 39L19 33L10 32L16 29L5 25Q17 27 34 23Z"/>
  <path d="M34 27L68 9L73 8L69 11L34 29Z"/>
  <path fill="none" stroke="var(--silk)" stroke-width=".82" d="M26 34L32 39L40 35L44 37L37 42M17 28L29 26M57 27L64 30M45 38L48 35"/>`;
export const sortie = `<svg class="vanguard" viewBox="0 0 205 72" preserveAspectRatio="xMaxYMax meet" fill="currentColor" aria-hidden="true">
  <path opacity=".16" d="M25 59L44 51L60 51L65 45L77 42L95 32L99 34L113 26L135 38L144 32L149 32L163 23L168 27L191 15L205 21V72H52L84 66L38 67L64 59Z"/>
  <path opacity=".24" d="M2 64Q87 60 126 54L181 42L198 45L205 42V72H63L80 65Z"/>
  <g opacity=".46" transform="translate(30 34) scale(.53)">${rider}</g>
  <g opacity=".66" transform="translate(65 24) scale(.68)">${rider}</g>
  <g transform="translate(106 2)">
    <path fill="var(--gold)" d="M32 34L25 2L27 1L35 34ZM27 4Q14 10 1 7L-12 10Q-29 8-31 11Q-23 16-10 14L-18 20Q-8 16-2 18Q10 20 19 14L7 22L30 14Z"/>
    ${rider}
  </g>
  <path d="M0 69L60 64L43 66L84 62L95 63L112 60L123 61L148 59L158 60L195 56L197 51L199 56L205 51V72H37L65 69Z"/>
</svg>`;
