// Injected only by gather-trace --shader-events. Accessing an info log or
// location can force a renderer/GPU round trip even when the shader is valid.
export function installShaderQueryProbe() {
  const sources = new WeakMap(), programs = new WeakMap(), contexts = new WeakSet();
  const slow = [], limit = 128;
  let active = false, dropped = 0, nextId = 0;
  const tick = () => window.__empireQaBattlefield?.snapshot.tick;
  function summarize(source) {
    if (!source) return null;
    const code = source.code;
    const prefix = code.split(/\buniform\s+(?:mat4|vec3)\s+(?:modelMatrix|viewMatrix|cameraPosition)\s*;/, 1)[0];
    const defines = [...prefix.matchAll(/^\s*#define\s+((?:USE_|SHADOWMAP_|ENVMAP_|MAP_UV|STANDARD\b|PHYSICAL\b|OPAQUE\b|DOUBLE_SIDED\b|FLIP_SIDED\b|TONE_MAPPING\b)[^\r\n]*)/gm)].map(m => m[1].trim());
    let hash = 2166136261;
    for (let i = 0; i < code.length; i++) hash = Math.imul(hash ^ code.charCodeAt(i), 16777619);
    return { stage: /\bgl_Position\s*=/.test(code) ? 'vertex' : 'fragment',
      type: /^\s*#define SHADER_TYPE\s+([^\r\n]+)/m.exec(code)?.[1]?.trim(),
      name: /^\s*#define SHADER_NAME[ \t]*([^\r\n]*)/m.exec(code)?.[1]?.trim(),
      fingerprint: (hash >>> 0).toString(16), defines,
      features: ['vValid', 'relief', 'vRelief', 'vGround', 'vWorldPos', 'uVisibilityLimit', 'fullyVisible',
        'vInstanceColor', 'getBoneMatrix', 'vMapUv', 'instanceColor'].filter(token => code.includes(token)),
    };
  }
  window.__empireQaShaderQueries = {
    begin() { active = true; },
    read() {
      active = false;
      const shaders = new Map();
      const events = slow.map(({ stages, ...event }) => {
        for (const source of stages) if (!shaders.has(source.id)) shaders.set(source.id, summarize(source));
        return { ...event, shaderIds: stages.map(source => source.id) };
      });
      return { events, dropped, shaders: Object.fromEntries(shaders) };
    },
  };
  const getContext = HTMLCanvasElement.prototype.getContext;
  HTMLCanvasElement.prototype.getContext = function (kind) {
    const gl = getContext.apply(this, arguments);
    if (this.id !== 'game-canvas' || !/^webgl2?$/.test(kind) || !gl || contexts.has(gl)) return gl;
    contexts.add(gl);
    const shaderSource = gl.shaderSource, attach = gl.attachShader, link = gl.linkProgram;
    gl.shaderSource = function (shader, code) {
      shaderSource.call(this, shader, code);
      sources.set(shader, { id: ++nextId, code });
    };
    gl.attachShader = function (program, shader) {
      attach.call(this, program, shader);
      if (!programs.has(program)) programs.set(program, { id: ++nextId, shaders: [] });
      programs.get(program).shaders.push(shader);
    };
    gl.linkProgram = function (program) {
      const p = programs.get(program);
      if (p) { p.linkedAtMs = performance.now(); p.linkedAtTick = tick(); }
      return link.call(this, program);
    };
    const enumNames = new Map([[gl.LINK_STATUS, 'LINK_STATUS'], [gl.ACTIVE_UNIFORMS, 'ACTIVE_UNIFORMS'],
      [gl.ACTIVE_ATTRIBUTES, 'ACTIVE_ATTRIBUTES'], [gl.VALIDATE_STATUS, 'VALIDATE_STATUS'], [0x91b1, 'COMPLETION_STATUS_KHR']]);
    for (const method of ['getProgramInfoLog', 'getShaderInfoLog', 'getProgramParameter', 'getActiveUniform',
      'getActiveAttrib', 'getAttribLocation', 'getUniformLocation']) {
      const fn = gl[method];
      gl[method] = function (object, query) {
        if (!active) return fn.apply(this, arguments);
        const start = performance.now();
        const result = fn.apply(this, arguments);
        const end = performance.now();
        if (end - start > 3) {
          if (slow.length >= limit) dropped++;
          else {
            const p = programs.get(object), attached = p ? p.shaders : [object];
            const stack = new Error().stack.split('\n').slice(2, 10);
            const origin = /https?:\/\//.test(stack[0]) ? 'game' : /<anonymous>/.test(stack[0]) ? 'qa' : 'unknown';
            slow.push({ method, query: method === 'getProgramParameter' ? enumNames.get(query) ?? query : query,
              startMs: start, endMs: end, durationMs: end - start, tick: tick(), origin, stack,
              programId: p?.id, linkedAtMs: p?.linkedAtMs, linkedAtTick: p?.linkedAtTick,
              stages: attached.map(shader => sources.get(shader)).filter(Boolean) });
          }
        }
        return result;
      };
    }
    return gl;
  };
}
