import type { LockstepTurnBundle } from '../../../packages/contracts/dist/index.js';

type RelayTurn = LockstepTurnBundle & { ticks: number; systemCommandCount: number };

// RoomLockstep appends in order and only reads the tape on reconnect.
// Retain each actual order (including relay commands) and every change of
// clock. Intervening empty turns are completely determined by those rows.
export class TurnHistory implements Iterable<RelayTurn> {
  private readonly anchors: RelayTurn[] = [];
  private length = 0;

  push(bundle: RelayTurn): void {
    const previous = this.anchors.at(-1);
    if (!previous || bundle.commands.length || bundle.systemCommandCount ||
        bundle.ticks !== previous.ticks ||
        bundle.startTick !== previous.startTick + (bundle.turn - previous.turn) * previous.ticks) {
      this.anchors.push(bundle);
    }
    this.length = bundle.turn + 1;
  }

  private end(index: number): number {
    return this.anchors[index + 1]?.turn ?? this.length;
  }

  // The negotiated relay can emit a run directly, without even transient
  // allocations for the missing arrays or objects.
  forEachRun(visit: (anchor: RelayTurn, idle: number) => void): void {
    for (const [index, anchor] of this.anchors.entries()) {
      visit(anchor, this.end(index) - anchor.turn - 1);
    }
  }

  *[Symbol.iterator](): Generator<RelayTurn> {
    for (const [index, anchor] of this.anchors.entries()) {
      yield anchor;
      const end = this.end(index);
      const { ticks } = anchor;
      let startTick = anchor.startTick;
      for (let turn = anchor.turn + 1; turn < end; turn++) {
        startTick += ticks;
        yield { turn, startTick, ticks, commands: [], systemCommandCount: 0 };
      }
    }
  }
}
