import type { AIDifficulty, AutopilotMode, MapDocument, PlayerStartSlot, SimCommand } from '@empire/contracts';
import type { ContentRegistry } from '@empire/data';
import { SeededRng } from '@empire/math';
import type { MatchPlayerConfig } from '@empire/sim';

export const SEAT_COUNTS = { '1v1': 2, '2v2': 4, '3v3': 6, '4v4': 8, ffa4: 4, ffa6: 6, ffa8: 8 } as const;
export const POPULATION_CAPS = [100, 150, 200, 300] as const;
export type MatchFormat = keyof typeof SEAT_COUNTS;
export type PopulationCap = (typeof POPULATION_CAPS)[number];
export type SpawnLayout = 'together' | 'interleaved' | 'random';

export interface LobbySeatConfig {
  civId: string;
  team: number | 'solo';
  difficulty: AIDifficulty;
  autopilot?: boolean;
  autopilotMode?: AutopilotMode;
}

interface RosterDefaults {
  matchFormat?: MatchFormat;
  playerCivId: string;
  enemyCivId: string;
  aiDifficulty: AIDifficulty;
}

export function defaultLobbySeats(config: RosterDefaults): LobbySeatConfig[] {
  const format = config.matchFormat ?? '1v1';
  const count = SEAT_COUNTS[format];
  const freeForAll = format.startsWith('ffa');
  const firstEnemy = freeForAll ? 1 : count / 2;
  return Array.from({ length: count }, (_, index) => ({
    civId: index === 0 ? config.playerCivId : index === firstEnemy ? config.enemyCivId : 'random',
    team: freeForAll ? (count > 4 ? 'solo' : index) : Number(index >= firstEnemy),
    difficulty: config.aiDifficulty,
  }));
}

export function firstOpponentIndex(seats: readonly LobbySeatConfig[]): number {
  const hostTeam = seats[0]?.team;
  return seats.findIndex((seat, index) => index > 0 && (seat.team === 'solo' || seat.team !== hostTeam));
}

export function resolveSeatCivilizations(registry: ContentRegistry, seed: number, seats: readonly { civId: string }[]): string[] {
  const rng = new SeededRng(seed);
  const civIds = [...registry.civilizations.keys()].sort();
  const picks = seats.map(seat => registry.civilizations.has(seat.civId) ? seat.civId : undefined);
  // Reserve every fixed civilization before resolving any random seat.
  const pool = civIds.filter(id => !picks.includes(id));
  return picks.map(id => id ?? (pool.length
    ? pool.splice(rng.nextInt(0, pool.length - 1), 1)[0]!
    : civIds[rng.nextInt(0, civIds.length - 1)]!));
}

export function createRoster(
  registry: ContentRegistry,
  config: RosterDefaults & { seed: number; seats?: readonly LobbySeatConfig[] },
): MatchPlayerConfig[] {
  const seats = config.seats ?? defaultLobbySeats(config);
  const civIds = resolveSeatCivilizations(registry, config.seed, seats);
  const reservedTeams = new Set(seats.map(seat => seat.team));
  let nextSoloTeam = 0;
  const teams = seats.map(seat => {
    if (seat.team !== 'solo') return seat.team;
    while (reservedTeams.has(nextSoloTeam)) nextSoloTeam++;
    return nextSoloTeam++;
  });
  return seats.map((seat, playerId) => {
    const civId = civIds[playerId]!;
    const team = teams[playerId]!;
    const isAI = playerId !== 0;
    const civName = registry.getCivilization(civId).displayName;
    return {
      playerId, civId, team, colorIndex: playerId, isAI,
      name: isAI ? `${civName}（${team === teams[0] ? '盟友' : 'AI'}）` : '帝国统帅',
      aiDifficulty: isAI ? seat.difficulty : undefined,
    };
  });
}

export function openingAutopilot(seat: LobbySeatConfig | undefined): SimCommand | undefined {
  if (seat?.autopilot) {
    return { type: 'set_player_autopilot', playerId: 0, enabled: true, mode: seat.autopilotMode ?? 'full', difficulty: seat.difficulty };
  }
}

function mapStartRing(map: MapDocument): PlayerStartSlot[] {
  if (map.playerStarts.length < 3) return [...map.playerStarts];
  // River maps can enumerate the banks alternately. Order by geographic angle
  // with integer cross products, anchored at the original first start.
  const points = map.playerStarts.map(start => {
    const x = 2 * start.tileX - (map.width - 1);
    const y = 2 * start.tileY - (map.height - 1);
    const half = y < 0 || (y === 0 && x < 0) ? 1 : 0;
    return { start, x, y, half };
  });
  points.sort((a, b) => a.half - b.half || a.y * b.x - a.x * b.y || a.start.playerIndex - b.start.playerIndex);
  const anchor = points.findIndex(point => point.start === map.playerStarts[0]);
  const ring = points.slice(anchor).concat(points.slice(0, anchor)).map(point => point.start);
  // Follow the generator's next ring slot or the next start on its first bank.
  const second = map.playerStarts[1];
  const previous = ring.at(-1);
  if (previous === second || (ring[1] !== second && previous === map.playerStarts[2])) {
    return [ring[0]!, ...ring.slice(1).reverse()];
  }
  return ring;
}

type TeamSeat = Pick<MatchPlayerConfig, 'playerId' | 'team'>;

function orderedSeats(players: readonly TeamSeat[], layout: SpawnLayout): TeamSeat[] {
  if (layout === 'random') return [...players].sort((a, b) => a.playerId - b.playerId);
  const grouped = [...players].sort((a, b) => a.team - b.team || a.playerId - b.playerId);
  if (layout === 'together') return grouped;

  const teams = new Map<number, TeamSeat[]>();
  for (const player of grouped) {
    const members = teams.get(player.team);
    if (members) members.push(player);
    else teams.set(player.team, [player]);
  }
  const interleaved: TeamSeat[] = [];
  for (let round = 0; interleaved.length < players.length; round++) {
    for (const members of teams.values()) {
      const player = members[round];
      if (player) interleaved.push(player);
    }
  }
  return interleaved;
}

export function assignPlayerStarts(map: MapDocument, players: readonly TeamSeat[], layout: SpawnLayout = 'together'): MapDocument {
  const ring = layout === 'random' ? [...map.playerStarts] : mapStartRing(map);
  if (layout === 'random') {
    const rng = new SeededRng(map.seed ^ 0x51a9c3);
    for (let i = ring.length - 1; i > 0; i--) {
      const j = rng.nextInt(0, i);
      [ring[i], ring[j]] = [ring[j]!, ring[i]!];
    }
  }
  const playerStarts = [...map.playerStarts];
  orderedSeats(players, layout).forEach(({ playerId }, index) => {
    playerStarts[playerId] = { ...ring[index]!, playerIndex: playerId };
  });
  return { ...map, playerStarts };
}
