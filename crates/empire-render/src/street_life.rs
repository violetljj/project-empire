//! The quieter side of a working town. Pitches are surveyed only when the street
//! mask changes. Actors live entirely on the sampled public clock, never in World.
use crate::architecture::{Joinery, Kit, surfaces};
use crate::regiments::BattleReports;
use bevy::mesh::MeshTag;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::{DesktopEntityActivity as Activity, SIM_TPS};
use empire_host::runner::{EntityView, WorldView};
use std::collections::HashMap;

mod apron;
pub(crate) use apron::{Bay, Reception};
mod district;
mod folk;
pub(crate) use folk::{KEYS, PUSH, barrow};
mod lanes;
pub(crate) use lanes::{Door, Lane};
mod shift;
mod visits;
mod wares;
mod yard;

fn livery(field: &BattlefieldMap, owner: i32) -> Option<u8> {
    field
        .seats
        .iter()
        .find(|seat| seat.player_id == owner)
        .and_then(|s| s.architecture_style.as_deref())
        .and_then(|s| STYLES.iter().position(|v| *v == s))
        .map(|i| i as u8)
}

pub(crate) fn install(app: &mut App) {
    app.init_resource::<Street>().add_systems(
        PostUpdate,
        work.before(TransformSystems::Propagate)
            .before(bevy::asset::AssetEventSystems),
    );
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
pub(crate) enum Job {
    Fair,
    Stand,
    Anvil,
    Stores,
    Hens,
    Broom,
}

fn freight(id: &str) -> bool {
    matches!(id, "trade_cart" | "horse_ore_cart" | "steppe_camp_wagon")
}

// Reserve standing wagons at survey time, not every frame. A passing carter
// must not make stalls disappear, nor change the permanent road network.
pub(crate) fn parked(view: &WorldView) -> impl Iterator<Item = (Vec2, f32)> + '_ {
    view.entities
        .iter()
        .filter(|e| {
            e.owner_id >= 0
                && e.death_tick.is_none()
                && !matches!(e.activity, Activity::Move | Activity::Attack)
                && freight(&view.model_ids[e.model_index as usize])
        })
        .map(|e| (Vec2::new(e.x as f32, e.y as f32) * 0.001, 0.98))
}

impl Job {
    pub(crate) fn extent(self) -> Vec2 {
        match self {
            Self::Fair => Vec2::new(1.37, 0.55),
            Self::Stand => Vec2::new(0.65, 0.50),
            Self::Anvil => Vec2::new(0.61, 0.46),
            Self::Stores => Vec2::new(1.10, 0.38),
            Self::Hens => Vec2::new(0.84, 0.42),
            Self::Broom => Vec2::new(0.43, 0.35),
        }
    }
}

#[derive(Resource, Default)]
pub(crate) struct Pitches {
    pub stalls: Vec<Pitch>,
    pub lanes: Vec<Lane>,
}

pub(crate) struct Pitch {
    pub job: Job,
    pub frame: Transform,
    pub seed: u32,
    pub id: u32,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Role {
    Vendor,
    Smith,
    Carrier,
    Sweeper,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Shape {
    Folk(Role, u8, u8, u8),
    Bird(u8, u8),
    Bench(Job, u8, bool),
    Canvas(u8),
    Sparks(u8),
}

const STYLES: [&str; 8] = [
    "west_europe",
    "east_asia",
    "steppe_nomad",
    "nordic_viking",
    "desert_oasis",
    "meso_sun",
    "byzantine_med",
    "ironforge_guild",
];
const STEPS: u8 = 16;

impl Shape {
    fn mesh(self) -> Mesh {
        let mut k = Kit::default();
        match self {
            Self::Folk(role, style, variant, frame) => folk::draw(
                &mut k,
                role,
                STYLES[style as usize],
                variant as u32,
                frame as f32 / STEPS as f32,
            ),
            Self::Bird(bird, frame) => yard::draw(&mut k, bird, frame % yard::FRAMES),
            Self::Bench(job, style, extra) => wares::build(&mut k, job, style, extra),
            Self::Canvas(style) => return crate::life::booth_canopy(wares::SILK[style as usize]),
            Self::Sparks(frame) => wares::sparks(&mut k, frame),
        }
        let mut mesh = k.finish();
        match self {
            Self::Folk(..) => folk::finish(&mut mesh),
            Self::Bird(..) => crate::architecture::relief::polish(&mut mesh, true),
            Self::Bench(..) => crate::architecture::patina::bake(&mut mesh),
            _ => {}
        }
        mesh
    }
}

struct Player {
    id: Entity,
    shape: Shape,
    pose: Transform,
    tag: Option<u32>,
    keep: bool,
}

#[derive(Clone, Copy)]
struct Observation {
    tick: u32,
    now: f32,
    clip: Mat4,
    seat: (Option<i32>, bool),
}

#[derive(Resource, Default)]
pub(crate) struct Street {
    players: HashMap<(u32, u8), Player>,
    atlas: HashMap<Shape, Handle<Mesh>>,
    cloth: Option<Handle<crate::life::StreetMaterial>>,
    watch: HashMap<u32, district::Watch>,
    visits: district::Visits,
    sample: Option<Observation>,
    review: Option<bool>,
}

impl Street {
    fn stop(&mut self, commands: &mut Commands) {
        for (_, player) in self.players.drain() {
            commands.entity(player.id).try_despawn();
        }
        self.watch.clear();
        self.visits.clear();
        self.sample = None;
    }
}

type Sites<'w> = (
    Option<Res<'w, BattlefieldMap>>,
    Option<Res<'w, Pitches>>,
    Option<Res<'w, crate::fog::FogImage>>,
);
type Workshop<'w> = (
    ResMut<'w, Assets<Mesh>>,
    ResMut<'w, Assets<StandardMaterial>>,
    ResMut<'w, Assets<Image>>,
    ResMut<'w, Joinery>,
    Res<'w, AssetServer>,
);

fn work(
    mut commands: Commands,
    reports: Res<BattleReports>,
    (field, pitches, fog): Sites,
    (reduced, preset): (Res<crate::ReducedEffects>, Res<crate::look::CurrentPreset>),
    cameras: Query<(&Camera, &GlobalTransform), With<Camera3d>>,
    (mut meshes, mut mats, mut images, mut joinery, assets): Workshop,
    (mut saved, carts): (ResMut<Street>, Query<&crate::traffic::Cart>),
) {
    let s = &mut *saved;
    let (Some(sample), Some(field), Some(pitches), Some(fog)) =
        (&reports.sample, field, pitches, fog)
    else {
        s.stop(&mut commands);
        return;
    };
    if field.is_changed() || reports.reloaded || fog.is_changed() {
        s.stop(&mut commands);
        s.atlas.clear();
        s.cloth = None;
    }
    if preset.0 == crate::look::Preset::WinterNight {
        s.stop(&mut commands);
        return;
    }
    let Ok((camera, lens)) = cameras.single() else {
        return;
    };
    let view = &sample.current;
    let tick = (sample.previous.tick as f32).lerp(view.tick as f32, sample.alpha);
    let now = tick / SIM_TPS as f32;
    let clip = camera.clip_from_view() * Mat4::from(lens.affine().inverse());
    let seat = (
        view.player_view.as_ref().map(|p| p.player_id),
        view.observing,
    );
    if s.sample
        .is_some_and(|old| old.seat != seat || old.tick > view.tick || now - old.now > 2.)
    {
        s.stop(&mut commands);
    }
    if !pitches.is_changed()
        && !reduced.is_changed()
        && s.sample.is_some_and(|old| {
            old.tick == view.tick
                && (old.now * 48.) as u32 == (now * 48.) as u32
                && old.clip == clip
        })
    {
        return;
    }
    let first = s.sample.is_none();
    let now = s.sample.map_or(now, |old| now.max(old.now));
    let dt = s.sample.map_or(0., |old| now - old.now);
    let audit = *s
        .review
        .get_or_insert_with(|| std::env::var_os("EMPIRE_STREET_REVIEW").is_some())
        && (pitches.is_changed() || s.sample.is_none_or(|prior| prior.now as u32 != now as u32));
    s.sample = Some(Observation {
        tick: view.tick,
        now,
        clip,
        seat,
    });
    let Street {
        players,
        atlas,
        cloth,
        watch,
        visits,
        ..
    } = s;
    if pitches.is_changed() {
        watch.retain(|id, _| pitches.stalls.iter().any(|p| p.id == *id));
    }
    for player in players.values_mut() {
        player.keep = false;
    }
    let in_view = |at: Vec3| {
        camera
            .world_to_ndc(lens, at)
            .is_some_and(|v| v.truncate().abs().max_element() < 1.44)
    };
    let style = |owner| livery(&field, owner);
    let clock = crate::life::fittings_clock(now * SIM_TPS as f32, reduced.0);
    let mut put = |address: u32, slot: u8, shape: Shape, pose: Transform, shut: f32| {
        let tag = matches!(shape, Shape::Canvas(_))
            .then(|| (clock & 0x8000_ffff) | (((shut * 255.).round() as u32) << 16));
        let entry = players.entry((address, slot));
        let actor = entry.or_insert_with(|| {
            let mesh = atlas
                .entry(shape)
                .or_insert_with(|| meshes.add(shape.mesh()));
            let mut spawned = commands.spawn((Mesh3d(mesh.clone()), pose));
            if let Some(stamp) = tag {
                let surface = cloth
                    .get_or_insert_with(|| assets.add(crate::life::cloth_material(&field, &fog)));
                spawned.insert((MeshMaterial3d(surface.clone()), MeshTag::new(stamp)));
            } else {
                let surface = joinery
                    .material
                    .get_or_insert_with(|| mats.add(surfaces::material(&mut images)));
                spawned.insert(MeshMaterial3d(surface.clone()));
            }
            Player {
                id: spawned.id(),
                shape,
                pose,
                tag,
                keep: true,
            }
        });
        actor.keep = true;
        if actor.tag != tag
            && let Some(stamp) = tag
        {
            commands.entity(actor.id).insert(MeshTag::new(stamp));
            actor.tag = tag;
        }
        if actor.shape != shape {
            let mesh = atlas
                .entry(shape)
                .or_insert_with(|| meshes.add(shape.mesh()));
            commands.entity(actor.id).insert(Mesh3d(mesh.clone()));
            actor.shape = shape;
        }
        if actor.pose != pose {
            commands.entity(actor.id).insert(pose);
            actor.pose = pose;
        }
    };
    if !pitches.stalls.is_empty() || !pitches.lanes.is_empty() {
        let previous = if first { view } else { &sample.previous };
        let mut street = district::StreetView::gather(view, previous, now, dt);
        street.bays.extend(carts.iter().filter_map(crate::traffic::Cart::bay));
        if audit {
            info!(
                "street: time={now:.2} lanes={} stalls={} prosperity={:?}",
                pitches.lanes.len(),
                pitches.stalls.len(),
                view.city_player.as_ref().map(|c| c.prosperity)
            );
        }
        if let Some(style) = street.owner.and_then(style) {
            visits.people(
                &pitches.lanes,
                &street,
                style,
                first,
                audit,
                |address, slot, shape, at, heading| {
                    let y = crate::battlefield::ground_height(&field.document, at.x, at.y);
                    let origin = Vec3::new(at.x, y + 0.008, at.y);
                    if in_view(origin) {
                        let pose = Transform::from_translation(origin)
                            .with_rotation(Quat::from_rotation_y(heading))
                            .with_scale(Vec3::splat(visits::SCALE));
                        put(address, slot, shape, pose, 0.);
                    }
                },
            );
        }
        let mut shown = 0;
        for p in &pitches.stalls {
            let Some(e) = district::entity(view, p.id) else {
                watch.remove(&p.id);
                continue;
            };
            let Some(style) = style(e.owner_id) else {
                continue;
            };
            let at = p.frame.translation;
            let axis = (p.frame.rotation * Vec3::Z).xz().abs();
            let half = p.job.extent() * p.frame.scale.x;
            let extent = axis * half.y + axis.yx() * half.x;
            if !district::visible(view, at.xz(), extent) {
                watch.remove(&p.id);
                continue;
            }
            let state = watch.entry(p.id).or_default();
            let since = state.update(&street, e, at.xz(), p.job == Job::Hens);
            if audit {
                info!(
                    "street: {:?} {} ({:.2},{:.2}) owner={} open={} cover={:.2} scale={} heading={:?}",
                    p.job,
                    p.id,
                    at.x,
                    at.z,
                    e.owner_id,
                    state.shut == 0.,
                    state.shut,
                    p.frame.scale.x,
                    p.frame.rotation * Vec3::Z
                );
            }
            if !in_view(at) || shown >= 56 {
                continue;
            }
            let shift = shift::Hours {
                now: if p.job == Job::Hens { now } else { state.clock },
                style,
                shut: state.shut,
                customer: visits.buying.get(&p.id).copied(),
                busy: street.busy(e, at.xz()),
                since,
                reduced: reduced.0,
            };
            shown += 1;
            shift.perform(p, |slot, shape, pose| {
                put(p.id, slot, shape, pose, shift.shut)
            });
        }
    } else {
        visits.clear();
    }
    players.retain(|_, player| {
        if !player.keep {
            commands.entity(player.id).try_despawn();
        }
        player.keep
    });
}

#[cfg(test)]
mod tests {
    use super::district::open;
    use super::*;
    #[test]
    fn no_shift_during_evacuation_construction_or_damage() {
        let view = WorldView::default();
        let mut e = EntityView::default();
        assert!(open(&view, &e, false));
        assert!(!open(&view, &e, true));
        e.build_permille = Some(830);
        assert!(!open(&view, &e, false));
        e.build_permille = None;
        e.hp_permille = 511;
        assert!(!open(&view, &e, false));
    }
}
