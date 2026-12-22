// Two fixed switches look at the host's real choices. The selected entry
// remains in the fan so every action keeps its wire id and focus target.
export function tacticalShelf(card, layout) {
  let current, crossing, lastY;
  const trigger = band => band.querySelector('.order-pick');
  const choices = band => band.querySelector('.order-fan');

  // A straight diagonal to the far choice can cross an adjacent switch
  // or verb. Preserve the fan while the pointer is heading up to it.
  function arrive() {
    if (!crossing) return;
    clearTimeout(crossing);
    crossing = undefined;
    card.removeAttribute('data-crossing');
  }
  function cross() {
    clearTimeout(crossing);
    if (!crossing) card.setAttribute('data-crossing', '');
    crossing = setTimeout(() => {
      arrive();
      const next = card.querySelector('.order-pick:hover');
      if (next) open(next.parentElement);
      else if (!current?.matches(':hover,:has(:focus-visible)')) close();
    }, 150);
  }
  function close(restoreFocus = false) {
    arrive();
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
    if (band === current) return arrive();
    close();
    current = band;
    trigger(band).setAttribute('aria-expanded', 'true');
    choices(band).hidden = false;
    // Hit regions are in native coordinates; measure the fan itself, not a
    // permanently enlarged rectangle over the player's troops.
    layout();
  }

  card.addEventListener('pointermove', event => {
    if (crossing && event.clientY < lastY) cross();
    lastY = event.clientY;
  });
  card.addEventListener('pointerover', event => {
    if (crossing) {
      if (!current?.contains(event.target)) return;
      arrive();
    }
    if (event.buttons) return;
    const b = event.target.closest('.order-pick');
    if (b) open(b.parentElement);
  });
  card.addEventListener('pointerout', event => {
    if (!current || current.contains(event.relatedTarget)) return;
    if (card.contains(event.relatedTarget) && (crossing || event.clientY < lastY)) return cross();
    if (!current.contains(document.activeElement?.matches(':focus-visible') ? document.activeElement : null)) close();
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
