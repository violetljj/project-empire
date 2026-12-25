//! Certify three distinct crossings of the divide, not just one path
//! connecting spawn points. Test on the final grid, with the resource
//! footprints in place. Only one crossing of the transverse cut is left
//! open at a time, on one side at a time.
use super::{CARDINAL, Layout, Point, VecDeque, WalkMap};
use empire_contracts::generated::{SkeletonGapKind as Gap, SkeletonLineKind as Line};

pub(super) fn check(w: &WalkMap, layout: &Layout, spawns: &[Point], failures: &mut Vec<String>) {
    let width = w.nav.width;
    let seats = spawns.len() / 2;
    for wall in layout.lines.iter().filter(|l| l.kind == Line::Ridge) {
        let Some(gate) = wall.gaps.iter().find(|g| g.kind == Gap::Pass) else {
            continue;
        };
        let first = wall.cell as usize * seats;
        let roots = &spawns[first..first + seats];
        for road in layout
            .lines
            .iter()
            .filter(|l| l.cell == wall.cell && matches!(l.kind, Line::Road | Line::Trail))
        {
            let (x, y) = road.points[0];
            let side = (x - y).signum();
            let crossing = |(u, v): Point| {
                if (u + v - gate.centre.0 - gate.centre.1).abs() > 3 {
                    return true;
                }
                if road.kind == Line::Road {
                    (u - v).abs() <= gate.width
                } else {
                    side * (u - v) >= width / 4
                }
            };
            if !reaches_basin(w, roots, crossing) {
                failures.push(format!("{} cell {} isolated crossing", road.id, road.cell));
            }
        }
    }
}

fn reaches_basin(w: &WalkMap, roots: &[Point], allowed: impl Fn(Point) -> bool) -> bool {
    let n = w.nav.width;
    let mut seen = vec![false; w.open.len()];
    let mut queue = VecDeque::new();
    for &p in roots {
        if w.open_at(p) && allowed(p) {
            seen[w.index(p)] = true;
            queue.push_back(p);
        }
    }
    while let Some(p) = queue.pop_front() {
        if (2 * p.0 + 1 - n).pow(2) + (2 * p.1 + 1 - n).pow(2) <= 64 {
            return true;
        }
        for d in CARDINAL {
            if let Some(q) = w.step(p, d)
                && !seen[w.index(q)]
                && allowed(q)
            {
                seen[w.index(q)] = true;
                queue.push_back(q);
            }
        }
    }
    false
}
