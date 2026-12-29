//! What the simulation is doing, made visible on the actors (TASK-242): buildings go up course by
//! course inside a timber scaffold as they are built (the fog shader cuts each site's model at the
//! height reached), villagers carry what they gather, and the fallen lie a while before sinking away.
//! Health bars and order acknowledgements are drawn with the other marks (`marks.rs`).
//!
//! Scaffolds and loads are plain `StandardMaterial` geometry, so the fog swap (`fog_material.rs`)
//! darkens them with the ground like any other scenery.
use bevy::camera::primitives::Aabb;
use bevy::prelude::*;

use super::actors::ActorMark;
use super::battlefield::settlement::Plot;
use super::fog_material::{FogExtension, FoggedMaterial, SiteMaterial};

pub(super) mod impact;
mod clearance;
mod fall;
mod scaffold;
use scaffold::{Lift, rig};

/// Shared meshes and materials for scaffolds, foundations and carried loads.
#[derive(Resource)]
pub(super) struct FeedbackKit {
    pub(super) loads: super::traffic::Loads,
    scaffold: Handle<StandardMaterial>,
}

pub(super) fn make_kit(mut commands: Commands, mut meshes: ResMut<Assets<Mesh>>, mut materials: ResMut<Assets<StandardMaterial>>) {
    let scaffold = materials.add(StandardMaterial { perceptual_roughness: 0.90, double_sided: true, cull_mode: None, ..default() });
    commands.insert_resource(FeedbackKit { loads: super::traffic::Loads::new(&mut meshes), scaffold });
}

// ---------------------------------------------------------------------------------------------------
// Construction

/// A building actor: its glTF model is a child of the actor, measured once its meshes have bounds.
#[derive(Component)]
pub(super) struct BuildingModel {
    pub model: Entity,
    /// Half the footprint side, in tiles.
    pub half: f32,
    /// Model height in tiles, measured once its meshes have bounds.
    pub height: Option<f32>,
}

/// A building still being built: `permille` from the simulation, `shown` eased toward it. While it
/// stands, its meshes wear site copies of their fogged materials, cut at the height reached.
#[derive(Component)]
pub(super) struct Construction {
    pub permille: i32,
    pub shown: f32,
    clearance: clearance::Clearance,
    scaffold: Option<(Entity, Lift)>,
    rig: rig::Joinery,
    /// (shared material, this site's cut copy)
    copies: Vec<(Handle<FoggedMaterial>, Handle<SiteMaterial>)>,
    cut: f32,
}

impl Construction {
    pub fn new(permille: i32) -> Self {
        Self {
            permille, shown: permille as f32 / 1000.0,
            clearance: clearance::Clearance::new(permille),
            scaffold: None, rig: default(), copies: Vec::new(), cut: f32::NAN,
        }
    }
}

/// A first guess at a model's height before its meshes are measured.
pub(super) fn estimated_height(half: f32) -> f32 {
    1.0 + 2.2 * half
}

/// The first course shows as soon as the site is founded.
const FIRST_COURSE: f32 = 0.08;

/// Measure each building model once, from the world bounds of its meshes.
pub(super) fn measure_buildings(
    mut buildings: Query<(&mut BuildingModel, &mut ActorMark)>,
    children: Query<&Children>,
    bounds: Query<(&Aabb, &GlobalTransform)>,
    transforms: Query<&GlobalTransform>,
) {
    for (mut building, mut mark) in &mut buildings {
        if building.height.is_some() {
            continue;
        }
        let Ok(base) = transforms.get(building.model) else { continue };
        let top = children
            .iter_descendants(building.model)
            .filter_map(|entity| bounds.get(entity).ok())
            .map(|(aabb, at)| {
                let (c, h) = (Vec3::from(aabb.center), Vec3::from(aabb.half_extents));
                let m = at.affine().matrix3;
                // The highest corner: centre plus the half extents projected onto world up.
                at.transform_point(c).y + (m.x_axis.y * h.x).abs() + (m.y_axis.y * h.y).abs() + (m.z_axis.y * h.z).abs()
            })
            .reduce(f32::max);
        if let Some(top) = top {
            let height = (top - base.translation().y).max(0.5);
            building.height = Some(height);
            mark.height = height;
        }
    }
}

type Site = (
    Entity, &'static BuildingModel, &'static mut Construction, &'static Transform, &'static Plot,
    Option<&'static crate::houses::HouseLook>,
);

/// Build each site up to its progress, and put up or take down its scaffold.
#[allow(clippy::too_many_arguments)] // each argument is a distinct store the site touches once
pub(super) fn raise_buildings(
    mut commands: Commands,
    kit: Option<Res<FeedbackKit>>,
    time: Res<Time>,
    mut sites: Query<Site>,
    actors: Query<(Entity, &ActorMark, &Transform)>,
    children: Query<&Children>,
    worn: Query<&MeshMaterial3d<FoggedMaterial>>,
    cut_parts: Query<&MeshMaterial3d<SiteMaterial>>,
    fogged: Res<Assets<FoggedMaterial>>,
    mut cut_materials: ResMut<Assets<SiteMaterial>>,
    mut meshes: ResMut<Assets<Mesh>>,
    mut frames: Local<std::collections::BTreeMap<Lift, Handle<Mesh>>>,
    mut parts: Local<rig::Parts>,
) {
    let Some(kit) = kit else { return };
    let k = 1.0 - (-6.0 * time.delta_secs()).exp();
    // Actor and building roots are in world space. Their local transforms are
    // current immediately after sync_actors; GlobalTransform is one frame late.
    let survey = std::cell::OnceCell::new();
    for (root, building, mut site, at, plot, house) in &mut sites {
        let height = building.height.unwrap_or_else(|| estimated_height(building.half));
        let target = site.permille as f32 / 1000.0;
        let local = if plot.court() { plot.half } else { Vec2::splat(building.half) };
        let lot = clearance::Foundation::new(local, (at.rotation * Vec3::Z).xz(), plot.through());
        let waiting = !plot.field() && site.clearance.hold(
            at.translation.xz(), lot, time.delta_secs(), &survey, &actors,
        );
        if waiting {
            site.shown = 0.;
        } else {
            site.shown += (target - site.shown) * k;
        }
        let complete = site.permille >= 1000 && site.shown > 0.995;
        // Every mesh wears this site's cut copy of its material (scenes load over several frames, and
        // the fog swap lands a frame late), and gets its shared material back once the building stands.
        for entity in children.iter_descendants(building.model) {
            if complete {
                if let Ok(part) = cut_parts.get(entity)
                    && let Some((shared, _)) = site.copies.iter().find(|(_, copy)| copy.id() == part.id())
                {
                    commands.entity(entity).remove::<MeshMaterial3d<SiteMaterial>>().insert(MeshMaterial3d(shared.clone()));
                }
                continue;
            }
            let Ok(material) = worn.get(entity) else { continue };
            let id = material.id();
            let copy = match site.copies.iter().find(|(shared, _)| shared.id() == id) {
                Some((_, copy)) => copy.clone(),
                None => {
                    let Some(mut cut) = fogged.get(id).cloned() else { continue };
                    // Open walls show their inside, which the shader shades.
                    cut.base.double_sided = true;
                    cut.base.cull_mode = None;
                    let base = at.translation.y;
                    cut.extension.params.cut = Vec4::new(base + FIRST_COURSE, 1.0, base, 0.0);
                    let copy = cut_materials.add(SiteMaterial {
                        base: cut.base,
                        extension: FogExtension { params: cut.extension.params, fog: cut.extension.fog },
                    });
                    site.copies.push((material.0.clone(), copy.clone()));
                    site.cut = f32::NAN;
                    copy
                }
            };
            // A half-built house must not throw a whole house's shadow; the scaffold still does.
            commands.entity(entity).remove::<MeshMaterial3d<FoggedMaterial>>().insert(MeshMaterial3d(copy));
        }
        if complete {
            if let Some((scaffold, _)) = site.scaffold.take() {
                commands.entity(scaffold).despawn();
            }
            commands.entity(root).remove::<Construction>();
            continue;
        }
        let cut = at.translation.y + FIRST_COURSE + site.shown * (height - FIRST_COURSE);
        // The first pass always writes (the stored cut starts as NaN).
        if site.cut.is_nan() || (cut - site.cut).abs() >= 0.002 {
            site.cut = cut;
            for (_, copy) in &site.copies {
                if let Some(mut material) = cut_materials.get_mut(copy) {
                    material.extension.params.cut.x = cut;
                }
            }
        }
        // While the original occupants are leaving only the low foundation is visible.
        if waiting {
            continue;
        }
        // Change the standing scaffold only at lifts. The crane, raising frames and roof
        // timbers are children of this same staging; they leave with it on completion.
        let Some(measured) = building.height else { continue };
        let style = house.map(|h| h.style.as_str());
        let lift = Lift::at(building.half, measured, site.shown, plot).for_home(style);
        let mut frame = || Mesh3d(frames.entry(lift).or_insert_with(|| meshes.add(lift.mesh())).clone());
        let entity = match site.scaffold {
            Some((id, previous)) => {
                if previous != lift {
                    commands.entity(id).insert(frame());
                }
                id
            }
            None => commands.spawn((
                frame(),
                MeshMaterial3d(kit.scaffold.clone()),
                Transform::from_scale(Vec3::new(local.x / building.half, 1., local.y / building.half)),
                ChildOf(root),
            )).id(),
        };
        site.scaffold = Some((entity, lift));
        let stage = rig::Stage::new(lift, measured, site.shown, plot);
        site.rig.set(stage, entity, &mut commands, &mut meshes, &kit.scaffold, &mut parts);
    }
}

// ---------------------------------------------------------------------------------------------------
// Carried loads

/// The load a unit carries back to a drop-off, as a child of the unit (models face +Z, ~0.82 tall).
pub(super) fn spawn_load(commands: &mut Commands, kit: &FeedbackKit, unit: Entity, load: super::traffic::Cargo) -> Entity {
    commands.spawn((
        Mesh3d(kit.loads.mesh(load)), MeshMaterial3d(kit.scaffold.clone()),
        // The authored socket is first available when both child queries resolve.
        if load.tier.is_some() { Transform::from_scale(Vec3::ZERO) } else { Transform::default() },
        super::traffic::BundleMotion, ChildOf(unit),
    )).id()
}

// ---------------------------------------------------------------------------------------------------
// The fallen

/// A unit that died in view and has left the simulation's view: it lies, then sinks away.
#[derive(Component)]
pub(super) struct Corpse {
    id: u32,
    since: f32,
    floor: f32,
    until: Option<f32>,
}

impl Corpse {
    pub(super) fn new(id: u32, since: f32, floor: f32) -> Self {
        Self { id, since, floor, until: None }
    }

    /// Pick a short rest once, at the fall. Never move a body up again
    /// when neighbouring casualties disappear, nor integrate frame time.
    fn settle(&mut self, now: f32, crowd: usize) -> f32 {
        let until = *self.until.get_or_insert_with(|| {
            let stagger = (self.id.wrapping_mul(0x9e37_79b9) >> 24) as f32 / 255.;
            let crowded = (crowd.saturating_sub(4) as f32 / 20.).min(1.);
            self.since + 4.75 + 1.35 * stagger - 3.15 * crowded
        });
        let t = ((now - until) / 2.65).clamp(0., 1.);
        t * t * (3. - 2. * t)
    }

    fn retire(&self, pose: &mut Transform, t: f32, on_span: bool) {
        if on_span {
            // An arch has air below it. Withdraw into the top course only.
            // Unit roots are uniformly scaled; recover that original scale
            // every frame rather than multiplying down with the frame rate.
            let u = (t * 2.4).min(1.);
            pose.translation.y = self.floor - 0.058 * u;
            pose.scale.y = pose.scale.x * (1. - 0.988 * u);
        } else {
            pose.translation.y = self.floor - 1.02 * t;
        }
    }
}

pub(super) fn sink_corpses(
    mut commands: Commands,
    time: Res<Time>,
    playback: Res<crate::vat::Playback>,
    reports: Res<crate::regiments::BattleReports>,
    map: Option<Res<empire_client_core::BattlefieldMap>>,
    mut corpses: Query<(Entity, &mut Corpse, &mut Transform)>,
    mut falls: fall::Landings,
) {
    let now = playback.elapsed(time.elapsed()).as_secs_f32();
    falls.apply(now, map.as_deref());
    if corpses.is_empty() {
        return;
    }
    let sight = reports.sample.as_ref().and_then(|sample| sample.current.player_view.as_deref());
    let reset = reports.reloaded || map.as_ref().is_none_or(|map| map.is_changed());
    let crowd = corpses.iter().len();
    for (entity, mut corpse, mut transform) in &mut corpses {
        let tile = transform.translation.xz().floor().as_ivec2();
        if reset || sight.is_none_or(|v| !v.is_visible(tile.x, tile.y)) {
            commands.entity(entity).despawn();
            continue;
        }
        if playback.paused() {
            continue;
        }
        let t = corpse.settle(now, crowd);
        if t >= 1. {
            commands.entity(entity).despawn();
        } else if t > 0. {
            let p = transform.translation;
            let bridge = map.as_ref().is_some_and(|m| {
                crate::battlefield::deck_height(&m.document, p.x, p.z).is_some()
            });
            if bridge && t >= 1. / 2.4 {
                commands.entity(entity).despawn();
            } else {
                corpse.retire(&mut transform, t, bridge);
            }
        }
    }
}

#[test]
fn a_fallen_guard_never_emerges_beneath_the_arch() {
    let body = Corpse::new(51, 1., 1.8);
    let start = Transform::from_xyz(48.5, body.floor, 34.).with_scale(Vec3::splat(1.34));
    let mut here = start;
    for i in 0..=100 {
        let t = i as f32 / 100.;
        body.retire(&mut here, t, true);
        let mut direct = start;
        body.retire(&mut direct, t, true);
        assert_eq!(here, direct);
        assert_eq!(here.translation.xz(), start.translation.xz());
        assert!(here.translation.y >= body.floor - 0.06 && here.scale.y > 0.);
    }
    let mut earth = start;
    body.retire(&mut earth, 0.95, false);
    assert!(earth.translation.y < body.floor - 0.9);
    assert_eq!(earth.scale, start.scale);
}

#[test]
fn falls_thin_out_in_a_melee_without_popping_back_as_it_clears() {
    let mut lone = Corpse::new(17, 0., 0.);
    let mut siege = Corpse::new(17, 0., 0.);
    assert_eq!(lone.settle(3.8, 1), 0.);
    assert!(siege.settle(3.8, 40) > 0.);
    let depth = siege.settle(3.9, 40);
    assert_eq!(siege.settle(3.9, 1), depth);
    assert!(siege.settle(4., 1) >= depth);
    assert_eq!(siege.settle(6., 1), 1.);
    assert_eq!(lone.settle(10., 1), 1.);
}

#[cfg(test)]
#[test]
fn staging_never_closes_the_market_road_or_reuses_the_barracks_frame() {
    use bevy::mesh::{Indices, VertexAttributeValues};
    let mut arcade = Plot::new("market", 0, 1, 2.);
    arcade.half = Vec2::new(2., 1.5);
    arcade.passage = true;
    let mut court = Plot::new("barracks", 0, 2, 2.);
    court.half = arcade.half;
    for progress in [0., 0.2, 0.36, 0.49, 0.65, 0.84, 0.96] {
        let lift = Lift::at(2., 4.76, progress, &arcade);
        assert_ne!(lift, Lift::at(2., 4.76, progress, &court));
        let mesh = lift.mesh();
        let Some(VertexAttributeValues::Float32x3(points)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION) else {
            panic!("missing scaffold positions");
        };
        let Some(Indices::U32(indices)) = mesh.indices() else { panic!("missing scaffold indices") };
        assert!(points.iter().all(|[x, _, z]| x.abs() <= 2. && z.abs() * 0.75 <= 1.5));
        // Testing vertices alone misses rails with one end on each side of the road.
        let mut overhead = false;
        for face in indices.as_chunks::<3>().0 {
            let triangle = face.map(|i| points[i as usize]);
            if triangle.iter().all(|p| p[0] >= 1.) || triangle.iter().all(|p| p[0] <= -1.) {
                continue;
            }
            assert!(triangle.iter().all(|p| p[1] >= 2.23), "{progress}: {triangle:?}");
            overhead = true;
        }
        assert_eq!(overhead, (0.49..=0.84).contains(&progress));
    }
}
