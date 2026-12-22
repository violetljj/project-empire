// Both WebView pages share the native UI bus, its cooldowns and the player's
// effects level. Never open a second output device in the browser.
const host = window.chrome?.webview;

function gesture(button, arrow) {
  if (button.closest('[inert], [hidden], [aria-disabled="true"]') || button.matches(':disabled')) return;
  // Selections and audition buttons have native acknowledgements. A click
  // under the sample would make even a muted channel appear to play.
  if (button.matches('[data-id^="select/"], [data-narrow], #game-menu [data-preview]')) return;
  if (!arrow && button.matches('[role="radio"][aria-checked="true"]')) return;
  if (button.matches('[aria-pressed="true"]:is(.pick, .menu-segment, [data-build-page], [data-speed]:not([data-speed="0"]))')) return;
  if (button.matches('[data-civ], [data-seats]')) return 'ui.banner';
  if (button.matches('#start, .archive-primary, [data-do="overwrite"], [data-do="load"], .realm-terms button, [data-answer], .age-act')) return 'ui.seal';
  if (button.matches('[data-pick], [data-tune], [data-level], #reroll, [role="switch"], [data-speed], .menu-segment')) return 'ui.notch';
  if (button.matches('[data-map], #lan, [aria-controls], [data-menu], [data-build-page], [data-age-open], .resource.realm')) return 'ui.page';
  return 'ui.click';
}

let last = -Infinity;
function activate(event) {
  if (!event.isTrusted || document.hidden) return;
  const button = event.target.closest?.('button, [role="button"]');
  if (!button) return;
  const arrow = event.type === 'keydown';
  if (arrow) {
    // The lobby moves map/seat radios with a synthetic click, and tunes
    // difficulty directly. Only their original key press is trusted.
    if (!button.matches('[data-level], [data-map], [data-seats]') ||
        !['ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(event.key) ||
        event.repeat || event.altKey || event.ctrlKey || event.metaKey) return;
  } else if (event.button !== 0) return;
  const name = gesture(button, arrow);
  const now = performance.now();
  if (!name || now - last < 80) return;
  last = now;
  host.postMessage({ type: 'cue', name });
}

if (host) {
  // One completed activation for mouse, touch or keyboard. Capture before
  // handlers replace the clicked element, not on hover or on a cancelled drag.
  document.addEventListener('click', activate, true);
  document.addEventListener('keydown', activate, true);
}
