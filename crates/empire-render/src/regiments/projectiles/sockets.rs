//! Release at the visible weapon, not at the simulation capsule. Latch the
//! displayed root through the draw, then let the archer move independently.
//! We have no target, range, future vector or privileged ballistic data.
use super::{Kind, Report};
use crate::regiments::equipment::{Fittings, Grip};
use crate::vat::{Battery, Nock};
use crate::{
    actors::{ActorMark, UnitPoses},
    battlefield::settlement::Plot,
};
use bevy::prelude::*;
use empire_contracts::generated::SIM_TPS;
use empire_host::runner::{Launch, WorldView};
use std::collections::HashMap;

#[derive(Default)]
pub(crate) struct Muzzles {
    shots: HashMap<i32, Socket>,
    tick: Option<u32>,
}

enum Mouth {
    Tip(Vec3, f32),
    Hand(Nock),
    Wall(Vec2, f32, f32, Option<crate::building_atlas::Gallery>),
    Opening(Vec3),
    Deck(Battery, usize),
}

struct Socket {
    launch: Launch,
    pose: Transform,
    mouth: Mouth,
    grip: Grip,
    first: Option<Vec3>,
    nozzle: Option<Vec3>,
    seen: u32,
}

pub(super) struct Segment {
    pub head: Vec3,
    pub direction: Vec3,
    pub length: f32,
    pub powder: Option<Report>,
}

const LANES: [f32; 7] = [0., -1., 1., -2., 2., -3., 3.];

impl Muzzles {
    pub(crate) fn observe(
        &mut self,
        view: &WorldView,
        poses: &UnitPoses,
        actors: &Query<(&ActorMark, &Transform, Option<&Plot>)>,
        fittings: &Fittings,
    ) {
        if view.launches.is_empty() {
            if !self.shots.is_empty() {
                self.shots.clear();
            }
            self.tick = None;
            return;
        }
        let fresh = self.tick.replace(view.tick) != Some(view.tick);
        let mut batch = None;
        let mut lane = 0;
        for &launch in &view.launches {
            if batch == Some((launch.source, launch.tick)) {
                lane += 1;
            } else {
                batch = Some((launch.source, launch.tick));
                lane = 0;
            }
            if let Some(socket) = self.shots.get_mut(&launch.shot)
                && launch == socket.launch
            {
                let draw = launch.tick == view.tick
                    || (socket.seen == launch.tick && view.tick.saturating_sub(launch.tick) == 1);
                socket.seen = view.tick;
                if !draw {
                    // Keep the front of the jet ballistic, but the feed
                    // hose still heaves and travels with a moving hull.
                    if socket.nozzle.is_some()
                        && let Mouth::Deck(rig, _) = socket.mouth
                        && let Some(root) = poses.root(launch.source)
                        && let Ok((_, at, _)) = actors.get(root)
                    {
                        let (deck, phase) = fittings.deck(root, *at);
                        socket.nozzle = Some(deck.transform_point(rig.pump(phase)));
                    }
                    continue;
                }
                // Include the last interpolated fraction of the turn.
                if let Some(root) = poses.root(launch.source)
                    && let Ok((_, at, _)) = actors.get(root)
                {
                    socket.pose = if matches!(socket.mouth, Mouth::Deck(..)) {
                        fittings.deck(root, *at).0
                    } else {
                        *at
                    };
                    socket.grip = fittings.read(root);
                }
                continue;
            }
            // Late streaming, a cut to another seat, or resuming a save in
            // mid-flight must not snap the missile to today's shooter.
            if view.tick.saturating_sub(launch.tick) > 1 {
                continue;
            }
            let Ok(index) = view.entities.binary_search_by_key(&launch.source, |e| e.id) else {
                continue;
            };
            let e = &view.entities[index];
            let Some(root) = poses.root(e.id) else {
                continue;
            };
            let Ok((mark, at, plot)) = actors.get(root) else {
                continue;
            };
            let Some(key) = view.model_ids.get(e.model_index as usize) else {
                continue;
            };
            let side = LANES[lane % LANES.len()];
            let mouth = if let Some(plot) = plot {
                let ledge = match plot.role() {
                    "castle" | "town_center" => 0.51,
                    "harbor" | "dock" => 0.38,
                    _ => 0.66,
                };
                Mouth::Wall(plot.half, mark.height * ledge, side, fittings.gallery(root))
            } else if let Some((_, bake)) = poses.unit(e) {
                if let Some(nock) = bake.release_tip(side) {
                    Mouth::Hand(nock)
                } else if let Some(p) = crate::siege_life::release_socket(key, side) {
                    Mouth::Tip(p, 0.)
                } else if let Some(battery) = bake.battery {
                    Mouth::Deck(battery, lane)
                } else if view
                    .player_view
                    .as_ref()
                    .and_then(|v| v.resolved_defs.get(key.as_str()))
                    .is_some_and(|d| d.tags.iter().any(|t| t == "ship"))
                {
                    // A replacement rig with no verified socket must not
                    // shoot from the top of its sail or an imagined rail.
                    continue;
                } else {
                    // Nonstandard legacy takes: shoulder and forearm measured
                    // against this actual figure rather than world elevation.
                    Mouth::Tip(Vec3::new(-0.06, bake.bounds.1.y * 0.72, 0.36), 0.)
                }
            } else {
                continue;
            };
            self.shots.insert(
                launch.shot,
                Socket {
                    launch,
                    pose: if matches!(mouth, Mouth::Deck(..)) {
                        fittings.deck(root, *at).0
                    } else {
                        *at
                    },
                    mouth,
                    grip: fittings.read(root),
                    first: None,
                    nozzle: None,
                    seen: view.tick,
                },
            );
        }
        if fresh {
            self.shots.retain(|_, item| item.seen == view.tick);
        }
    }

    pub(super) fn issued(&self, shot: i32) -> Option<(Nock, u32)> {
        let socket = self.shots.get(&shot)?;
        match socket.mouth {
            Mouth::Hand(nock) => Some((nock, socket.launch.tick)),
            _ => None,
        }
    }

    pub(super) fn place(
        &mut self,
        shot: i32,
        kind: Kind,
        raw: Vec3,
        delta: Vec3,
        length: f32,
        alpha: f32,
    ) -> Option<Segment> {
        if let Some(socket) = self.shots.get_mut(&shot) {
            // The later arc is not the take-off velocity. Holding this
            // sample keeps the handoff continuous as vertical speed changes.
            // The first moving observation can be missing after a
            // camera cut. Don't use a later bearing as the initial arc.
            if socket.first.is_none() && socket.seen <= socket.launch.tick.saturating_add(1) {
                let axis = delta.try_normalize()?;
                socket.first = Some(delta);
                if kind == Kind::FireStream
                    && let Mouth::Deck(rig, _) = socket.mouth
                {
                    socket.nozzle = Some(socket.pose.transform_point(rig.pump(0.)));
                }
                if let Mouth::Wall(half, _, side, ref mut gallery) = socket.mouth
                    && let Some(shape) = gallery.take()
                    && let Some(p) = shape.opening(
                        (socket.pose.rotation.inverse() * axis)
                            .xz()
                            .normalize_or(Vec2::Y),
                        half,
                        side,
                    )
                {
                    socket.mouth = Mouth::Opening(p);
                }
                let source = match socket.mouth {
                    Mouth::Hand(..) => "hand",
                    Mouth::Tip(..) => "gear",
                    Mouth::Wall(..) => "plot",
                    Mouth::Opening(_) => "gallery",
                    Mouth::Deck(rig, _) if rig.broadside() => "broadside",
                    Mouth::Deck(..) => "prow",
                };
                trace!(target: "empire_client::render::muzzle",
                        "release id={shot} tick={} actor={} from={source} kind={kind:?} step={delta:?}",
                        socket.launch.tick, socket.launch.source);
            }
            if socket.first.is_some() {
                return socket.place(kind, raw, delta, length, alpha);
            }
        }
        Some(Segment {
            head: raw,
            direction: delta.try_normalize()?,
            length,
            powder: None,
        })
    }
}

impl Socket {
    fn place(
        &self,
        kind: Kind,
        raw: Vec3,
        delta: Vec3,
        length: f32,
        alpha: f32,
    ) -> Option<Segment> {
        let [x, z, y] = self.launch.origin;
        let origin = Vec3::new(x as f32, y as f32, z as f32) * 0.001;
        let axis = delta.try_normalize()?;
        let pose = &self.pose;
        let forward = pose.rotation
            * match self.mouth {
                Mouth::Hand(nock) => {
                    // The same rigid turn as the hand and stock. Preserve
                    // the full local obliquity of a saddle bow or dart.
                    let shaft = nock.shaft.normalize_or(Vec3::Z);
                    self.grip.weapon(shaft, nock.mounted)
                        - self.grip.weapon(Vec3::ZERO, nock.mounted)
                }
                _ => Vec3::Z,
            };
        let first = self.first.unwrap_or(delta);
        let aim = (pose.rotation.inverse() * first).xz().normalize_or(Vec2::Y);
        let (local, handoff) = match self.mouth {
            Mouth::Hand(nock) => (
                self.grip.weapon(nock.tip, nock.mounted),
                nock.delay * SIM_TPS as f32,
            ),
            Mouth::Tip(p, delay) => (p, delay * SIM_TPS as f32),
            Mouth::Opening(p) => (p, 0.),
            Mouth::Wall(half, h, ..) => {
                // Intersect the first *observed* heading with the firing
                // gallery. A static tower never turns its front to shoot.
                let reach = (aim.abs() / half.max(Vec2::splat(0.12)))
                    .max_element()
                    .recip();
                (
                    Vec3::new(aim.x, 0., aim.y) * (0.88 * reach) + Vec3::Y * h,
                    0.,
                )
            }
            Mouth::Deck(rig, lane) => {
                let mut outlet = rig.outlet(lane);
                // Use the near bank if a shot has already gone during
                // the turn. A small zero crossing must not flip banks.
                if rig.broadside() && aim.x < -0.20 {
                    outlet.x = -outlet.x;
                }
                (outlet, 0.)
            }
        };
        let steps = self.seen.saturating_sub(self.launch.tick) as f32;
        let elapsed = steps - (1. - alpha);
        if elapsed < handoff {
            return None;
        }
        let socket = pose.transform_point(local);
        let step = delta.xz().length();
        let span = ((raw - origin).xz().length() - first.xz().length() * handoff).max(0.);
        // Decay along observed *distance*. Limiting the maximum derivative
        // keeps even a wide tower opening from pulling the arrow backwards.
        let shift = socket - origin - first * handoff;
        // A nocked arrow is already half a tile ahead of the capsule and
        // below its flight datum. Catching both offsets in the first tile
        // made the tail flick upward as if the shaft had hit a ramp. Share
        // that correction over the ascent and start matching speed at once.
        let bow = matches!(self.mouth, Mouth::Hand(..));
        let (scale, runway, bias) = if bow {
            (3.65, 2.80, 0.95)
        } else {
            (2.32, 1.35, 2.)
        };
        let reach = (shift.xz().length() * scale)
            .max(shift.y.abs() * 1.37)
            .max(runway);
        let u = (span / reach).clamp(0., 1.);
        // A parabolic arc observed at 20 Hz is not a staircase of straight
        // arrows. Recover the change of vertical speed from two *past*
        // secants, never from range or a target. Keep both endpoints exact.
        let curve = (delta.y - first.y) / (steps - 1.).max(1.);
        let arc = Vec3::Y * curve;
        let mut head =
            raw + arc * (0.5 * alpha * (alpha - 1.)) + shift * ((1. - u).powi(2) * (1. + bias * u));
        let slope = (1. - u) * (2. - bias + 3. * bias * u);
        let mut velocity = delta + arc * (alpha - 0.5) - shift * (slope * step / reach);
        // Match the velocity, not just the point. The tip must slide down
        // the last visible shaft before taking the steeper, observed arc.
        // A rational falloff keeps the bend local and spreads the recovery
        // across the rest of the runway. Both offset and slope vanish at 1.
        let initial = first.xz().length();
        if bow
            && u < 1.
            && initial > 0.001
            && matches!(kind, Kind::Arrow | Kind::Bolt | Kind::Spear)
            && forward.dot(first.normalize_or(axis)) > 0.65
        {
            let start = first - shift * ((2. - bias) * initial / reach);
            let target = forward * (start.xz().length() / forward.xz().length().max(0.1));
            let guide = ((target - start) / initial).clamp_length_max(0.7);
            let trail = (1. - u).powi(2) * (1. + 2. * u);
            let fade = (1. + 9. * u).recip();
            head += guide * (span * fade * trail);
            velocity += guide * (step * fade * (fade * trail - 6. * u * u * (1. - u)));
        }
        let tangent = velocity.normalize_or(axis);
        let loose = (span / if bow { 0.72 } else { 0.56 }).clamp(0., 1.);
        let orient = matches!(self.mouth, Mouth::Hand(..) | Mouth::Tip(..))
            && matches!(kind, Kind::Arrow | Kind::Bolt | Kind::Spear | Kind::Axe)
            && forward.dot(axis) > 0.32;
        let direction = if orient {
            forward
                .lerp(tangent, loose * loose * (3. - 2. * loose))
                .normalize_or(tangent)
        } else {
            tangent
        };
        let start = match self.mouth {
            Mouth::Hand(nock) if nock.kind == kind && nock.shaft != Vec3::ZERO => {
                nock.shaft.length()
            }
            _ => match kind {
                Kind::Arrow => 0.41,
                Kind::Bolt => 0.31,
                Kind::FireStream => 0.06,
                _ => length,
            },
        };
        // A pressurised jet stays attached to the valve for the first
        // quarter second. Follow the actual visible span rather than
        // throwing an arrow-length ball of fire out of the pipe.
        let (direction, length) =
            if kind == Kind::FireStream && matches!(self.mouth, Mouth::Deck(..)) {
                let flow = head - self.nozzle.unwrap_or(socket);
                (flow.normalize_or(direction), flow.length().min(2.42))
            } else {
                (direction, start.lerp(length, loose))
            };
        // A projecting flame must not grow back through the bow. Likewise
        // grow an arrow *out* of a firing port, not in front of the wall.
        let length = if matches!(
            self.mouth,
            Mouth::Deck(..) | Mouth::Wall(..) | Mouth::Opening(_)
        ) {
            length.min(head.distance(self.nozzle.unwrap_or(socket)) + 0.039)
        } else {
            length
        };
        // Field guns already have a modelled pan and crew. Only the
        // unserved firearms, bastions and naval guns need this flash.
        let powder =
            (kind == Kind::Cannonball && !matches!(self.mouth, Mouth::Tip(..))).then_some(Report {
                id: self.launch.shot,
                tick: self.launch.tick,
                muzzle: socket,
                direction: first.normalize_or(axis),
                small: matches!(self.mouth, Mouth::Hand(..)),
            });
        Some(Segment {
            head,
            direction,
            length,
            powder,
        })
    }
}

#[cfg(test)]
mod tests;
