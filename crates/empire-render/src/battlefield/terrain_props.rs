//! Launch-map terrain props (TASK-258): reeds and pebble shores along water, layered cliff faces along
//! elevation steps, gold-vein outcrops around gold, and tall-grass drifts with shrubs ringing the
//! woods. Render-only scenery: placement is a pure function of the map document and the opening
//! entities, hashed from the map seed, so every client dresses a map the same way and the simulation
//! never sees it.
//!
//! Each prop spawns as its glTF primitive and material directly (not as a scene), so all instances of
//! one variant share a mesh and a material and draw as one batch.
use bevy::light::NotShadowCaster;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::ResourceType;
use empire_contracts::map::TerrainType;

use super::{BattlefieldSurface, ELEVATION_STEP, ground_height, is_water, tile_height};
use crate::wind::Sway;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Prop { Reed, Pebbles, Cliff, GoldVein, TallGrass, EdgeShrub }

impl Prop {
    const ALL: [Prop; 6] = [Prop::Reed, Prop::Pebbles, Prop::Cliff, Prop::GoldVein, Prop::TallGrass, Prop::EdgeShrub];

    fn id(self) -> &'static str {
        match self {
            Prop::Reed => "reed_clump",
            Prop::Pebbles => "pebble_shore",
            Prop::Cliff => "layered_cliff_straight",
            Prop::GoldVein => "gold_vein_outcrop",
            Prop::TallGrass => "tall_grass_clump",
            Prop::EdgeShrub => "island_edge_shrub",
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
        for entity in &field.initial_entities {
            let (cx, cy) = (entity.position[0] as f32 / 1000.0, entity.position[1] as f32 / 1000.0);
            let [fx, fy] = entity.footprint_tiles.map_or([0.0, 0.0], |[x, y]| [x as f32, y as f32]);
            let (x0, y0) = ((cx - fx / 2.0).floor() as i32 - 1, (cy - fy / 2.0).floor() as i32 - 1);
            let (x1, y1) = ((cx + fx / 2.0).floor() as i32 + 1, (cy + fy / 2.0).floor() as i32 + 1);
            if entity.footprint_tiles.is_some() {
                mark(&mut ground.taken, x0, y0, x1, y1);
            } else {
                mark(&mut ground.taken, cx as i32, cy as i32, cx as i32, cy as i32);
            }
        }
        for &index in &field.forest_entities {
            let p = field.initial_entities[index].position;
            let (x, y) = (p[0].div_euclid(1000), p[1].div_euclid(1000));
            mark(&mut ground.forest, x, y, x, y);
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
        let at = Vec3::new(x, ground_height(&self.field.document, x, z), z);
        self.out.push(Place { prop, variant, at, yaw, scale });
    }

    /// Reeds in clumps where the bank meets the water, with pebble shelves between them.
    fn shores(&mut self) {
        for y in 0..self.h {
            for x in 0..self.w {
                if !self.open(x, y) {
                    continue;
                }
                let toward: Vec2 = [(0, -1), (1, 0), (0, 1), (-1, 0)]
                    .into_iter()
                    .filter(|&(dx, dy)| self.water(x + dx, y + dy))
                    .map(|(dx, dy)| Vec2::new(dx as f32, dy as f32))
                    .sum();
                let Some(dir) = toward.try_normalize() else { continue };
                let along = dir.perp();
                let centre = Vec2::new(x as f32 + 0.5, y as f32 + 0.5);
                let mut rng = Rng::new(self.seed, x, y, 1);
                let reeds = self.patch(x, y, 6, 2);
                if reeds > 0.36 && rng.float() < 0.9 {
                    let count = 2 + usize::from(reeds > 0.55) + usize::from(rng.float() < 0.5);
                    for _ in 0..count {
                        let p = centre + dir * rng.range(0.25, 0.75) + along * rng.range(-0.5, 0.5);
                        let s = rng.range(0.7, 1.0);
                        let v = rng.variant();
                        self.put(Prop::Reed, v, p.x, p.y, rng.range(0.0, std::f32::consts::TAU), Vec3::splat(s));
                    }
                } else if self.patch(x, y, 5, 3) > 0.45 && rng.float() < 0.45 {
                    // On the bank itself: further out it drowns under the water sheet.
                    let p = centre + dir * 0.05 + along * rng.range(-0.2, 0.2);
                    let s = rng.range(0.8, 1.1);
                    let v = rng.variant();
                    self.put(Prop::Pebbles, v, p.x, p.y, facing(dir), Vec3::new(s, 1.0, s));
                }
            }
        }
    }

    /// Layered rock on the highland's slopes. Every tile that drops to a lower neighbour faces the sum
    /// of its drops.
    /// A true cliff (a drop of two levels or more) that runs on along its face gets a full-height wall. Walkable slopes and lone steep steps get
    /// only low ledges breaking through the ground, so the way up still reads as a way up.
    fn cliffs(&mut self) {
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
                let (sum, most) = fall(x, y);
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
                    // The kit reads as flat planks when a face looks straight at the game camera (a 45°
                    // face, and the kit's end model), so corners take one axis face per drop and runs end
                    // on a narrower straight face.
                    let faces = if diagonal { vec![Vec2::new(sum.x, 0.0), Vec2::new(0.0, sum.y)] } else { vec![dir] };
                    let end = !diagonal && !(along(side) && along(-side));
                    for face in faces {
                        let sx = if end { 0.9 } else { rng.range(1.04, 1.12) };
                        let scale = Vec3::new(sx, (rise + 0.04) / 1.18, rng.range(1.1, 1.2));
                        let c = Vec2::new(x as f32 + 0.5, y as f32 + 0.5) + face * 0.5;
                        let at = Vec3::new(c.x, low - 0.08, c.y);
                        self.out.push(Place { prop: Prop::Cliff, variant: rng.variant(), at, yaw: facing(face), scale });
                    }
                } else if !self.taken[i] && !self.town[i] && field.document.terrain[i] != TerrainType::Dirt && rng.float() < 0.3 {
                    // A ledge: a short slab of the same strata out on the slope face, its back in the hill.
                    let p = centre + dir * rng.range(0.1, 0.4) + side * rng.range(-0.25, 0.25);
                    let scale = Vec3::new(rng.range(0.6, 0.95), rng.range(0.18, 0.3), rng.range(0.5, 0.7));
                    let base = ground_height(&field.document, p.x, p.y) - 0.14;
                    let yaw = facing(dir) + rng.range(-0.6, 0.6);
                    self.out.push(Place { prop: Prop::Cliff, variant: v, at: Vec3::new(p.x, base, p.y), yaw, scale });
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

    /// Tall grass in wind-shaped drifts across open meadow, and shrubs ringing every wood.
    fn grassland(&mut self) {
        for y in 0..self.h {
            for x in 0..self.w {
                if !self.open(x, y) {
                    continue;
                }
                let mut rng = Rng::new(self.seed, x, y, 8);
                let woods: Vec2 = (-1..=1)
                    .flat_map(|dy| (-1..=1).map(move |dx| (dx, dy)))
                    .filter(|&(dx, dy)| self.index(x + dx, y + dy).is_some_and(|i| self.forest[i]))
                    .map(|(dx, dy)| Vec2::new(dx as f32, dy as f32))
                    .sum();
                let centre = Vec2::new(x as f32 + 0.5, y as f32 + 0.5);
                if woods != Vec2::ZERO {
                    if rng.float() < 0.45 {
                        let p = centre + woods.normalize() * rng.range(0.1, 0.35) + Vec2::new(rng.range(-0.2, 0.2), rng.range(-0.2, 0.2));
                        let s = rng.range(0.9, 1.25);
                        let v = rng.variant();
                        self.put(Prop::EdgeShrub, v, p.x, p.y, rng.range(0.0, std::f32::consts::TAU), Vec3::splat(s));
                    }
                    continue;
                }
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
pub(super) fn spawn(commands: &mut Commands, field: &BattlefieldMap, assets: &AssetServer) {
    if std::env::var("EMPIRE_TERRAIN_PROPS").is_ok_and(|v| v == "off") {
        return;
    }
    let mut ground = Ground::new(field);
    match field.document.template_id.as_str() {
        "twin_river_crossings" => ground.shores(),
        "golden_basin_highlands" => {
            ground.cliffs();
            ground.gold();
        }
        "grass_sea" => {
            ground.shores();
            ground.grassland();
        }
        _ => return,
    }
    // Only the props this map uses are loaded.
    let used = Prop::ALL.map(|prop| ground.out.iter().filter(|p| p.prop == prop).collect::<Vec<_>>());
    let kit: [Option<[Variant; 3]>; Prop::ALL.len()] = std::array::from_fn(|slot| {
        let prop = Prop::ALL[slot];
        (!used[slot].is_empty()).then(|| {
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
        let mut prop = commands.spawn((BattlefieldSurface, Mesh3d(mesh.clone()), MeshMaterial3d(material.clone()), transform));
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
