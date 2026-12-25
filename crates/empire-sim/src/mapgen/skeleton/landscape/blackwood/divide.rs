//! A branching divide in thousandths of the board, not a widened line.
//! Positive depth is bedrock. Negative depth continues through the apron
//! into the valley and drives both the survey and the tree line.
use super::{Point, SeededRng, squared};

#[derive(Clone, Copy)]
struct Knot {
    p: Point,
    radius: i32,
}

pub(super) struct Divide(Vec<(Knot, Knot)>);

impl Divide {
    fn strand(&mut self, knots: &[Knot]) {
        self.0.extend(knots.windows(2).map(|k| (k[0], k[1])));
    }

    pub(super) fn depth(&self, p: Point) -> i32 {
        let mut best = -1000;
        for &(a, z) in &self.0 {
            let dx = z.p.0 - a.p.0;
            let dy = z.p.1 - a.p.1;
            let len = squared(a.p, z.p).max(1);
            let dot = (p.0 - a.p.0) * dx + (p.1 - a.p.1) * dy;
            let t = dot.clamp(0, len) * 1024 / len;
            let project = |start, delta: i32| start + (delta * t + 512).div_euclid(1024);
            let q = (project(a.p.0, dx), project(a.p.1, dy));
            let radius = project(a.radius, z.radius - a.radius);
            best = best.max(radius - squared(q, p).isqrt());
        }
        best
    }

    pub(super) fn grow(rng: &mut SeededRng, pass: Point, outer: bool) -> Self {
        let mut divide = Self(Vec::new());
        // One wing curls around the basin; the opposite wing throws its
        // longest buttress towards the headwaters. Exchange the two catchments
        // between seeds, never between players on the same map.
        let reverse = rng.next_int(0, 1) == 1;
        for west in [false, true] {
            let bend = if west == reverse { 1 } else { -1 };
            let sweep = rng.next_int(22, 52) * bend;
            let length = rng.next_int(134, 176);
            let mut node = |reach: i32, offset: i32, radius, shake: i32| {
                let x = pass.0 + reach + offset + rng.next_int(-shake, shake);
                let y = pass.1 - reach + offset + rng.next_int(-shake, shake);
                Knot {
                    p: if west { (y, x) } else { (x, y) },
                    radius,
                }
            };
            let gate = node(21, 0, 21, 0);
            let shoulder = node(54, -sweep / 3, 31, 6);
            let crown = node(95, sweep / 2, 49, 9);
            let neck = node(123, sweep, 27, 9);
            let toe = node(length, sweep / 2, 19, 13);
            divide.strand(&[gate, shoulder, crown, neck, toe]);
            divide.strand(&[crown, node(76, 57, 21, 12), node(102, 73, 9, 8)]);
            divide.strand(&[shoulder, node(72, -53, 23, 11), node(94, -74, 10, 9)]);
        }
        if outer {
            // Beyond the two bypasses a second, older chain turns across the
            // strike. Its interrupted crest leaves a hanging valley between
            // the long western face and a short outlier.
            let mut crag = |x: i32, y: i32, radius| Knot {
                p: (x + rng.next_int(-24, 24), y + rng.next_int(-22, 22)),
                radius,
            };
            let horn = crag(712, 138, 59);
            let saddle = crag(790, 213, 29);
            divide.strand(&[
                crag(546, 66, 14),
                crag(635, 102, 43),
                horn,
                saddle,
                crag(851, 233, 40),
                crag(939, 207, 12),
            ]);
            divide.strand(&[horn, crag(743, 66, 26), crag(806, 37, 12)]);
            divide.strand(&[saddle, crag(733, 241, 17)]);
            let peak = crag(853, 384, 47);
            divide.strand(&[
                crag(722, 392, 12),
                crag(795, 344, 28),
                peak,
                crag(915, 482, 14),
            ]);
            divide.strand(&[peak, crag(931, 366, 17)]);
        }
        divide
    }
}
