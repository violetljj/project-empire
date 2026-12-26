use std::collections::BTreeMap;

use super::*;

fn euclidean(mut x: u32, mut y: u32) -> i64 {
    while y != 0 {
        (x, y) = (y, x % y);
    }
    i64::from(x)
}

#[test]
fn contact_steps_match_euclidean_division_on_grid_and_extreme_axes() {
    let axes = || (0..=160).chain([777, u32::MAX / 2, 1 << 31, u32::MAX]);
    for x in axes() {
        for y in axes() {
            assert_eq!(gcd(x, y), euclidean(x, y));
        }
    }
}

// Deliberately skip all broad-phase and prefix filters. Split every vector
// before discovery and retain even clear edges for the ordered repair queue.
fn all_pairs(agents: &[OrcaAgent], velocities: &mut BTreeMap<i32, Vec2i>) {
    let mut solver = ContactSolver::default();
    for (i, a) in agents.iter().enumerate() {
        let v = velocities.get(&a.id).unwrap_or(&ZERO);
        let steps = euclidean(v.x.unsigned_abs(), v.y.unsigned_abs());
        let (x, y) = (i64::from(v.x) / steps.max(1), i64::from(v.y) / steps.max(1));
        solver.motions.push(Motion {
            x,
            y,
            steps,
            initial: steps,
            stride: x.abs() + y.abs(),
            edges: Vec::new(),
        });
        if steps > 0 {
            solver.active.push(i);
        }
    }
    solver.active.sort_unstable_by_key(|&i| agents[i].id);
    let mut order: Vec<_> = (0..agents.len()).collect();
    order.sort_unstable_by_key(|&i| agents[i].id);
    for &a in &solver.active {
        for &b in &order {
            let (p, q) = (&agents[a], &agents[b]);
            let (own, other) = (&solver.motions[a], &solver.motions[b]);
            if a == b || (other.steps > 0 && q.id < p.id) || p.layer != q.layer {
                continue;
            }
            let (px, py) = (i64::from(q.x - p.x), i64::from(q.y - p.y));
            let mut contact = Contact {
                a,
                b,
                px,
                py,
                initial_sq: squared(px, py),
                radius_sq: i64::from(p.radius + q.radius).pow(2),
                queued: false,
            };
            contact.queued = !contact.clear(own, other, own.steps, other.steps);
            let index = solver.pairs.len();
            if contact.queued {
                solver.queue.push(index);
            }
            solver.pairs.push(contact);
            solver.motions[a].edges.push(index);
            solver.motions[b].edges.push(index);
        }
    }
    solver.repair(agents, velocities);
}

#[test]
fn a_clear_pair_can_need_splitting_when_a_neighbor_stops() {
    let mut frame = AgentFrame::default();
    frame.rebuild_ordered(
        [(1, 2000), (2, 2660), (3, 3300), (4, 5000)]
            .into_iter()
            .map(|(id, x)| OrcaAgent {
                id,
                x,
                y: 2000,
                vx: 0,
                vy: 0,
                radius: 300,
                speed: 108,
                moving: id != 3,
                layer: None,
            }),
    );
    let mut solver = ContactSolver::default();
    let mut v = BTreeMap::from([
        (1, Vec2i { x: 108, y: 0 }),
        (2, Vec2i { x: 100, y: 0 }),
        (4, Vec2i { x: 91, y: 42 }),
    ]);
    solver.resolve(&frame, &mut v, |_| None);
    assert_eq!((v[&1].x, v[&2].x), (100, 40));
    assert_eq!(solver.motions[3].initial, 0);
}

#[test]
fn late_splitting_and_prefix_pruning_match_all_pairs() {
    let (mut solver, mut frame) = (ContactSolver::default(), AgentFrame::default());
    for tick in 0..48 {
        let mut agents = Vec::new();
        let mut observed = BTreeMap::new();
        for i in 0..(18 + tick % 19) {
            let id = 7 + i * 127;
            let k = tick * 79 + i * 23;
            agents.push(OrcaAgent {
                id,
                x: 3000 + (i % 6) * 586 + (k * 37) % 97,
                y: 3000 + (i / 6) * 603 + (k * 43) % 101,
                vx: 0,
                vy: 0,
                speed: 240,
                radius: 240 + k % 102,
                moving: k % 3 != 0,
                layer: Some(i32::from(k % 9 == 0)),
            });
            let step = (k % 6) + 1;
            let v = Vec2i {
                x: ((k * 17) % 55 - 27) * step,
                y: ((k * 29) % 53 - 26) * step,
            };
            if k % 5 != 0 {
                observed.insert(id, if k % 11 == 0 { ZERO } else { v });
            }
        }
        if tick % 7 == 0 {
            agents.reverse();
        }
        let mut expected = observed.clone();
        all_pairs(&agents, &mut expected);
        frame.rebuild_ordered(agents.into_iter());
        solver.resolve(&frame, &mut observed, |_| None);
        assert_eq!(observed, expected, "tick {tick}");
    }
}
