use empire_contracts::generated::Vec2i;

use super::super::{ceil_ratio, floor_ratio, squared};
use super::HalfPlane;
use super::projection::project;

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
    fn narrow(&mut self, center: (i64, i64), radius: i64) {
        self.left = self.left.max(center.0 - radius);
        self.right = self.right.min(center.0 + radius);
        self.bottom = self.bottom.max(center.1 - radius);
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

    /// Each integer-x column clips to a single interval. Reject a 32-column
    /// block when its relaxed bounds cannot beat the best available candidate.
    pub fn closest(&mut self, slack: i64, feasibility: bool) -> Option<Vec2i> {
        const BLOCK: i64 = 32;
        let (gx, gy) = self.goal;
        let speed = self.speed;
        let (mut min_x, mut max_x) = (-speed, speed);
        let mut feasible_goal = squared(gx, gy) <= speed * speed;
        let mut small = feasible_goal && speed <= 2048;
        for p in self.planes {
            let limit = p.offset - slack;
            feasible_goal &= p.nx * gx + p.ny * gy >= limit;
            small &= p.nx.abs() <= 2048 && p.ny.abs() <= 2048 && limit.abs() <= 0x100_0000;
            let rest = limit - p.ny.abs() * speed;
            if p.nx > 0 {
                min_x = min_x.max(ceil_ratio(rest, p.nx));
            } else if p.nx < 0 {
                max_x = max_x.min(floor_ratio(rest, p.nx));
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
            let origin = if feasibility { (0, 0) } else { self.goal };
            let projection = match project(origin, self.planes, slack) {
                Ok(p) => p,
                Err(proof) => {
                    self.proven_slack = self.proven_slack.max(proof);
                    return None;
                }
            };
            let center = projection.anchor();
            let lower = projection.distance_lower_bound(origin, speed)?;
            if feasibility {
                if lower > speed * speed {
                    return None;
                }
                bounds.narrow(center, 1 + (speed * speed - lower).isqrt());
            }
            if bounds.left > bounds.right {
                return None;
            }
            let trial = center.0.clamp(bounds.left, bounds.right);
            for x in trial..=(trial + 1).min(bounds.right) {
                if let Some(candidate) = self.column(x, slack) {
                    if feasibility {
                        return Some(Vec2i {
                            x: candidate.2 as i32,
                            y: candidate.3 as i32,
                        });
                    }
                    best = candidate;
                    bounds.narrow(center, 1 + (best.0 - lower).max(0).isqrt());
                    break;
                }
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
                let (left, right) = (near.min(far), near.max(far));
                let span = self.span(0.clamp(left, right));
                let (mut bottom, mut top) = (bounds.bottom.max(-span), bounds.top.min(span));
                self.block.clear();
                for p in self.planes {
                    let favor = if p.nx >= 0 { right } else { left };
                    let limit = p.offset - slack;
                    clip(&mut bottom, &mut top, p.ny, limit - p.nx * favor);
                    if bottom > top {
                        break;
                    }
                    let opposite = if p.nx >= 0 { left } else { right };
                    let unfavorable_y = if p.ny > 0 { bottom } else { top };
                    if p.ny != 0 && p.nx * opposite + p.ny * unfavorable_y <= limit {
                        self.block.push(HalfPlane {
                            offset: limit,
                            ..*p
                        });
                    }
                }
                if bottom > top {
                    continue;
                }
                let min_dy = 0.max(bottom - gy).max(gy - top);
                let mut x = near;
                while (far - x) * sign >= 0 {
                    let dx = (x - gx).abs();
                    if squared(dx, min_dy) > best.0 {
                        break;
                    }
                    let height = self.span(x);
                    let (mut low, mut high) = (bottom.max(-height), top.min(height));
                    for p in self.block.iter() {
                        if low > high {
                            break;
                        }
                        clip(&mut low, &mut high, p.ny, p.offset - p.nx * x);
                    }
                    if low <= high {
                        let y = gy.clamp(low, high);
                        if feasibility {
                            return Some(Vec2i {
                                x: x as i32,
                                y: y as i32,
                            });
                        }
                        // TS tie order: least squared distance, least |dx|, smallest x.
                        best = best.min((squared(dx, y - gy), dx, x, y));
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

    fn column(&self, x: i64, slack: i64) -> Option<Candidate> {
        let span = self.span(x);
        let (mut lo, mut hi) = (-span, span);
        for p in self.planes {
            clip(&mut lo, &mut hi, p.ny, p.offset - slack - p.nx * x);
            if lo > hi {
                return None;
            }
        }
        let (gx, gy) = self.goal;
        let y = gy.clamp(lo, hi);
        let dx = (x - gx).abs();
        Some((squared(dx, y - gy), dx, x, y))
    }
}

fn clip(low: &mut i64, high: &mut i64, coeff: i64, remaining: i64) {
    if coeff > 0 {
        *low = (*low).max(ceil_ratio(remaining, coeff));
    } else if coeff < 0 {
        *high = (*high).min(floor_ratio(remaining, coeff));
    }
}
