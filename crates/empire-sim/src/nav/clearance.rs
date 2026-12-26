use std::collections::BTreeSet;

use empire_contracts::generated::Vec2i;

use super::grid::BoxBounds;
use super::{AIR, LAND, NavGrid, WATER};
use crate::math::{MILLI_TILE, dist_sq_big_int, milli_to_tile, tile_to_milli_center};

#[derive(Clone, Copy)]
pub struct TravelProfile<'a> {
    pub mask: i32,
    pub team: Option<i32>,
    pub radius: i32,
    pub excluded_tiles: Option<&'a BTreeSet<usize>>,
}

pub fn hull_separation_radius(base: Option<i32>, mask: i32) -> i32 {
    let base = base.unwrap_or(300);
    if mask & WATER != 0 && mask & LAND == 0 {
        base * 165 / 100
    } else {
        base
    }
}

pub fn clear_shortcut(nav: &NavGrid, a: &Vec2i, b: &Vec2i, profile: TravelProfile<'_>) -> bool {
    clear_sweep(
        nav,
        a,
        b,
        TravelProfile {
            mask: nav.shortcut_mask(profile.mask),
            ..profile
        },
    )
}

pub(crate) struct Sweep {
    ax: i64,
    ay: i64,
    dx: i64,
    dy: i64,
    length_sq: i64,
    radius_sq: i64,
}

impl Sweep {
    pub(crate) fn new(a: &Vec2i, b: &Vec2i, radius: i32) -> Self {
        let (ax, ay) = (i64::from(a.x), i64::from(a.y));
        let (dx, dy) = (i64::from(b.x) - ax, i64::from(b.y) - ay);
        Self {
            ax,
            ay,
            dx,
            dy,
            length_sq: dx * dx + dy * dy,
            radius_sq: i64::from(radius).pow(2),
        }
    }

    /// If the bounding boxes are close enough, test the finite segment against the
    /// faces and supporting corners. Railings are zero-width boxes.
    fn clears(&self, bounds: BoxBounds) -> bool {
        let Self {
            ax,
            ay,
            dx,
            dy,
            length_sq,
            radius_sq,
        } = *self;
        let (lx, ly) = (i64::from(bounds.left) - ax, i64::from(bounds.top) - ay);
        let (hx, hy) = (i64::from(bounds.right) - ax, i64::from(bounds.bottom) - ay);
        let gap_x = (lx - dx.max(0)).max(dx.min(0) - hx).max(0);
        let gap_y = (ly - dy.max(0)).max(dy.min(0) - hy).max(0);
        if gap_x * gap_x + gap_y * gap_y >= radius_sq {
            return true;
        }
        if dx == 0 || dy == 0 {
            return false;
        }
        let (ex, ey) = (lx.max(-hx).max(0), ly.max(-hy).max(0));
        let (fx, fy) = ((lx - dx).max(dx - hx).max(0), (ly - dy).max(dy - hy).max(0));
        if ex * ex + ey * ey < radius_sq || fx * fx + fy * fy < radius_sq {
            return false;
        }
        let (mut px, mut py) = (if dy > 0 { lx } else { hx }, if dx > 0 { hy } else { ly });
        let mut cross = px * dy - py * dx;
        if cross <= 0 {
            (px, py) = (if dy > 0 { hx } else { lx }, if dx > 0 { ly } else { hy });
            cross = px * dy - py * dx;
            if cross >= 0 {
                return gap_x != 0 || gap_y != 0;
            }
        }
        let along = px * dx + py * dy;
        along <= 0
            || along >= length_sq
            || i128::from(cross).pow(2) >= i128::from(radius_sq) * i128::from(length_sq)
    }

    pub(crate) fn clears_tile(&self, x: i32, y: i32) -> bool {
        let (left, top) = (x * MILLI_TILE, y * MILLI_TILE);
        self.clears(BoxBounds {
            left,
            top,
            right: left + MILLI_TILE,
            bottom: top + MILLI_TILE,
        })
    }
}

pub fn clear_sweep(nav: &NavGrid, a: &Vec2i, b: &Vec2i, profile: TravelProfile<'_>) -> bool {
    let TravelProfile {
        mask,
        team,
        radius,
        excluded_tiles,
    } = profile;
    if radius == 0 {
        return nav.can_travel(a, b, mask, team, excluded_tiles);
    }
    if nav.has_bridge_railings() && mask & AIR == 0 && nav.segment_touches_bridge_railing(a, b) {
        if !nav.can_travel(a, b, mask, team, excluded_tiles) {
            return false;
        }
        let probe = Sweep::new(a, b, radius.min(480));
        if nav
            .railing_segments()
            .iter()
            .any(|&rail| !probe.clears(rail))
        {
            return false;
        }
    }
    let lo = Vec2i {
        x: milli_to_tile(a.x.min(b.x) - radius),
        y: milli_to_tile(a.y.min(b.y) - radius),
    };
    let hi = Vec2i {
        x: milli_to_tile(a.x.max(b.x) + radius),
        y: milli_to_tile(a.y.max(b.y) + radius),
    };
    let probe = Sweep::new(a, b, radius);
    if hi.x - lo.x <= 1 && hi.y - lo.y <= 1 {
        if radius > 0 && excluded_tiles.is_none() && nav.plain_quad(lo.x, lo.y, hi.x, hi.y, mask) {
            return true;
        }
        return (lo.y..=hi.y).rev().all(|y| {
            (lo.x..=hi.x).rev().all(|x| {
                nav.is_walkable(x, y, mask, team, excluded_tiles) || probe.clears_tile(x, y)
            })
        });
    }
    long_sweep(nav, a, b, profile, &lo, hi, &probe)
}

fn long_sweep(
    nav: &NavGrid,
    a: &Vec2i,
    b: &Vec2i,
    p: TravelProfile<'_>,
    lo: &Vec2i,
    mut hi: Vec2i,
    probe: &Sweep,
) -> bool {
    let r = p.radius;
    if a.x.min(b.x) < r
        || a.x.max(b.x) > nav.width * MILLI_TILE - r
        || a.y.min(b.y) < r
        || a.y.max(b.y) > nav.height * MILLI_TILE - r
    {
        return false;
    }
    hi.x = (nav.width - 1).min(hi.x);
    hi.y = (nav.height - 1).min(hi.y);
    if p.excluded_tiles.is_none()
        && (lo.y >> 4..=hi.y >> 4)
            .all(|y| (lo.x >> 4..=hi.x >> 4).all(|x| nav.open_chunk(x, y, p.mask)))
    {
        return true;
    }
    // Only a capsule's row intersection can meet a tile. The extra milli on
    // both sides preserves the TS interpolation bounds at fractional contacts.
    let (top_x, top_y, run) = if probe.dy < 0 {
        (b.x, b.y, -probe.dx)
    } else {
        (a.x, a.y, probe.dx)
    };
    let rise = probe.dy.abs();
    let compact = hi.x - lo.x < 64 && p.excluded_tiles.is_none_or(BTreeSet::is_empty);
    for y in lo.y..=hi.y {
        let mut candidates = if compact {
            nav.obstacles_in_row(lo.x, hi.x, y, p.mask)
        } else {
            u64::MAX
        };
        if candidates == 0 {
            continue;
        }
        let (mut first, mut last) = (lo.x, hi.x);
        if rise != 0 && run != 0 && hi.x - lo.x > 3 {
            let top = y * MILLI_TILE;
            let enter = i64::from((top - r - top_y).max(0));
            let exit = i64::from(top + MILLI_TILE + r - top_y).min(rise);
            let (l, h) = if run > 0 {
                (enter, exit)
            } else {
                (exit, enter)
            };
            let left = top_x + (run * l / rise) as i32;
            let right = top_x + (run * h / rise) as i32;
            first = first.max(milli_to_tile(left - r - 1));
            last = last.min(milli_to_tile(right + r + 1));
        }
        let blocked = |x| {
            !nav.is_walkable(x, y, p.mask, p.team, p.excluded_tiles) && !probe.clears_tile(x, y)
        };
        if compact {
            if first > last {
                continue;
            }
            candidates &= (u64::MAX << (first - lo.x)) & (u64::MAX >> (63 - (last - lo.x)));
            while candidates != 0 {
                let x = lo.x + candidates.trailing_zeros() as i32;
                if blocked(x) {
                    return false;
                }
                candidates &= candidates - 1;
            }
        } else if (first..=last).any(blocked) {
            return false;
        }
    }
    true
}

pub(super) fn tile_center(x: i32, y: i32) -> Vec2i {
    Vec2i {
        x: tile_to_milli_center(x) as i32,
        y: tile_to_milli_center(y) as i32,
    }
}

pub fn standing_point(nav: &NavGrid, point: &Vec2i, profile: TravelProfile<'_>) -> Option<Vec2i> {
    if clear_sweep(nav, point, point, profile) {
        return Some(point.clone());
    }
    let center = tile_center(milli_to_tile(point.x), milli_to_tile(point.y));
    let inset = (profile.radius - MILLI_TILE / 2 + 1).clamp(0, 499);
    let offsets = [0, -inset, inset, -400, 400];
    let offsets = &offsets[..if inset > 0 { 5 } else { 1 }];
    for &dy in offsets {
        for &dx in offsets {
            let p = Vec2i {
                x: center.x + dx,
                y: center.y + dy,
            };
            if clear_sweep(nav, &p, &p, profile) {
                return Some(p);
            }
        }
    }
    None
}

pub fn exit_point(
    nav: &NavGrid,
    from: &Vec2i,
    profile: TravelProfile<'_>,
    mut accept: impl FnMut(&Vec2i) -> bool,
) -> Option<Vec2i> {
    let (tx, ty) = (milli_to_tile(from.x), milli_to_tile(from.y));
    let (mut best, mut best_sq) = (None, i128::MAX);
    for r in 0..nav.width.max(nav.height) {
        if i128::from((r - 1) * MILLI_TILE).pow(2) >= best_sq {
            break;
        }
        for y in (ty - r).max(0)..=(ty + r).min(nav.height - 1) {
            for x in (tx - r).max(0)..=(tx + r).min(nav.width - 1) {
                if (x - tx).abs().max((y - ty).abs()) != r {
                    continue;
                }
                if let Some(p) = standing_point(nav, &tile_center(x, y), profile) {
                    let sq = dist_sq_big_int(from.x, from.y, p.x, p.y);
                    if sq < best_sq && accept(&p) {
                        best_sq = sq;
                        best = Some(p);
                    }
                }
            }
        }
    }
    best
}
