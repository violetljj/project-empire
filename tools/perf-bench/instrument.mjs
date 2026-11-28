import ts from 'typescript';

const probe = 'globalThis.__empirePerf';

export function scriptProbe(url) {
  const path = new URL(url).pathname;
  if (/\/sim\.worker(?:-[\w-]+)?\.(?:ts|js)$/.test(path)) return 'worker';
  if (/\/(?:src\/main\.ts|assets\/index-[\w-]+\.js)$/.test(path)) return 'main';
  if (/\/(?:vendor-three-[\w-]+\.js|three(?:\.module)?\.js|WebGLRenderer\.js)$/.test(path)) return 'three';
  if (/\/\.vite\/deps\/chunk-[\w-]+\.js$/.test(path)) return 'three-chunk';
}

function walk(node, visit) {
  visit(node);
  ts.forEachChild(node, child => walk(child, visit));
}

const property = (node, name) => !!node && ts.isPropertyAccessExpression(node) && node.name.text === name;

function enclosingFunction(node) {
  for (let current = node.parent; current; current = current.parent) {
    if (ts.isFunctionLike(current)) return current;
  }
}

function callbackName(callback) {
  if (!callback) return undefined;
  if (ts.isVariableDeclaration(callback.parent) && ts.isIdentifier(callback.parent.name)) return callback.parent.name.text;
  if (ts.isFunctionDeclaration(callback)) return callback.name?.text;
}

function schedulesItself(callback) {
  const name = callbackName(callback);
  if (!name) return false;
  let found = false;
  walk(callback.body, node => {
    if (ts.isCallExpression(node) && ts.isIdentifier(node.expression) && node.expression.text === 'requestAnimationFrame' &&
        node.arguments.some(arg => ts.isIdentifier(arg) && arg.text === name)) found = true;
  });
  return found;
}

function frameCallback(render) {
  if (schedulesItself(render)) return render;
  const name = callbackName(render);
  if (!name) return undefined;
  // Some entries split rendering from the rAF callback so that a failed
  // render can be caught and the next frame can still be scheduled.
  let callback;
  walk(enclosingFunction(render) ?? render.getSourceFile(), node => {
    if (!ts.isCallExpression(node) || !ts.isIdentifier(node.expression) || node.expression.text !== name) return;
    const caller = enclosingFunction(node);
    if (schedulesItself(caller)) callback = caller;
  });
  return callback;
}

export function instrument(source, kind) {
  const file = ts.createSourceFile('probe.js', source, ts.ScriptTarget.ESNext, true, ts.ScriptKind.JS);
  const edits = [];
  let sites = 0;
  const insert = (at, content) => edits.push([at, content]);
  const enclose = (node, before, after) => {
    insert(node.getStart(file), before);
    insert(node.end, after);
  };

  walk(file, node => {
    if (!ts.isCallExpression(node)) return;
    if (kind === 'main' && property(node.expression, 'renderFrame')) {
      const callback = frameCallback(enclosingFunction(node));
      // The dev and production entry assign the rAF callback to a local.
      if (!callback || !ts.isVariableDeclaration(callback.parent)) return;
      enclose(callback, `${probe}.wrapFrame(`, ')');
      const receiver = node.expression.expression;
      enclose(receiver, `(${probe}.observeWorld(${receiver.getText(file)}),`, ')');
      sites++;
    } else if (kind === 'worker' && property(node.expression, 'step') && node.arguments.length === 1) {
      const callback = enclosingFunction(node);
      if (callback?.parameters.length !== 2) return;
      const sim = node.expression.expression.getText(file);
      if (sim !== callback.parameters[0].name.getText(file) ||
          node.arguments[0].getText(file) !== callback.parameters[1].name.getText(file) ||
          !callback.getText(file).includes('.projectiles')) return;
      enclose(node, '(globalThis.__empirePerfStepStart=performance.now(),', `,globalThis.__empirePerfStepEnd(${sim}.tick))`);
      sites++;
    } else if (kind === 'three' && node.arguments.length === 4 &&
        node.arguments[2].getText(file) === '0' && property(node.arguments[3], 'sortObjects')) {
      enclose(node, `(${probe}?.projectStart(),`, `,${probe}?.projectEnd())`);
      sites++;
    }
  });
  if (sites !== 1) throw new Error(`Expected one ${kind} probe site, found ${sites}`);
  let result = source;
  for (const [offset, body] of edits.sort(([a], [b]) => b - a)) {
    result = result.slice(0, offset) + body + result.slice(offset);
  }
  if (kind !== 'worker') return result;
  return `
let __empirePerfTicks = [];
globalThis.__empirePerfStepEnd = tick => {
  if (tick <= 13000) {
    if (tick % 1000 === 0) self.postMessage({ type: '__empirePerfProgress', tick });
    return;
  }
  const duration = performance.now() - globalThis.__empirePerfStepStart;
  __empirePerfTicks.push([tick, duration]);
  if (__empirePerfTicks.length >= 16) __empirePerfFlush();
};
function __empirePerfFlush() {
  if (__empirePerfTicks.length) self.postMessage({ type: '__empirePerfTicks', samples: __empirePerfTicks.splice(0) });
}
self.addEventListener('message', event => {
  if (event.data?.type === '__empirePerfFlush') {
    event.stopImmediatePropagation();
    __empirePerfFlush();
    self.postMessage({ type: '__empirePerfFlushed' });
  }
});
` + result;
}
