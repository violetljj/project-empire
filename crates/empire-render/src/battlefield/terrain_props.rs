//! Launch-map terrain props (TASK-258): reeds and pebble shores along water, layered cliff faces along
//! elevation steps, gold-vein outcrops around gold, and tall-grass drifts with shrubs ringing the
//! woods. Render-only scenery: placement is a pure function of the map document and the opening
//! entities, hashed from the map seed, so every client dresses a map the same way and the simulation
//! never sees it.
//!
//! Props share their glTF primitive directly, or a river-worn drift from ecotones. All instances of
//! one variant share a mesh and a material and draw as one batch.
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::ResourceType;
use empire_contracts::map::TerrainType;

use super::{BattlefieldSurface, ELEVATION_STEP, ground_height, is_water, tile_height};
use crate::wind::Sway;

mod deltas;
mod fringe;
mod polish;
mod springs;
mod massif;
mod strata;
pub(super) use strata::weather;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Prop { Reed, Pebbles, Cliff, GoldVein, TallGrass, EdgeShrub, Rock }

impl Prop {
    const ALL: [Prop; 7] = [Prop::Reed, Prop::Pebbles, Prop::Cliff, Prop::GoldVein, Prop::TallGrass, Prop::EdgeShrub, Prop::Rock];

    fn id(self) -> &'static str {
        match self {
            Prop::Reed => "reed_clump",
            Prop::Pebbles => "pebble_shore",
            Prop::Cliff => "layered_cliff_straight",
            Prop::GoldVein => "gold_vein_outcrop",
            Prop::TallGrass => "tall_grass_clump",
            Prop::EdgeShrub => "island_edge_shrub",
            Prop::Rock => "rock",
        }
    }

    /// These carry wind weights in UV1 (0 at the root, 1 at the tip).
    fn sways(self) -> bool {
        matches!(self, Prop::Reed | Prop::TallGrass | Prop::EdgeShrub)
    }

    /// Ground-hugging props whose shadow cannot be read at game distance.
    fn casts_shadow(self) -> bool {
        !matches!(self, Prop::Pebbles | Prop::TallGrass)
    }
}

/// One model variant: its mesh and its material.
type Variant = (Handle<Mesh>, Handle<StandardMaterial>);

struct Place {
    prop: Prop,
    variant: usize,
    at: Vec3,
    yaw: f32,
    scale: Vec3,
}

/// Small deterministic generator (splitmix64), seeded per tile and purpose.
struct Rng(u64);

impl Rng {
    fn new(seed: u64, x: i32, y: i32, salt: u64) -> Self {
        let tile = ((x as u32 as u64) << 32) | y as u32 as u64;
        Rng(seed ^ tile.wrapping_mul(0xD6E8_FEB8_6659_FD93) ^ salt.wrapping_mul(0x9E37_79B9_7F4A_7C15))
    }

    fn float(&mut self) -> f32 {
        self.0 = self.0.wrapping_add(0x9E37_79B9_7F4A_7C15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
        ((z ^ (z >> 31)) >> 40) as f32 / (1u64 << 24) as f32
    }

    fn range(&mut self, low: f32, high: f32) -> f32 {
        low + (high - low) * self.float()
    }

    fn variant(&mut self) -> usize {
        (self.float() * 3.0) as usize % 3
    }
}

/// The yaw that turns a model's +Z toward `dir` (x, z).
fn facing(dir: Vec2) -> f32 {
    dir.x.atan2(dir.y)
}

struct Ground<'a> {
    field: &'a BattlefieldMap,
    w: i32,
    h: i32,
    seed: u64,
    /// Tiles under a building, resource, tree, decoration or bridge.
    taken: Vec<bool>,
    /// Tiles inside a start's town, kept clear for building.
    town: Vec<bool>,
    forest: Vec<bool>,
    out: Vec<Place>,
}

const TOWN_RADIUS: i32 = 8;

impl<'a> Ground<'a> {
    fn new(field: &'a BattlefieldMap) -> Self {
        let map = &field.document;
        let (w, h) = (map.width, map.height);
        let cells = (w * h) as usize;
        let mut ground = Ground {
            field,
            w,
            h,
            seed: map.seed as u64,
            taken: vec![false; cells],
            town: vec![false; cells],
            forest: vec![false; cells],
            out: Vec::new(),
        };
        let mark = |mask: &mut Vec<bool>, x0: i32, y0: i32, x1: i32, y1: i32| {
            for y in y0.max(0)..=y1.min(h - 1) {
                for x in x0.max(0)..=x1.min(w - 1) {
                    mask[(y * w + x) as usize] = true;
                }
            }
        };
        // Trees reserve their own cells, not a construction apron. Applying the building
        // padding to a tree grid would make every single woodland edge inaccessible.
        for &index in &field.forest_entities {
            let p = field.initial_entities[index].position;
            let (x, y) = (p[0].div_euclid(1000), p[1].div_euclid(1000));
            mark(&mut ground.forest, x, y, x, y);
            mark(&mut ground.taken, x, y, x, y);
        }
        for entity in &field.initial_entities {
            let (cx, cy) = (entity.position[0] as f32 / 1000.0, entity.position[1] as f32 / 1000.0);
            if ground.index(cx as i32, cy as i32).is_some_and(|i| ground.forest[i]) {
                continue;
            }
            let [fx, fy] = entity.footprint_tiles.map_or([0.0, 0.0], |[x, y]| [x as f32, y as f32]);
            let (x0, y0) = ((cx - fx / 2.0).floor() as i32 - 1, (cy - fy / 2.0).floor() as i32 - 1);
            let (x1, y1) = ((cx + fx / 2.0).floor() as i32 + 1, (cy + fy / 2.0).floor() as i32 + 1);
            if entity.footprint_tiles.is_some() {
                mark(&mut ground.taken, x0, y0, x1, y1);
            } else {
                mark(&mut ground.taken, cx as i32, cy as i32, cx as i32, cy as i32);
            }
        }
        for d in &field.decorations {
            mark(&mut ground.taken, d.tile_x, d.tile_y, d.tile_x, d.tile_y);
        }
        for b in map.bridges.iter().flatten() {
            let r = b.width_tiles + 2;
            let (x0, x1) = (b.start_tile_x.min(b.end_tile_x), b.start_tile_x.max(b.end_tile_x));
            let (y0, y1) = (b.start_tile_y.min(b.end_tile_y), b.start_tile_y.max(b.end_tile_y));
            mark(&mut ground.taken, x0 - r, y0 - r, x1 + r, y1 + r);
        }
        for s in &map.player_starts {
            let r = TOWN_RADIUS;
            mark(&mut ground.town, s.tile_x - r, s.tile_y - r, s.tile_x + r, s.tile_y + r);
        }
        ground
    }

    fn index(&self, x: i32, y: i32) -> Option<usize> {
        ((0..self.w).contains(&x) && (0..self.h).contains(&y)).then(|| (y * self.w + x) as usize)
    }

    fn terrain(&self, x: i32, y: i32) -> Option<TerrainType> {
        self.index(x, y).map(|i| self.field.document.terrain[i])
    }

    fn water(&self, x: i32, y: i32) -> bool {
        self.terrain(x, y).is_some_and(is_water)
    }

    /// Free land for loose scenery: not water, road, town, or under anything.
    fn open(&self, x: i32, y: i32) -> bool {
        self.index(x, y).is_some_and(|i| {
            let t = self.field.document.terrain[i];
            !is_water(t) && t != TerrainType::Dirt && !self.taken[i] && !self.town[i] && !self.forest[i]
        })
    }

    fn patch(&self, x: i32, y: i32, cell: i32, salt: u64) -> f32 {
        let (gx, gy) = (x.div_euclid(cell), y.div_euclid(cell));
        let fx = (x.rem_euclid(cell) as f32 + 0.5) / cell as f32;
        let fy = (y.rem_euclid(cell) as f32 + 0.5) / cell as f32;
        let s = |t: f32| t * t * (3.0 - 2.0 * t);
        let c = |i: i32, j: i32| Rng::new(self.seed, gx + i, gy + j, salt).float();
        let top = c(0, 0) + (c(1, 0) - c(0, 0)) * s(fx);
        let bottom = c(0, 1) + (c(1, 1) - c(0, 1)) * s(fx);
        top + (bottom - top) * s(fy)
    }

    fn put(&mut self, prop: Prop, variant: usize, x: f32, z: f32, yaw: f32, scale: Vec3) {
        let sink = match prop {
            Prop::Rock => 0.13 * scale.y,
            Prop::Cliff => 0.26 * scale.y,
            Prop::TallGrass | Prop::EdgeShrub | Prop::Reed => 0.022 * scale.y,
            _ => 0.0,
        };
        let at = Vec3::new(x, ground_height(&self.field.document, x, z) - sink, z);
        self.out.push(Place { prop, variant, at, yaw, scale });
    }

    /// Layered rock on the highland's slopes. Every tile that drops to a lower neighbour faces the sum
    /// of its drops.
    /// A true cliff (a drop of two levels or more) that runs on along its face gets a full-height wall. Walkable slopes and lone steep steps get
    /// only low ledges breaking through the ground, so the way up still reads as a way up.
    fn cliffs(&mut self, sculpted: &[bool]) {
        let field = self.field;
        let elevation = &field.document.elevation;
        let (w, h) = (self.w, self.h);
        let at = |x: i32, y: i32| ((0..w).contains(&x) && (0..h).contains(&y)).then(|| (y * w + x) as usize);
        let fall = |x: i32, y: i32| -> (Vec2, i32) {
            let Some(i) = at(x, y) else { return (Vec2::ZERO, 0) };
            let mut sum = Vec2::ZERO;
            let mut most = 0;
            for (dx, dy) in [(0, -1), (1, 0), (0, 1), (-1, 0)] {
                if let Some(n) = at(x + dx, y + dy) {
                    let drop = elevation[i] - elevation[n];
                    if drop > 0 && !is_water(field.document.terrain[n]) {
                        sum += Vec2::new(dx as f32, dy as f32);
                        most = most.max(drop);
                    }
                }
            }
            (sum, most)
        };
        let wall = |x: i32, y: i32| fall(x, y).1 >= 2;
        for y in 0..h {
            for x in 0..w {
                if sculpted[(y * w + x) as usize] {
                    continue;
                }
                let (sum, most) = fall(x, y);
                // A passable contour is pasture, not an exposed fault.
                // Repeated miniature cliff models give away every level.
                if most == 1 && field.document.id.starts_with("skeleton_") {
                    continue;
                }
                let Some(dir) = sum.try_normalize() else { continue };
                let i = (y * w + x) as usize;
                let mut rng = Rng::new(self.seed, x, y, 4);
                let diagonal = sum.x != 0.0 && sum.y != 0.0;
                let side = Vec2::new(dir.y, -dir.x);
                let along = |s: Vec2| wall(x + s.x.round() as i32, y + s.y.round() as i32);
                let run = most >= 2 && (diagonal || along(side) || along(-side));
                let rise = most as f32 * ELEVATION_STEP;
                let low = tile_height(&field.document, i) - rise;
                let centre = Vec2::new(x as f32 + 0.5, y as f32 + 0.5) + dir * 0.5;
                let v = rng.variant();
                if run {
                    // A long diagonal stair is one oblique ridge, not two identical stone
                    // teeth per cell. Only projecting buttresses split into two planes.
                    let crest = self.patch(x, y, 5, 61);
                    let weathering = self.patch(x, y, 3, 87);
                    let split = diagonal && rng.float() < 0.32;
                    let faces = if split { vec![Vec2::new(sum.x, 0.0), Vec2::new(0.0, sum.y)] } else { vec![dir] };
                    let end = !diagonal && !(along(side) && along(-side));
                    for face in faces {
                        let sx = if end {
                            0.9
                        } else if diagonal && !split {
                            rng.range(1.46, 1.83)
                        } else {
                            rng.range(1.04, 1.29)
                        };
                        let cap = if field.document.terrain[i] == TerrainType::Rock {
                            strata::cap(&field.document.template_id, crest, weathering)
                        } else { 1. };
                        let height = (rise + 0.10) * (0.83 + 0.39 * crest + rng.range(-0.11, 0.20)) * cap;
                        let scale = Vec3::new(sx, height / 1.18, 0.87 + 0.69 * weathering);
                        let c = Vec2::new(x as f32 + 0.5, y as f32 + 0.5) + face * rng.range(0.36, 0.58);
                        let at = Vec3::new(c.x, low - 0.13, c.y);
                        let yaw = facing(face) + rng.range(-0.31, 0.31);
                        self.out.push(Place { prop: Prop::Cliff, variant: rng.variant(), at, yaw, scale });
                        // Coarser, rounded capstones interrupt the exposed razor edge. The
                        // high point is a real rock cell; a playable pass stays completely open.
                        if !split && field.document.terrain[i] == TerrainType::Rock && !self.taken[i]
                            && !self.town[i] && rng.float() < 0.18 + weathering * 0.60
                        {
                            let cap = c - face * rng.range(0.47, 0.79);
                            let s = rng.range(0.89, 1.47);
                            self.put(Prop::Rock, 0, cap.x, cap.y, yaw + rng.float(), Vec3::new(s * 1.24, s * 0.84, s));
                            // Broken ribs run back into the *unwalkable* crown. Capping every
                            // cell at the same height made the cut look like a masonry wall.
                            let spur = cap - face * rng.range(0.46, 0.92) + side * rng.range(-0.36, 0.36);
                            if let Some(j) = self.index(spur.x.floor() as i32, spur.y.floor() as i32)
                                && field.document.terrain[j] == TerrainType::Rock && elevation[j] == elevation[i]
                                && !self.taken[j] && !self.town[j]
                            {
                                let bulk = (0.63 + crest * 1.32)
                                    * strata::cap(&field.document.template_id, crest, weathering);
                                let scale = Vec3::new(s * 1.49, bulk * rng.range(0.48, 1.21), s * 1.08);
                                self.put(Prop::Rock, 0, spur.x, spur.y, yaw + rng.range(0.31, 2.69), scale);
                                if weathering > 0.45 {
                                    let bush = spur + face * 0.28 + side * 0.35;
                                    self.put(Prop::EdgeShrub, rng.variant(), bush.x, bush.y, yaw, Vec3::splat(s * 0.77));
                                }
                            }
                        }
                        // Scree gathers at the feet of buttresses, never across a road or pass.
                        let foot = c + face * 0.66;
                        let (tx, ty) = (foot.x.floor() as i32, foot.y.floor() as i32);
                        if self.open(tx, ty) && rng.float() < 0.44 {
                            let size = rng.range(0.52, 0.95);
                            self.put(Prop::Rock, 0, foot.x, foot.y, yaw + rng.float(), Vec3::new(size, size * 0.68, size * 0.8));
                        }
                    }
                } else if !self.taken[i] && !self.town[i] && field.document.terrain[i] != TerrainType::Dirt && rng.float() < 0.3 {
                    // A cropped cliff on a walking slope looked like a
                    // sawn-off plank. Drop a handful of fractured gravel
                    // instead. It already seats on a slope, casts no extra
                    // shadow and recedes when a path is worn through it.
                    let p = centre + dir * rng.range(0.08, 0.23) + side * rng.range(-0.23, 0.23);
                    if self.open(p.x.floor() as i32, p.y.floor() as i32) {
                        let scale = Vec3::new(rng.range(0.59, 1.06), rng.range(1.05, 1.73), rng.range(0.62, 0.9));
                        let yaw = facing(dir) + rng.range(-0.6, 0.6);
                        self.put(Prop::Pebbles, v, p.x, p.y, yaw, scale);
                    }
                }
            }
        }
    }

    /// Three small outcrops around every gold deposit. Kept small and only beside real gold, so scenery
    /// is never mistaken for a deposit.
    fn gold(&mut self) {
        let field = self.field;
        for point in field.resource_points.iter().filter(|p| p.resource == ResourceType::Gold) {
            let p = field.initial_entities[point.entity_index].position;
            let centre = Vec2::new(p[0] as f32, p[1] as f32) / 1000.0;
            let mut rng = Rng::new(self.seed, p[0], p[1], 6);
            let start = rng.range(0.0, std::f32::consts::TAU);
            for k in 0..3 {
                let angle = start + k as f32 * 2.1 + rng.range(-0.4, 0.4);
                let at = centre + Vec2::from_angle(angle) * rng.range(1.3, 2.1);
                let (tx, ty) = (at.x.floor() as i32, at.y.floor() as i32);
                if self.terrain(tx, ty).is_some_and(|t| !is_water(t)) && self.index(tx, ty).is_some_and(|i| !self.taken[i]) {
                    let s = rng.range(0.45, 0.65);
                    let v = rng.variant();
                    self.put(Prop::GoldVein, v, at.x, at.y, rng.range(0.0, std::f32::consts::TAU), Vec3::splat(s));
                }
            }
        }
    }

    /// Tall grass in wind-shaped drifts across open meadow away from the wood line.
    fn grassland(&mut self) {
        for y in 0..self.h {
            for x in 0..self.w {
                if !self.open(x, y) {
                    continue;
                }
                let mut rng = Rng::new(self.seed, x, y, 8);
                if self.woodline(x, y).is_some() {
                    continue;
                }
                let centre = Vec2::new(x as f32 + 0.5, y as f32 + 0.5);
                let drift = self.patch(x, y, 9, 9) * 0.75 + self.patch(x, y, 3, 10) * 0.25;
                if drift < 0.63 || !matches!(self.terrain(x, y), Some(TerrainType::Grass | TerrainType::Meadow)) {
                    continue;
                }
                let count = 1 + usize::from(drift > 0.72);
                for _ in 0..count {
                    let p = centre + Vec2::new(rng.range(-0.42, 0.42), rng.range(-0.42, 0.42));
                    let s = rng.range(1.2, 1.6);
                    let v = rng.variant();
                    self.put(Prop::TallGrass, v, p.x, p.y, rng.range(0.0, std::f32::consts::TAU), Vec3::splat(s));
                }
            }
        }
    }
}

/// `EMPIRE_TERRAIN_PROPS=off` leaves them out (frame-time comparisons).
pub(super) fn spawn(
    commands: &mut Commands, field: &BattlefieldMap, assets: &AssetServer,
    meshes: &mut Assets<Mesh>, standard: &mut Assets<StandardMaterial>,
) {
    if std::env::var("EMPIRE_TERRAIN_PROPS").is_ok_and(|v| v == "off") {
        return;
    }
    let mut ground = Ground::new(field);
    let biome = field.document.template_id.as_str();
    let authored = matches!(
        biome,
        "blackwood_pass"
            | "twin_river_crossings"
            | "longwater_demesne"
            | "golden_basin_highlands"
            | "grass_sea"
            | "six_rivers"
    );
    match biome {
        "golden_basin_highlands" => ground.gold(),
        "grass_sea" => ground.grassland(),
        _ => {}
    }
    // Hand-built scenarios can have a river without a named biome or water-area
    // metadata. Follow the same actual wet cells as the water mesh in that case.
    if !field.water_areas.is_empty() || field.document.terrain.iter().copied().any(super::is_water) {
        ground.shores();
        deltas::spawn(commands, field);
        springs::spawn(commands, field);
    }
    if authored {
        if !field.cliffs.is_empty() {
            let sculpted = massif::spawn(commands, &ground);
            ground.cliffs(&sculpted);
        }
        ground.understory(biome == "blackwood_pass");
    }
    // Only the props this map uses are loaded.
    let used = Prop::ALL.map(|prop| ground.out.iter().filter(|p| p.prop == prop).collect::<Vec<_>>());
    let kit: [Option<[Variant; 3]>; Prop::ALL.len()] = std::array::from_fn(|slot| {
        let prop = Prop::ALL[slot];
        (!used[slot].is_empty()).then(|| {
            if prop == Prop::Pebbles {
                // Opaque waterworn stones, not a feathered plane hovering
                // above a sloping or freshly trodden bank.
                let stone = standard.add(StandardMaterial {
                    perceptual_roughness: 0.86, reflectance: 0.22, ..default()
                });
                return [0, 1, 2].map(|v| (meshes.add(super::ecotones::shingle(v)), stone.clone()));
            }
            ["", "_v2", "_v3"].map(|suffix| {
                // A variant not yet modelled falls back to the base prop instead of drawing nothing.
                let path = Some(format!("models/v2/v2_{}{suffix}.glb", prop.id()))
                    .filter(|path| crate::actors::v2_exists(path))
                    .unwrap_or_else(|| format!("models/v2/v2_{}.glb", prop.id()));
                let mesh: Handle<Mesh> = assets.load(GltfAssetLabel::Primitive { mesh: 0, primitive: 0 }.from_asset(path.clone()));
                // bevy_pbr files a StandardMaterial beside each glTF material, under `<label>/std`.
                let material: Handle<StandardMaterial> =
                    assets.load(format!("{path}#{}/std", GltfAssetLabel::Material { index: 0, is_scale_inverted: false }));
                (mesh, material)
            })
        })
    });
    for place in &ground.out {
        let slot = Prop::ALL.iter().position(|&p| p == place.prop).unwrap_or(0);
        let Some(variants) = &kit[slot] else { continue };
        let (mesh, material) = &variants[place.variant];
        let transform =
            Transform::from_translation(place.at).with_rotation(Quat::from_rotation_y(place.yaw)).with_scale(place.scale);
        if place.prop == Prop::Pebbles {
            let (seat, cover) = super::ecotones::riverbed(&field.document, transform);
            commands.spawn((BattlefieldSurface, Mesh3d(mesh.clone()), MeshMaterial3d(material.clone()),
                seat, cover, NotShadowCaster));
            continue;
        }
        let mut prop = commands.spawn((BattlefieldSurface, Mesh3d(mesh.clone()), MeshMaterial3d(material.clone()), transform));
        if let Some(stone) = strata::bedrock(biome, place) {
            prop.insert(stone);
        }
        if place.prop.sways() {
            prop.insert(Sway);
        }
        if !place.prop.casts_shadow() {
            prop.insert(NotShadowCaster);
        }
    }
    // Count per prop, with the middle one's position as a look-dev camera target.
    let summary: Vec<String> = used
        .iter()
        .filter_map(|places| {
            let middle = places.get(places.len() / 2)?;
            Some(format!("{} {} @{:.0},{:.0}", middle.prop.id(), places.len(), middle.at.x, middle.at.z))
        })
        .collect();
    info!(target: "empire_client::render::battlefield", "battlefield: terrain props {}", summary.join(", "));
}
