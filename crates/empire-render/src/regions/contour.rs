//! Trace one seam between two regions, then stroke its two banks. No
//! marching diagonals through a junction, no separate square caps on turns.
use std::collections::BTreeMap;

use bevy::asset::RenderAssetUsages;
use bevy::mesh::{Indices, PrimitiveTopology};
use bevy::prelude::*;
use empire_contracts::map::MapDocument;

use crate::battlefield::{ground_height, water_surface};

// Keep the inflection inside the two cells that supplied a boundary.
// Stroke width and alpha measured inward from the common centreline.
const LIMIT: f32 = 0.405;
// The narrow core reads as one continuous contour even under occupation.
// The feather carries the legal owner's second colour, never alternating dashes.
const CONTROL: [(f32, f32); 3] = [(0., 1.), (0.036, 0.95), (0.081, 0.87)];
const TITLE: [(f32, f32); 4] = [CONTROL[2], (0.13, 0.84), (0.22, 0.40), (0.39, 0.)];

#[derive(Clone, Copy)]
struct Edge {
    a: IVec2,
    b: IVec2,
    sides: [usize; 2],
}

/// Visit each shared edge just once, keeping the lower-index region on the
/// positive perpendicular. Only join a unique incoming and outgoing edge.
fn trace(w: i32, h: i32, cells: &[i32], mut visit: impl FnMut([usize; 2], &[Vec2], bool)) {
    let mut edges = Vec::new();
    let mut joins = BTreeMap::<(i32, i32), Vec<usize>>::new();
    let mut add = |left: i32, right: i32, mut a: IVec2, mut b: IVec2| {
        if left == right || left < 0 || right < 0 {
            return;
        }
        if left > right {
            std::mem::swap(&mut a, &mut b);
        }
        let sides = [left.min(right) as usize, left.max(right) as usize];
        for p in [a, b] {
            joins.entry((p.x, p.y)).or_default().push(edges.len());
        }
        edges.push(Edge { a, b, sides });
    };
    for (i, &here) in cells.iter().enumerate() {
        let p = IVec2::new(i as i32 % w, i as i32 / w);
        if p.x + 1 < w {
            add(here, cells[i + 1], p + IVec2::X, p + IVec2::ONE);
        }
        if p.y + 1 < h {
            add(here, cells[i + w as usize], p + IVec2::ONE, p + IVec2::Y);
        }
    }
    let mut next = vec![None; edges.len()];
    let mut head = vec![true; edges.len()];
    for joint in joins.values() {
        let &[i, j] = joint.as_slice() else { continue };
        if edges[i].sides != edges[j].sides {
            continue;
        }
        let (from, to) = if edges[i].b == edges[j].a {
            (i, j)
        } else {
            (j, i)
        };
        next[from] = Some(to);
        head[to] = false;
    }
    let mut used = vec![false; edges.len()];
    let mut points = Vec::new();
    // Open runs before rings. An island has no head and returns to its start.
    for start in (0..edges.len()).filter(|&i| head[i]).chain(0..edges.len()) {
        if used[start] {
            continue;
        }
        points.clear();
        points.push(edges[start].a.as_vec2());
        let mut edge = start;
        while !used[edge] {
            used[edge] = true;
            points.push(edges[edge].b.as_vec2());
            let Some(n) = next[edge] else { break };
            edge = n;
        }
        visit(edges[start].sides, &points, !head[start]);
    }
}

fn neighbours(i: usize, n: usize, closed: bool) -> (usize, usize) {
    let a = if i == 0 && closed {
        n - 1
    } else {
        i.saturating_sub(1)
    };
    let b = if i == n && closed { 1 } else { (i + 1).min(n) };
    (a, b)
}

fn smooth(raw: &[Vec2], closed: bool) -> Vec<Vec2> {
    let last = raw.len() - 1;
    let mut p = raw.to_vec();
    let mut tmp = p.clone();
    for _ in 0..4 {
        for (i, knot) in tmp.iter_mut().enumerate() {
            if !closed && (i == 0 || i == last) {
                continue;
            }
            let (a, b) = neighbours(i, last, closed);
            *knot = p[i] * 0.5 + (p[a] + p[b]) * 0.25;
        }
        std::mem::swap(&mut tmp, &mut p);
    }
    let limit = if closed && last <= 6 { 0.18 } else { LIMIT };
    for (point, &anchor) in p.iter_mut().zip(raw) {
        *point = anchor + (*point - anchor).clamp_length_max(limit);
    }
    p
}

// Share the half-tile triangle sample with the units instead of draping
// each boundary station three more times.
fn drape(map: &MapDocument, p: Vec2) -> (f32, f32) {
    let ground = ground_height(map, p.x, p.y);
    // A seam often sits exactly on a bank. Sampling only the containing
    // tile pulled one half of the stroke down to the bed and left the
    // other on the water, making a vertical wall of team colour. Keep
    // the thin core together and ease the dry feather down by the next
    // tile centre. This changes neither the water nor the walkable bank.
    let corner = p.round();
    let mut surface = ground;
    for y in [corner.y - 0.5, corner.y + 0.5] {
        for x in [corner.x - 0.5, corner.x + 0.5] {
            let Some(level) = water_surface(map, x, y) else {
                continue;
            };
            let outside = ((p - Vec2::new(x, y)).abs() - Vec2::splat(0.5)).max(Vec2::ZERO);
            let t = ((0.5 - outside.length()) / 0.4).clamp(0., 1.);
            surface = surface.max(ground + (level - ground) * t * t * (3. - 2. * t));
        }
    }
    let wet = ((surface - ground) * 5.).clamp(0., 1.);
    (surface + 0.045, 1. - wet * 0.30)
}

#[derive(Default)]
struct Stroke {
    positions: Vec<[f32; 3]>,
    colours: Vec<[f32; 4]>,
    stations: Vec<[f32; 2]>,
    indices: Vec<u32>,
}

impl Stroke {
    fn section(
        &mut self,
        map: &MapDocument,
        samples: &[(Vec2, Vec2, f32); 3],
        side: f32,
        profile: &[(f32, f32)],
    ) {
        let start = self.positions.len() as u32;
        for &(depth, alpha) in profile {
            for &(at, normal, station) in samples {
                let p = at + normal * (depth * side);
                let (height, strength) = drape(map, p);
                self.positions.push([p.x, height, p.y]);
                self.colours.push([1., 1., 1., alpha * strength]);
                self.stations.push([station, depth]);
            }
        }
        for row in 0..profile.len() as u32 - 1 {
            for col in 0..2 {
                let a = start + row * 3 + col;
                self.indices
                    .extend_from_slice(&[a, a + 3, a + 1, a + 1, a + 3, a + 4]);
            }
        }
    }

    fn mesh(self) -> Option<Mesh> {
        if self.indices.is_empty() {
            return None;
        }
        let normals = vec![[0., 1., 0.]; self.positions.len()];
        Some(
            Mesh::new(
                PrimitiveTopology::TriangleList,
                RenderAssetUsages::RENDER_WORLD,
            )
            .with_inserted_attribute(Mesh::ATTRIBUTE_POSITION, self.positions)
            .with_inserted_attribute(Mesh::ATTRIBUTE_NORMAL, normals)
            .with_inserted_attribute(Mesh::ATTRIBUTE_COLOR, self.colours)
            .with_inserted_attribute(Mesh::ATTRIBUTE_UV_0, self.stations)
            .with_inserted_indices(Indices::U32(self.indices)),
        )
    }
}

pub(super) fn bands(map: &MapDocument, cells: &[i32], count: usize) -> Vec<Option<Mesh>> {
    if cells.len() != map.terrain.len() {
        return Vec::new();
    }
    let mut strokes: Vec<_> = (0..2 * count).map(|_| Stroke::default()).collect();
    trace(
        map.width,
        map.height,
        cells,
        |[left, right], raw, closed| {
            if right >= count {
                return;
            }
            let p = smooth(raw, closed);
            let n = p.len() - 1;
            // One shared survey chain for both inks. Place the lozenges by
            // arc length, never on a joint or twice on a closed seam.
            let span: f32 = p.windows(2).map(|s| s[0].distance(s[1])).sum();
            let rate = if span >= 5. {
                (span / 7.6).round() / span
            } else {
                0.
            };
            let mut station = 0.;
            let tangent = |i| {
                let (a, b) = neighbours(i, n, closed);
                (p[b] - p[a]).normalize_or_zero()
            };
            for i in 0..n {
                let (a, b) = (p[i], p[i + 1]);
                let (u, v) = (tangent(i), tangent(i + 1));
                // Cubic midpoint between consecutive knots, with a short handle.
                let arc = (a + b) * 0.5 + (u - v) * (a.distance(b) * 0.10);
                let mid = (raw[i] + raw[i + 1]) * 0.5;
                let centre = mid + (arc - mid).clamp_length_max(LIMIT);
                let next = station + a.distance(b) * rate;
                let samples = [
                    (a, u.perp(), station),
                    (
                        centre,
                        (b - a).normalize_or_zero().perp(),
                        (station + next) * 0.5,
                    ),
                    (b, v.perp(), next),
                ];
                station = next;
                for (side, sign) in [(left, 1.), (right, -1.)] {
                    strokes[side * 2].section(map, &samples, sign, &CONTROL);
                    strokes[side * 2 + 1].section(map, &samples, sign, &TITLE);
                }
            }
        },
    );
    strokes.into_iter().map(Stroke::mesh).collect()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn one_staircase_becomes_a_shared_diagonal_not_a_pair_of_jagged_caps() {
        let cells: Vec<_> = (0..64).map(|i| i32::from(i % 8 >= i / 8)).collect();
        let mut runs = 0;
        trace(8, 8, &cells, |sides, raw, closed| {
            runs += 1;
            assert_eq!(sides, [0, 1]);
            assert_eq!(raw.len(), 15);
            let p = smooth(raw, closed);
            assert_eq!(p[0], raw[0]);
            assert_eq!(p[14], raw[14]);
            for (&before, &after) in raw.iter().zip(&p) {
                assert!(before.distance(after) <= LIMIT + 0.00001);
            }
            for sample in p[4..11].windows(3) {
                let bend = sample[0] + sample[2] - sample[1] * 2.;
                assert!(bend.length() < 0.0001);
            }
        });
        assert_eq!(runs, 1);
    }

    fn bank() -> MapDocument {
        use empire_contracts::map::TerrainType;
        MapDocument {
            format_version: 1,
            id: "bank".into(),
            name: String::new(),
            template_id: String::new(),
            seed: 7,
            width: 2,
            height: 2,
            elevation: vec![2, 0, 0, 0],
            terrain: vec![TerrainType::Grass; 4],
            player_starts: vec![],
            placements: vec![],
            bridges: None,
            territory: None,
            triggers: vec![],
        }
    }

    #[test]
    fn water_carries_a_dimmer_stroke_above_the_bed() {
        use empire_contracts::map::TerrainType;
        let mut map = bank();
        let (land, dry) = drape(&map, Vec2::splat(0.75));
        assert!((land - 0.795).abs() < 1e-5);
        map.elevation.fill(0);
        map.terrain.fill(TerrainType::DeepWater);
        let p = Vec2::splat(0.75);
        let (surface, wet) = drape(&map, p);
        assert!(surface > water_surface(&map, p.x, p.y).unwrap());
        assert!(wet < dry);
    }

    #[test]
    fn a_ford_on_the_boundary_does_not_turn_the_ink_into_a_wall() {
        use empire_contracts::map::TerrainType::{Grass as G, ShallowWater as W};
        let mut map = bank();
        map.elevation.fill(0);
        for row in [
            [W, G, W, G],
            [G, W, G, W],
            [W, W, G, G],
            [G, G, W, W],
            [W, G, G, G],
        ] {
            map.terrain = row.to_vec();
            let centre = drape(&map, Vec2::ONE);
            for offset in [Vec2::X, Vec2::Y, -Vec2::X, -Vec2::Y, Vec2::ONE.normalize()] {
                for (depth, _) in CONTROL {
                    let at = drape(&map, Vec2::ONE + offset * depth);
                    assert!((at.0 - centre.0).abs() < 0.001);
                    assert!((at.1 - centre.1).abs() < 0.001);
                }
            }
            for (i, tile) in row.iter().enumerate() {
                if *tile == G {
                    let p = Vec2::new((i % 2) as f32 + 0.5, (i / 2) as f32 + 0.5);
                    assert!(
                        (drape(&map, p).0 - ground_height(&map, p.x, p.y) - 0.045).abs() < 0.001
                    );
                }
            }
        }
    }

    #[test]
    fn island_closes_and_the_three_way_junction_stays_pinned() {
        let mut edges = 0;
        trace(3, 3, &[0, 0, 0, 0, 1, 0, 0, 0, 0], |_, raw, closed| {
            let p = smooth(raw, closed);
            edges += raw.len() - 1;
            assert_eq!(p.first(), p.last());
            assert!(p[1].distance(p[0]) > 0.5);
        });
        assert_eq!(edges, 4);
        let mut branches = 0;
        trace(2, 2, &[0, 1, 2, 2], |_, raw, closed| {
            let p = smooth(raw, closed);
            assert_eq!(p.len(), 2);
            assert!(p.contains(&Vec2::ONE));
            branches += 1;
        });
        assert_eq!(branches, 3);
    }
}
