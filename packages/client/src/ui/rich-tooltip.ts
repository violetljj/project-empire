/**
 * Global tooltip (HTML Popover top layer so it renders above open dialogs).
 * Declarative attributes on any element:
 *   data-tip-title  — heading (optional if data-tip is short)
 *   data-tip-key    — optional hotkey badge (e.g. "F3", "Alt+F", ".")
 *   data-tip-meta   — optional tabular metric line (e.g. "储备 200 · 采集 3 人")
 *   data-tip        — body text (supports \n line breaks)
 */
import './rich-tooltip.css';

const TIP_SELECTOR = '[data-tip], [data-tip-title], [data-tip-meta]';
const HOVER_DELAY_MS = 110;
const WARM_WINDOW_MS = 220;
const EDGE_MARGIN = 8;
const ANCHOR_GAP = 8;

let mounted = false;

function hasTipContent(el: HTMLElement): boolean {
  return Boolean(el.dataset.tipTitle || el.dataset.tip || el.dataset.tipMeta);
}

function findTipTarget(node: EventTarget | null): HTMLElement | null {
  if (!(node instanceof Element)) return null;
  if (node.closest('#command-grid')) return null;
  const target = node.closest<HTMLElement>(TIP_SELECTOR);
  if (!target || !hasTipContent(target)) return null;
  if (target.getAttribute('aria-expanded') === 'true') return null;
  return target;
}

export function mountRichTooltip(): void {
  if (mounted || typeof document === 'undefined') return;
  mounted = true;

  const tip = document.createElement('div');
  tip.id = 'rich-tooltip';
  tip.setAttribute('role', 'tooltip');
  const supportsPopover = 'showPopover' in tip;
  if (supportsPopover) tip.popover = 'manual';
  tip.hidden = true;
  document.body.append(tip);

  const head = document.createElement('div');
  head.className = 'rt-head';
  const titleEl = document.createElement('strong');
  const keyEl = document.createElement('kbd');
  head.append(titleEl, keyEl);

  const metaEl = document.createElement('div');
  metaEl.className = 'rt-meta';
  const bodyEl = document.createElement('div');
  bodyEl.className = 'rt-body';
  tip.append(head, metaEl, bodyEl);

  let activeTarget: HTMLElement | null = null;
  let describedTarget: HTMLElement | null = null;
  let pendingTarget: HTMLElement | null = null;
  let showTimer = 0;
  let lastHideTime = -Infinity;

  const describe = (target: HTMLElement | null) => {
    if (target === describedTarget) return;
    if (describedTarget) {
      const ids = (describedTarget.getAttribute('aria-describedby') ?? '').split(/\s+/).filter(id => id && id !== tip.id);
      if (ids.length) describedTarget.setAttribute('aria-describedby', ids.join(' '));
      else describedTarget.removeAttribute('aria-describedby');
    }
    describedTarget = null;
    if (target) {
      const ids = (target.getAttribute('aria-describedby') ?? '').split(/\s+/).filter(Boolean);
      if (!ids.includes(tip.id)) {
        target.setAttribute('aria-describedby', [...ids, tip.id].join(' '));
        describedTarget = target;
      }
    }
  };

  const hide = () => {
    window.clearTimeout(showTimer);
    showTimer = 0;
    pendingTarget = null;
    if (!activeTarget && tip.hidden) return;
    activeTarget = null;
    describe(null);
    lastHideTime = performance.now();
    if (supportsPopover) {
      try { if (tip.matches(':popover-open')) tip.hidePopover(); } catch { /* detached */ }
    }
    tip.hidden = true;
  };

  const renderAndPlace = (target: HTMLElement) => {
    if (!target.isConnected || !hasTipContent(target) || target.getAttribute('aria-expanded') === 'true') { hide(); return; }
    const rect = target.getBoundingClientRect();
    if (rect.width === 0 && rect.height === 0) { hide(); return; }

    const title = target.dataset.tipTitle ?? '';
    const key = target.dataset.tipKey ?? '';
    const meta = target.dataset.tipMeta ?? '';
    const body = target.dataset.tip ?? '';

    titleEl.textContent = title;
    titleEl.hidden = !title;
    keyEl.textContent = key;
    keyEl.hidden = !key;
    head.hidden = !title && !key;

    metaEl.textContent = meta;
    metaEl.hidden = !meta;
    bodyEl.textContent = body;
    bodyEl.hidden = !body;

    const viewport = window.visualViewport;
    const x0 = viewport?.offsetLeft ?? 0;
    const y0 = viewport?.offsetTop ?? 0;
    const width = viewport?.width ?? window.innerWidth;
    const height = viewport?.height ?? window.innerHeight;
    tip.hidden = false;
    if (supportsPopover) {
      try { if (!tip.matches(':popover-open')) tip.showPopover(); } catch { /* fallback to fixed z-index */ }
    }

    // Fixed CSS offsets use the popover's own units even when the HUD is scaled.
    const zoom = tip.currentCSSZoom || (parseFloat(getComputedStyle(tip).zoom) || 1)
      * (parseFloat(getComputedStyle(document.documentElement).zoom) || 1);
    tip.style.setProperty('--rt-viewport-width', `${Math.max(1, width - 2 * EDGE_MARGIN) / zoom}px`);
    const tipRect = tip.getBoundingClientRect();
    const right = x0 + width - EDGE_MARGIN;
    const bottom = y0 + height - EDGE_MARGIN;

    let left = rect.left + (rect.width - tipRect.width) / 2;
    left = Math.max(x0 + EDGE_MARGIN, Math.min(right - tipRect.width, left));

    const preferBelow = rect.top + rect.height / 2 < y0 + height * 0.48;
    const dockCard = !preferBelow ? target.closest<HTMLElement>('#orders-dock') : null;
    const dockTop = dockCard?.getBoundingClientRect().top ?? rect.top;
    const aboveDock = Math.min(dockTop, rect.top) - tipRect.height - ANCHOR_GAP;
    const aboveTarget = rect.top - tipRect.height - ANCHOR_GAP;
    const above = aboveDock >= y0 + EDGE_MARGIN ? aboveDock : aboveTarget;
    const below = rect.bottom + ANCHOR_GAP;
    const fitsAbove = above >= y0 + EDGE_MARGIN;
    const fitsBelow = below + tipRect.height <= bottom;
    let top = fitsBelow && (preferBelow || !fitsAbove) ? below : above;
    top = Math.max(y0 + EDGE_MARGIN, Math.min(bottom - tipRect.height, top));

    tip.style.left = `${left / zoom}px`;
    tip.style.top = `${top / zoom}px`;
    const focused = document.activeElement;
    describe(focused instanceof HTMLElement && target.contains(focused) && focused.matches(':focus-visible') ? focused : target);
  };

  const scheduleShow = (target: HTMLElement, immediate = false) => {
    window.clearTimeout(showTimer);
    showTimer = 0;
    pendingTarget = null;
    if (activeTarget === target && !tip.hidden) {
      renderAndPlace(target);
      return;
    }
    const warm = activeTarget !== null || performance.now() - lastHideTime < WARM_WINDOW_MS;
    const delay = immediate || warm ? 0 : HOVER_DELAY_MS;
    if (delay === 0) {
      activeTarget = target;
      renderAndPlace(target);
      return;
    }
    pendingTarget = target;
    showTimer = window.setTimeout(() => {
      showTimer = 0;
      if (pendingTarget !== target) return;
      pendingTarget = null;
      activeTarget = target;
      renderAndPlace(target);
    }, delay);
  };

  // Refresh live tooltip metrics (e.g. resource stock ticking) while hovering.
  const refresh = () => {
    if (activeTarget && !tip.hidden) renderAndPlace(activeTarget);
  };
  const observer = new MutationObserver(records => {
    if (records.some(record => record.target === activeTarget)) refresh();
  });
  window.addEventListener('resize', refresh);
  window.visualViewport?.addEventListener('resize', refresh);
  window.visualViewport?.addEventListener('scroll', refresh);
  document.documentElement.addEventListener('transitionend', event => {
    if (event.propertyName === '--game-ui-scale') refresh();
  });
  observer.observe(document.body, {
    subtree: true,
    attributes: true,
    attributeFilter: ['data-tip', 'data-tip-title', 'data-tip-meta', 'data-tip-key', 'aria-expanded'],
  });

  document.addEventListener('pointerover', (event) => {
    if (event.pointerType === 'touch') return;
    const target = findTipTarget(event.target);
    if (!target) {
      if (activeTarget || pendingTarget) hide();
      return;
    }
    scheduleShow(target);
  });

  document.addEventListener('pointerout', (event) => {
    const current = activeTarget ?? pendingTarget;
    if (!current) return;
    const next = findTipTarget(event.relatedTarget);
    if (next === current) return;
    if (!next) hide();
  });

  document.addEventListener('focusin', (event) => {
    const target = findTipTarget(event.target);
    if (target && event.target instanceof Element && event.target.matches(':focus-visible')) scheduleShow(target, true);
  });

  document.addEventListener('focusout', () => hide());
  document.addEventListener('pointerdown', () => hide(), true);
  document.addEventListener('scroll', () => hide(), true);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') hide();
  }, true);
  window.addEventListener('blur', () => hide());
}
