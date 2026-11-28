// Observe the production worker without copying its snapshots. Only the epic
// benchmark holds the battle clock while its opening camera and assets settle.
export function installBattlefieldSnapshot() {
  let battlefield = null;
  let activeWorker;
  Object.defineProperty(window, '__empireQaBattlefield', { get: () => battlefield });
  window.Worker = new Proxy(window.Worker, {
    construct(target, args, newTarget) {
      const worker = Reflect.construct(target, args, newTarget);
      const { pathname } = new URL(args[0], document.baseURI);
      if (!/\/sim\.worker(?:-[\w-]+)?\.(?:ts|js)$/.test(pathname)) return worker;

      activeWorker = worker;
      battlefield = null;
      const post = worker.postMessage;
      let holdOpening = false;
      worker.postMessage = function (message) {
        if (message?.type === 'init' || message?.type?.startsWith('init_')) {
          holdOpening = message.type === 'init_scenario' && message.scenarioId === 'epic_late_war' && !message.showcase;
          const result = Reflect.apply(post, this, arguments);
          if (holdOpening) post.call(this, { type: 'set_speed', speed: 0 });
          return result;
        }
        if (holdOpening && message?.type === 'set_speed' && message.speed > 0) return;
        const result = Reflect.apply(post, this, arguments);
        if (this === activeWorker && battlefield && message?.type === 'command' && message.command.type === 'gather') {
          const { entityIds, resourceEntityId, playerId } = message.command;
          battlefield.lastGather = { sequence: (battlefield.lastGather?.sequence ?? 0) + 1,
            tick: battlefield.snapshot.tick, playerId, entityIds: [...entityIds], resourceEntityId };
        }
        return result;
      };
      worker.addEventListener('message', ({ data }) => {
        if (worker !== activeWorker) return;
        if (data.type === 'ready') {
          battlefield = { map: data.map, scenarioId: data.scenarioId ?? null, snapshot: data.snapshot, lastGather: null };
          if (holdOpening && data.scenarioId === 'epic_late_war') {
            battlefield.resumeOpening = () => {
              if (!holdOpening || worker !== activeWorker) return false;
              holdOpening = false;
              post.call(worker, { type: 'set_speed', speed: 1 });
              return true;
            };
          }
        } else if (battlefield && data.type === 'snapshot') {
          battlefield.snapshot = data.snapshot;
        }
      });
      return worker;
    },
  });
}

// Runs in the page. Return compact evidence instead of serializing the entire typed fog grid through CDP.
export function readParadeEvidence(battlefield = window.__empireQaBattlefield) {
  const scenarioId = battlefield?.scenarioId ?? null;
  const snapshot = battlefield?.snapshot;
  const result = { scenarioId, tick: snapshot?.tick ?? null, civilizations: [], failures: [] };
  if (!snapshot || scenarioId !== 'civ_parade') {
    result.failures.push(`Missing civ_parade worker snapshot (active scenario: ${scenarioId ?? 'none'})`);
    return result;
  }

  const owners = new Map(snapshot.players.map(player => [player.playerId, player.civId]));
  const represented = new Map();
  for (const entity of snapshot.entities) {
    if (entity.ownerId < 0 || entity.hp <= 0 || entity.action === 'dead' ||
        (entity.kind !== 'building' && entity.kind !== 'unit')) continue;
    // RenderSnapshot uses milli-tiles for x/y and FogState.VISIBLE = 2.
    const x = Math.floor(entity.x / 1000), y = Math.floor(entity.y / 1000);
    if (x < 0 || x >= snapshot.mapWidth || y < 0 || y >= snapshot.mapHeight ||
        snapshot.fogGrid[y * snapshot.mapWidth + x] !== 2) continue;
    const civId = owners.get(entity.ownerId);
    if (!civId) continue;
    const row = represented.get(civId);
    if (row) row.entities++;
    else represented.set(civId, { civId, playerId: entity.ownerId, entities: 1, exampleEntityId: entity.id });
  }
  result.civilizations = [...represented.values()].sort((a, b) => a.playerId - b.playerId);
  if (represented.size !== 8) {
    const missing = [...new Set(owners.values())].filter(id => !represented.has(id));
    result.failures.push(`civ_parade: ${represented.size}/8 civilizations have living visible units or buildings` +
      (missing.length ? ` (without visible entities: ${missing.join(', ')})` : ''));
  }
  return result;
}
