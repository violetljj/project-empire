import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { promisify } from 'node:util';
import { SIM_TPS, StrategicIntentGoalSchema } from '../../../packages/contracts/src/primitives.js';
import { BASE_CONTENT_PACK, ContentRegistry } from '../../../packages/data/dist/index.js';
import { SimEngine } from '../../../packages/sim/src/engine.js';
import { generateStarterMap } from '../../../packages/sim/src/mapgen/starter-map.js';
import { ENDGAME_SEEDS, runEndgame, summarizeEndgames } from './endgame-audit.js';

const registry = new ContentRegistry([BASE_CONTENT_PACK]);
const civilizations = [...registry.civilizations.keys()].sort();
const mapSize = 96;
const goals = StrategicIntentGoalSchema.options;
type Counts = Record<string, number>;
const zero = (ids: Iterable<string>): Counts => Object.fromEntries(Array.from(ids, id => [id, 0]));
const hash = (n: number) => n.toString(16).padStart(8, '0');

// Indices 0..10 are the published M28 paired experiment. Blind seeds have
// independent indices and reuse the seat rotation of the matching reference map.
const wars = new Map([
  [0, { seed: 28101, templateId: 'twin_rivers', rotation: 0, ticks: 24000 }],
  [1, { seed: 28102, templateId: 'open_plains', rotation: 2, ticks: 24000 }],
  [2, { seed: 28103, templateId: 'twin_rivers', rotation: 4, ticks: 24000 }],
  [11, { seed: 29501, templateId: 'open_plains', rotation: 2, ticks: 54000 }],
  [12, { seed: 29502, templateId: 'twin_rivers', rotation: 0, ticks: 24000 }],
]);

function setup(index: number) {
  const war = wars.get(index);
  const seed = war?.seed ?? 28200;
  const templateId = war?.templateId ?? 'open_plains';
  const seats = war ? Array.from({ length: 6 }, (_, p) => civilizations[(war.rotation + p) % civilizations.length]!) :
    [civilizations[index - 3]!, 'aegis_kingdom'];
  const map = generateStarterMap({ templateId, seed, playerCount: seats.length, width: mapSize, height: mapSize });
  const sim = new SimEngine(registry, {
    seed, map, victoryMode: war ? 'standard' : 'conquest', diplomacyLocked: !war,
    seasonsEnabled: !!war, treatyMinutes: war ? 0 : 20, retainHistory: true,
    players: seats.map((civId, playerId) => ({ civId, name: registry.getCivilization(civId).displayName, playerId,
      team: playerId + 1, colorIndex: playerId, isAI: !!war || playerId === 0, aiDifficulty: 'hard' })),
  });
  return { sim, seed, templateId, seats, mapHash: createHash('sha256').update(JSON.stringify(map)).digest('hex') };
}

function census(sim: SimEngine, id: number) {
  const player = sim.players.get(id)!;
  const civ = registry.getCivilization(player.civId);
  const unique = zero([civ.uniqueBuildingId, ...(civ.extraUniqueBuildingIds ?? [])].filter((s): s is string => !!s));
  const force = { infantry: 0, archer: 0, cavalry: 0, siege: 0, other: 0, trade: 0 };
  for (const e of sim.entities.roster.buildings) {
    if (e.ownerId === id && e.isComplete && e.action !== 'dead' && e.defId in unique) unique[e.defId]!++;
  }
  for (const e of sim.entities.roster.units) {
    if (e.ownerId !== id || !e.isComplete || e.action === 'dead') continue;
    const def = sim.getDefForEntity(e), tags = def.tags;
    if (tags.includes('trade') && !tags.includes('ship')) force.trade++;
    else if (def.combat && !def.gatherer) {
      const role = tags.includes('siege') ? 'siege' : tags.includes('cavalry') || tags.includes('camel') ? 'cavalry' :
        tags.includes('archer') ? 'archer' : tags.includes('infantry') ? 'infantry' : 'other';
      force[role]++;
    }
  }
  return { civ: civ.id, name: civ.displayName, age: player.age, policy: player.economicPolicyId ?? null, force, unique };
}

function warMilestone(sim: SimEngine, firstCastleOwners: Set<number>, battles: number) {
  const seats = [...sim.players.values()];
  const castles = sim.entities.roster.buildings.filter(b => sim.players.has(b.ownerId) &&
    b.isComplete && b.action !== 'dead' && sim.getDefForEntity(b).tags.includes('castle'));
  for (const castle of castles) firstCastleOwners.add(castle.ownerId);
  const eliminated = seats.filter(p => p.defeated).map(p => p.playerId);
  const landmarks = sim.getMatchAnalytics().historicalLandmarks ?? [];
  return { tick: sim.tick, survivors: seats.length - eliminated.length, eliminated,
    imperialSeats: seats.filter(p => !p.defeated && p.age === 'imperial').length,
    castles: castles.length, firstCastles: firstCastleOwners.size,
    victoryCountdown: sim.getPlayerView(seats[0]!.playerId).victoryCountdown ?? null,
    battles, landmarks: landmarks.length, battlefields: landmarks.filter(l => l.kind === 'battlefield').length };
}

function observeWar(sim: SimEngine, limit: number, trackMilestones = false) {
  const seats = [...sim.players.values()];
  const seatStats = seats.map(p => ({
    last: '', length: 0, since: -1, switches: 0, renewals: 0, live: 0, unassigned: 0,
    ticks: zero(goals), spells: zero(goals), longest: zero(goals), terms: zero(goals),
    policy: p.economicPolicyId, doctrine: p.doctrineId,
  }));
  const opening = seats.map(p => ({ policy: p.economicPolicyId ?? null, doctrine: p.doctrineId ?? null }));
  const policy = zero(registry.economicPolicies.keys()), doctrine = zero(registry.doctrines.keys());
  const edict = zero(registry.edicts.keys()), policyTicks = { ...policy, none: 0 }, doctrineTicks = { ...doctrine, none: 0 };
  const relations = seats.map(p => new Map(p.diplomacy));
  const diplomacy = { allyOffers: 0, alliances: 0, neutralDeclarations: 0, ceasefires: 0, wars: 0,
    brokenPromises: 0, betrayedAlliances: 0, tributes: 0, netTribute: 0 };
  const timeline: { tick: number; what: string; from: number; to: number; detail?: string }[] = [];
  let frozen = 0, winterStarts = 0, raids = 0;
  const iceOperations = new Set<string>();
  // A battle record's start tick and pair stay fixed as its location and casualty count evolve.
  // Track multiplicity in case two fronts involving the same pair start on the same tick.
  const battleCounts = new Map<string, number>();
  const totalBattles = () => [...battleCounts.values()].reduce((a, b) => a + b, 0);
  const milestones: ReturnType<typeof warMilestone>[] = [];
  // Count seats that completed a first castle even if it falls before the next
  // checkpoint. Fortress kill awards to ordinary towers do not qualify.
  const firstCastleOwners = new Set<number>();
  while (sim.tick < limit && !sim.officialResult) {
    sim.step();
    if (sim.nav.waterFrozen) frozen++;
    for (const p of seats) {
      if (p.defeated) continue;
      const s = seatStats[p.playerId]!;
      s.live++;
      const pol = p.economicPolicyId, doc = p.doctrineId;
      (policyTicks as Counts)[pol ?? 'none']!++;
      (doctrineTicks as Counts)[doc ?? 'none']!++;
      if (pol && pol !== s.policy) policy[pol]!++;
      if (doc && doc !== s.doctrine) doctrine[doc]!++;
      s.policy = pol;
      s.doctrine = doc;
      const intent = p.strategicIntent;
      if (!intent) { s.unassigned++; s.last = ''; s.length = 0; s.since = -1; continue; }
      const { goal, sinceTick } = intent;
      const changed = s.last !== goal;
      if (changed) {
        if (s.last) s.switches++;
        s.spells[goal]!++;
        s.length = 0;
      }
      if (changed || s.since !== sinceTick) {
        if (!changed) s.renewals++;
        s.terms[goal]!++;
        if (goal === 'winter_strike' && sim.nav.waterFrozen) winterStarts++;
      }
      s.last = goal;
      s.since = sinceTick;
      s.ticks[goal]!++;
      s.longest[goal] = Math.max(s.longest[goal]!, ++s.length);
    }
    if (sim.nav.waterFrozen && seats.some(p => !p.defeated && p.strategicIntent?.goal === 'winter_strike')) {
      for (const u of sim.entities.roster.units) {
        const intent = sim.players.get(u.ownerId)?.strategicIntent;
        if (intent?.goal !== 'winter_strike' || u.action === 'dead') continue;
        const key = u.ownerId + '/' + intent.sinceTick;
        if (!iceOperations.has(key) && sim.nav.isWinterIce(Math.floor(u.y / 1000) * mapSize + Math.floor(u.x / 1000)) &&
          sim.getDefForEntity(u).tags.includes('military')) iceOperations.add(key);
      }
    }
    let casualties = false;
    for (const event of sim.drainRenderEvents(-1)) {
      if (trackMilestones && (event.type === 'building_completed' || event.type === 'entity_spawned') &&
          sim.players.has(event.ownerId) && registry.getEntity(event.defId).tags.includes('castle') &&
          (event.type === 'building_completed' || sim.entities.get(event.entityId)?.isComplete)) {
        firstCastleOwners.add(event.ownerId);
      }
      if (event.type === 'entity_died') casualties = true;
      if (event.type === 'civ_bonus_triggered' && event.title === '截获敌方商队') raids++;
      if (event.type === 'edict_enacted') edict[event.edictId]!++;
      if (event.type === 'tribute_sent') {
        diplomacy.tributes++;
        diplomacy.netTribute += event.netAmount;
        timeline.push({ tick: event.tick, what: '进贡', from: event.fromPlayerId, to: event.toPlayerId,
          detail: event.resource + ' ' + event.netAmount });
      }
      if (event.type !== 'diplomacy_changed') continue;
      const { playerId: from, targetPlayerId: to, stance, tick } = event;
      const before = relations[from]!.get(to), reverse = relations[to]!.get(from);
      relations[from]!.set(to, stance);
      if (before === stance) continue;
      let what: string;
      if (stance === 'ally') {
        diplomacy.allyOffers++;
        if (reverse === 'ally') diplomacy.alliances++;
        what = reverse === 'ally' ? '缔结同盟' : '结盟提议';
      } else if (stance === 'neutral') {
        diplomacy.neutralDeclarations++;
        if (reverse === 'neutral') diplomacy.ceasefires++;
        what = reverse === 'neutral' ? '达成停战' : '单方中立';
      } else {
        diplomacy.wars++;
        if (before === 'ally') diplomacy.brokenPromises++;
        if (before === 'ally' && reverse === 'ally') diplomacy.betrayedAlliances++;
        what = before === 'ally' ? '背盟宣战' : '宣战';
      }
      timeline.push({ tick, what, from, to });
    }
    if (casualties) {
      const current = new Map<string, number>();
      for (const entry of sim.getMatchAnalytics().chronicle ?? []) {
        if (entry.kind !== 'battle' || entry.title !== '关键战役') continue;
        const key = entry.tick + '/' + entry.playerIds.join(',');
        current.set(key, (current.get(key) ?? 0) + 1);
      }
      for (const [key, count] of current) battleCounts.set(key, Math.max(count, battleCounts.get(key) ?? 0));
    }
    if (trackMilestones && (sim.tick % (5 * 60 * SIM_TPS) === 0 || sim.officialResult)) {
      milestones.push(warMilestone(sim, firstCastleOwners, totalBattles()));
    }
  }
  const report = sim.getMatchAnalytics();
  return { seatStats, opening, policy, doctrine, edict, policyTicks, doctrineTicks, diplomacy, timeline,
    ...(trackMilestones && { milestones }), frozen, winterStarts, onIce: iceOperations.size, raids, battles: totalBattles(),
    survivors: seats.filter(p => !p.defeated).map(p => p.playerId), ages: seats.map(p => p.age),
    losses: report.players.map(p => p.unitsLost), outcome: sim.officialResult ?? null,
    chronicle: report.chronicle, landmarks: report.historicalLandmarks, dossiers: report.heroicDossiers };
}

function measure(index: number) {
  const start = performance.now();
  const { sim, ...fixture } = setup(index);
  const war = wars.get(index);
  let observations;
  if (war) observations = observeWar(sim, war.ticks, index === 11);
  else {
    while (sim.tick < 14400 && !sim.officialResult) { sim.step(); sim.drainRenderEvents(-1); }
    const p = sim.getMatchAnalytics().players.find(p => p.playerId === 0)!;
    observations = { ...census(sim, 0), collected: p.resourcesCollected, tradeGold: p.tradeGoldEarned,
      reached: p.ageReachedTicks, outcome: sim.officialResult ?? null };
  }
  return { index, ...fixture, ticks: sim.tick, stateHash: hash(sim.computeStateHash()),
    seconds: +((performance.now() - start) / 1000).toFixed(2), observations };
}

async function main() {
  if (process.argv[2] === '--endgame-seed') {
    const seed = Number(process.argv[3]);
    if (process.argv.length !== 4 || !ENDGAME_SEEDS.some(s => s === seed)) throw new Error('unknown endgame seed');
    console.log(JSON.stringify(runEndgame(registry, seed)));
    return;
  }
  if (process.argv[2] === '--fixture') {
    const index = Number(process.argv[3]);
    if (!Number.isInteger(index) || index < 0 || index > 12) throw new Error('fixture index must be 0..12');
    console.log(JSON.stringify(measure(index)));
    return;
  }
  const start = performance.now();
  const run = promisify(execFile);
  if (process.argv[2] === '--endgame' && process.argv.length === 3) {
    const reports = await Promise.all(ENDGAME_SEEDS.map(async seed => {
      const job = run(process.execPath, ['--import', 'tsx', process.argv[1]!, '--endgame-seed', String(seed)],
        { maxBuffer: 8 * 1024 * 1024, windowsHide: true });
      job.child.stderr?.pipe(process.stderr, { end: false });
      const { stdout } = await job;
      console.log(stdout.trim());
      return JSON.parse(stdout) as ReturnType<typeof runEndgame>;
    }));
    console.log(JSON.stringify({ ...summarizeEndgames(reports), wallSeconds: +((performance.now() - start) / 1000).toFixed(2) }));
    return;
  }
  if (process.argv.length !== 2) throw new Error('usage: sandbox-audit.ts [--endgame]');
  let next = 0;
  const end = 11;
  await Promise.all(Array.from({ length: Math.min(5, end - next) }, async () => {
    while (next < end) {
      const index = next++;
      const { stdout } = await run(process.execPath, ['--import', 'tsx', process.argv[1]!, '--fixture', String(index)],
        { maxBuffer: 8 * 1024 * 1024, windowsHide: true });
      console.log(stdout.trim());
    }
  }));
  console.log(JSON.stringify({ wallSeconds: +((performance.now() - start) / 1000).toFixed(2), ticksPerSecond: SIM_TPS }));
}

main().catch(error => { console.error(error); process.exitCode = 1; });
