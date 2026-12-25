//! The quieter side of a working town. Pitches are surveyed only when the street
//! mask changes. Actors live entirely on the sampled public clock, never in World.
use crate::architecture::{Joinery, Kit, surfaces};
use crate::regiments::BattleReports;
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::{DesktopEntityActivity as Activity, SIM_TPS};
use empire_host::runner::{ActorLook, EntityView, WorldView};
use std::collections::HashMap;

mod folk;
mod shift;
mod wares;
mod yard;

pub(crate) fn install(app: &mut App) {
    app.add_systems(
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
pub(crate) struct Pitches(pub Vec<Pitch>);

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
    keep: bool,
}

#[derive(Default)]
struct Street {
    players: HashMap<(u32, u8), Player>,
    atlas: HashMap<Shape, Handle<Mesh>>,
    fright: HashMap<u32, f32>,
    sample: Option<(u32, Mat4)>,
    review: Option<bool>,
}

impl Street {
    fn stop(&mut self, commands: &mut Commands) {
        for (_, player) in self.players.drain() {
            commands.entity(player.id).try_despawn();
        }
        self.fright.clear();
        self.sample = None;
    }
}

fn open(view: &WorldView, e: &EntityView, alarm: bool) -> bool {
    if alarm
        || e.hp_permille < 600
        || e.death_tick.is_some()
        || e.look == ActorLook::Cold
        || e.build_permille.is_some_and(|v| v < 1000)
    {
        return false;
    }
    if view
        .player_view
        .as_ref()
        .is_none_or(|p| p.player_id != e.owner_id)
    {
        return true;
    }
    if let Some(city) = &view.city_player {
        let n = &city.resident_counts;
        if n.idle + n.working + n.hauling == 0 {
            return false;
        }
    }
    !view.city_entities.get(&e.id).is_some_and(|c| {
        c.stop_reason.is_some()
            || c.residents == Some(0)
            || c.workers.as_ref().is_some_and(|w| w.assigned == 0)
            || c.unmet_needs.as_ref().is_some_and(|v| v.len() >= 2)
    })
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
);

fn work(
    mut commands: Commands,
    reports: Res<BattleReports>,
    (field, pitches, fog): Sites,
    (reduced, preset): (Res<crate::ReducedEffects>, Res<crate::look::CurrentPreset>),
    cameras: Query<(&Camera, &GlobalTransform), With<Camera3d>>,
    (mut meshes, mut mats, mut images, mut joinery): Workshop,
    mut saved: Local<Street>,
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
    let key = ((now * 48.) as u32, clip);
    if !pitches.is_changed() && !reduced.is_changed() && s.sample == Some(key) {
        return;
    }
    s.sample = Some(key);
    let review = *s
        .review
        .get_or_insert_with(|| std::env::var_os("EMPIRE_STREET_REVIEW").is_some());
    let owner = view.player_view.as_ref().map(|p| p.player_id);
    let mut bell = false;
    let mut paid = Vec::new();
    let mut near = Vec::new();
    if !pitches.0.is_empty() {
        bell = view
            .player_view
            .as_ref()
            .is_some_and(|p| p.own_entities.iter().any(|a| a.town_bell_active));
        for c in view.city_entities.values() {
            if let Some(r) = &c.market_receipt
                && view
                    .tick
                    .checked_sub(r.tick)
                    .is_some_and(|a| a < 24 * SIM_TPS)
            {
                paid.push(r.building_id);
            }
        }
        for e in &view.entities {
            if e.owner_id < 0
                || e.death_tick.is_some()
                || !matches!(e.activity, Activity::Move | Activity::Attack)
            {
                continue;
            }
            let id = &view.model_ids[e.model_index as usize];
            let cart = freight(id);
            near.push((
                Vec2::new(e.x as f32, e.y as f32) * 0.001,
                cart,
                e.owner_id,
                e.activity == Activity::Attack,
            ));
        }
    }
    if pitches.is_changed() {
        s.fright
            .retain(|id, _| pitches.0.iter().any(|p| p.id == *id));
    }
    for player in s.players.values_mut() {
        player.keep = false;
    }
    let mut shown = 0;
    for p in &pitches.0 {
        let Ok(i) = view.entities.binary_search_by_key(&p.id, |e| e.id) else {
            continue;
        };
        let e = &view.entities[i];
        let ours = owner == Some(e.owner_id);
        let at = p.frame.translation;
        if review && pitches.is_changed() {
            info!(
                "street: {:?} {} ({:.2},{:.2}) owner={} open={} scale={} heading={:?}",
                p.job,
                p.id,
                at.x,
                at.z,
                e.owner_id,
                open(view, e, ours && bell),
                p.frame.scale.x,
                p.frame.rotation * Vec3::Z
            );
        }
        if shown >= 56
            || !camera
                .world_to_ndc(lens, at)
                .is_some_and(|v| v.truncate().abs().max_element() < 1.44)
        {
            continue;
        }
        let Some(style) = field
            .seats
            .iter()
            .find(|seat| seat.player_id == e.owner_id)
            .and_then(|seat| seat.architecture_style.as_deref())
            .and_then(|style| STYLES.iter().position(|v| *v == style))
        else {
            continue;
        };
        let mut cart = false;
        let mut alarm = ours && bell;
        let mut passing = false;
        for &(pos, freight, team, attack) in &near {
            let d = pos.distance_squared(at.xz());
            if d > 12.25 {
                continue;
            }
            cart |= freight && team == e.owner_id;
            alarm |= attack && d < 6.25;
            passing |= d < if freight { 4. } else { 1.65 };
        }
        let fright = s.fright.entry(p.id).or_insert(-100.);
        if passing || alarm {
            if now - *fright > 3.9 {
                *fright = now;
            } else if now - *fright > 1.45 {
                *fright = now - 1.45;
            }
        }
        let active = open(view, e, alarm);
        let shift = shift::Hours {
            now,
            style: style as u8,
            active,
            busy: cart || (ours && paid.contains(&p.id)),
            since: now - *fright,
            reduced: reduced.0,
        };
        shown += 1;
        shift.perform(p, |slot, shape, pose| {
            let entry = s.players.entry((p.id, slot));
            let actor = entry.or_insert_with(|| {
                let surface = joinery
                    .material
                    .get_or_insert_with(|| mats.add(surfaces::material(&mut images)));
                let mesh = s
                    .atlas
                    .entry(shape)
                    .or_insert_with(|| meshes.add(shape.mesh()));
                let id = commands
                    .spawn((Mesh3d(mesh.clone()), MeshMaterial3d(surface.clone()), pose))
                    .id();
                Player {
                    id,
                    shape,
                    pose,
                    keep: true,
                }
            });
            actor.keep = true;
            if actor.shape != shape {
                let mesh = s
                    .atlas
                    .entry(shape)
                    .or_insert_with(|| meshes.add(shape.mesh()));
                commands.entity(actor.id).insert(Mesh3d(mesh.clone()));
                actor.shape = shape;
            }
            if actor.pose != pose {
                commands.entity(actor.id).insert(pose);
                actor.pose = pose;
            }
        });
    }
    s.players.retain(|_, player| {
        if !player.keep {
            commands.entity(player.id).try_despawn();
        }
        player.keep
    });
}

#[cfg(test)]
mod tests {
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
