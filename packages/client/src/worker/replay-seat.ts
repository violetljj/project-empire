import type { ReplayDocument, SimCommand } from '@empire/contracts';
import type { SimEngine } from '@empire/sim';

type SeatRecording = ReplayDocument & { viewerPlayerId?: number };

export function resumedPlayerId(replay: SeatRecording): number {
  return replay.players.find(p => p.playerId === replay.viewerPlayerId)?.playerId
    ?? replay.players.find(p => !p.isAI)?.playerId ?? replay.players[0]?.playerId ?? 0;
}

/** Apply these as ordinary logged orders on the first tick after a multiplayer save becomes local. */
export function resumedSeatCommands(replay: SeatRecording, sim: SimEngine): SimCommand[] {
  const humans = replay.players.filter(p => !p.isAI);
  if (!humans.some(p => p.playerId === replay.viewerPlayerId)) return [];
  const commands: SimCommand[] = [];
  for (const seat of humans) {
    const player = sim.players.get(seat.playerId);
    const enabled = seat.playerId !== replay.viewerPlayerId;
    if (!player || player.defeated || !!player.autopilotEnabled === enabled) continue;
    commands.push({ type: 'set_player_autopilot', playerId: seat.playerId, enabled, mode: 'full',
      difficulty: seat.aiDifficulty ?? 'standard' });
  }
  return commands;
}
