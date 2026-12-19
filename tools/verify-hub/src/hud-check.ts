// Runtime WebView files aren't bundled by the Rust compiler. Resolve both
// pages and their module graphs in memory, without producing a second HUD.
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildSync, formatMessagesSync } from 'esbuild';

const root = fileURLToPath(new URL('../../../crates/empire-hud/src/webview/web/', import.meta.url));
const files = readdirSync(root);
const entries = new Set(files.filter(name => /\.(?:js|css)$/.test(name)));
const pages = new Set(['index.html', 'lobby.html', ...files.filter(name => name.endsWith('.html'))]);
for (const page of pages) {
  const html = readFileSync(join(root, page), 'utf8').replace(/<!--[\s\S]*?-->/g, '');
  const ids = new Set<string>();
  for (const [, id] of html.matchAll(/\sid\s*=\s*["']([^"']+)["']/gi)) {
    if (!id || ids.has(id)) throw new Error(`${page}: duplicate id #${id}`);
    ids.add(id);
  }
  for (const [, ref] of html.matchAll(/<(?:script|link)\b[^>]*?\s(?:href|src)\s*=\s*["']([^"'?#]+\.(?:js|css))(?:[?#][^"']*)?["']/gi)) {
    if (ref) entries.add(ref);
  }
}
const { warnings } = buildSync({
  absWorkingDir: root, entryPoints: [...entries], bundle: true, platform: 'browser', format: 'esm',
  write: false, outdir: 'in-memory', logLevel: 'silent', target: 'esnext',
  loader: { '.webp': 'file', '.svg': 'file', '.png': 'file', '.jpg': 'file', '.woff2': 'file' },
});
// CSS parse errors and broken import/export pairs are often warnings in esbuild.
if (warnings.length) throw new Error(formatMessagesSync(warnings, { kind: 'warning' }).join('\n'));
console.log(`[hud] ${pages.size} pages, ${entries.size} JS/CSS entries · references and syntax OK`);
