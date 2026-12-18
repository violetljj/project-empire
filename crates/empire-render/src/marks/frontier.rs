//! Show the new edge of an anchor, or the closest existing boundary
//! when a single plot is out of reach. Farm yield and territorial ownership are separate.
use std::sync::{Arc, Weak};

use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, InputPresentation};
use empire_contracts::generated::{InfluenceMechanicTerrainAnchorsTerrain as Water, TerrainType};
use empire_host::{input::placement::BuildIssue, runner::WorldView};

use super::{MarkGizmos, on_ground};

pub(super) type Preview<'w, 's> = (
    Option<Res<'w, HostRuntime>>,
    Option<Res<'w, InputPresentation>>,
    Local<'s, Frontier>,
);

const PEWTER: Color = Color::srgba(0.86, 0.9, 0.91, 0.72);
const VERDIGRIS: Color = Color::srgba(0.51, 0.89, 0.78, 0.96);
type Plot = (IVec2, IVec2, Option<BuildIssue>);

#[derive(Default)]
pub(super) struct Frontier {
    view: Weak<WorldView>,
    plot: Option<Plot>,
    anchor: String,
    mask: Mask,
    lines: Vec<(Vec3, Vec3, Color)>,
}

impl Frontier {
    pub(super) fn draw(
        &mut self,
        ink: &mut Gizmos<MarkGizmos>,
        map: &BattlefieldMap,
        host: &HostRuntime,
        input: &InputPresentation,
    ) {
        let Some(id) = input.placement_def_id() else {
            return;
        };
        let [preview] = input.placement_sites() else {
            return;
        };
        let (tile, size) = (preview.site.tile, preview.site.size);
        let plot = (
            IVec2::new(tile.x, tile.y),
            IVec2::new(size.x, size.y),
            preview.issue,
        );
        let frame = host.sample_view().current;
        if self.view.as_ptr() != Arc::as_ptr(&frame) || self.plot != Some(plot) || self.anchor != id
        {
            self.lines.clear();
            self.refresh(&frame, map, id, plot);
            self.view = Arc::downgrade(&frame);
            self.plot = Some(plot);
            id.clone_into(&mut self.anchor);
        }
        for &(a, b, colour) in &self.lines {
            ink.line(a, b, colour);
        }
    }

    fn refresh(
        &mut self,
        frame: &WorldView,
        map: &BattlefieldMap,
        id: &str,
        (tile, size, issue): Plot,
    ) {
        let Some(player) = frame.player_view.as_deref() else {
            return;
        };
        if frame.mechanics.is_none() || frame.observing || player.tick != frame.tick {
            return;
        }
        let Some(rule) = frame
            .local_civilization
            .as_ref()
            .filter(|c| c.id == player.civ_id)
            .and_then(|c| c.mechanics.as_ref()?.influence.as_ref())
        else {
            return;
        };
        let radius = |id: &str| {
            rule.anchors
                .iter()
                .find(|a| a.building_def_id == id)
                .map(|a| a.radius_tiles)
        };
        let reach = match radius(id) {
            Some(r) => r,
            // A house does not project influence. Only show the existing
            // edge if the host rejected this specific lot on that ground.
            None if issue == Some(BuildIssue::OutsideInfluence) => 8,
            None => return,
        };
        let legal = issue.is_none();
        let bounds = IVec2::new(player.map_width, player.map_height);
        let pad = IVec2::splat(reach.min(bounds.max_element()) + 2);
        let lo = (tile - pad).max(IVec2::ZERO);
        let hi = (tile + size + pad).min(bounds);
        if (hi - lo).min_element() < 2 {
            return;
        }
        let mask = &mut self.mask;
        mask.reset(lo, hi - lo);
        // Paint the proposal first. Active anchors overwrite it: overlapping
        // sites extend only the envelope, never the interior seams.
        if legal {
            mask.disk(tile * 1000 + size * 500, reach, Zone::Gain);
        }
        for e in &player.own_entities {
            if e.is_complete
                && e.hp > 0
                && let Some(r) = radius(&e.def_id)
            {
                mask.disk(IVec2::new(e.x, e.y), r, Zone::Held);
            }
        }
        for source in rule.terrain_anchors.iter().flatten() {
            let water = match source.terrain {
                Water::ShallowWater => TerrainType::ShallowWater,
                Water::DeepWater => TerrainType::DeepWater,
            };
            let span = IVec2::splat(source.radius_tiles.min(bounds.max_element()));
            let from = (lo - span).max(IVec2::ZERO);
            let to = (hi + span).min(bounds);
            for y in from.y..to.y {
                for x in from.x..to.x {
                    if player.tile_terrain(x, y) == Some(water) {
                        mask.disk(
                            IVec2::new(x, y) * 1000 + IVec2::splat(500),
                            source.radius_tiles,
                            Zone::Held,
                        );
                    }
                }
            }
        }
        let expand = legal
            && (rule.exempt_building_def_ids.iter().any(|s| s == id)
                || mask.contains_plot(tile, size));
        let point = |p: Vec2| on_ground(map, p.x, p.y);
        let lines = &mut self.lines;
        mask.trace(
            expand,
            |p| player.is_explored(p.x, p.y),
            |a, b, gain| {
                let (a, b, colour) = if gain {
                    (a, b, VERDIGRIS)
                } else {
                    (a.lerp(b, 0.19), a.lerp(b, 0.81), PEWTER)
                };
                lines.push((point(a), point(b), colour));
            },
        );
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Zone {
    Open,
    Held,
    Gain,
}

#[derive(Default)]
struct Mask {
    origin: IVec2,
    size: IVec2,
    cells: Vec<Zone>,
}

impl Mask {
    fn reset(&mut self, origin: IVec2, size: IVec2) {
        self.origin = origin;
        self.size = size;
        self.cells.clear();
        self.cells.resize((size.x * size.y) as usize, Zone::Open);
    }

    // BuildInfluence tests tile centres in millitiles. The integer span
    // paints a disk one row at a time, even for half-tile centres.
    fn disk(&mut self, center: IVec2, radius: i32, zone: Zone) {
        let c = center - self.origin * 1000;
        let r = i64::from(radius) * 1000;
        let rr = r * r;
        let first_y = (i64::from(c.y) - r + 499).div_euclid(1000).max(0) as i32;
        let end_y = (i64::from(c.y) + r + 500)
            .div_euclid(1000)
            .min(i64::from(self.size.y)) as i32;
        for row in first_y..end_y {
            let spare = rr - i64::from(row * 1000 + 500 - c.y).pow(2);
            if spare < 0 {
                continue;
            }
            let dx = spare.isqrt();
            let col = |x: i64| x.div_euclid(1000).clamp(0, i64::from(self.size.x)) as usize;
            let first = col(i64::from(c.x) + 499 - dx);
            let end = col(i64::from(c.x) + 500 + dx);
            let start = (row * self.size.x) as usize;
            self.cells[start + first..start + end].fill(zone);
        }
    }

    fn contains_plot(&self, tile: IVec2, size: IVec2) -> bool {
        let p = tile - self.origin;
        p.cmpge(IVec2::ZERO).all()
            && (p + size).cmple(self.size).all()
            && (p.y..p.y + size.y).all(|y| {
                (p.x..p.x + size.x)
                    .all(|x| self.cells[(y * self.size.x + x) as usize] == Zone::Held)
            })
    }

    fn trace(
        &self,
        expand: bool,
        known: impl Fn(IVec2) -> bool,
        mut line: impl FnMut(Vec2, Vec2, bool),
    ) {
        let w = self.size.x as usize;
        for y in 0..self.size.y - 1 {
            for x in 0..self.size.x - 1 {
                let k = y as usize * w + x as usize;
                let cells = [k, k + 1, k + w + 1, k + w].map(|i| self.cells[i]);
                if cells.iter().all(|c| *c == cells[0]) {
                    continue;
                }
                let p = self.origin + IVec2::new(x, y);
                // Never infer a boundary from the edge of the player's fog.
                if ![IVec2::ZERO, IVec2::X, IVec2::ONE, IVec2::Y]
                    .iter()
                    .all(|&v| known(p + v))
                {
                    continue;
                }
                let center = p.as_vec2() + Vec2::ONE;
                contour(center, cells, false, &mut line);
                if expand && cells.contains(&Zone::Gain) {
                    contour(center, cells, true, &mut line);
                }
            }
        }
    }
}

// Join crossings between tile centres rather than drawing staircase outlines.
// In a diagonal saddle, preserve two separate islands.
fn contour(center: Vec2, cells: [Zone; 4], future: bool, line: &mut impl FnMut(Vec2, Vec2, bool)) {
    let inside = cells.map(|z| z == Zone::Held || future && z == Zone::Gain);
    let mut start = None;
    let offset = if inside[0] { 3 } else { 0 };
    for i in offset..offset + 4 {
        let side = i % 4;
        let next = (side + 1) % 4;
        if inside[side] != inside[next] {
            let at = center + [Vec2::NEG_Y, Vec2::X, Vec2::Y, Vec2::NEG_X][side] * 0.5;
            let new = cells[side] == Zone::Gain || cells[next] == Zone::Gain;
            if let Some((prev, changed)) = start.take() {
                if !future || changed || new {
                    line(prev, at, future);
                }
            } else {
                start = Some((at, new));
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn millitile_spans_match_the_plot_test_even_on_half_tiles() {
        let mut mask = Mask::default();
        mask.reset(IVec2::new(4, 6), IVec2::splat(20));
        for center in [
            IVec2::new(12000, 15000),
            IVec2::new(12500, 15500),
            IVec2::new(4500, 6500),
        ] {
            mask.disk(center, 9, Zone::Held);
            for i in 0..400 {
                let p = mask.origin + IVec2::new(i % 20, i / 20);
                let covered =
                    (p * 1000 + IVec2::splat(500) - center).length_squared() <= 9000 * 9000;
                assert_eq!(mask.contains_plot(p, IVec2::ONE), covered);
            }
            mask.cells.fill(Zone::Open);
        }
    }

    #[test]
    fn only_the_new_outer_lip_gets_solid_ink() {
        use Zone::{Gain, Held, Open};
        let mut mask = Mask::default();
        mask.reset(IVec2::ZERO, IVec2::new(4, 2));
        mask.cells
            .copy_from_slice(&[Held, Held, Gain, Open, Held, Held, Gain, Open]);
        let count = |enabled: bool, explored: i32| {
            let mut lines = [0; 2];
            mask.trace(
                enabled,
                |p| p.x < explored,
                |_, _, gain| lines[usize::from(gain)] += 1,
            );
            lines
        };
        assert_eq!(count(true, 4), [1, 1]);
        assert_eq!(count(false, 4), [1, 0]);
        assert_eq!(count(true, 3), [1, 0]);
        assert_eq!(count(true, 2), [0, 0]);
        assert!(!mask.contains_plot(IVec2::X, IVec2::splat(2)));
    }
}
