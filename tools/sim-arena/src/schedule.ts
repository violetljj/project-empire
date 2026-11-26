export interface Fixture {
  seed: number;
  civs: [string, string];
  seatA: number;
}

// The circle schedule gives every civ the same set of maps in an even-sized field.
// Both legs use the same map and difficulty per seat; only the civs change sides.
export function* roundRobin(civs: string[], cycles: number, firstSeed: number): Generator<Fixture> {
  const circle: (string | undefined)[] = [...civs];
  if (circle.length % 2) circle.push(undefined);
  let seed = firstSeed;
  for (let cycle = 0; cycle < cycles; cycle++) {
    for (let round = 0; round < circle.length - 1; round++) {
      for (let i = 0; i < circle.length / 2; i++) {
        const a = circle[i];
        const b = circle[circle.length - 1 - i];
        if (a === undefined || b === undefined) continue;
        yield { seed, civs: [a, b], seatA: 0 };
        yield { seed, civs: [b, a], seatA: 0 };
      }
      circle.splice(1, 0, circle.pop());
      seed += 97;
    }
  }
}

export function* duels(
  civs: string[], matches: number, firstSeed: number, equalDifficulty: boolean,
  civA?: string, civB?: string, mirrorCiv?: string,
): Generator<Fixture> {
  const fixedDuel = civA !== undefined || civB !== undefined;
  for (let m = 0; m < matches; m++) {
    const swapSeats = fixedDuel || !equalDifficulty;
    const pair = swapSeats ? Math.floor(m / 2) : m;
    const seatA = swapSeats ? m % 2 : 0;
    const seed = firstSeed + pair * 97;
    if (fixedDuel) {
      // A pinned profile stays with its civilization when it changes starting position.
      const others = civs.filter(c => c !== (civA ?? civB));
      const a = civA ?? others[pair % others.length]!;
      const b = civB ?? others[pair % others.length]!;
      yield { seed, civs: seatA === 0 ? [a, b] : [b, a], seatA };
    } else {
      // Preserve the original difficulty benchmark: each seat keeps its civ across the pair.
      yield { seed, civs: [mirrorCiv ?? civs[pair * 2 % civs.length]!,
        mirrorCiv ?? civs[(pair * 2 + 1) % civs.length]!], seatA };
    }
  }
}
