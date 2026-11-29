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
const dock = declarations('ui/hud-dock.css');
const town = declarations('ui/town-center-orders.css');
const dossier = declarations('ui/unit-dossier.css');

describe('battlefield HUD materials and order layouts', () => {
  it('uses matte charcoal, a one-pixel warm rim and light glass on the field panels', () => {
    const tokens = Object.fromEntries(materials.filter(d => d.selector === '#hud').map(d => [d.prop, d.value]));
    expect(tokens['--field-surface']?.replaceAll(/\s/g, '')).toMatch(/^rgba\(19,21,24,0?\.85\)$/);
    expect(tokens['--field-rim']?.replaceAll(/\s/g, '')).toMatch(/^rgba\(196,174,134,0?\.22\)$/);
    expect(tokens['--field-blur']).toBe('blur(8px)');
    expect(tokens['--folio-hide']).toBe('var(--field-surface)');
    expect(tokens['--folio-tile']).toBe('var(--field-well)');
    for (const panel of ['#top-bar', '#orders-dock', '#minimap-panel']) {
      const rules = materials.filter(d => d.selector.includes(panel));
      expect(rules.some(d => d.prop === 'background' && d.value === 'var(--field-surface)'), panel).toBe(true);
      expect(rules.some(d => d.prop === 'border' && /1px solid var\(--field-rim\)/.test(d.value)), panel).toBe(true);
      expect(rules.some(d => d.prop === 'backdrop-filter' && d.value === 'var(--field-blur)'), panel).toBe(true);
    }
  });

  it('keeps hide textures and nine-slice bronze frames off the battlefield', () => {
    const globalHud = declarations('styles.css').filter(d => d.selector.includes('#hud'));
    const field = [...materials, ...globalHud, ...dock, ...town, ...dossier,
      ...['hud-topbar', 'hud-feedback', 'advisor-guide', 'power-scoreboard', 'production-strip', 'tactical-chips', 'tactical-signals']
        .flatMap(name => declarations('ui/' + name + '.css'))];
    expect(field.filter(d => /field-(?:leather\.webp|bronze-frame\.png)/i.test(d.value))).toEqual([]);
  });

  it('gives the town-center order rail and the villager economy page dedicated fitting grids', () => {
    const deskGrid = (d: (typeof town)[number]) =>
      d.selector.includes('#command-grid') && !d.selector.includes('@media (max-width: 580px)') &&
      d.prop === 'grid-template-columns';
    expect(town.filter(d => deskGrid(d) && d.selector.includes('town-center'))
      .some(d => /repeat\(\s*(auto-fit|auto-fill|[4-9])\s*,/.test(d.value))).toBe(true);
    expect(town.some(d => d.selector.includes('.cmd-btn') && !d.selector.includes('@media (max-width: 580px)') &&
      d.prop === 'grid-template' && /"art title"/.test(d.value))).toBe(true);
    expect(dock.filter(d => deskGrid(d) && d.selector.includes('#vil-build-tabs'))
      .some(d => /repeat\(\s*5\s*,\s*minmax\(0,\s*1fr\)/.test(d.value))).toBe(true);
  });

  it('keeps a carrying villager’s amount and resource name on the same line', () => {
    expect(dossier.some(d => d.selector.includes('[data-stat="carry"]') &&
      d.prop === 'white-space' && d.value === 'nowrap')).toBe(true);
  });
});
