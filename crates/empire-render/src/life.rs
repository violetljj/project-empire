//! Street life follows the host's visible buildings, never its last-seen records. Two world-space
//! batches carry everything: opaque joinery/cloth, translucent hearth smoke. The GPU runs the
//! continuous motion; a frame with unchanged fixtures never rebuilds either mesh.
use bevy::asset::embedded_asset;
use bevy::camera::visibility::NoFrustumCulling;
use bevy::mesh::MeshTag;
use bevy::pbr::{ExtendedMaterial, MaterialExtension};
use bevy::prelude::*;
use bevy::render::render_resource::AsBindGroup;
use bevy::shader::{ShaderRef, load_shader_library};
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::SIM_TPS;
use empire_host::runner::{ActorLook, EntityView};

use super::actors::ActorMark;
use super::feedback::{BuildingModel, Construction};
use super::fog::FogImage;
use super::fog_material::FogParams;
use super::houses::{HouseLook, TownHall};
use super::lab::TEAM_COLOURS;

mod craft;
mod hearth;
mod signals;
mod traders;
use craft::Batch;
pub(crate) use craft::booth_canopy;
use traders::Trade;

pub(crate) struct LifePlugin;

impl Plugin for LifePlugin {
    fn build(&self, app: &mut App) {
        if crate::scene() == crate::Scene::Battlefield {
            load_shader_library!(app, "life/linen.wesl");
            embedded_asset!(app, "life/motion.wesl");
            app.add_plugins(MaterialPlugin::<StreetMaterial>::default())
                .add_systems(Update, dress_streets.after(super::feedback::raise_buildings));
        }
    }
}

/// Low 31 bits are the existing 1/256 s simulation clock. The top bit
/// softens wind without changing the timing of a merchant's gestures.
pub(crate) fn fittings_clock(tick: f32, reduced: bool) -> u32 {
    ((tick * (256. / SIM_TPS as f32)) as u32 & 0x7fff_ffff) | (u32::from(reduced) << 31)
}

pub(crate) type StreetMaterial = ExtendedMaterial<StandardMaterial, StreetMotion>;

#[derive(Asset, AsBindGroup, Reflect, Debug, Clone)]
pub(crate) struct StreetMotion {
    #[uniform(120)]
    params: FogParams,
    #[texture(121)]
    #[sampler(122)]
    fog: Handle<Image>,
}

/// Town standards and field colours share the same cloth, wind and visibility.
pub(crate) fn cloth_material(field: &BattlefieldMap, fog: &FogImage) -> StreetMaterial {
    let map = Vec4::new(field.document.width as f32, field.document.height as f32, crate::fog_material::SILK, 0.);
    StreetMaterial {
        base: StandardMaterial {
            perceptual_roughness: 0.96,
            reflectance: 0.16,
            cull_mode: None,
            double_sided: true,
            ..default()
        },
        extension: StreetMotion { params: FogParams { map, cut: Vec4::ZERO }, fog: fog.0.clone() },
    }
}

impl MaterialExtension for StreetMotion {
    fn vertex_shader() -> ShaderRef {
        "embedded://empire_render/life/motion.wesl".into()
    }

    fn fragment_shader() -> ShaderRef {
        "embedded://empire_render/fog_scene.wesl".into()
    }

    // Smoke billboards expand in the vertex stage. The stock depth/shadow passes would
    // see them as points and pin the moving edges of the flags in their rest pose.
    fn enable_prepass() -> bool {
        false
    }
    fn enable_shadows() -> bool {
        false
    }
}

#[derive(Clone, Copy, PartialEq, Debug)]
enum Stock {
    Closed,
    Trading,
    Abundant,
}

fn stock(stopped: bool, prosperity: Option<i32>, dispatching: bool) -> Stock {
    if stopped {
        Stock::Closed
    } else if dispatching || prosperity.is_some_and(|p| p >= 550) {
        Stock::Abundant
    } else {
        Stock::Trading
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Fly {
    Forked,
    Tapered,
    Square,
}

impl Fly {
    fn for_style(style: &str) -> Self {
        match style {
            "steppe_nomad" | "desert_oasis" | "nordic_viking" => Self::Tapered,
            "meso_sun" | "ironforge_guild" | "byzantine_med" => Self::Square,
            _ => Self::Forked,
        }
    }
}

#[derive(Clone, Copy, PartialEq)]
enum Piece {
    Standard { height: f32, team: usize, fly: Fly },
    Brazier,
    Stall { team: usize, stock: Stock, covered: bool },
    Drapery { market: bool, lot: u32, abundant: bool },
    Merchant(Trade),
    Sign(signals::Sign),
    DryingRack { lot: u32, linen: bool },
    Wash { lot: u32 },
    Plume { size: f32, forge: bool },
}

#[derive(Clone, Copy, PartialEq)]
struct Fixture {
    frame: Transform,
    piece: Piece,
}

#[derive(Default)]
struct Street {
    shown: Vec<Fixture>,
    next: Vec<Fixture>,
    entity: Option<Entity>,
    material: Option<Handle<StreetMaterial>>,
}

impl Street {
    fn put(&mut self, root: &Transform, anchor: Vec3, piece: Piece) {
        let frame = Transform::from_translation(root.transform_point(anchor)).with_rotation(root.rotation);
        self.next.push(Fixture { frame, piece });
    }

    fn clear(&mut self, commands: &mut Commands) {
        if let Some(entity) = self.entity.take() {
            commands.entity(entity).despawn();
        }
        *self = Self::default();
    }

    fn refresh(
        &mut self,
        commands: &mut Commands,
        assets: &AssetServer,
        material: impl FnOnce() -> StreetMaterial,
    ) {
        if self.next == self.shown {
            return;
        }
        std::mem::swap(&mut self.shown, &mut self.next);
        if self.shown.is_empty() {
            if let Some(entity) = self.entity.take() {
                commands.entity(entity).despawn();
            }
            return;
        }
        let mut batch = Batch::default();
        for fixture in &self.shown {
            batch.add(*fixture);
        }
        let mesh = Mesh3d(assets.add(batch.finish()));
        if let Some(entity) = self.entity {
            commands.entity(entity).insert(mesh);
        } else {
            let material = self.material.get_or_insert_with(|| assets.add(material()));
            self.entity = Some(commands.spawn((mesh, MeshMaterial3d(material.clone()), NoFrustumCulling)).id());
        }
    }
}

#[derive(Default)]
struct Streets {
    fittings: Street,
    smoke: Street,
    traders: traders::Roster,
    day: signals::Day,
    sampled: Option<(u32, f32)>,
}

type Building<'a> = (&'a ActorMark, &'a Transform, &'a BuildingModel, Option<&'a HouseLook>, Option<&'a TownHall>, Option<&'a crate::battlefield::settlement::Plot>, Has<super::actors::FittedExchange>);

fn present(entity: &EntityView) -> bool {
    entity.death_tick.is_none() && entity.hp_permille > 0 && entity.build_permille.is_none_or(|p| p >= 1000)
}

fn dress_streets(
    mut commands: Commands,
    assets: Res<AssetServer>,
    reports: Res<crate::regiments::BattleReports>,
    (field, fog, reduced): (Option<Res<BattlefieldMap>>, Option<Res<FogImage>>, Res<crate::ReducedEffects>),
    buildings: Query<Building, Without<Construction>>,
    (time, mut tags): (Res<Time>, Query<&mut MeshTag, With<MeshMaterial3d<StreetMaterial>>>),
    mut streets: Local<Streets>,
) {
    let streets = &mut *streets;
    if field.as_ref().is_none_or(|map| map.is_changed())
        || fog.as_ref().is_none_or(|fog| fog.is_changed())
        || reports.reloaded || reports.sample.is_none()
    {
        streets.fittings.clear(&mut commands);
        streets.smoke.clear(&mut commands);
        streets.traders = traders::Roster::default();
        streets.sampled = None;
    }
    let (Some(sample), Some(field), Some(fog)) = (reports.sample.as_ref(), field, fog) else { return };
    let view = &sample.current;
    // One interpolated clock for the entire opaque batch, not an entity per
    // assistant. A frozen tick also freezes a raised hand and its parcel.
    let tick = (sample.previous.tick as f32).lerp(view.tick as f32, sample.alpha);
    let clock = fittings_clock(tick, reduced.0);
    let existing = streets.fittings.entity;
    if let Some(id) = existing && let Ok(mut tag) = tags.get_mut(id) && tag.value != clock {
        *tag = MeshTag::new(clock);
    }
    // GLBs can finish loading even while the simulation is paused.
    let now = time.elapsed_secs();
    if !reduced.is_changed() && streets.sampled.is_some_and(|(tick, when)| tick == view.tick && now - when < 0.18) {
        return;
    }
    streets.sampled = Some((view.tick, now));
    let Streets { fittings, smoke, traders, day, .. } = streets;
    day.observe(view);
    fittings.next.clear();
    smoke.next.clear();
    traders.begin(view.city_player.as_ref().map(|city| &city.resident_counts));
    for (mark, root, building, house, hall, plot, fitted) in &buildings {
        if building.height.is_none() {
            continue;
        }
        let Ok(i) = view.entities.binary_search_by_key(&mark.id, |e| e.id) else { continue };
        let e = &view.entities[i];
        if !present(e) {
            continue;
        }
        let role = plot.map_or_else(|| view.model_ids[e.model_index as usize].as_str(), |p| p.role());
        let Some(seat) = field.seats.iter().find(|s| s.player_id == e.owner_id) else { continue };
        let Some(style) = seat.architecture_style.as_deref() else { continue };
        let team = seat.color_index.max(0) as usize % TEAM_COLOURS.len();
        let city = view.city_entities.get(&mark.id);
        let stopped = e.look == ActorLook::Cold
            || city.is_some_and(|c| c.stop_reason.is_some() || c.workers.as_ref().is_some_and(|w| w.assigned == 0));
        let half = building.half;
        if hall.is_some() || role == "castle" {
            // Approach the gate from local +Z. Keep the procession lane and the roofline free.
            let height = if hall.is_some() { 1.85 } else { 2.25 };
            let fly = Fly::for_style(style);
            fittings.put(root, Vec3::new(-half * 0.77, 0., half - 0.11), Piece::Standard { height, team, fly });
        }
        let jamb = house.map_or(0., |h| h.door_milli() as f32 / 1000.);
        let market = role == "market";
        let passage = e.look.passage().then_some(style);
        if passage.is_some() && !fitted {
            // A missing gallery has no safe counter sockets. Never fill its lane.
            continue;
        }
        if passage.is_some() || market || house.is_some() || hall.is_some() || role == "granary" {
            if let Some(crew) = day.crew(e) {
                fittings.repair(root, half, crew, passage.is_some());
                continue;
            }
            if day.boarded(e) {
                fittings.threshold(root, half, jamb, signals::Sign::Boards, passage);
                continue;
            }
        }
        if passage.is_some() && !market {
            // Open long halls use their own heraldry, never street vendors.
            continue;
        }
        let arcade = plot.is_some_and(|p| p.ward)
            && (role == "granary" || (market && super::actors::v2_exists("patina/assets/models/lot-market.glb")));
        if market || arcade {
            // Only this seat's own prosperity can influence its display. No fabricated
            // information for another player: their visible market has the basic stock.
            let ours = view.player_view.as_ref().filter(|p| p.player_id == e.owner_id);
            let shop = ours.and_then(|p| {
                p.own_entities
                    .binary_search_by_key(&e.id, |a| a.id)
                    .ok().map(|i| &p.own_entities[i])
            });
            let dispatching = shop.is_some_and(|e| !e.production_queue.is_empty());
            let local = view.city_player.as_ref().filter(|_| ours.is_some());
            let evacuated = local.is_some_and(|p| {
                let counts = &p.resident_counts;
                counts.working + counts.hauling + counts.idle == 0
            });
            let paid = day.paid(e.id);
            // The second gallery counter opens on a local receipt, not just
            // because another district prospered or a cart is in training.
            let stock = if passage.is_some() {
                stock(stopped || evacuated, None, paid)
            } else {
                stock(stopped || evacuated, local.map(|p| p.prosperity), dispatching || paid)
            };
            if fitted && market && passage.is_none() {
                // These two narrow stone and slate exchanges read like the
                // drill hall from the side. Hang the balance at the lintel,
                // not on the passage, and keep its mark when a shop closes.
                let hook = match style {
                    "west_europe" => Some(Vec3::new(0.75, 1.53, 1.376)),
                    "ironforge_guild" => Some(Vec3::new(0.76, 1.37, 1.272)),
                    _ => None,
                };
                if let Some(anchor) = hook {
                    fittings.put(root, anchor, Piece::Sign(signals::Sign::Scales));
                }
            }
            if stock == Stock::Closed {
                fittings.threshold(root, half, jamb, signals::Sign::Boards, passage);
                continue;
            }
            if fitted {
                // All eight exchanges already have shelves and roofs. A second
                // generic booth here would obscure the goods and clip the steps.
                if shop.is_some() {
                    signals::assistants(traders, root, style, e.id, stock, passage.is_some());
                    if paid {
                        fittings.threshold(root, half, jamb, signals::Sign::Bunting(team), passage);
                    }
                }
                if passage.is_some() {
                    continue;
                }
                let flue = match style {
                    "west_europe" => Some(Vec3::new(-0.737, 2.77, -0.548)),
                    "ironforge_guild" => Some(Vec3::new(-0.57, 2.78, -0.16)),
                    _ => None,
                };
                if let Some(anchor) = flue {
                    smoke.put(root, anchor, Piece::Plume { size: 0.84, forge: style == "ironforge_guild" });
                }
                continue;
            }
            if arcade {
                // Counters already fill these arches. Hang samples from the cornice
                // instead of spawning another shop on the pedestrian approach.
                if stock != Stock::Closed {
                    let lot = super::houses::address(e.x, e.y);
                    let piece = Piece::Drapery { market, lot, abundant: stock == Stock::Abundant };
                    fittings.put(root, Vec3::ZERO, piece);
                    if shop.is_some() {
                        traders.offer(e.id, root, market, lot, stock);
                    }
                }
                continue;
            }
            // Aegis' weigh house already has a built-in scalloped roof. Slide just
            // the counter under it. The tent market and souk have a narrow apron.
            let (x, depth) = match style {
                "west_europe" => (-0.847, 0.69),
                "steppe_nomad" => (-0.963, 0.56),
                "desert_oasis" => (0.93, 0.58),
                "nordic_viking" => (-0.93, 0.80),
                _ => (0.93, 1.),
            };
            let anchor = Vec3::new(x, 0., half - 0.185 * depth);
            let frame = Transform::from_translation(root.transform_point(anchor))
                .with_rotation(root.rotation)
                .with_scale(Vec3::new(1., 1., depth));
            let piece = Piece::Stall { team, stock, covered: style == "west_europe" };
            fittings.next.push(Fixture { frame, piece });
        }
        if house.is_some() && let Some(city) = city {
            if city.residents == Some(0) || city.unmet_needs.as_ref().is_some_and(|v| v.len() >= 2) {
                fittings.threshold(root, half, jamb, signals::Sign::Boards, None);
                continue;
            }
            let front = Vec3::new(jamb + 0.186, 0.047, half - 0.092);
            fittings.delivery(root, front, e.id, view);
        }
        if stopped || day.boarded(e) || city.is_some_and(|c| c.residents == Some(0)) {
            continue;
        }
        let flue = if let Some(home) = house {
            if let Some(kind) = home.path.strip_prefix("patina/assets/models/lot-") {
                // The tall houses keep the right-hand strip for a ground-floor
                // stall. Dry the dyer's pieces above it, on occupied houses only.
                let linen = kind == "weaver.glb";
                if linen || (kind == "inn.glb" && (home.lot / 4).is_multiple_of(2)) {
                    fittings.put(root, Vec3::Y * (1.89 * home.height_scale()),
                        Piece::DryingRack { lot: home.lot, linen });
                }
            }
            hearth::home(style, &home.path).map(|p| p.with_y(p.y * home.height_scale()))
        } else if let Some(hall) = hall {
            // Socket the two pegs in the west gable at the low
            // window sill (ford_council::nave). The raised halls have no
            // safe laundry bay; never borrow a socket for another model.
            let sill = match hall.path.as_str() {
                "patina/assets/models/lot-hall-hamlet.glb" => Some(0.65),
                "patina/assets/models/lot-hall-league.glb" => Some(0.98),
                _ => None,
            };
            if let Some(y) = sill {
                let lot = super::houses::address(e.x, e.y);
                fittings.put(root, Vec3::new(-1.84, y, -0.875), Piece::Wash { lot });
            }
            hearth::hall(style, &hall.path)
        } else {
            hearth::workshop(role, style)
        };
        let forge = house.is_none() && hall.is_none() && role != "estate_manor";
        if let Some(anchor) = flue {
            let size = if let Some(home) = house {
                hearth::fire(&home.path, city.and_then(|c| c.residents))
            } else if forge {
                1.28
            } else {
                1.12
            };
            smoke.put(root, anchor, Piece::Plume { size, forge });
        } else if style == "west_europe" && (hall.is_some() || (house.is_some() && mark.id.is_multiple_of(3))) {
            // No chimney in this model. Give the cook fire its own clay stove by the
            // threshold rather than venting smoke through intact tiles or a ridge ornament.
            let anchor = Vec3::new(half * 0.68, 0., half - 0.165);
            fittings.put(root, anchor, Piece::Brazier);
            let size = if hall.is_some() { 1.14 } else { 0.79 };
            smoke.put(root, anchor + Vec3::Y * 0.36, Piece::Plume { size, forge: false });
        }
    }
    traders.fill(fittings);
    fittings.refresh(&mut commands, &assets, || cloth_material(&field, &fog));
    if existing.is_none() && let Some(id) = fittings.entity {
        commands.entity(id).insert(MeshTag::new(clock));
    }
    if reduced.0 {
        // Decorative chimney curls are optional. Damage smoke is owned by ruin.
        smoke.next.clear();
    }
    smoke.refresh(&mut commands, &assets, || {
        let mut smoke = cloth_material(&field, &fog);
        smoke.base.base_color_texture = Some(assets.add(hearth::brush()));
        smoke.base.alpha_mode = AlphaMode::Blend;
        smoke
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_job_stoppage_overrides_prosperity_and_missing_data_is_neutral() {
        assert_eq!(stock(false, None, false), Stock::Trading);
        assert_eq!(stock(false, Some(810), false), Stock::Abundant);
        assert_eq!(stock(false, Some(220), true), Stock::Abundant);
        assert_eq!(stock(true, Some(810), true), Stock::Closed);
    }

    #[test]
    fn no_life_on_sites_ruins_or_dead_actors() {
        let mut actor = EntityView { build_permille: Some(999), ..default() };
        assert!(!present(&actor));
        actor.build_permille = None;
        assert!(present(&actor));
        actor.death_tick = Some(4);
        assert!(!present(&actor));
        actor.death_tick = None;
        actor.hp_permille = 0;
        assert!(!present(&actor));
    }
}
