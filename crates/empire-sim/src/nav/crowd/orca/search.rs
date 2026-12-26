use empire_contracts::generated::Vec2i;

use super::super::geometry::{floor, length};
use super::super::squared;
use super::projection::project;
use super::{HalfPlane, face};

type Candidate = (i64, i64, i64, i64);

pub(super) struct VelocitySearch<'a> {
    pub goal: (i64, i64),
    pub speed: i64,
    pub spans: Option<&'a [i64]>,
    pub planes: &'a [HalfPlane],
    pub block: &'a mut Vec<HalfPlane>,
    pub proven_slack: i64,
}

#[derive(Clone, Copy)]
struct Bounds {
    left: i64,
    right: i64,
    bottom: i64,
    top: i64,
}

impl Bounds {
    fn narrow(&mut self, center: (i64, i64), remainder: i64) {
        // center is floor(P), for the real closest point P. A feasible
        // integer point can tie or win only inside |v-P|² <= remainder.
        let radius = 1 + length(remainder);
        self.left = self.left.max(center.0 - radius + 1);
        self.right = self.right.min(center.0 + radius);
        self.bottom = self.bottom.max(center.1 - radius + 1);
        self.top = self.top.min(center.1 + radius);
    }
}

impl VelocitySearch<'_> {
    fn span(&self, x: i64) -> i64 {
        self.spans.map_or_else(
            || (self.speed * self.speed - x * x).isqrt(),
            |s| s[x.unsigned_abs() as usize],
        )
    }

    #[inline]
    pub fn closest(&mut self, slack: i64, feasibility: bool) -> Option<Vec2i> {
        self.search::<true>(slack, feasibility)
    }

    /// Each integer-x column clips to a single interval. Reject a 32-column
    /// block when its relaxed bounds cannot beat the best available candidate.
    fn search<const TRY_FACE: bool>(&mut self, slack: i64, feasibility: bool) -> Option<Vec2i> {
        const BLOCK: i64 = 32;
        let (gx, gy) = self.goal;
        let speed = self.speed;
        let (mut min_x, mut max_x) = (-speed, speed);
        let mut feasible_goal = squared(gx, gy) <= speed * speed;
        let mut small = feasible_goal && speed <= 2048;
        let (mut cut, mut gap) = (None, 0);
        for p in self.planes {
            let limit = p.offset - slack;
            small &= p.nx.abs() <= 2048 && p.ny.abs() <= 2048 && limit.abs() <= 0x100_0000;
            let dot = p.nx * gx + p.ny * gy;
            if dot < limit {
                feasible_goal = false;
                if TRY_FACE && small && !feasibility && limit - dot > gap {
                    cut = Some(p);
                    gap = limit - dot;
                }
            }
            let rest = limit - p.ny.abs() * speed;
            if p.nx > 0 {
                if p.nx * min_x < rest {
                    min_x = -floor(-rest, p.nx);
                }
            } else if p.nx < 0 {
                if p.nx * max_x < rest {
                    max_x = floor(-rest, -p.nx);
                }
            } else if rest > 0 {
                return None;
            }
            if min_x > max_x {
                return None;
            }
        }
        if feasible_goal {
            return Some(Vec2i {
                x: gx as i32,
                y: gy as i32,
            });
        }
        let mut bounds = Bounds {
            left: min_x,
            right: max_x,
            bottom: -speed,
            top: speed,
        };
        let mut best: Candidate = (i64::MAX, i64::MAX, 0, 0);
        if small {
            // Any individual plane is a relaxation. Try the largest raw
            // deficit; accept only if its exact integer optimum is also
            // feasible for the full problem. Never change slack witnesses.
            if let Some(p) = cut
                && let Some((x, y)) = face::nearest(p, gap, self.goal, speed)
                && squared(x, y) <= speed * speed
                && self
                    .planes
                    .iter()
                    .all(|p| p.nx * x + p.ny * y >= p.offset - slack)
            {
                return Some(Vec2i {
                    x: x as i32,
                    y: y as i32,
                });
            }
            let full = bounds;
            let origin = if feasibility { (0, 0) } else { self.goal };
            let projection = match project(origin, self.planes, slack) {
                Ok(p) => p,
                Err(proof) => {
                    self.proven_slack = self.proven_slack.max(proof);
                    return None;
                }
            };
            let (center, lower) = projection.bounds(origin, speed)?;
            if feasibility {
                if lower > speed * speed {
                    return None;
                }
                bounds.narrow(center, speed * speed - lower);
            }
            if bounds.left > bounds.right {
                return None;
            }
            let trial = center.0.clamp(bounds.left, bounds.right);
            let mut tried = trial;
            for x in trial..=(trial + 1).min(bounds.right) {
                tried = x;
                if let Some(candidate) = self.column(x, full, self.planes, slack) {
                    // Equality with the projected lower bound implies this
                    // is the real projection, hence the unique optimum.
                    if feasibility || candidate.0 == lower {
                        return Some(Vec2i {
                            x: candidate.2 as i32,
                            y: candidate.3 as i32,
                        });
                    }
                    best = candidate;
                    bounds.narrow(center, (best.0 - lower).max(0));
                    break;
                }
            }
            // Most nearby projections leave only a few integer columns.
            // Don't rebuild the relaxed 32-column constraints to test
            // them, or test the trial columns a second time.
            if bounds.right - bounds.left <= 5 {
                for x in bounds.left..=bounds.right {
                    if !(trial..=tried).contains(&x)
                        && let Some(candidate) = self.column(x, full, self.planes, slack)
                    {
                        best = best.min(candidate);
                    }
                }
                return (best.0 != i64::MAX).then_some(Vec2i {
                    x: best.2 as i32,
                    y: best.3 as i32,
                });
            }
            // A successful trial typically leaves two short runs either
            // side of P. Filter the planes once, then search outwards from
            // the trial columns, NOT from the (possibly distant) goal.
            if best.0 != i64::MAX && bounds.right - bounds.left < 2 * BLOCK {
                let window = self.active_block(bounds, slack)?;
                let reach = (trial - 1 - bounds.left).max(bounds.right - tried - 1);
                for d in 0..=reach {
                    // On either nonempty side the next untried column is
                    // at least d from the real P.x, even if the trial was
                    // clamped. A better candidate can end both runs early.
                    if d * d > best.0 - lower {
                        break;
                    }
                    for x in [tried + 1 + d, trial - 1 - d] {
                        if (bounds.left..=bounds.right).contains(&x)
                            && let Some(candidate) = self.column(x, window, self.block, 0)
                        {
                            best = best.min(candidate);
                        }
                    }
                }
                return Some(Vec2i {
                    x: best.2 as i32,
                    y: best.3 as i32,
                });
            }
        }
        (min_x, max_x) = (bounds.left, bounds.right);
        let near_distance = 0.max(min_x - gx - 1).max(gx - max_x);
        let mut distance = near_distance - near_distance % BLOCK;
        let far_distance = (gx - min_x).max(max_x - gx);
        while distance <= far_distance && distance * distance <= best.0 {
            for sign in [-1, 1] {
                let (mut near, far) = if sign < 0 {
                    (gx - distance, min_x.max(gx - distance - BLOCK + 1))
                } else {
                    (gx + distance + 1, max_x.min(gx + distance + BLOCK))
                };
                near = if sign < 0 {
                    near.min(max_x)
                } else {
                    near.max(min_x)
                };
                if (far - near) * sign < 0 {
                    continue;
                }
                let range = Bounds {
                    left: near.min(far),
                    right: near.max(far),
                    ..bounds
                };
                let Some(window) = self.active_block(range, slack) else {
                    continue;
                };
                let min_dy = 0.max(window.bottom - gy).max(gy - window.top);
                let mut x = near;
                while (far - x) * sign >= 0 {
                    let dx = (x - gx).abs();
                    if squared(dx, min_dy) > best.0 {
                        break;
                    }
                    if let Some(candidate) = self.column(x, window, self.block, 0) {
                        if feasibility {
                            return Some(Vec2i {
                                x: x as i32,
                                y: candidate.3 as i32,
                            });
                        }
                        best = best.min(candidate);
                    }
                    x += sign;
                }
            }
            distance += BLOCK;
        }
        (best.0 != i64::MAX).then_some(Vec2i {
            x: best.2 as i32,
            y: best.3 as i32,
        })
    }

    // Relax each constraint at the more favorable end of the x range.
    // If even its least favorable corner is valid, every subsequent
    // subinterval satisfies that constraint and need not test it again.
    fn active_block(&mut self, mut b: Bounds, slack: i64) -> Option<Bounds> {
        let span = self.span(0.clamp(b.left, b.right));
        b.bottom = b.bottom.max(-span);
        b.top = b.top.min(span);
        self.block.clear();
        for p in self.planes {
            let (favor, other) = if p.nx >= 0 {
                (b.right, b.left)
            } else {
                (b.left, b.right)
            };
            let limit = p.offset - slack;
            clip(&mut b.bottom, &mut b.top, p.ny, limit - p.nx * favor);
            if b.bottom > b.top {
                return None;
            }
            let worst_y = if p.ny > 0 { b.bottom } else { b.top };
            if p.ny != 0 && p.nx * other + p.ny * worst_y < limit {
                self.block.push(HalfPlane {
                    offset: limit,
                    ..*p
                });
            }
        }
        (b.bottom <= b.top).then_some(b)
    }

    #[inline]
    fn column(
        &self,
        x: i64,
        window: Bounds,
        planes: &[HalfPlane],
        slack: i64,
    ) -> Option<Candidate> {
        let span = self.span(x);
        let (mut lo, mut hi) = (window.bottom.max(-span), window.top.min(span));
        if lo > hi {
            return None;
        }
        for p in planes {
            clip(&mut lo, &mut hi, p.ny, p.offset - slack - p.nx * x);
            if lo > hi {
                return None;
            }
        }
        let (gx, gy) = self.goal;
        let y = gy.clamp(lo, hi);
        let dx = (x - gx).abs();
        // TS tie order: least squared distance, least |dx|, smallest x.
        Some((squared(dx, y - gy), dx, x, y))
    }
}

#[inline]
fn clip(low: &mut i64, high: &mut i64, coeff: i64, remaining: i64) {
    if coeff > 0 {
        if coeff * *low < remaining {
            *low = -floor(-remaining, coeff);
        }
    } else if coeff < 0 && coeff * *high < remaining {
        *high = floor(-remaining, -coeff);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn exhaustive(s: &VelocitySearch<'_>, slack: i64) -> Option<Vec2i> {
        let (gx, gy) = s.goal;
        let mut best = None::<Candidate>;
        for x in -s.speed..=s.speed {
            let span = (s.speed.pow(2) - x.pow(2)).isqrt();
            for y in -span..=span {
                if s.planes
                    .iter()
                    .all(|p| p.nx * x + p.ny * y >= p.offset - slack)
                {
                    let value = (squared(x - gx, y - gy), (x - gx).abs(), x, y);
                    best = Some(best.map_or(value, |old| old.min(value)));
                }
            }
        }
        best.map(|(_, _, x, y)| Vec2i {
            x: x as i32,
            y: y as i32,
        })
    }

    #[test]
    fn outward_windows_match_wide_blocks_and_exhaustive_tie_order() {
        let mut block = Vec::new();
        // For x + 5y >= 13, both (-52,13) and (-47,12) score 2873.
        // The floor trial is (-50,13); the winner is on its left.
        for (a, b, limit, cap) in [
            (1, 5, 13, 13),
            (3, 5, 2, 40),
            (1, 13, 52, 8),
            (15, 1, 25, 54),
        ] {
            for (sx, sy) in [(1, 1), (-1, 1), (1, -1), (-1, -1)] {
                let mut expected = None;
                // Common scaling forces the original wide-block path
                // without changing the set of feasible lattice points.
                for scale in [4096, 1] {
                    let slack = 1024;
                    let planes =
                        [(a, b, limit), (1, 0, -81), (0, -1, -cap)].map(|(x, y, k)| HalfPlane {
                            nx: sx * x * scale,
                            ny: sy * y * scale,
                            offset: slack + k * scale,
                        });
                    let mut search = VelocitySearch {
                        goal: (-60 * sx, -40 * sy),
                        speed: 96,
                        spans: None,
                        planes: &planes,
                        block: &mut block,
                        proven_slack: 0,
                    };
                    if scale == 4096 {
                        expected = exhaustive(&search, slack);
                        assert!(expected.is_some());
                    }
                    assert_eq!(search.closest(slack, false), expected, "{planes:?}");
                    assert_eq!(search.search::<false>(slack, false), expected, "{planes:?}");
                }
            }
        }
    }

    #[test]
    fn projected_columns_preserve_full_disc_optima_feasibility_and_ties() {
        // Include vertical constraints, parallel and opposed normals,
        // speed-disc tangencies, and minima between integer columns.
        let normals = [
            (1, 0),
            (0, 1),
            (1, 1),
            (2, 3),
            (0, -1),
            (-2, 3),
            (-1, 0),
            (3, -2),
            (-1, -1),
            (-1, 7),
        ];
        let mut block = Vec::new();
        let mut seed = 1941_u32;
        let mut next = |n: i64| {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            i64::from(seed >> 8) % n
        };
        for i in 0..256 {
            let speed = if i < 4 { 70 } else { 2 + next(13) };
            let goal = (next(speed + 1) - speed / 2, next(speed + 1) - speed / 2);
            let planes: Vec<_> = (0..=i % 7)
                .map(|_| {
                    let (nx, ny) = normals[next(normals.len() as i64) as usize];
                    HalfPlane {
                        nx,
                        ny,
                        offset: next(speed * 6 + 1) - speed * 3,
                    }
                })
                .collect();
            let mut s = VelocitySearch {
                goal,
                speed,
                spans: None,
                planes: &planes,
                block: &mut block,
                proven_slack: 0,
            };
            for slack in [0, speed, speed * 2] {
                let expected = exhaustive(&s, slack);
                assert_eq!(s.search::<false>(slack, false), expected);
                assert_eq!(
                    s.closest(slack, false),
                    expected,
                    "{goal:?} {speed} {planes:?} {slack}"
                );
                assert_eq!(s.closest(slack, true).is_some(), expected.is_some());
            }
        }
    }
}
