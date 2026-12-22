//! Find the landward side of each feature. Only the parent of a drift is
//! sampled from the map; its smaller siblings follow one broken, bending line.
use bevy::prelude::*;
use empire_contracts::map::{MapDocument, TerrainType};

use super::super::{ground_height, is_water};
use super::{Form, Patch, Stream};

mod skirts;
mod windrows;

const LIMIT: usize = 640;
// Seven clear tiles across: keep the starting hall and its workers unobscured.
const CLEARING: i32 = 3;

pub(super) struct Plant {
    pub(super) patch: Patch,
    pub(super) form: Form,
    pub(super) variant: u8,
    pub(super) height: f32,
    pub(super) size: Vec3,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Land {
    Forest,
    Ford,
    Basin,
    Sea,
    Valley,
}

struct Ground<'a> {
    map: &'a MapDocument,
    land: Land,
    occupied: Vec<bool>,
    woods: Vec<bool>,
}

impl Ground<'_> {
    fn slot(&self, at: IVec2) -> Option<usize> {
        (at.min_element() >= 0 && at.x < self.map.width && at.y < self.map.height)
            .then(|| (at.y * self.map.width + at.x) as usize)
    }

    fn reserve(&mut self, at: IVec2, radius: IVec2) {
        let lo = (at - radius).max(IVec2::ZERO);
        let hi = (at + radius).min(IVec2::new(self.map.width, self.map.height) - 1);
        for y in lo.y..=hi.y {
            for x in lo.x..=hi.x {
                self.occupied[(y * self.map.width + x) as usize] = true;
            }
        }
    }

    // Estimate a tangent from the whole edge, not one stair-stepped neighbour.
    // A riverbank wins over a nearby towpath.
    fn tangent(&self, p: IVec2, inland: bool) -> Option<(Vec2, i32)> {
        let level = self.map.elevation[self.slot(p)?];
        let mut sum = Vec2::ZERO;
        let mut nearest = i32::MAX;
        for z in -5..=5 {
            for x in -5..=5 {
                let d = IVec2::new(x, z);
                let r = d.length_squared();
                if !(1..=25).contains(&r) {
                    continue;
                }
                let Some(i) = self.slot(p + d) else { continue };
                let surface = self.map.terrain[i];
                let hit = match self.land {
                    Land::Forest => self.woods[i],
                    Land::Basin => self.map.elevation[i] != level || surface == TerrainType::Rock,
                    Land::Valley if inland => surface == TerrainType::Dirt,
                    _ => is_water(surface),
                };
                if hit {
                    nearest = nearest.min(r);
                    sum += d.as_vec2() * (1. / r as f32 - 1. / 30.);
                }
            }
        }
        Some((sum.try_normalize()?.perp(), nearest))
    }

    fn drift(&self, p: IVec2, rng: &mut Stream) -> Option<(Form, Vec2, i32)> {
        let roll = rng.unit();
        let meadow = self.map.terrain[self.slot(p)?] == TerrainType::Meadow;
        let wind = Vec2::new(0.8, 0.6); // same as wind.wesl
        let row = match self.land {
            Land::Forest => {
                // The first tile already carries tall shrubs. The fallen side of
                // a bough marks the cooler fringe under their outer branches.
                let (run, d) = self.tangent(p, false)?;
                if d < 3 || (d > 14 && roll > 0.2) {
                    return None;
                }
                (
                    if d <= 8 && roll < 0.38 {
                        Form::Litter
                    } else {
                        Form::Bracken
                    },
                    run,
                    4,
                )
            }
            Land::Ford | Land::Valley => {
                if let Some((run, d)) = self.tangent(p, false) {
                    if d < 3 {
                        return None;
                    }
                    let form = if self.land == Land::Valley && roll < 0.34 {
                        Form::Plume
                    } else if d < 13 && roll < 0.52 {
                        Form::Shingle
                    } else {
                        Form::Rush
                    };
                    (form, run, 5)
                } else if self.land == Land::Valley {
                    // A grassy seam between meadow allotments, never closed
                    // rectangles, upright cereals or the colour of a ripe farm.
                    if !meadow || roll > 0.43 {
                        return None;
                    }
                    let (run, d) = self.tangent(p, true)?;
                    if d < 4 {
                        return None;
                    }
                    (Form::Sedge, run, 6)
                } else {
                    if !meadow || roll > 0.14 {
                        return None;
                    }
                    (Form::Sedge, wind.perp(), 4)
                }
            }
            Land::Basin => {
                if let Some((run, d)) = self.tangent(p, false) {
                    if d < 2 {
                        return None;
                    }
                    (
                        if d <= 16 || roll < 0.57 {
                            Form::Shale
                        } else {
                            Form::Sedge
                        },
                        run,
                        5,
                    )
                } else {
                    if roll > 0.11 {
                        return None;
                    }
                    let centre = Vec2::new(self.map.width as f32, self.map.height as f32) * 0.5;
                    (
                        Form::Sedge,
                        (p.as_vec2() - centre).normalize_or(Vec2::X).perp(),
                        3,
                    )
                }
            }
            Land::Sea => {
                let at = p.as_vec2();
                let across = -wind.perp();
                let phase = at.dot(across) * 0.22 + (self.map.seed % 41) as f32;
                // Wide travelling crests with ragged gaps on the leeward side.
                if (at.dot(wind) * 0.76 + phase.sin() * 1.3).cos() < roll * 1.35 - 0.54 {
                    return None;
                }
                let run = (across - wind * (0.38 * phase.cos())).normalize();
                (Form::Feather, run, 8)
            }
        };
        Some(row)
    }

    fn height(&self, patch: &Patch) -> Option<f32> {
        let at = patch.middle;
        let base = ground_height(self.map, at.x, at.y);
        // A small instanced shape has a flat root. Leave the actual slope and
        // submerged lip to the cliff and waterline geometry, never float above it.
        for point in patch.samples() {
            let i = self.slot(point.floor().as_ivec2())?;
            if self.occupied[i] || (ground_height(self.map, point.x, point.y) - base).abs() > 0.034 {
                return None;
            }
        }
        Some(base)
    }

    fn grow(&mut self, rng: &mut Stream, rows: &mut Vec<Plant>, tile: IVec2) {
        let Some((form, axis, n)) = self.drift(tile, rng) else {
            return;
        };
        let length = rng.range(2.7, n as f32 + 0.98) as i32;
        let centre = tile.as_vec2() + Vec2::new(rng.range(0.2, 0.8), rng.range(0.2, 0.8));
        let turn = rng.range(-0.094, 0.094);
        let pitch = rng.range(0.86, 1.31);
        for i in 0..length {
            if rows.len() == LIMIT {
                break;
            }
            let t = i as f32 - (length - 1) as f32 * 0.5;
            let edge = t.abs() * 2. / length as f32;
            let scale = rng.range(0.88, 1.21) * (1. - 0.28 * edge);
            let dx = pitch * t + rng.range(-0.16, 0.16);
            let dz = turn * t * t + rng.range(-0.46, 0.46);
            let middle = centre + axis * dx + axis.perp() * dz;
            let heading = axis + axis.perp() * (2. * turn * t + rng.range(-0.63, 0.63));
            let patch = Patch {
                middle,
                half: heading.normalize() * (scale * 0.58),
            };
            let Some(height) = self.height(&patch) else {
                continue;
            };
            let variant = (rng.unit() * 5.) as u8;
            let size = Vec3::new(scale, scale * rng.range(0.73, 1.), scale);
            self.reserve(middle.floor().as_ivec2(), IVec2::ZERO);
            rows.push(Plant {
                patch,
                form,
                variant,
                height,
                size,
            });
        }
    }
}

// A shallow tongue of silt is not level enough for a normal drift.
// Follow a straight half-face at a time: all the roots stay over its
// land cell, sunk below the downhill lip. Never march around corners.
fn water_margin(ground: &Ground, rows: &mut Vec<Plant>) {
    let map = ground.map;
    if !matches!(ground.land, Land::Valley | Land::Ford | Land::Sea) {
        return;
    }
    for (i, &surface) in map.terrain.iter().enumerate() {
        if !is_water(surface) {
            continue;
        }
        let tile = IVec2::new(i as i32 % map.width, i as i32 / map.width);
        for out in [IVec2::X, IVec2::Y, IVec2::NEG_X, IVec2::NEG_Y] {
            let Some(bank) = ground.slot(tile + out) else {
                continue;
            };
            if ground.occupied[bank] || map.elevation[bank] != map.elevation[i] + 1 {
                continue;
            }
            let dir = out.as_vec2();
            let toe = tile.as_vec2() + Vec2::splat(0.5) + dir * 0.5;
            let phase = toe.dot(Vec2::new(0.93, 0.76)) + (map.seed % 31) as f32;
            let bend = (phase * 0.47).sin() * 0.29 + phase.cos() * 0.31;
            let mut rng = Stream((bank as u32).wrapping_mul(0x3cf9_6b81) ^ map.seed as u32);
            if rng.unit() > 0.46 + bend {
                continue;
            }
            let stone = rng.unit() < 0.63;
            for n in 0..if bend > 0.14 { 3 } else { 2 } {
                let rock = (n == 0) == stone;
                let scale = rng.range(0.48, 0.84);
                let foot = if rock { 0.067 } else { 0.21 };
                let middle = toe + dir * foot + dir.perp() * rng.range(-0.31, 0.31);
                let patch = Patch {
                    middle,
                    half: dir.perp() * (scale * 0.52),
                };
                let valid = patch.samples().iter().all(|p| {
                    ground.slot(p.floor().as_ivec2()).is_some_and(|k| {
                        (!ground.occupied[k] || is_water(map.terrain[k]))
                            && (k == i || k == bank || map.elevation[k] == map.elevation[bank])
                    })
                });
                if !valid {
                    continue;
                }
                let form = if rock { Form::Shingle } else { Form::Rush };
                let height = ground_height(map, middle.x, middle.y) - 0.055;
                let size = Vec3::new(scale, rng.range(0.88, 1.47), scale * 0.8);
                rows.push(Plant {
                    patch,
                    form,
                    variant: (rng.unit() * 5.) as u8,
                    height,
                    size,
                });
            }
        }
    }
}

pub(super) fn survey(map: &MapDocument, props: impl Iterator<Item = Vec2>) -> Vec<Plant> {
    let land = match map.template_id.as_str() {
        "blackwood_pass" | "regiment_clash" | "border_war" | "hegemony_review" => Land::Forest,
        "twin_river_crossings" => Land::Ford,
        "golden_basin_highlands" => Land::Basin,
        "grass_sea" => Land::Sea,
        "longwater_demesne" => Land::Valley,
        _ => return Vec::new(),
    };
    let mut ground = Ground {
        map,
        land,
        occupied: map
            .terrain
            .iter()
            .map(|surface| !matches!(surface, TerrainType::Grass | TerrainType::Meadow))
            .collect(),
        woods: vec![false; map.terrain.len()],
    };
    for start in &map.player_starts {
        ground.reserve(IVec2::new(start.tile_x, start.tile_y), IVec2::splat(CLEARING));
    }
    // Map placements are authored positions. The save's initial_entities can
    // also contain live actors, and must not be used to reveal a cleared patch.
    for p in &map.placements {
        let at = IVec2::new(p.tile_x, p.tile_y);
        let def = crate::placeholder::definition(&p.def_id);
        if def.is_some_and(|d| d.tags.iter().any(|s| s == "tree")) {
            if let Some(i) = ground.slot(at) {
                ground.occupied[i] = true;
                ground.woods[i] = true;
            }
        } else {
            let size = def.map_or(Vec2::ONE, |d| Vec2::from(d.tiles));
            let bounds = IVec2::new(
                p.footprint_tiles_x.unwrap_or(size.x as i32),
                p.footprint_tiles_y.unwrap_or(size.y as i32),
            );
            ground.reserve(at, (bounds + 1) / 2);
        }
    }
    for bridge in map.bridges.iter().flatten() {
        let start = IVec2::new(bridge.start_tile_x, bridge.start_tile_y);
        let end = IVec2::new(bridge.end_tile_x, bridge.end_tile_y);
        let reach = (end - start).abs();
        let shoulder = if reach.x > 0 { IVec2::Y } else { IVec2::X };
        ground.reserve(
            (start + end) / 2,
            (reach + 1) / 2 + shoulder * (bridge.width_tiles / 2) + 1,
        );
    }
    // A shuffled short list spreads truncation evenly, not from one spawn to
    // the other. Never stop halfway across the map with a straight seam.
    let mut rng = Stream(map.seed as u32 ^ 0xaa13_483b);
    let mut sites = Vec::new();
    for y in 1..map.height - 1 {
        for x in 1..map.width - 1 {
            let rank = rng.next();
            if rank < u32::MAX / 7 && !ground.occupied[(y * map.width + x) as usize] {
                sites.push((rank, IVec2::new(x, y)));
            }
        }
    }
    sites.sort_unstable_by_key(|s| s.0);
    let mut rows = Vec::new();
    water_margin(&ground, &mut rows);
    // Distribute a limited budget across all banks, not just the north shore.
    if rows.len() > LIMIT / 2 {
        for i in (1..rows.len()).rev() {
            rows.swap(i, rng.next() as usize % (i + 1));
        }
        rows.truncate(LIMIT / 2);
    }
    skirts::plant(&mut ground, &mut rows);
    windrows::plant(&mut ground, &mut rows);
    for (rank, p) in sites {
        if rows.len() == LIMIT {
            break;
        }
        // A discarded sprig must not re-roll the valley downwind of it.
        ground.grow(&mut Stream(rank ^ 0xbf72_5db9), &mut rows, p);
    }
    // A prop can cover an existing drift, but it must never shift the next
    // one. In particular a reloaded game may not have the same tall grass.
    ground.occupied.fill(false);
    for point in props {
        ground.reserve(point.floor().as_ivec2(), IVec2::ZERO);
    }
    rows.retain(|plant| {
        plant.patch.samples().into_iter().all(|point| {
            ground
                .slot(point.floor().as_ivec2())
                .is_some_and(|i| !ground.occupied[i])
        })
    });
    rows
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_contracts::map::PlayerStartSlot;

    #[test]
    fn a_prop_clips_only_its_own_cell_and_no_drift_occupies_the_road_or_start() {
        let map = MapDocument {
            format_version: 1,
            id: "ridge".into(),
            name: String::new(),
            template_id: "grass_sea".into(),
            seed: 1000,
            width: 32,
            height: 32,
            elevation: vec![0; 1024],
            terrain: (0..1024)
                .map(|i| {
                    if i % 32 == 17 {
                        TerrainType::Dirt
                    } else {
                        TerrainType::Grass
                    }
                })
                .collect(),
            player_starts: vec![PlayerStartSlot {
                player_index: 0,
                tile_x: 8,
                tile_y: 8,
            }],
            placements: vec![],
            bridges: None,
            territory: None,
            triggers: vec![],
        };
        let mut original = survey(&map, std::iter::empty());
        assert!(original.len() > 2);
        let prop = original[0].patch.middle;
        for plant in &original {
            for point in plant.patch.samples() {
                let cell = point.floor().as_ivec2();
                assert_ne!(cell.x, 17);
                assert!((cell - IVec2::splat(8)).abs().max_element() > CLEARING);
            }
        }
        original.retain(|plant| {
            plant
                .patch
                .samples()
                .into_iter()
                .all(|p| p.floor() != prop.floor())
        });
        let clipped = survey(&map, std::iter::once(prop));
        let pose = |p: &Plant| (p.patch.middle, p.patch.half, p.variant, p.size);
        assert!(original.iter().map(pose).eq(clipped.iter().map(pose)));
    }
}
