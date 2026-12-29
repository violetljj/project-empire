//! Weight transfer on an articulated figure. A strike has two independent
//! clocks: the visible weapon's own wind-up, and a witnessed loss of HP.
//! Neither supplies a target for the other.

mod clearance;
mod crowd;
mod duel;
mod spacing;

use super::{ActorMark, BattlefieldMap, HostRuntime, RegimentArchetype, RegimentState};
use crate::actors::Actor;
use crate::vat::{Playback, PoseClock, VatMaterial};
use bevy::camera::visibility::VisibilitySystems;
use bevy::ecs::entity::{EntityHashMap, EntityHashSet};
use bevy::prelude::*;
use empire_contracts::generated::DesktopEntityActivity as Action;
use std::collections::HashMap;
use std::sync::{Arc, Weak};

pub(super) fn install(app: &mut App) {
    app.add_systems(
        PostUpdate,
        perform
            .after(TransformSystems::Propagate)
            .before(crate::vat::MatchSilhouettes)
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
    // The planted hand holds until key 18; then the weight rolls through
    // the knees before the trailing shoulder takes it back. No displacement
    // at the authored contact or the ends of the clip.
    let brake = rise(t, 0.665, 0.727) - rise(t, 0.727, 0.85);
    let recover = rise(t, 0.735, 0.852) - rise(t, 0.852, 0.99);
    let heft = if mounted { 0.75 } else { 1. };
    Vec3::new(
        0.052 * wind - 0.044 * hit - 0.024 * brake + 0.021 * recover,
        0.029 * wind + 0.042 * hit + 0.023 * brake,
        0.174 * hit - 0.094 * wind - 0.046 * recover,
    ) * heft
}

// A small personal shoulder set on the draw and recovery, not a random
// delay. At release every weapon still reaches the same authored mark.
fn accent(id: u32, t: f32, mounted: bool, ranged: bool) -> Vec3 {
    let drive = strike(t, mounted, ranged);
    let set = ((id.wrapping_mul(0x9e37_79b9) >> 16) as f32 / 32768.) - 1.;
    let wind = rise(t, 0., 0.33) - rise(t, 0.39, 0.54);
    let settle = rise(t, 0.66, 0.79) - rise(t, 0.79, 0.97);
    let spread = set * (wind - 0.61 * settle);
    drive + Vec3::new(0.026, 0.009, -0.018) * spread
}

// Keep a long point on the opponent's near shoulder; giving it the same
// lunge as a short blade sends it through the next rank. The latter adds
// a half-step in pose.wesl. This envelope shares the authored contact key.
fn reach(t: f32, cut: bool, thrust: bool) -> Vec3 {
    let shift = if cut {
        Vec3::new(0.064, -0.006, 0.151)
    } else if thrust {
        Vec3::new(0.146, 0.006, -0.134)
    } else {
        return Vec3::ZERO;
    };
    shift * (rise(t, 0.38, 0.55) - rise(t, 0.65, 0.94))
}

fn commitment(t: f32) -> f32 {
    rise(t, 0.36, 0.49) - rise(t, 0.67, 0.84)
}

#[derive(Default)]
struct Balance {
    slot: usize,
    hp: i32,
    hit: f32,
    impulse: f32,
    direction: Option<Vec2>,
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

    fn pose(&mut self, id: u32, now: f32, dt: f32, drive: Vec3, committed: f32) -> Vec3 {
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
        // A heavy blow loads the legs longer than a glancing arrow.
        // The initial kick is as prompt; only the return is delayed.
        let load = 0.043 * self.impulse;
        let back = rise(t, 0., 0.055) - rise(t, 0.064 + load, 0.201 + load);
        let fold = rise(t, 0.026, 0.102 + load) - rise(t, 0.133 + load, 0.34);
        let catch = rise(t, 0.19, 0.248) - rise(t, 0.248, 0.35);
        let side = if id.wrapping_mul(0x9e37_79b9) >> 31 == 0 {
            1.
        } else {
            -1.
        };
        // Let the knees and off shoulder take a blow during a committed
        // cut. Stun and a stopped charge still own their entire clips.
        let recoil = self.direction.map_or_else(
            || {
                Vec2::new(
                    side * (0.083 * back - 0.036 * catch),
                    0.051 * catch - 0.217 * back,
                )
            },
            |push| push * (0.218 * back - 0.054 * catch),
        );
        let reaction = Vec3::new(
            recoil.x * (1. - 0.46 * committed),
            0.081 * fold,
            recoil.y * (1. - 0.83 * committed),
        );
        self.drive * (1. - back * self.impulse * (0.89 - 0.82 * committed))
            + reaction * self.impulse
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
    snapshot: Weak<empire_host::runner::WorldView>,
    ranged: Vec<Option<bool>>,
    engaged: bool,
    groups: HashMap<i32, (RegimentState, RegimentArchetype)>,
    floor: duel::Floor,
    crowd: crowd::Crowd,
    clearance: clearance::Clearance,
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
        self.clearance.reset();
        0.
    }
}

type Part = (
    &'static ChildOf,
    &'static Transform,
    &'static PoseClock,
    &'static MeshMaterial3d<VatMaterial>,
    &'static mut GlobalTransform,
);

fn perform(
    runtime: Option<Res<HostRuntime>>,
    field: Option<Res<BattlefieldMap>>,
    (time, playback, cues, reports): (
        Res<Time>,
        Res<Playback>,
        Res<super::Cues>,
        Res<super::BattleReports>,
    ),
    actors: Query<(Entity, &ActorMark, &Actor, &Children)>,
    roots: Query<&GlobalTransform, Without<MeshMaterial3d<VatMaterial>>>,
    (materials, mut parts): (Res<Assets<VatMaterial>>, Query<Part>),
    mut company: Local<Company>,
) {
    let state = &mut *company;
    std::mem::swap(&mut state.posed, &mut state.expired);
    if let (Some(host), Some(field), Some(sample)) =
        (runtime.as_ref(), field, reports.sample.as_ref())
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
            reports.reloaded || field.is_changed() || host.is_added(),
        );
        state.crowd.clear();
        state.clearance.begin();
        // Several animation frames share one immutable seat view. A seek or
        // observer change can publish a different view with the SAME tick.
        if state.snapshot.as_ptr() != Arc::as_ptr(view) {
            state.snapshot = Arc::downgrade(view);
            state.engaged = view.entities.iter().any(|unit| unit.activity == Action::Attack);
            state.ranged.clear();
            state.ranged.resize(view.entities.len(), None);
            state.groups.clear();
            state.groups.extend(player.regiments.iter().map(|r| (r.id, (r.state, r.archetype))));
        }
        let engaged = state.engaged;
        let mut place = |root, children: &Children, lean, parts: &mut Query<Part>| {
            if lean == Vec3::ZERO {
                return;
            }
            let Ok(base) = roots.get(root) else { return };
            let weight = *base * planted(lean);
            for &id in children {
                if let Ok((_, local, _, _, mut world)) = parts.get_mut(id) {
                    world.set_if_neq(weight.mul_transform(*local));
                    state.posed.insert(id);
                    state.expired.remove(&id);
                }
            }
        };
        for (root, mark, actor, children) in &actors {
            if !mark.unit || mark.hp <= 0 {
                continue;
            }
            let balance = state.units.entry(root).or_insert_with(|| Balance::standing(mark.hp));
            // Casualties and fog can compact the sorted list at any tick.
            if view.entities.get(balance.slot).is_none_or(|unit| unit.id != mark.id) {
                let Ok(i) = view.entities.binary_search_by_key(&mark.id, |unit| unit.id) else {
                    continue;
                };
                balance.slot = i;
            }
            let i = balance.slot;
            let unit = &view.entities[i];
            if unit.activity == Action::Death
                || !player.is_visible(unit.x.div_euclid(1000), unit.y.div_euclid(1000))
            {
                continue;
            }
            let group = unit
                .regiment_id
                .and_then(|id| state.groups.get(&id).copied());
            let order = group.map(|g| g.0);
            let braced = order == Some(RegimentState::Braced);
            if balance.hp > mark.hp && now - balance.hit >= 0.35 {
                balance.direction = cues.impacts.push(mark.id).and_then(|direction| {
                    let rotation = roots.get(root).ok()?.rotation().inverse();
                    Some((rotation * Vec3::new(direction.x, 0., direction.y)).xz())
                });
            }
            balance.contact(mark.hp, now, braced);
            let saddle = actor.saddle();
            let charging = order == Some(RegimentState::Charging) && unit.activity == Action::Move;
            let blocked = order == Some(RegimentState::ChargeBlocked);
            let attacking = unit.activity == Action::Attack && !blocked;
            let Some((tag, material)) = children.into_iter().find_map(|&id| {
                let (_, _, clock, slot, _) = parts.get(id).ok()?;
                Some((clock.tag.value, &materials.get(slot.id())?.extension))
            }) else {
                continue;
            };
            let params = &material.params;
            if engaged && (params.waist > 0. || params.guard_atlas != 0)
                && let Ok(base) = roots.get(root)
            {
                state.clearance.add(root, base, params.waist > 0.5, attacking);
            }
            if !charging
                && !attacking
                && !blocked
                && !braced
                && saddle == Vec3::ZERO
                && balance.drive == Vec3::ZERO
                && now - balance.hit >= 0.35
            {
                if engaged && let Ok(base) = roots.get(root) {
                    state.crowd.add(base, mark.radius > 0.34, None);
                }
                continue;
            }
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
            let mut melee = false;
            let mut contact = None;
            let mut committed = 0.;
            let drive = if balance.recoil.is_some() {
                Vec3::ZERO
            } else if attacking {
                let ranged = group.is_some_and(|(_, kind)| kind == RegimentArchetype::Archer)
                    // The art key is shared by melee and ranged variants.
                    // Resolve only the actor that this seat presently sees.
                    || *state.ranged[i].get_or_insert_with(|| {
                        [&player.own_entities, &player.visible_enemies, &player.allied_entities]
                            .into_iter()
                            .find_map(|units| {
                                let i = units.binary_search_by_key(&mark.id, |e| e.id).ok()?;
                                player.resolved_defs.get(&units[i].def_id)
                            })
                            .and_then(|def| def.combat.as_ref())
                            .is_some_and(|combat| {
                                combat.weapons.iter().any(|w| w.projectile_speed_milli_per_tick > 0)
                            })
                    });
                melee = !ranged;
                let clip = params.clips[(tag & 7) as usize];
                let t = progress(tag, clip, clock, wrap.as_secs_f32());
                committed = commitment(t);
                let mut cut = accent(mark.id, t, mounted, ranged);
                // Courser takes already include the forehand extension.
                if params.guard_atlas == 5 {
                    cut.z = cut.z.min(0.);
                }
                if !ranged && !mounted {
                    let index = tag & 7;
                    let blade = index == params.cut;
                    let thrust = index == params.thrust;
                    cut += reach(t, blade, thrust);
                    if !view.observing
                        && unit.owner_id != player.player_id
                        && ((blade && (0.40..0.90).contains(&t))
                            || (thrust && (0.095..1.).contains(&t)))
                    {
                        // Match only the displayed attack clock of a currently
                        // visible enemy in the owner's contact below.
                        contact = Some(duel::Contact::Counter {
                            id: mark.id,
                            blade,
                            at: t,
                        });
                    } else if (blade || thrust)
                        && (0.38..0.94).contains(&t)
                        && let Some((lean, target)) = spacing::drive(view, unit, blade)
                    {
                        let adjust = spacing::shoulder(lean, material.tip_set)
                            * (rise(t, 0.38, 0.55) - rise(t, 0.65, 0.94));
                        cut.x += adjust.x;
                        cut.z += adjust.y;
                        contact = Some(duel::Contact::Own {
                            id: mark.id,
                            target,
                            blade,
                            tip_set: if thrust { material.tip_set } else { 0. },
                            at: t,
                        });
                        trace!(target: "empire_client::render::spacing", tick = view.tick, actor = mark.id, blade, phase = t, transfer = adjust.y, shoulder = adjust.x, "contact pose");
                    }
                }
                cut
            } else if charging && mounted {
                saddle + Vec3::new(0., 0.025, 0.111)
            } else if mounted {
                saddle
            } else if braced && unit.activity == Action::Idle {
                Vec3::new(0., 0.031, 0.064)
            } else {
                Vec3::ZERO
            };
            if let Some(contact) = contact {
                state.floor.add(
                    duel::Pose {
                        root,
                        drive,
                        committed,
                    },
                    contact,
                );
            } else {
                if engaged && let Ok(base) = roots.get(root) {
                    state.crowd.add(base, mounted, melee.then_some(duel::Pose { root, drive, committed }));
                    if melee {
                        continue;
                    }
                }
                place(
                    root,
                    children,
                    balance.pose(mark.id, now, dt, drive, committed),
                    &mut parts,
                );
            }
        }
        for pose in state.floor.arrange(view.tick, |id| roots.get(id).ok().copied()) {
            if let Ok(base) = roots.get(pose.root) {
                state.crowd.add(base, false, Some(pose));
            }
        }
        for duel::Pose { root, drive, committed } in state.crowd.resolve() {
            let Ok((_, mark, _, children)) = actors.get(root) else {
                continue;
            };
            let Some(balance) = state.units.get_mut(&root) else {
                continue;
            };
            place(
                root,
                children,
                balance.pose(mark.id, now, dt, drive, committed),
                &mut parts,
            );
        }
        state.clearance.resolve(dt, view.tick, |root, shift| {
            if !state.units.get(&root).is_some_and(|b| b.seen) { return; }
            let (Ok(base), Ok((_, mark, _, children))) = (roots.get(root), actors.get(root)) else { return };
            let pos = base.translation();
            let target = pos.xz() + shift;
            let shift = shift + (crate::battlefield::deck_lane(&field.document, pos.xz(), target, mark.radius) - target);
            let height = |x, z| crate::battlefield::deck_height(&field.document, x, z)
                .unwrap_or_else(|| crate::battlefield::ground_height(&field.document, x, z));
            let dy = height(pos.x + shift.x, pos.z + shift.y) - height(pos.x, pos.z);
            let offset = GlobalTransform::from_xyz(shift.x, dy.clamp(-0.08, 0.08), shift.y);
            for &id in children {
                if let Ok((_, local, pose, slot, mut world)) = parts.get_mut(id) {
                    let fresh = if !state.posed.insert(id) {
                        *world
                    } else if let Some(mat) = materials.get(slot.id())
                        && matches!(mat.extension.params.guard_atlas, 3 | 4 | 6)
                    {
                        let tag = pose.tag.value;
                        let clip = mat.extension.params.clips[(tag & 7) as usize];
                        let phase = progress(tag, clip, clock, wrap.as_secs_f32());
                        let lean = clearance::check_step(base, shift, phase);
                        (*base * planted(lean)).mul_transform(*local)
                    } else {
                        base.mul_transform(*local)
                    };
                    world.set_if_neq(offset * fresh);
                    state.expired.remove(&id);
                }
            }
        });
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
mod tests;
