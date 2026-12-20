//! Weight transfer on an articulated figure. A strike has two independent
//! clocks: the visible weapon's own wind-up, and a witnessed loss of HP.
//! Neither supplies a target for the other.

use super::{ActorMark, BattlefieldMap, HostRuntime, RegimentArchetype, RegimentState};
use crate::vat::{Playback, VatMaterial};
use bevy::camera::visibility::VisibilitySystems;
use bevy::ecs::entity::{EntityHashMap, EntityHashSet};
use bevy::mesh::MeshTag;
use bevy::prelude::*;
use empire_contracts::generated::DesktopEntityActivity as Action;
use std::collections::HashMap;

pub(super) fn install(app: &mut App) {
    app.add_systems(
        PostUpdate,
        perform
            .after(TransformSystems::Propagate)
            .before(VisibilitySystems::CheckVisibility),
    );
}

// The strike in unit_motion.py draws back at keys 11–12, lands at 15 and
// holds at 16–18 of 27. Follow the actual tagged one-shot, including restarts
// and the VAT clock's hour wrap. Never run a separate metronome for an army.
fn progress(tag: u32, clip: Vec4, clock: f32, wrap: f32) -> f32 {
    if clip.z <= 0. || clip.w > 0.5 {
        return 1.;
    }
    let age = clock - (tag >> 14) as f32 * 0.02;
    let elapsed = if age < -1. { age + wrap } else { age };
    (elapsed / clip.z).clamp(0., 1.)
}

fn rise(t: f32, a: f32, b: f32) -> f32 {
    let x = ((t - a) / (b - a)).clamp(0., 1.);
    x * x * (3. - 2. * x)
}

// Local +Z faces forward. X is the weight crossing from one shoulder
// to the other; Y is how far the knees give, never a vertical translation.
fn strike(t: f32, mounted: bool, ranged: bool) -> Vec3 {
    let wind = rise(t, 0., 0.38) - rise(t, 0.405, 0.565);
    let hit = rise(t, 0.42, 0.565) - rise(t, 0.65, 0.97);
    if ranged {
        // Keep the line of aim through release. The bow arm opens *after* it.
        let loose = rise(t, 0.56, 0.64) - rise(t, 0.64, 0.9);
        return Vec3::new(-0.02 * loose, 0.014 * wind, 0.025 * wind - 0.044 * loose);
    }
    let heft = if mounted { 0.75 } else { 1. };
    Vec3::new(
        0.052 * wind - 0.044 * hit,
        0.029 * wind + 0.042 * hit,
        0.174 * hit - 0.094 * wind,
    ) * heft
}

#[derive(Default)]
struct Balance {
    hp: i32,
    hit: f32,
    impulse: f32,
    drive: Vec3,
    recoil: Option<u32>,
    seen: bool,
}

impl Balance {
    fn standing(hp: i32) -> Self {
        Self {
            hp,
            hit: f32::NEG_INFINITY,
            ..default()
        }
    }

    fn contact(&mut self, hp: i32, now: f32, braced: bool) {
        self.seen = true;
        if self.hp > hp {
            // A volley can deepen a stagger without rewinding the shoulders
            // to neutral on every arrow. A planted spear yields less.
            let weight = ((self.hp - hp) as f32 / 220.).clamp(0., 1.);
            let force = (0.42 + 0.58 * weight.sqrt()) * if braced { 0.61 } else { 1. };
            if now - self.hit >= 0.35 {
                self.hit = now;
                self.impulse = force;
            } else {
                self.impulse = self.impulse.max(force);
            }
        }
        self.hp = hp;
    }

    fn pose(&mut self, id: u32, now: f32, dt: f32, drive: Vec3) -> Vec3 {
        // Short follow-through also when the action changes mid-swing.
        let blend = 1. - (-dt * 33.).exp();
        self.drive = self.drive.lerp(drive, blend);
        if self.drive.length_squared() < 1e-7 {
            self.drive = Vec3::ZERO;
        }
        let t = now - self.hit;
        if !(0.0..0.35).contains(&t) {
            return self.drive;
        }
        let back = rise(t, 0., 0.069) - rise(t, 0.093, 0.244);
        let fold = rise(t, 0.035, 0.131) - rise(t, 0.14, 0.329);
        let catch = rise(t, 0.19, 0.248) - rise(t, 0.248, 0.35);
        let side = if id.wrapping_mul(0x9e37_79b9) >> 31 == 0 {
            1.
        } else {
            -1.
        };
        // Recoil in the figure's own guard, not towards a guessed assailant.
        // Briefly check the thrust so two opposing poses don't cancel out.
        let reaction = Vec3::new(
            side * (0.083 * back - 0.036 * catch),
            0.066 * fold,
            0.051 * catch - 0.217 * back,
        );
        self.drive * (1. - back * self.impulse * 0.89) + reaction * self.impulse
    }
}

// Bending about the sole instead of rotating the whole mesh keeps **all**
// planted hooves fixed, not just the origin. Build from the unmodified local
// transform every frame. This affine is a render-only operation on VAT leaves,
// shared by the colour, motion-vector, depth and shadow passes. Actor roots,
// their children carrying flags/loads and the selection geometry never move.
fn planted(lean: Vec3) -> GlobalTransform {
    let up = Vec3::new(lean.x, 1., lean.z).normalize() * (1. - lean.y);
    GlobalTransform::from(Mat4::from_cols(Vec4::X, up.extend(0.), Vec4::Z, Vec4::W))
}

#[derive(Default)]
struct Company {
    units: EntityHashMap<Balance>,
    groups: HashMap<i32, (RegimentState, RegimentArchetype)>,
    posed: EntityHashSet,
    expired: EntityHashSet,
    last: Option<(i32, bool, u32, f32)>,
}

impl Company {
    fn begin(&mut self, seat: i32, watching: bool, tick: u32, now: f32, reset: bool) -> f32 {
        let last = self.last.replace((seat, watching, tick, now));
        if !reset
            && let Some((id, observed, before, then)) = last
            && seat == id
            && watching == observed
            && (before..=before.saturating_add(4)).contains(&tick)
            && now >= then
        {
            return now - then;
        }
        self.units.clear();
        0.
    }
}

type Part = (
    &'static ChildOf,
    &'static Transform,
    &'static MeshTag,
    &'static MeshMaterial3d<VatMaterial>,
    &'static mut GlobalTransform,
);

fn perform(
    runtime: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    (time, playback): (Res<Time>, Res<Playback>),
    actors: Query<(Entity, &ActorMark, &Children)>,
    roots: Query<&GlobalTransform, Without<MeshMaterial3d<VatMaterial>>>,
    (materials, mut parts): (Res<Assets<VatMaterial>>, Query<Part>),
    mut company: Local<Company>,
) {
    let state = &mut *company;
    std::mem::swap(&mut state.posed, &mut state.expired);
    let sample = runtime.as_ref().map(|host| host.sample_view());
    if let (Some(host), Some(field), Some(sample)) = (runtime.as_ref(), field, sample)
        && let Some(player) = sample.current.player_view.as_deref()
    {
        let view = &sample.current;
        let elapsed = playback.elapsed(time.elapsed());
        let now = elapsed.as_secs_f32();
        let wrap = time.wrap_period();
        let clock = elapsed.as_secs_f64().rem_euclid(wrap.as_secs_f64()) as f32;
        let dt = state.begin(
            player.player_id,
            view.observing,
            view.tick,
            now,
            field.is_changed() || host.is_added(),
        );
        state.groups.clear();
        state
            .groups
            .extend(player.regiments.iter().map(|r| (r.id, (r.state, r.archetype))));
        for (root, mark, children) in &actors {
            if !mark.unit || mark.hp <= 0 {
                continue;
            }
            let Ok(i) = view.entities.binary_search_by_key(&mark.id, |unit| unit.id) else {
                continue;
            };
            let unit = &view.entities[i];
            if unit.activity == Action::Death
                || !player.is_visible(unit.x.div_euclid(1000), unit.y.div_euclid(1000))
            {
                continue;
            }
            let group = unit.regiment_id.and_then(|id| state.groups.get(&id).copied());
            let order = group.map(|g| g.0);
            let braced = order == Some(RegimentState::Braced);
            let balance = state
                .units
                .entry(root)
                .or_insert_with(|| Balance::standing(mark.hp));
            balance.contact(mark.hp, now, braced);
            let charging = order == Some(RegimentState::Charging) && unit.activity == Action::Move;
            let blocked = order == Some(RegimentState::ChargeBlocked);
            let attacking = unit.activity == Action::Attack && !blocked;
            if !charging
                && !attacking
                && !blocked
                && !braced
                && balance.drive == Vec3::ZERO
                && now - balance.hit >= 0.35
            {
                continue;
            }
            let Some((tag, params)) = children.into_iter().find_map(|&id| {
                let (_, _, tag, slot, _) = parts.get(id).ok()?;
                Some((tag.value, &materials.get(slot.id())?.extension.params))
            }) else {
                continue;
            };
            if params.waist <= 0. {
                continue;
            }
            let mounted = params.waist > 0.5;
            // The VAT horse can still be rearing for a few frames after
            // the simulation resumes attacking. Wait for a new clip tag.
            if blocked {
                balance.recoil = Some(tag);
            } else if balance.recoil != Some(tag) {
                balance.recoil = None;
            }
            let drive = if balance.recoil.is_some() {
                Vec3::ZERO
            } else if attacking {
                let ranged = group.is_some_and(|(_, kind)| kind == RegimentArchetype::Archer)
                    || view
                        .model_ids
                        .get(unit.model_index as usize)
                        .and_then(|name| player.resolved_defs.get(name.as_str()))
                        .and_then(|def| def.combat.as_ref())
                        .is_some_and(|combat| {
                            combat
                                .weapons
                                .iter()
                                .any(|w| w.projectile_speed_milli_per_tick > 0)
                        });
                let clip = params.clips[(tag & 7) as usize];
                strike(progress(tag, clip, clock, wrap.as_secs_f32()), mounted, ranged)
            } else if charging && mounted {
                Vec3::new(0., 0.025, 0.111)
            } else if braced && unit.activity == Action::Idle {
                Vec3::new(0., 0.031, 0.064)
            } else {
                Vec3::ZERO
            };
            let lean = balance.pose(mark.id, now, dt, drive);
            if lean == Vec3::ZERO {
                continue;
            }
            let Ok(base) = roots.get(root) else { continue };
            let weight = *base * planted(lean);
            for &id in children {
                if let Ok((_, local, _, _, mut world)) = parts.get_mut(id) {
                    world.set_if_neq(weight.mul_transform(*local));
                    state.posed.insert(id);
                    state.expired.remove(&id);
                }
            }
        }
        state.units.retain(|_, b| std::mem::take(&mut b.seen));
    } else {
        state.last = None;
        state.units.clear();
    }
    // Propagation can skip a stationary parent. Restore a leaf once when
    // it comes to rest or the actor turns into an unmarked corpse.
    for id in state.expired.drain() {
        if let Ok((parent, local, _, _, mut world)) = parts.get_mut(id)
            && let Ok(base) = roots.get(parent.parent())
        {
            world.set_if_neq(base.mul_transform(*local));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_written_contact_holds_for_two_frames_across_the_clock_wrap() {
        let tag = crate::vat::vat_tag(3, 0, 3599.5).value;
        let clip = Vec4::new(117., 34., 1.1, 0.);
        let at = |time| strike(progress(tag, clip, time, 3600.), true, false);
        assert!(at(3599.92).z < -0.06);
        assert!(at(0.13).z > 0.12);
        assert!((at(0.13) - at(0.20)).length() < 0.001);
        assert_eq!(at(0.63), Vec3::ZERO);
        assert_eq!(progress(tag, clip.with_w(1.), 0.13, 3600.), 1.);
    }

    #[test]
    fn opposing_hooves_do_not_slide_even_at_full_extension() {
        let root = Transform::from_xyz(1.3, 0.5, -2.7)
            .with_rotation(Quat::from_rotation_y(0.92))
            .with_scale(Vec3::splat(1.12));
        let rest = GlobalTransform::from(root);
        let driven = rest * planted(strike(0.6, true, false));
        for x in [-0.15, 0.15] {
            for z in [-0.55, 0.55] {
                let foot = Vec3::new(x, 0., z);
                assert!((rest.transform_point(foot) - driven.transform_point(foot)).length() < 1e-5);
            }
        }
        let chest = Vec3::Y * 1.05;
        let delta = driven.transform_point(chest) - rest.transform_point(chest);
        assert!(delta.dot(root.rotation * Vec3::Z) > 0.12 && delta.y < 0.);
    }

    #[test]
    fn first_sighting_is_not_a_hit_and_paused_volleys_do_not_retrigger() {
        let mut b = Balance::standing(680);
        let pose = |b: &mut Balance, t| b.pose(27, t, 0., Vec3::ZERO);
        assert_eq!(pose(&mut b, 1.), Vec3::ZERO);
        b.contact(450, 1., false);
        let stagger = pose(&mut b, 1.08);
        assert!(stagger.z < -0.19);
        b.contact(422, 1.08, false);
        assert_eq!(stagger, pose(&mut b, 1.08));
        assert!(pose(&mut b, 1.26).z > 0.03);
        assert_eq!(pose(&mut b, 1.37), Vec3::ZERO);
        b.contact(600, 1.4, false);
        assert_eq!(pose(&mut b, 1.47), Vec3::ZERO);
    }

    #[test]
    fn switching_player_or_seeking_forgets_the_previous_front() {
        let mut c = Company::default();
        c.begin(0, false, 45, 0., true);
        c.units.insert(Entity::PLACEHOLDER, Balance::standing(1000));
        c.begin(0, false, 46, 0.05, false);
        assert_eq!(c.units.len(), 1);
        c.begin(1, false, 46, 0.06, false);
        assert!(c.units.is_empty());
        c.units.insert(Entity::PLACEHOLDER, Balance::standing(350));
        c.begin(1, false, 40, 0.07, false);
        assert!(c.units.is_empty());
    }
}
