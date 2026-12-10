//! A settlement is painted by the buildings actually standing in the viewer's world.
//! No access to enemy placements: remembered buildings retain their last yard until re-scouted.
//! One small RGBA texture per map. It changes on construction/removal, not on movement or camera pans.
use bevy::asset::RenderAssetUsages;
use bevy::image::{ImageFilterMode, ImageSampler, ImageSamplerDescriptor};
use bevy::prelude::*;
use bevy::render::render_resource::{Extent3d, TextureDimension, TextureFormat};
use empire_client_core::BattlefieldMap;
use empire_contracts::map::MapDocument;

use super::{TerrainKit, TerrainMaterial, is_water};
use crate::feedback::Construction;
use crate::look::{CurrentPreset, Preset};
use crate::placeholder;

mod verges;

const DENSITY: u32 = 6;
const REACH: f32 = 10.5;

#[derive(Component, Clone)]
pub(crate) struct Plot {
    id: u32,
    owner: i32,
    role: String,
    half: Vec2,
}

impl Plot {
    pub fn new(role: &str, owner: i32, id: u32, radius: f32) -> Self {
        let half = placeholder::definition(role).map_or(Vec2::splat(radius), |d| Vec2::from(d.tiles) * 0.5);
        Self { id, owner, role: role.to_owned(), half }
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

    fn distance(self, p: Vec2) -> f32 {
        let d = (p - self.centre).abs() - self.half;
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
        let civic = lot.plot.civic();
        let apron = if civic { 1.83 } else { 1.16 };
        let entrance = lot.door() + lot.front * (if civic { 0.63 } else { 0.22 });
        self.brush(lot.centre - lot.half, lot.centre + lot.half, apron + 1.6, |p| {
            let d = lot.distance(p);
            let threshold = p.distance(entrance) * if civic { 0.77 } else { 0.90 };
            let walk = (1.0 - threshold / (apron + 0.55)).clamp(0.0, 1.0);
            let skirt = (1.0 - d.max(0.0) / apron).max(0.0);
            let earth = (skirt * 0.81).max(walk * 1.48);
            let stone = if civic { (skirt * 0.68).max(walk * 1.30) } else { 0.0 };
            Vec4::new(earth, stone, (1.0 - d.max(0.0) / 0.48).max(0.0), 0.0)
        });
    }

    fn lane(&mut self, a: Vec2, b: Vec2, civic: bool) {
        let delta = b - a;
        let len = delta.length();
        if len < 0.4 {
            return;
        }
        let normal = delta.perp() / len;
        let bend = curvature(a, b);
        let width = if civic { 0.94 } else { 0.68 };
        self.brush(a, b, width + 0.97, |p| {
            let t = ((p - a).dot(delta) / (len * len)).clamp(0.0, 1.0);
            let d = p.distance(a + t * delta + normal * (bend * 4.0 * t * (1.0 - t)));
            let track = (1.42 - d / width).clamp(0.0, 1.0);
            let stone = if civic { (1.47 - d * 1.60).clamp(0.0, 1.0) } else { 0.0 };
            let rut = (1.0 - (d - 0.23).abs() * 7.0).max(0.0);
            Vec4::new(track, stone, 0.0, rut * (1.0 - stone))
        });
    }
}

fn curvature(a: Vec2, b: Vec2) -> f32 {
    (a.x * 1.37 + b.y * 2.3).sin() * (a.distance(b) * 0.065).min(0.55)
}

/// Local frontages make narrow lanes. Each open side of the town square can also
/// carry a wider approach to a district beyond the nearest row of houses.
fn approaches(paint: &mut Paint, lots: &[Lot], i: usize) {
    let hall = lots[i];
    for dir in [Vec2::X, Vec2::Y, Vec2::NEG_X, Vec2::NEG_Y] {
        let a = hall.centre + dir * (dir.abs().dot(hall.half) + 0.26);
        let mut options = Vec::new();
        for (j, &other) in lots.iter().enumerate() {
            if j == i || hall.plot.owner != other.plot.owner || !other.connects() {
                continue;
            }
            let gate = other.centre - dir * dir.abs().dot(other.half);
            let b = if other.door().distance(gate) < 2.1 { other.door() } else { gate };
            let run = (b - a).dot(dir);
            let drift = (b - a).perp_dot(dir).abs();
            if !(2.0..=REACH).contains(&run) || drift > run * 0.86 {
                continue;
            }
            let score = drift * 0.75 + (run - 5.3).abs() - if other.plot.civic() { 1.3 } else { 0.0 };
            options.push((score, j, b));
        }
        options.sort_by(|a, b| a.0.total_cmp(&b.0));
        if let Some((_, _, b)) = options.into_iter().find(|&(_, j, b)| clear(paint.map, lots, i, j, a, b)) {
            paint.lane(a, b, true);
        }
    }
}

fn streets(paint: &mut Paint, lots: &[Lot]) {
    for (i, &lot) in lots.iter().enumerate() {
        paint.yard(lot);
        if !lot.connects() {
            continue;
        }
        if lot.plot.role == "town_center" {
            approaches(paint, lots, i);
        }
        let a = lot.door();
        let mut neighbours = Vec::new();
        for (j, &other) in lots.iter().enumerate() {
            if i == j || lot.plot.owner != other.plot.owner || !other.connects() {
                continue;
            }
            let to_lot = a - other.centre;
            let gate = other.centre + to_lot / (to_lot.abs() / other.half).max_element().max(1.0);
            let door = other.door();
            let b = if a.distance(door) < a.distance(gate) + 1.65 { door } else { gate };
            let length = a.distance(b);
            if !(0.65..=REACH).contains(&length) {
                continue;
            }
            // A short link to the next plinth is already covered by the two yards.
            let score = (length - 3.35).abs() + 0.26 * length - if other.plot.civic() { 1.6 } else { 0.0 };
            neighbours.push((score, j, b));
        }
        neighbours.sort_by(|a, b| a.0.total_cmp(&b.0));
        let mut first: Option<Vec2> = None;
        for (_, j, b) in neighbours.into_iter().take(6) {
            let direction = (b - a).normalize();
            if first.is_some_and(|d| d.dot(direction) > 0.12) {
                continue;
            }
            if !clear(paint.map, lots, i, j, a, b) {
                continue;
            }
            paint.lane(a, b, lot.plot.civic() && lots[j].plot.civic());
            if first.is_some() || (!lot.plot.civic() && a.distance(b) > 2.85) {
                break;
            }
            first = Some(direction);
        }
    }
}

fn clear(map: &MapDocument, lots: &[Lot], i: usize, j: usize, a: Vec2, b: Vec2) -> bool {
    let steps = (a.distance(b) * 2.5).ceil() as usize;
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
    !lots.iter().enumerate().any(|(k, other)| {
        if k == i || k == j {
            return false;
        }
        let t = ((other.centre - a).dot(b - a) / a.distance_squared(b)).clamp(0.0, 1.0);
        other.distance(point(t)) < -0.08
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
    scenery.update(&mut commands, &assets, &paint, &lots, preset.0 == Preset::WinterNight);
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
        assert_eq!(super::super::water_colour(&map, 7, 6), [0.5, 0.5, 0.0, 1.0]);
        assert_eq!(super::super::water_colour(&map, 0, 0), [0.0, 1.0, 0.0, 1.0]);
    }
}
