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
use crate::houses::HouseLook;
use crate::look::{CurrentPreset, Preset};
use crate::placeholder;
use crate::wards::Portal;

mod stamps;
mod banks;
pub(super) use banks::fringe::fringe;
#[cfg(test)]
mod density;
#[cfg(test)]
mod growth;
mod lofts;
mod landing;
mod courts;
mod landscape;
mod verges;
mod ward;
mod paving;
mod doorstep;
mod outcrops;
pub(crate) use outcrops::Outcrop;
use paving::Paving;
mod streetscape;
mod frontage;
mod thresholds;
mod guides;
pub(super) use guides::draw_guides;
pub(super) use ward::Fronts;
use landscape::MeshBuilder;

const DENSITY: u32 = 6;
const REACH: f32 = 10.5;

#[derive(Component, Clone)]
pub(crate) struct Plot {
    id: u32,
    pub(crate) owner: i32,
    role: String,
    pub(crate) ward: bool,
    paving: Paving,
    pub(crate) auto_front: bool,
    pub(crate) half: Vec2,
    pub(crate) passage: bool,
}

impl Plot {
    pub fn new(role: &str, owner: i32, id: u32, radius: f32) -> Self {
        let half = placeholder::definition(role).map_or(Vec2::splat(radius), |d| Vec2::from(d.tiles) * 0.5);
        Self { id, owner, role: role.to_owned(), half, passage: false, paving: Paving::Common, ward: false, auto_front: false }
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
    door_milli: i16,
    half: Vec2,
}

impl<'a> Lot<'a> {
    fn new(root: Entity, plot: &'a Plot, at: &Transform, complete: bool) -> Self {
        let front = (at.rotation * Vec3::Z).xz();
        let half = front.abs() * plot.half.y + front.perp().abs() * plot.half.x;
        Self { plot, root, complete, centre: at.translation.xz(), front, half, door_milli: 0 }
    }

    fn door_x(self) -> f32 {
        f32::from(self.door_milli) * 0.001
    }

    // glTF local +X transforms to -front.perp() in world XZ. local()
    // below uses the opposite axis to match the street's normal.
    fn threshold(self, front: Vec2, outset: f32) -> Vec2 {
        self.centre - front.perp() * self.door_x() + front * (self.plot.half.y + outset)
    }

    fn door(self) -> Vec2 {
        self.threshold(self.front, 0.26)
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

    fn touches(self, p: Vec2, radius: f32) -> bool {
        (p - self.centre).abs().cmple(self.half + radius).all() && self.distance(p) < radius
    }

    fn connects(self) -> bool {
        self.half.max_element() >= 0.94 && !self.plot.role.ends_with("_wall")
    }

    fn household(self) -> bool {
        self.complete && self.plot.street() && self.plot.role == "house"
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
    cache: Option<&'a mut stamps::Stamps>,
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
        self.raster(a,b,radius,paint,|_,_| {});
    }

    fn raster(&mut self, a:Vec2,b:Vec2,radius:f32,paint:impl Fn(Vec2)->Vec4,mut record:impl FnMut(usize,[u8;4])) {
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
                let rgba = paint(p).to_array().map(|v| (v * 255.).round() as u8);
                if rgba != [0; 4] {
                    record(offset,rgba);
                    stamps::blend(self.pixels,offset,rgba);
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
        self.stamp(stamps::Key::yard(lot), lot.centre - lot.half, lot.centre + lot.half, apron + 0.85, |p| {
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
            let edge = q.abs() - half;
            let d = edge.max(Vec2::ZERO).length() + edge.max_element().min(0.);
            // A cultivated headland, not the civic stamp shrunk to farm size.
            // Keep the furrows in plot space as the building rotates. Use the
            // existing soil and contact channels, never the wheel or sett mask.
            if field {
                let rows = 0.5 + 0.5 * (q.x * 11.4 + q.y * 0.34).cos();
                let turned = (1.0 - d.max(0.) / (0.54 + 0.26 * front)).max(0.);
                let furrow = rows * (edge.y * 4.0).clamp(0., 1.);
                let bund = (1. - (d - 0.31).abs() * 5.).max(0.);
                let soil = turned * (0.94 + 0.31 * furrow);
                let shade = turned * (0.84 - 0.33 * furrow) + 0.16 * bund;
                return Vec4::new(soil, 0., shade, 0.);
            }
            let band = if wall { 0.46 } else { 0.76 + 0.57 * front };
            let skirt = (1.0 - d.max(0.0) / band).max(0.0);
            let offset = Vec2::new((q.x + lot.door_x()) * 0.86, q.y - half.y - apron * 0.23);
            let walk = if wall { 0.0 } else { (1.0 - offset.length() / apron).max(0.0) };
            let earth = (skirt * (0.58 + 0.25 * front)).max(walk * 1.56);
            let stone = if civic {
                (skirt * front * 0.73).max(walk * 1.45)
            } else if lot.complete && !wall {
                // Salvaged stone at a workshop door fades into the cart lane.
                walk * 0.61 * (1. - d.max(0.) / 0.88).max(0.)
            } else {
                0.
            };
            let contact = (1.0 - (d - 0.025).max(0.0) / 0.83).max(0.0);
            if let Some(landing) = landing {
                return landing.ink(p, q.y - half.y, skirt, contact);
            }
            Vec4::new(earth, stone, contact * contact, 0.0)
        });
    }

    fn lane(&mut self, a: Vec2, b: Vec2, civic: bool) {
        self.route(a, b, if civic { Street::Paved } else { Street::Cart });
    }

    fn route(&mut self, a: Vec2, b: Vec2, street: Street) {
        self.pave(a, b, street, Paving::Common);
    }

    fn pave(&mut self, a: Vec2, b: Vec2, street: Street, paving: Paving) {
        let delta = b - a;
        let len = delta.length();
        if len < 0.4 {
            return;
        }
        let normal = delta.perp() / len;
        let bend = curvature(a, b);
        let (width, stone_amount, wheels) = paving.section(street, match street {
            Street::Boulevard => (1.08, 1., 1.),
            Street::Paved => (0.91, 1., 1.),
            Street::Approach => (0.72, 0.51, 0.72),
            Street::Cart => (0.54, 0., 1.),
            Street::Mews => (0.49, 0.36, 0.),
            Street::Foot => (0.39, 0., 0.),
        });
        let stone_falloff = 1.65 / width;
        self.stamp(stamps::Key::lane(a, b, street, paving), a, b, width + 0.97, |p| {
            let t = ((p - a).dot(delta) / (len * len)).clamp(0.0, 1.0);
            let arc = 4.0 * t * (1.0 - t);
            let mut d = p.distance(a + t * delta + normal * (bend * arc));
            if street == Street::Mews {
                // Mostly earthen, with a broader fan of worn setts where
                // the steps open onto a shared court or a through street.
                let fray = 0.051 * (p.x * 7.1 + p.y * 3.4).sin() + 0.043 * (p.y * 6.1 - p.x).cos();
                d = (d + fray - 0.19 * (1. - arc)).max(0.);
            }
            // Pinch between doorways, open out at intersections. Cart grooves fade
            // before the turn so crossing paths don't stamp circles at their ends.
            let pinch = 1.14 - 0.29 * arc + arc * 0.115 * (p.x * 1.84 + p.y * 1.17).sin();
            // Cart wheels polish two uneven tracks. The middle grows back
            // first; a footpath or a paved square keeps an unbroken centre.
            let stage = (arc * len * 0.34).min(1.0);
            let wear = (p.x * 3.41 - p.y * 2.05).sin() * (p.y * 1.74 + p.x * 1.79).cos();
            let crown = (1.0 - d * 5.1).max(0.) * stage * wheels * (1. - stone_amount);
            let track = (1.33 - d / (width * pinch) + 0.084 * stage * wear).clamp(0.0, 1.0)
                * (1. - crown * (0.37 + 0.15 * wear));
            let stone = stone_amount * (1.55 - d * stone_falloff + 0.105 * stage * wear).clamp(0.0, 1.0);
            let rut = wheels * (1.0 - (d - (0.251 + 0.025 * wear)).abs() * 5.88).max(0.0);
            Vec4::new(track, stone, 0.0, rut * (1.0 - stone) * stage)
        });
    }
}

#[derive(Clone, Copy, PartialEq, Eq, PartialOrd, Ord)]
enum Street {
    Boulevard,
    Paved,
    Approach,
    Cart,
    Mews,
    Foot,
}

fn curvature(a: Vec2, b: Vec2) -> f32 {
    (a.x * 1.37 + b.y * 2.3).sin() * (a.distance(b) * 0.11).min(0.76)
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
            paint.lane(a, b, true);
        }
    }
}

#[cfg(test)]
fn streets(paint: &mut Paint, lots: &[Lot], fixed: &[(Vec2, f32)]) -> BTreeSet<(usize, usize)> {
    let network = streetscape::Network::survey(paint.map, lots, fixed);
    paint_streets(paint, lots, fixed, network)
}

fn paint_streets(
    paint: &mut Paint, lots: &[Lot], fixed: &[(Vec2, f32)], network: streetscape::Network,
) -> BTreeSet<(usize, usize)> {
    let mut laid = BTreeSet::new();
    for (i, &lot) in lots.iter().enumerate() {
        paint.yard(lot);
        if !lot.plot.street() && lot.complete && lot.plot.role == "town_center" {
            approaches(paint, lots, i, &mut laid);
        }
    }
    if lots.iter().any(|l| l.plot.street()) {
        network.connect(paint, lots, &mut laid, fixed);
    }
    for (i, &lot) in lots.iter().enumerate() {
        if lot.plot.street() || !lot.connects() {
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
                paint.lane(a, b, lot.complete && lot.plot.civic() && lots[j].plot.civic());
            }
            if first.is_some() || !lot.complete || (!lot.plot.civic() && a.distance(b) > 2.85) {
                break;
            }
            first = Some(direction);
        }
    }
    laid
}

fn clear(map: &MapDocument, lots: &[Lot], i: usize, j: usize, a: Vec2, b: Vec2) -> bool {
    let steps = ((a.distance(b) * 4.0).ceil() as usize).max(1);
    let bend = (b - a).normalize_or_zero().perp() * curvature(a, b);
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

type PlotChange = Or<(Added<Plot>, Added<Construction>, Changed<HouseLook>)>;
type SurveyPlot = (Entity, &'static Plot, &'static Transform, Has<Construction>, Option<&'static HouseLook>);

fn order_street(lots: &mut [Lot]) {
    lots.sort_unstable_by(|a,b| a.centre.y.total_cmp(&b.centre.y)
        .then(a.centre.x.total_cmp(&b.centre.x)).then(a.plot.id.cmp(&b.plot.id)));
}

#[allow(clippy::too_many_arguments)] // change tracking, terrain assets and the filtered actor query are independent ECS stores
pub(super) fn refresh(
    mut commands: Commands,
    field: Option<Res<BattlefieldMap>>,
    kit: Option<Res<TerrainKit>>,
    materials: Res<Assets<TerrainMaterial>>,
    mut images: ResMut<Assets<Image>>,
    plots: Query<SurveyPlot>,
    changes: Query<(), PlotChange>,
    mut finished: RemovedComponents<Construction>,
    preset: Res<CurrentPreset>,
    mut removed: RemovedComponents<Plot>,
    assets: Res<AssetServer>,
    (mut scenery, mut cache): (Local<verges::Scenery>, Local<stamps::Stamps>),
    mut shops: ResMut<Fronts>,
    obstacles: Query<(&crate::actors::ActorMark, &Transform), Without<Plot>>,
    mut landscape: landscape::Landscape,
    (mut resources, portals, mut lost): (
        MessageReader<crate::actors::ResourceChange>, Query<Ref<Portal>>, RemovedComponents<Portal>,
    ),
) {
    let beds_changed = landscape.beds.changed();
    let rehang = lost.read().count() != 0 || portals.iter().any(|gate| gate.is_changed());
    let changed = removed.read().count() + finished.read().count() > 0 || !changes.is_empty();
    let (Some(field), Some(kit)) = (field, kit) else { return };
    // A felled tree may open an arch or a lane. Only inspect the nearer half
    // of a possible lane at either end, plus the curve and shoulder allowance.
    let repaint = changed || beds_changed || rehang || field.is_changed() || resources.read().any(|change| {
        // Near a bridge the other endpoint is terrain, not a second plot.
        let near_deck = field.document.bridges.iter().flatten().any(|bridge| {
            [(bridge.start_tile_x, bridge.start_tile_y), (bridge.end_tile_x, bridge.end_tile_y)]
                .into_iter().any(|(x, y)| {
                    let gate = Vec2::new(x as f32, y as f32) + 0.5;
                    change.0.distance(gate) <= landscape::BRIDGE_REACH * 0.5 + 1.65 + change.1
                })
        });
        plots.iter().any(|(_, plot, at, _, _)| {
            let radius = if near_deck {
                landscape::BRIDGE_REACH + plot.half.max_element() + 3.
            } else if matches!(plot.role.as_str(), "granary" | "market") {
                11.
            } else if field.document.bridges.as_ref().is_some_and(|b| !b.is_empty()) {
                plot.half.max_element() + landscape::BRIDGE_REACH * 0.5 + 1.65
            } else {
                plot.half.max_element() + REACH * 0.5 + 1.65
            };
            plot.street() && (change.0 - at.translation.xz()).abs().max_element() <= radius + change.1
        })
    });
    resources.clear(); // rebuilding covers every change in this frame
    if !repaint {
        return;
    }
    let Some(material) = materials.get(&kit.material) else { return };
    let Some(mut image) = images.get_mut(&material.extension.streets) else { return };
    let mut lots: Vec<_> = plots.iter().map(|(root, p, t, building, house)| {
        let mut lot = Lot::new(root, p, t, !building);
        if p.street() && p.role == "house" && let Some(house) = house {
            lot.door_milli = house.door_milli();
        }
        lot
    }).collect();
    let mut fixed = Vec::new();
    let ward = lots.iter().any(|l| l.plot.street());
    if ward {
        // Use visible or remembered scenery, never hidden simulation entities.
        fixed.extend(obstacles.iter().filter(|(m, _)| !m.unit && !m.building)
            .map(|(m, t)| (t.translation.xz(), m.radius.max(0.32))));
        // A late insertion must settle into the same street as an opening building.
        order_street(&mut lots);
    } else {
        lots.sort_unstable_by_key(|l| l.plot.id);
    }
    cache.begin(field.is_changed());
    let mut paint =
        Paint { cache: Some(&mut cache), pixels: image.data.as_mut().expect("settlement mask keeps its CPU copy"), map: &field.document };
    // Survey the final frontage before painting a single approach. Square
    // storehouses can turn in place; neither footprint nor simulation changes.
    if ward && changed {
        let mut turned = Vec::new();
        lofts::align(paint.map, &mut lots, &fixed, |root, rotation| {
            if let Ok((_, _, at, _, _)) = plots.get(root) {
                commands.entity(root).insert(at.with_rotation(rotation));
                turned.push(root);
            }
        });
        if let Some(stamps) = paint.cache.as_mut() {
            for root in turned {
                stamps.turn(root);
            }
        }
    }
    // A public street can exist before the first house. Survey its final
    // route once, after the stores turn but before new households choose a
    // doorstep. Previously settled homes keep their original frontages.
    let network = streetscape::Network::survey(paint.map, &lots, &fixed);
    if ward && changed {
        frontage::orient(&paint, &mut lots, &fixed, &network, |root, rotation| {
            if let Ok((_, p, at, _, _)) = plots.get(root) {
                commands.entity(root).insert(Plot { auto_front: false, ..p.clone() });
                if let Some(rotation) = rotation {
                    commands.entity(root).insert(at.with_rotation(rotation));
                }
            }
        });
    }
    paint.pixels.fill(0);
    let roads = paint_streets(&mut paint, &lots, &fixed, network);
    banks::towpaths(&mut paint);
    for gate in &portals {
        paint.brush(gate.mid, gate.mid, 2.25, |p| gate.wear(p));
    }
    shops.lofts.refresh(&mut commands, &assets, &mut paint, &lots, &fixed, preset.0 == Preset::Harvest);
    shops.update(&mut commands, &assets, &mut paint, &lots, &roads, &fixed);
    scenery.update(&mut commands, &assets, &mut paint, &lots, preset.0 == Preset::WinterNight);
    // Retire the last block even if the last dwelling was just demolished.
    if preset.0 != Preset::WinterNight {
        landscape.rebuild(&mut commands, &mut paint, (&lots, &fixed), (&shops, &roads), material.extension.fog.clone(), field.is_changed());
    }
    // Contact shadows are not obstacles. Apply after surveying the stalls.
    if ward {
        thresholds::weather(&mut paint, &lots);
    }
    // Last, so the contact bed cannot reroute a footpath or block a stall.
    landscape.beds.draw(&mut paint);
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_contracts::map::TerrainType;

    pub(super) fn valley() -> MapDocument {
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
    fn market_frontage_retracts_at_groundbreaking_and_returns_after_removal() {
        let map = valley();
        let mut house = Plot::new("house", 0, 51, 1.);
        let mut market = Plot::new("market", 0, 9, 1.5);
        house.ward = true;
        market.ward = true;
        let wall = Plot::new("stone_wall", 0, 12, 0.5);
        let site = |x| Transform::from_xyz(x, 0., 5.);
        let mut mask = blank(&map);
        let mut paint = Paint { cache: None, pixels: mask.data.as_mut().unwrap(), map: &map };
        let mut lots = vec![
            Lot::new(Entity::PLACEHOLDER, &house, &site(3.), true),
            Lot::new(Entity::PLACEHOLDER, &market, &site(11.), false),
        ];
        let plan = |lots: &[Lot], paint: &mut Paint| {
            paint.pixels.fill(0);
            let roads = streets(paint, lots, &[]);
            ward::uses(lots, &roads).iter().filter(|p| p.is_some()).count()
        };
        assert_eq!(plan(&lots, &mut paint), 0);
        lots[1].complete = true;
        assert_eq!(plan(&lots, &mut paint), 2);
        let tree = (Vec2::new(7., 5.), 0.65);
        assert!(streets(&mut paint, &lots, &[tree]).is_empty());
        assert_eq!(plan(&lots, &mut paint), 2);
        lots.insert(1, Lot::new(Entity::PLACEHOLDER, &wall, &site(7.), false));
        assert_eq!(plan(&lots, &mut paint), 0);
        lots.remove(1);
        assert_eq!(plan(&lots, &mut paint), 2);
        lots.pop();
        assert_eq!(plan(&lots, &mut paint), 0);
    }

    #[test]
    fn reversing_ids_does_not_reroute_a_commercial_street() {
        let map = valley();
        let render = |ids:[u32;4]| {
            let mut plots=ids.map(|id| Plot::new("house", 0, id, 1.));
            plots[1]=Plot::new("market", 0, ids[1], 1.5);
            for p in &mut plots {p.ward=true;}
            let centres=[(3.,3.),(9.,3.),(3.,9.),(10.,9.)];
            let lots:Vec<_>=plots.iter().zip(centres).map(|(p,(x,z))|
                Lot::new(Entity::PLACEHOLDER,p,&Transform::from_xyz(x,0.,z),true)).collect();
            let mut mask=blank(&map);
            let mut paint=Paint { cache: None, pixels:mask.data.as_mut().unwrap(),map:&map};
            let roads=streets(&mut paint,&lots,&[]);
            assert!(roads.len()>=3);
            (roads,mask.data)
        };
        assert_eq!(render([1,2,3,4]),render([4,3,2,1]));
    }

    #[test]
    fn a_turned_field_keeps_its_headland_off_the_water_and_out_of_the_cart_mask() {
        let mut map = valley();
        map.terrain[6 * 16 + 10] = TerrainType::ShallowWater;
        let mut field = Plot::new("farm", 0, 10, 1.);
        field.half = Vec2::new(1., 2.);
        let mut mask = blank(&map);
        let mut paint = Paint { cache: None, pixels: mask.data.as_mut().unwrap(), map: &map };
        let at = Transform::from_xyz(8., 0., 6.)
            .with_rotation(Quat::from_rotation_y(std::f32::consts::FRAC_PI_2));
        paint.yard(Lot::new(Entity::PLACEHOLDER, &field, &at, true));
        assert_eq!(paint.texel(Vec2::new(10.2, 6.2)), [0; 4]);
        let bank = paint.texel(Vec2::new(10.2, 5.8));
        assert!(bank[0] > 80 && bank[2] > 24);
        assert_eq!(paint.texel(Vec2::new(8., 7.9)), [0; 4]);
        assert!(paint.pixels.as_chunks::<4>().0.iter().all(|p| p[1] == 0 && p[3] == 0));
    }

    #[test]
    fn no_paved_square_until_the_market_opens() {
        let map = valley();
        let market = Plot::new("market", 0, 10, 1.5);
        let mut mask = blank(&map);
        let pixels = mask.data.as_mut().unwrap();
        let mut paint = Paint { cache: None, pixels, map: &map };
        let mut lot = Lot::new(Entity::PLACEHOLDER, &market, &Transform::from_xyz(8.0, 0.0, 6.0), false);
        paint.yard(lot);
        assert!(paint.pixels.as_chunks::<4>().0.iter().all(|p| p[1] == 0));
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
            streets(&mut Paint { cache: None, pixels, map }, &lots, &[]);
            let x = 8 * DENSITY as usize;
            pixels.as_chunks::<{ 16 * DENSITY as usize * 4 }>().0.iter().any(|r| r[x * 4] > 128)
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
