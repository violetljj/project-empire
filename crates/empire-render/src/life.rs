//! Street life follows the host's visible buildings, never its last-seen records. Two world-space
//! batches carry everything: opaque joinery/cloth, translucent hearth smoke. The GPU runs the
//! continuous motion; a frame with unchanged fixtures never rebuilds either mesh.
use bevy::asset::embedded_asset;
use bevy::camera::visibility::NoFrustumCulling;
use bevy::pbr::{ExtendedMaterial, MaterialExtension};
use bevy::prelude::*;
use bevy::render::render_resource::AsBindGroup;
use bevy::shader::ShaderRef;
use empire_client_core::{BattlefieldMap, HostRuntime};
use empire_host::runner::{ActorLook, EntityView};

use super::actors::ActorMark;
use super::feedback::{BuildingModel, Construction};
use super::fog::FogImage;
use super::fog_material::FogParams;
use super::houses::{HouseLook, TownHall};
use super::lab::TEAM_COLOURS;

mod craft;
mod hearth;
use craft::Batch;

pub(crate) struct LifePlugin;

impl Plugin for LifePlugin {
    fn build(&self, app: &mut App) {
        if crate::scene() == crate::Scene::Battlefield {
            embedded_asset!(app, "life/motion.wesl");
            app.add_plugins(MaterialPlugin::<StreetMaterial>::default())
                .add_systems(Update, dress_streets.after(super::feedback::raise_buildings));
        }
    }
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
    let map = Vec4::new(field.document.width as f32, field.document.height as f32, 0., 0.);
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
    sampled: Option<(u32, f32)>,
}

type Building<'a> = (&'a ActorMark, &'a Transform, &'a BuildingModel, Option<&'a HouseLook>, Option<&'a TownHall>);

fn present(entity: &EntityView) -> bool {
    entity.death_tick.is_none() && entity.hp_permille > 0 && entity.build_permille.is_none_or(|p| p >= 1000)
}

fn dress_streets(
    mut commands: Commands,
    assets: Res<AssetServer>,
    runtime: Option<Res<HostRuntime>>,
    (field, fog): (Option<Res<BattlefieldMap>>, Option<Res<FogImage>>),
    buildings: Query<Building, Without<Construction>>,
    time: Res<Time>,
    mut streets: Local<Streets>,
) {
    let streets = &mut *streets;
    if field.as_ref().is_none_or(|map| map.is_changed())
        || fog.as_ref().is_none_or(|fog| fog.is_changed())
        || runtime.is_none()
    {
        streets.fittings.clear(&mut commands);
        streets.smoke.clear(&mut commands);
        streets.sampled = None;
    }
    let (Some(runtime), Some(field), Some(fog)) = (runtime, field, fog) else { return };
    let sample = runtime.sample_view();
    let view = &sample.current;
    // GLBs can finish loading even while the simulation is paused.
    let now = time.elapsed_secs();
    if streets.sampled.is_some_and(|(tick, when)| tick == view.tick && now - when < 0.18) {
        return;
    }
    streets.sampled = Some((view.tick, now));
    let Streets { fittings, smoke, .. } = streets;
    fittings.next.clear();
    smoke.next.clear();
    for (mark, root, building, house, hall) in &buildings {
        if building.height.is_none() {
            continue;
        }
        let Ok(i) = view.entities.binary_search_by_key(&mark.id, |e| e.id) else { continue };
        let e = &view.entities[i];
        if !present(e) {
            continue;
        }
        let role = view.model_ids[e.model_index as usize].as_str();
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
        if role == "market" {
            // Only this seat's own prosperity can influence its display. No fabricated
            // information for another player: their visible market has the basic stock.
            let ours = view.player_view.as_ref().filter(|p| p.player_id == e.owner_id);
            let dispatching = ours.is_some_and(|p| {
                p.own_entities
                    .binary_search_by_key(&e.id, |a| a.id)
                    .is_ok_and(|i| !p.own_entities[i].production_queue.is_empty())
            });
            let local = view.city_player.as_ref().filter(|_| ours.is_some());
            let evacuated = local.is_some_and(|p| {
                let counts = &p.resident_counts;
                counts.sheltered > 0 && counts.working + counts.hauling + counts.idle == 0
            });
            let stock = stock(stopped || evacuated, local.map(|p| p.prosperity), dispatching);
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
        if stopped || city.is_some_and(|c| c.residents == Some(0)) {
            continue;
        }
        let flue = if let Some(home) = house {
            hearth::home(style, &home.path)
        } else if let Some(hall) = hall {
            hearth::hall(style, &hall.path)
        } else {
            hearth::workshop(role, style)
        };
        let forge = house.is_none() && hall.is_none();
        if let Some(anchor) = flue {
            let size = if forge {
                1.28
            } else if hall.is_some() {
                1.12
            } else {
                0.83
            };
            smoke.put(root, anchor, Piece::Plume { size, forge });
        } else if hall.is_some() || (house.is_some() && mark.id.is_multiple_of(3)) {
            // No chimney in this model. Give the cook fire its own clay stove by the
            // threshold rather than venting smoke through intact tiles or a ridge ornament.
            let anchor = Vec3::new(half * 0.68, 0., half - 0.165);
            fittings.put(root, anchor, Piece::Brazier);
            let size = if hall.is_some() { 1.14 } else { 0.79 };
            smoke.put(root, anchor + Vec3::Y * 0.36, Piece::Plume { size, forge: false });
        }
    }
    fittings.refresh(&mut commands, &assets, || cloth_material(&field, &fog));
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
