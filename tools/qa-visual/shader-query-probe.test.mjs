import assert from 'node:assert/strict';
import test from 'node:test';
import { createContext, runInContext } from 'node:vm';
import { installShaderQueryProbe } from './shader-query-probe.mjs';

test('shader diagnostics retain the slow caller and exact variants without a GL readback during setup', () => {
  let clock = 10, cost = 0;
  const gl = { shaderSource() {}, attachShader() {}, linkProgram() {},
    getUniformLocation() { clock += cost; return 7; } };
  class Canvas { getContext() { return gl; } }
  const window = { __empireQaBattlefield: { snapshot: { tick: 284 } } };
  const canvas = new Canvas(), program = {};
  canvas.id = 'game-canvas';
  const ctx = createContext({ window, program, HTMLCanvasElement: Canvas, performance: { now: () => clock } });
  runInContext('(' + installShaderQueryProbe.toString() + ')()', ctx);
  ctx.gl = canvas.getContext('webgl2');
  const vertex = {}, fragment = {};
  gl.shaderSource(vertex, '#define SHADER_NAME Ghost\n#define USE_INSTANCING\nattribute float relief; void main(){gl_Position=vec4(1.);}');
  gl.shaderSource(fragment, '#define SHADER_NAME Ghost\nvarying float vValid;');
  gl.attachShader(program, vertex);
  gl.attachShader(program, fragment);
  gl.linkProgram(program);
  const lookup = 'gl.getUniformLocation(program, "valid")';
  cost = 10;
  assert.equal(runInContext(lookup, ctx), 7);
  window.__empireQaShaderQueries.begin();
  cost = 3;
  runInContext(lookup, ctx);
  cost = 5;
  runInContext(lookup, ctx, { filename: 'http://example.test/bundled/client.js' });
  runInContext(lookup, ctx, { filename: '<anonymous>' });
  const { shaders, events, dropped } = window.__empireQaShaderQueries.read();
  assert.equal(dropped, 0);
  assert.equal(events.length, 2);
  assert.equal(events[0].origin, 'game');
  assert.equal(events[1].origin, 'qa');
  assert.equal(events[1].query, 'valid');
  assert.equal(events[1].durationMs, 5);
  assert.equal(events[1].linkedAtTick, 284);
  const [v, f] = events[1].shaderIds.map(id => shaders[id]);
  assert.equal(v.name, 'Ghost');
  assert.equal(v.stage, 'vertex');
  assert.equal(f.stage, 'fragment');
  assert.ok(v.defines.includes('USE_INSTANCING') && v.features.includes('relief') && f.features.includes('vValid'));
  assert.notEqual(v.fingerprint, f.fingerprint);
});
