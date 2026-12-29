//! Forest ecotones, gravel bars and reed beds. A shared noise field chooses habitats;
//! the per-tile stream only breaks their edges, so this never reads as a hedge or a grid.
use super::{Ground, Place, Prop, Rng, facing};
use crate::battlefield::{ground_height, water_surface};
use bevy::prelude::*;
use empire_contracts::map::TerrainType;
use std::f32::consts::TAU;

impl Ground<'_> {
    /// An opening facing a stand of trees. A void surrounded on all sides isn't a forest edge.
    pub(super) fn woodline(&self, x: i32, y: i32) -> Option<Vec2> {
        let mut dir = Vec2::ZERO;
        for dy in -1..=1 {
            for dx in -1..=1 {
                if self.index(x + dx, y + dy).is_some_and(|i| self.forest[i]) {
                    dir += Vec2::new(dx as f32, dy as f32);
                }
            }
        }
        dir.try_normalize()
    }

    pub(super) fn understory(&mut self, blackwood: bool) {
        let map = &self.field.document;
        for y in 0..self.h {
            for x in 0..self.w {
                let i = (y * self.w + x) as usize;
                if self.taken[i] || !matches!(map.terrain[i], TerrainType::Grass | TerrainType::Meadow) {
                    continue;
                }
                let Some(inward) = self.woodline(x, y) else { continue };
                let mut rng = Rng::new(self.seed, x, y, 40);
                let wet = self.patch(x, y, 6, 41) * 0.74 + self.patch(x, y, 3, 42) * 0.26;
                let density = if blackwood { 0.81 } else { 0.48 };
                if rng.float() > density * (wet * 1.15 + 0.12) {
                    continue;
                }
                let side = inward.perp();
                let centre = Vec2::new(x as f32 + 0.5, y as f32 + 0.5);
                let p = centre + inward * rng.range(0.08, 0.33) + side * rng.range(-0.21, 0.21);
                // New building plots can extend into the starting clearing: keep these tufts
                // ankle high, and the shrub tier further out in the shade of the trunks.
                let shrub = !self.town[i] && wet > 0.38 && rng.float() < 0.62;
                let prop = if shrub { Prop::EdgeShrub } else { Prop::TallGrass };
                let s = if self.town[i] {
                    rng.range(0.47, 0.71)
                } else {
                    rng.range(0.76, 1.21)
                };
                let scale = Vec3::new(s, s * rng.range(0.72, 1.06), s * rng.range(0.79, 1.08));
                self.put(prop, rng.variant(), p.x, p.y, rng.range(0.0, TAU), scale);
                if shrub && rng.float() < 0.56 {
                    let tuft = centre - inward * 0.17 + side * rng.range(-0.27, 0.27);
                    let scale = Vec3::splat(rng.range(0.59, 0.91));
                    self.put(
                        Prop::TallGrass,
                        rng.variant(),
                        tuft.x,
                        tuft.y,
                        rng.range(0.0, TAU),
                        scale,
                    );
                }
            }
        }
    }

    /// On a continuous ridge the straight cliff's sawn end is hidden
    /// inside its neighbour. On a bank both ends are exposed. Use the
    /// existing scanned boulder as the shoulder, not as a submerged toe
    /// underneath a second wall mesh. Always bury its cut base.
    fn outcrop(&mut self, centre: Vec2, dir: Vec2, rng: &mut Rng) {
        // At a corner only the two cardinal neighbours are known to be
        // water; the diagonal across them can be dry ground.
        let adjacent = centre + if dir.x != 0. { Vec2::X * dir.x.signum() } else { dir };
        let map = &self.field.document;
        let Some(tide) = water_surface(map, adjacent.x, adjacent.y) else { return };
        let p = centre + dir * rng.range(0.31, 0.415) + dir.perp() * rng.range(-0.16, 0.16);
        let yaw = facing(dir) + rng.range(-0.43, 0.43) + if rng.float() < 0.5 { 0. } else { TAU * 0.5 };
        let scale = Vec3::new(rng.range(0.97, 1.35), rng.range(0.61, 0.97), rng.range(0.62, 0.81));
        let foot = (ground_height(map, p.x, p.y) - 0.19 * scale.y).min(tide - 0.15 * scale.y);
        self.out.push(Place { prop: Prop::Rock, variant: 0, at: Vec3::new(p.x, foot, p.y), yaw, scale });
    }

    /// The bank continues above the waterline, in disconnected fans of damp vegetation.
    /// Never send the dry-land part of a fan onto a road, cliff, occupied plot or bridge.
    fn backshore(&mut self, centre: Vec2, dir: Vec2, rng: &mut Rng) {
        let p = centre - dir * rng.range(0.28, 1.18);
        let count = if rng.float() < 0.61 { 2 } else { 1 };
        for j in 0..count {
            let q = p + dir.perp() * rng.range(-0.49, 0.49) + dir * (j as f32 * 0.43);
            let (x, y) = (q.x.floor() as i32, q.y.floor() as i32);
            if !self.open(x, y) || !matches!(self.terrain(x, y), Some(TerrainType::Grass | TerrainType::Meadow)) {
                continue;
            }
            let shrub = j == 0 && rng.float() < 0.49;
            let prop = if shrub { Prop::EdgeShrub } else { Prop::TallGrass };
            let s = rng.range(0.79, 1.26);
            let scale = Vec3::new(s, s * rng.range(0.67, 1.04), s * 0.93);
            self.put(prop, rng.variant(), q.x, q.y, rng.range(0.0, TAU), scale);
        }
    }

    pub(super) fn shores(&mut self) {
        for y in 0..self.h {
            for x in 0..self.w {
                if !self.open(x, y) {
                    continue;
                }
                let mut toward = Vec2::ZERO;
                let mut ford = false;
                for (dx, dy) in [(0, -1), (1, 0), (0, 1), (-1, 0)] {
                    if self.water(x + dx, y + dy) {
                        toward += Vec2::new(dx as f32, dy as f32);
                        ford |= self.terrain(x + dx, y + dy) == Some(TerrainType::ShallowWater);
                    }
                }
                let Some(dir) = toward.try_normalize() else { continue };
                let along = dir.perp();
                let centre = Vec2::new(x as f32 + 0.5, y as f32 + 0.5);
                let mut rng = Rng::new(self.seed, x, y, 1);
                let wet = self.patch(x, y, 5, 2);
                let gravel = self.patch(x, y, 4, 3);
                let breaks = self.patch(x, y, 4, 54);
                let crag = !ford && breaks > 0.47 && rng.float() < 0.39;
                if crag {
                    self.outcrop(centre, dir, &mut rng);
                } else if wet > 0.45 && rng.float() < 0.74 {
                    let centreline = rng.range(-0.23, 0.23);
                    let count = 1 + usize::from(wet > 0.57) + usize::from(wet > 0.72);
                    for j in 0..count {
                        // The first row roots in the shallows and the next one grows inland.
                        let across = centreline + (j as f32 - (count - 1) as f32 * 0.5) * 0.46;
                        let offset = rng.range(0.55, 0.84) - j as f32 * 0.27;
                        let p = centre + dir * offset + along * across;
                        let s = rng.range(0.65, 1.06);
                        let scale = Vec3::new(s, s * rng.range(0.89, 1.24), s);
                        self.put(Prop::Reed, rng.variant(), p.x, p.y, rng.range(0.0, TAU), scale);
                    }
                }
                if crag || (gravel > 0.41 && rng.float() < 0.56) {
                    let p = centre - dir * rng.range(0.12, 0.35) + along * rng.range(-0.23, 0.23);
                    let scale = Vec3::new(rng.range(0.57, 1.06), rng.range(1.43, 2.12), rng.range(0.53, 0.87));
                    self.put(
                        Prop::Pebbles,
                        rng.variant(),
                        p.x,
                        p.y,
                        facing(dir) + rng.range(-0.31, 0.31),
                        scale,
                    );
                }
                let grasses = self.patch(x, y, 7, 55);
                if !ford && grasses * 0.65 + wet * 0.35 > 0.38 && rng.float() < 0.57 {
                    self.backshore(centre, dir, &mut rng);
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_client_core::BattlefieldMap;
    use empire_contracts::{generated::EntityKind, map::MapDocument};
    use empire_host::battlefield::{BattlefieldMap as Opening, OpeningEntity};

    #[test]
    fn tree_footprints_allow_fringe_but_buildings_keep_their_apron() {
        let mut terrain = vec![TerrainType::Meadow; 36];
        terrain[1] = TerrainType::Dirt;
        let map = MapDocument {
            format_version: 1,
            id: "grove".into(),
            name: String::new(),
            template_id: "blackwood_pass".into(),
            seed: 1000,
            width: 9,
            height: 4,
            elevation: vec![0; 36],
            terrain,
            player_starts: vec![],
            placements: vec![],
            bridges: None,
            territory: None,
            triggers: vec![],
        };
        let entity = |x: i32, kind| OpeningEntity {
            id: x as u32,
            owner_id: 0,
            def_id: String::new(),
            visual_asset_key: String::new(),
            kind,
            position: [1000 * x + 500, 1500, 0],
            facing_milli_deg: 0,
            footprint_tiles: Some([1, 1]),
        };
        let field = BattlefieldMap::from(Opening {
            document: map.into(),
            water_areas: vec![],
            cliffs: vec![],
            rock_cells: vec![],
            decorations: vec![],
            seats: vec![],
            resource_points: vec![],
            placed_count: 0,
            initial_entities: vec![entity(1, EntityKind::Resource), entity(6, EntityKind::Building)],
            forest_entities: vec![0],
        });
        let ground = Ground::new(&field);
        assert!(!ground.open(1, 1));
        assert!(!ground.open(1, 0)); // Road at the forest margin.
        assert!(ground.open(2, 1));
        assert_eq!(ground.woodline(2, 1), Some(Vec2::NEG_X));
        assert!(!ground.open(5, 1));
    }
}
