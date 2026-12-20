//! A settlement is painted by the buildings actually standing in the viewer's world.
//! No access to enemy placements: remembered buildings retain their last yard until re-scouted.
//! One small RGBA texture per map. It changes on construction/removal, not on movement or camera pans.
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};
use empire_client_core::BattlefieldMap;
use empire_contracts::map::MapDocument;
use std::collections::BTreeSet;

use super::{TerrainKit, TerrainMaterial, is_water};
use crate::feedback::Construction;
use crate::look::{CurrentPreset, Preset};
use crate::placeholder;

mod paving;
mod doorstep;
mod verges;
use paving::Paving;

const DENSITY: u32 = 6;
const REACH: f32 = 10.5;

#[derive(Component, Clone)]
pub(crate) struct Plot {
    id: u32,
    owner: i32,
    role: String,
    pub(crate) half: Vec2,
    pub(crate) passage: bool,
    paving: Paving,
}

impl Plot {
    pub fn new(role: &str, owner: i32, id: u32, radius: f32) -> Self {
        let half = placeholder::definition(role).map_or(Vec2::splat(radius), |d| Vec2::from(d.tiles) * 0.5);
        Self { id, owner, role: role.to_owned(), half, passage: false, paving: Paving::Common }
    }

    pub(crate) fn role(&self) -> &str {
        &self.role
    }

    pub(crate) fn court(&self) -> bool {
        self.passage
            || (self.half.x != self.half.y
                && matches!(self.role.as_str(), "barracks" | "palisade_gate" | "stone_gate"))
    }

    pub(crate) fn through(&self) -> bool {
        self.passage
    }

    pub(crate) fn field(&self) -> bool {
        self.role == "farm"
    }

    fn civic(&self) -> bool {
        matches!(self.role.as_str(), "town_center" | "market" | "guild_hall" | "castle" | "university" | "wonder")
            || self.role.starts_with("landmark_")
    }
}

#[derive(Clone, Copy)]
struct Lot<'a> {
    plot: &'a Plot,
    root: Entity,
    complete: bool,
    centre: Vec2,
    front: Vec2,
    half: Vec2,
}

impl<'a> Lot<'a> {
    fn new(root: Entity, plot: &'a Plot, at: &Transform, complete: bool) -> Self {
        let front = (at.rotation * Vec3::Z).xz();
        let half = front.abs() * plot.half.y + front.perp().abs() * plot.half.x;
        Self { plot, root, complete, centre: at.translation.xz(), front, half }
    }

    fn door(self) -> Vec2 {
        self.centre + self.front * (self.plot.half.y + 0.26)
    }

    fn local(self, p: Vec2) -> Vec2 {
        Vec2::new(self.front.perp_dot(p - self.centre), self.front.dot(p - self.centre))
    }

    // Meet a side alley at the near wall rather than painting through the building
    // from a door on the opposite side. Use the actual rotated footprint.
    fn entry(self, from: Vec2) -> Vec2 {
        let d = self.local(from);
        let edge = d / (d.abs() / (self.plot.half + 0.12)).max_element().max(1.0);
        let gate = self.centre + self.front.perp() * edge.x + self.front * edge.y;
        if d.y > self.plot.half.y && self.door().distance(from) < gate.distance(from) + 1.45 {
            self.door()
        } else {
            gate
        }
    }

    fn distance(self, p: Vec2) -> f32 {
        let d = self.local(p).abs() - self.plot.half;
        d.max(Vec2::ZERO).length() + d.max_element().min(0.0)
    }

    fn connects(self) -> bool {
        self.half.max_element() >= 0.94 && !self.plot.role.ends_with("_wall")
    }
}

pub(super) fn blank(map: &MapDocument) -> Image {
    let mut image = Image::new_fill(
        Extent3d { width: map.width as u32 * DENSITY, height: map.height as u32 * DENSITY, depth_or_array_layers: 1 },
        TextureDimension::D2,
        &[0; 4],
        TextureFormat::Rgba8Unorm,
        RenderAssetUsages::MAIN_WORLD | RenderAssetUsages::RENDER_WORLD,
    );
    image.sampler = ImageSampler::Descriptor(ImageSamplerDescriptor {
        min_filter: ImageFilterMode::Linear,
        mag_filter: ImageFilterMode::Linear,
        ..default()
    });
    image
}

struct Paint<'a> {
    pixels: &'a mut [u8],
    map: &'a MapDocument,
}

impl Paint<'_> {
    fn texel(&self, p: Vec2) -> &[u8] {
        let c = (p * DENSITY as f32).as_uvec2();
        let i = ((c.y * DENSITY * self.map.width as u32 + c.x) * 4) as usize;
        &self.pixels[i..i + 4]
    }

    /// R: packed earth, G: dressed stone, B: dark contact skirt, A: wheel ruts.
    fn brush(&mut self, a: Vec2, b: Vec2, radius: f32, paint: impl Fn(Vec2) -> Vec4) {
        let scale = DENSITY as f32;
        let lo = ((a.min(b) - radius).max(Vec2::ZERO) * scale).as_uvec2();
        let size = Vec2::new(self.map.width as f32, self.map.height as f32);
        let hi = ((a.max(b) + radius).min(size) * scale).ceil().as_uvec2();
        let w = self.map.width as u32;
        for z in lo.y..hi.y {
            for x in lo.x..hi.x {
                let tile = ((z / DENSITY) * w + x / DENSITY) as usize;
                if is_water(self.map.terrain[tile]) {
                    continue;
                }
                let p = (Vec2::new(x as f32, z as f32) + 0.5) / scale;
                let offset = ((z * w * DENSITY + x) * 4) as usize;
                for (dst, src) in self.pixels[offset..offset + 4].iter_mut().zip(paint(p).to_array()) {
                    *dst = (*dst).max((src * 255.0).round() as u8);
                }
            }
        }
    }

    fn yard(&mut self, lot: Lot) {
        let civic = lot.complete && lot.plot.civic();
        let wall = lot.plot.role.ends_with("_wall");
        let field = lot.plot.field();
        let apron = if civic { 2.35 } else if wall || field { 0.74 } else { 1.38 };
        let landing = doorstep::Landing::survey(self.map, lot);
        let half = lot.plot.half;
        self.brush(lot.centre - lot.half, lot.centre + lot.half, apron + 0.85, |p| {
            // Work is concentrated at the front. Behind a shed turf grows right up
            // to the foundation. Incomplete buildings have dirt, never a laid court.
            let q = lot.local(p);
            // The wheel track leaves both ends of the building. Keep the
            // deep contact shadow at the two shop walls, not across the road.
            if lot.plot.through() && q.x.abs() <= half.x-1. && q.y.abs() < half.y+1.72 {
                let t = (half.y+1.72-q.y.abs()).clamp(0.,1.);
                let edge = (q.x.abs()-(half.x-1.42)).max(0.)/0.42;
                let wheel = (1.-(q.x.abs()-0.54).abs()*4.15).max(0.);
                return Vec4::new(t*(0.74+0.23*wheel), if lot.complete { t*(0.94-0.28*wheel) } else { 0. }, t*edge*edge,0.);
            }
            let front = (0.5 + q.y / (2.0 * half.y)).clamp(0.0, 1.0);
            let d = lot.distance(p);
            let band = if wall || field { 0.46 } else { 0.51 + 0.56 * front };
            let skirt = (1.0 - d.max(0.0) / band).max(0.0);
            let offset = Vec2::new(q.x * 0.86, q.y - half.y - apron * 0.23);
            let walk = if wall { 0.0 } else { (1.0 - offset.length() / apron).max(0.0) };
            let earth = (skirt * (0.46 + 0.27 * front)).max(walk * 1.56);
            let stone = if civic { (skirt * front * 0.64).max(walk * 1.45) } else { 0.0 };
            let contact = (1.0 - (d + 0.08).max(0.0) / 0.56).max(0.0);
            if let Some(landing) = landing {
                return landing.ink(p, q.y - half.y, skirt, contact);
            }
            Vec4::new(earth, stone, contact * contact, 0.0)
        });
    }

    fn lane(&mut self, a: Vec2, b: Vec2, civic: bool, paving: Paving) {
        let delta = b - a;
        let len = delta.length();
        if len < 0.4 {
            return;
        }
        let normal = delta.perp() / len;
        let bend = curvature(a, b);
        let (width, stone_amount, wheels) = paving.section(civic);
        let stone_falloff = 1.65 / width;
        self.brush(a, b, width + 0.97, |p| {
            let t = ((p - a).dot(delta) / (len * len)).clamp(0.0, 1.0);
            let arc = 4.0 * t * (1.0 - t);
            let d = p.distance(a + t * delta + normal * (bend * arc));
            // Pinch between doorways, open out at intersections. Cart grooves fade
            // before the turn so crossing paths don't stamp circles at their ends.
            let track = (1.33 - d / (width * (1.08 - 0.16 * arc))).clamp(0.0, 1.0);
            let stone = stone_amount * (1.55 - d * stone_falloff).clamp(0.0, 1.0);
            let rut = wheels * (1.0 - (d - 0.225).abs() * 6.5).max(0.0);
            Vec4::new(track, stone, 0.0, rut * (1.0 - stone) * (arc * len * 0.34).min(1.0))
        });
    }
}

fn curvature(a: Vec2, b: Vec2) -> f32 {
    (a.x * 1.37 + b.y * 2.3).sin() * (a.distance(b) * 0.065).min(0.55)
}

fn edge(i: usize, j: usize) -> (usize, usize) {
    (i.min(j), i.max(j))
}

/// Set the main approaches first. A return route between the same two buildings
/// bends the other way; painting both would fill in the bend and obliterate the ruts.
fn approaches(paint: &mut Paint, lots: &[Lot], i: usize, laid: &mut BTreeSet<(usize, usize)>) {
    let hall = lots[i];
    for dir in [Vec2::X, Vec2::Y, Vec2::NEG_X, Vec2::NEG_Y] {
        let a = hall.centre + dir * (dir.abs().dot(hall.half) + 0.26);
        let mut options = Vec::new();
        for (j, &other) in lots.iter().enumerate() {
            if j == i || hall.plot.owner != other.plot.owner || !other.connects() || !other.complete {
                continue;
            }
            let b = other.entry(a);
            let run = (b - a).dot(dir);
            let drift = (b - a).perp_dot(dir).abs();
            if !(2.0..=REACH).contains(&run) || drift > run * 0.86 {
                continue;
            }
            let score = drift * 0.75 + (run - 5.3).abs() - if other.plot.civic() { 1.3 } else { 0.0 };
            options.push((score, j, b));
        }
        options.sort_by(|a, b| a.0.total_cmp(&b.0));
        if let Some((_, j, b)) = options.into_iter().find(|&(_, j, b)| {
            !laid.contains(&edge(i, j)) && clear(paint.map, lots, i, j, a, b)
        }) {
            laid.insert(edge(i, j));
            paint.lane(a, b, true, hall.plot.paving);
        }
    }
}

fn streets(paint: &mut Paint, lots: &[Lot]) {
    let mut laid = BTreeSet::new();
    for (i, &lot) in lots.iter().enumerate() {
        paint.yard(lot);
        if lot.complete && lot.plot.role == "town_center" {
            approaches(paint, lots, i, &mut laid);
        }
    }
    for (i, &lot) in lots.iter().enumerate() {
        if !lot.connects() {
            continue;
        }
        let mut neighbours = Vec::new();
        for (j, &other) in lots.iter().enumerate() {
            if i == j || lot.plot.owner != other.plot.owner || !other.connects() || !other.complete {
                continue;
            }
            let reach = REACH + lot.half.max_element() + other.half.max_element() + 0.52;
            if (lot.centre - other.centre).abs().max_element() > reach {
                continue;
            }
            let a = lot.entry(other.centre);
            let b = other.entry(a);
            let length = a.distance(b);
            if !(0.65..=REACH).contains(&length) {
                continue;
            }
            // A short link to the next plinth is already covered by the two yards.
            let score = (length - 3.35).abs() + 0.26 * length + a.distance(lot.door()) * 0.52
                - if other.plot.civic() { 1.6 } else { 0.0 };
            neighbours.push((score, j, a, b));
        }
        neighbours.sort_by(|a, b| a.0.total_cmp(&b.0));
        let mut first: Option<Vec2> = None;
        for (_, j, a, b) in neighbours.into_iter().take(6) {
            let direction = (b - a).normalize();
            if first.is_some_and(|d| d.dot(direction) > 0.12) {
                continue;
            }
            if !laid.contains(&edge(i, j)) {
                if !clear(paint.map, lots, i, j, a, b) {
                    continue;
                }
                laid.insert(edge(i, j));
                let civic = lot.complete && lot.plot.civic() && lots[j].plot.civic();
                paint.lane(a, b, civic, lot.plot.paving);
            }
            if first.is_some() || !lot.complete || (!lot.plot.civic() && a.distance(b) > 2.85) {
                break;
            }
            first = Some(direction);
        }
    }
}

fn clear(map: &MapDocument, lots: &[Lot], i: usize, j: usize, a: Vec2, b: Vec2) -> bool {
    let steps = (a.distance(b) * 4.0).ceil() as usize;
    let bend = (b - a).normalize().perp() * curvature(a, b);
    let point = |t: f32| a.lerp(b, t) + bend * (4.0 * t * (1.0 - t));
    let mut last = None;
    for n in 0..=steps {
        let p = point(n as f32 / steps as f32);
        if p.min_element() < 0.0 || p.x >= map.width as f32 || p.y >= map.height as f32 {
            return false;
        }
        let tile = p.y as usize * map.width as usize + p.x as usize;
        let level = map.elevation[tile];
        if is_water(map.terrain[tile]) || last.is_some_and(|y: i32| level.abs_diff(y) > 1) {
            return false;
        }
        last = Some(level);
    }
    let lo = a.min(b) - bend.abs() - 0.30;
    let hi = a.max(b) + bend.abs() + 0.30;
    !lots.iter().enumerate().any(|(k, other)| {
        // Probe the actual arc, not just the projection of a building's centre:
        // that missed corners, especially when a wall was near the end of a bend.
        let in_range = (other.centre + other.half).cmpge(lo).all() && (other.centre - other.half).cmple(hi).all();
        let margin = if i == k || j == k { 0.0 } else { 0.30 };
        in_range && (0..=steps).any(|n| other.distance(point(n as f32 / steps as f32)) < margin)
    })
}

type NewPlotOrSite = Or<(Added<Plot>, Added<Construction>)>;

#[allow(clippy::too_many_arguments)] // change tracking, terrain assets and the filtered actor query are independent ECS stores
pub(super) fn refresh(
    mut commands: Commands,
    field: Option<Res<BattlefieldMap>>,
    kit: Option<Res<TerrainKit>>,
    materials: Res<Assets<TerrainMaterial>>,
    mut images: ResMut<Assets<Image>>,
    plots: Query<(Entity, &Plot, &Transform, Has<Construction>)>,
    added: Query<(), NewPlotOrSite>,
    mut finished: RemovedComponents<Construction>,
    preset: Res<CurrentPreset>,
    mut removed: RemovedComponents<Plot>,
    assets: Res<AssetServer>,
    mut scenery: Local<verges::Scenery>,
) {
    let changed = removed.read().count() + finished.read().count() > 0 || !added.is_empty();
    let (Some(field), Some(kit)) = (field, kit) else { return };
    if !field.is_changed() && !changed {
        return;
    }
    let Some(material) = materials.get(&kit.material) else { return };
    let Some(mut image) = images.get_mut(&material.extension.streets) else { return };
    let mut lots: Vec<_> = plots.iter().map(|(root, p, t, building)| Lot::new(root, p, t, !building)).collect();
    lots.sort_unstable_by_key(|l| l.plot.id);
    let mut paint =
        Paint { pixels: image.data.as_mut().expect("settlement mask keeps its CPU copy"), map: &field.document };
    paint.pixels.fill(0);
    streets(&mut paint, &lots);
    scenery.update(&mut commands, &assets, &mut paint, &lots, preset.0 == Preset::WinterNight);
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_contracts::map::TerrainType;

    fn valley() -> MapDocument {
        MapDocument {
            format_version: 1,
            id: "test".into(),
            name: String::new(),
            template_id: String::new(),
            seed: 0,
            width: 16,
            height: 12,
            elevation: vec![0; 192],
            terrain: vec![TerrainType::Grass; 192],
            player_starts: vec![],
            placements: vec![],
            bridges: None,
            territory: None,
            triggers: vec![],
        }
    }

    #[test]
    fn no_paved_square_until_the_market_opens() {
        let map = valley();
        let market = Plot::new("market", 0, 10, 1.5);
        let mut mask = blank(&map);
        let pixels = mask.data.as_mut().unwrap();
        let mut paint = Paint { pixels, map: &map };
        let mut lot = Lot::new(Entity::PLACEHOLDER, &market, &Transform::from_xyz(8.0, 0.0, 6.0), false);
        paint.yard(lot);
        assert!(paint.pixels.chunks_exact(4).all(|p| p[1] == 0));
        lot.complete = true;
        paint.yard(lot);
        assert!(paint.texel(Vec2::new(8.0, 8.0))[1] > 180);
        assert_eq!(paint.texel(Vec2::new(8.0, 4.0))[1], 0);
    }

    #[test]
    fn a_back_alley_goes_to_the_near_edge_not_through_the_house() {
        let map = valley();
        let house = Plot::new("house", 0, 10, 1.0);
        let mill = Plot::new("mill", 0, 19, 1.0);
        let wall = Plot::new("stone_wall", 0, 20, 0.5);
        let a = Lot::new(Entity::PLACEHOLDER, &house, &Transform::from_xyz(6.0, 0.0, 9.0), true);
        let b = Lot::new(Entity::PLACEHOLDER, &mill, &Transform::from_xyz(6.0, 0.0, 2.0), true);
        let block = Lot::new(Entity::PLACEHOLDER, &wall, &Transform::from_xyz(6.0, 0.0, 5.5), true);
        let near = a.entry(b.centre);
        assert!(!clear(&map, &[a, b], 0, 1, a.door(), b.door()));
        assert!(clear(&map, &[a, b], 0, 1, near, b.door()));
        assert!(!clear(&map, &[a, b, block], 0, 1, near, b.door()));
    }

    #[test]
    fn lane_requires_friendly_plots_and_an_open_crossing() {
        let mut map = valley();
        let crossing = |map: &MapDocument, owner: i32| {
            let home = Plot::new("town_center", 0, 10, 2.0);
            let mill = Plot::new("mill", owner, 19, 1.5);
            let lots = [
                Lot::new(Entity::PLACEHOLDER, &home, &Transform::from_xyz(3.0, 0.0, 5.0), true),
                Lot::new(Entity::PLACEHOLDER, &mill, &Transform::from_xyz(13.0, 0.0, 5.0), true),
            ];
            let mut mask = blank(map);
            let pixels = mask.data.as_mut().unwrap();
            streets(&mut Paint { pixels, map }, &lots);
            let x = 8 * DENSITY as usize;
            pixels.chunks_exact(16 * DENSITY as usize * 4).any(|r| r[x * 4] > 128)
        };
        assert!(crossing(&map, 0));
        assert!(!crossing(&map, 1));
        for row in map.elevation.chunks_mut(16) {
            row[7] = 2;
        }
        assert!(!crossing(&map, 0));
        map.elevation.fill(0);
        for row in map.terrain.chunks_mut(16) {
            row[7] = TerrainType::DeepWater;
        }
        assert!(!crossing(&map, 0));
    }
}
