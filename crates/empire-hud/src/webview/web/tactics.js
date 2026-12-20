// Two fixed switches look at the host's real choices. The selected entry
// remains in the fan so every action keeps its wire id and focus target.
export function tacticalShelf(card, layout) {
  let current;
  const trigger = band => band.querySelector('.order-pick');
  const choices = band => band.querySelector('.order-fan');

  function close(restoreFocus = false) {
    if (!current) return false;
    const band = current;
    current = null;
    trigger(band).setAttribute('aria-expanded', 'false');
    choices(band).hidden = true;
    if (restoreFocus && band.isConnected) trigger(band).focus({ preventScroll: true });
    layout();
    return true;
  }
  function open(band) {
    if (band === current) return;
    close();
    current = band;
    trigger(band).setAttribute('aria-expanded', 'true');
    choices(band).hidden = false;
    // Hit regions are in native coordinates; measure the fan itself, not a
    // permanently enlarged rectangle over the player's troops.
    layout();
  }

  card.addEventListener('pointerover', event => {
    if (event.buttons) return;
    const b = event.target.closest('.order-pick');
    if (b) open(b.parentElement);
  });
  card.addEventListener('pointerout', event => {
    if (current && !current.contains(event.relatedTarget)
      && !current.contains(document.activeElement?.matches(':focus-visible') ? document.activeElement : null)) close();
  });
  card.addEventListener('focusout', event => {
    if (current && !current.contains(event.relatedTarget) && !current.matches(':hover')) close();
  });
  card.addEventListener('click', event => {
    const pick = event.target.closest('.order-pick');
    if (pick) {
      open(pick.parentElement);
      if (!event.detail) {
        const fan = choices(current);
        (fan.querySelector('[aria-pressed=true]') ?? fan.querySelector('button:not([aria-disabled=true])'))?.focus({ preventScroll: true });
      }
    } else if (event.target.closest('.order-fan button')) {
      // Do not intercept the order: the existing command router sends it.
      close(!event.detail);
    }
  });
  card.addEventListener('keydown', event => {
    const band = event.target.closest('.tactics');
    if (!band) return;
    if (['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(event.key)) {
      const pick = trigger(band);
      open(band);
      const buttons = [...choices(band).querySelectorAll('button')];
      const i = buttons.indexOf(event.target);
      const step = event.key === 'ArrowLeft' ? -1 : 1;
      if (i >= 0 && event.key === 'ArrowDown') {
        close(true);
      } else {
        const selected = buttons.find(b => b.getAttribute('aria-pressed') === 'true');
        const next = event.target === pick ? selected ?? buttons[0] : buttons[(i + step + buttons.length) % buttons.length];
        next.focus({ preventScroll: true });
      }
    } else return;
    event.preventDefault();
    event.stopPropagation();
  });
  addEventListener('blur', () => close());
  addEventListener('resize', () => close());
  document.addEventListener('pointerdown', e => {
    if (current && !current.contains(e.target)) close();
  });
  return { close, dismiss: () => close(!!current?.contains(document.activeElement)) };
}
