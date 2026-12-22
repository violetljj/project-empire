import test from 'node:test';
import assert from 'node:assert/strict';
import { fieldMetrics } from '../../crates/empire-hud/src/webview/web/field-layout.js';

test('raster scaling cannot move a physical hotspot or change the composition', () => {
  for (const [w, h] of [[1280,720],[1024,640],[2560,1080],[3840,2160]]) {
    for (const zoom of [80,100,110,125,140]) {
      const base = fieldMetrics(w, h, zoom);
      for (const dpr of [1,1.25,1.5,2]) {
        const page = fieldMetrics(w/dpr, h/dpr, zoom);
        assert.ok(Math.abs(840 * page.scale*dpr - 840 * base.scale) < 1e-6);
        assert.equal(page.short, base.short);
        assert.equal(page.compact, base.compact);
        assert.ok(1352 * page.top * page.scale*dpr <= w + .1);
        assert.ok(1430 * page.bottom * page.scale*dpr <= w + .1);
      }
    }
  }
});
test('minimise does not persist a degenerate field transform', () => {
  assert.equal(fieldMetrics(0,720,100), null);
  assert.equal(fieldMetrics(1280,0,100), null);
  const base = fieldMetrics(1600,900,100);
  assert.deepEqual(base, {scale:1,compact:false,short:false,top:1,bottom:1});
});
