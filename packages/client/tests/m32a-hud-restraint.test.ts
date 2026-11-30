import { readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { describe, expect, it } from 'vitest';

// Vite owns the CSS parser in the client package. Use it on the actual stylesheets
// so comments, nested media queries and similarly named properties cannot satisfy a check.
type CssNode = { type: string; selector?: string; name?: string; params?: string; parent?: CssNode };
type Declaration = CssNode & { prop: string; value: string };
const clientRequire = createRequire(import.meta.url);
const { parse } = createRequire(clientRequire.resolve('vite/package.json'))('postcss') as {
  parse(css: string): { walkDecls(visit: (decl: Declaration) => void): void };
};

function declarations(file: string) {
  const css = readFileSync(new URL('../src/' + file, import.meta.url), 'utf8');
  const rows: { selector: string; prop: string; value: string }[] = [];
  parse(css).walkDecls(decl => {
    const selectors: string[] = [];
    for (let node = decl.parent; node; node = node.parent) {
      if (node.type === 'rule') selectors.unshift(node.selector!);
      if (node.name === 'media') selectors.unshift('@media ' + node.params);
    }
    rows.push({ selector: selectors.join(' '), prop: decl.prop, value: decl.value });
  });
  return rows;
}

const materials = declarations('ui/hud-materials.css');
const system = declarations('ui/hud-system.css');
const deck = declarations('ui/hud-deck.css');
const dock = declarations('ui/hud-dock.css');
const dossier = declarations('ui/unit-dossier.css');

describe('battlefield HUD materials and order layouts', () => {
  it('uses the shared translucent surface on the command desk and atlas and honours reduced transparency', () => {
    const tokens = Object.fromEntries(system.filter(d => d.selector === ':root').map(d => [d.prop, d.value]));
    expect(tokens['--ui-battle-glass']).toMatch(/^linear-gradient\(.*rgb\(.*\/.*\)/);
    expect(tokens['--ui-battle-blur']).toMatch(/^blur\(/);
    for (const panel of ['#orders-dock', '#minimap-panel']) {
      const rules = deck.filter(d => d.selector.includes(panel));
      expect(rules.some(d => d.prop === 'background' && d.value === 'var(--ui-battle-glass)'), panel).toBe(true);
      expect(rules.some(d => d.prop === 'border' && d.value === '1px solid var(--ui-rim)'), panel).toBe(true);
      expect(rules.some(d => d.prop === 'backdrop-filter' && d.value === 'var(--ui-battle-blur)'), panel).toBe(true);
    }
    expect(system.some(d => d.selector.includes('prefers-reduced-transparency') && d.prop === '--ui-battle-blur' && d.value === 'none')).toBe(true);
  });

  it('keeps hide textures and nine-slice bronze frames off the battlefield', () => {
    const globalHud = declarations('styles.css').filter(d => d.selector.includes('#hud'));
    const field = [...materials, ...system, ...deck, ...globalHud, ...dock, ...dossier,
      ...['hud-topbar', 'hud-feedback', 'advisor-guide', 'power-scoreboard', 'production-strip', 'tactical-chips', 'tactical-signals']
        .flatMap(name => declarations('ui/' + name + '.css'))];
    expect(field.filter(d => /field-(?:leather\.webp|bronze-frame\.png)/i.test(d.value))).toEqual([]);
  });

  it('uses the same fixed card spacing for civilian and building orders on desktop', () => {
    const orders = dock.filter(d => d.selector.includes('min-width: 821px') && d.selector.includes('.production-orders'));
    expect(orders.some(d => d.prop === '--order-card-width')).toBe(true);
    expect(orders.some(d => d.selector.includes('#command-grid') && d.prop === 'grid-template-columns' &&
      /repeat\(auto-fill,.*var\(--order-card-width\)/.test(d.value))).toBe(true);
    expect(orders.some(d => d.selector.includes('#command-grid') && d.prop === 'gap' && d.value === 'var(--order-card-gap)')).toBe(true);
    expect(orders.some(d => d.selector.includes('#selection-panel > #sel-queue') && d.prop === 'max-height')).toBe(true);
  });

  it('keeps a carrying villager’s amount and resource name on the same line', () => {
    expect(dossier.some(d => d.selector.includes('[data-stat="carry"]') &&
      d.prop === 'white-space' && d.value === 'nowrap')).toBe(true);
  });
});
