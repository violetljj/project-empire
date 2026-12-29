//! A dark shaft against the sky, pale vanes over woods and a tilted bevel.
//! Only the segment seen by this seat: never paint a destination or leave
//! a wake after a crossing into fog.
use super::{
    Frame,
    impacts::{Filings, Impacts, Report},
    on_ground,
};
use crate::battlefield::{deck_height, water_surface};
use crate::marks::Relation;
use bevy::prelude::*;
use empire_contracts::generated::{
    ProjectileRenderState as Shot, ProjectileRenderStateKind as Kind,
};
mod sockets;
pub(super) use sockets::Muzzles;

const MAX_VISIBLE: usize = 128;

fn sample(shot: &Shot, alpha: f32) -> (Vec3, Vec3) {
    let point = Vec3::new(shot.x as f32, shot.z as f32, shot.y as f32) / 1_000.;
    let movement = Vec3::new(shot.vx as f32, shot.vz as f32, shot.vy as f32) / 1_000.;
    (point - movement, point - movement * (1. - alpha))
}

/// Only the head moves on the observed segment. The shaft extends backwards
/// a little beyond it; when that extra length grazes fog, omit the extension.
fn shaft(
    start: Vec3,
    head: Vec3,
    direction: Vec3,
    length: f32,
    visible: impl Fn(i32, i32) -> bool,
) -> Vec3 {
    let tail = head - direction * length;
    let clear = |p: Vec3| {
        let lo = p.min(head).floor().as_ivec3();
        let hi = p.max(head).floor().as_ivec3();
        (lo.z..=hi.z).all(|z| (lo.x..=hi.x).all(|x| visible(x, z)))
    };
    // The prior sample was visible *then*. A closing fog edge may cover
    // it now, or the interpolated head may cross an unseen corner.
    if clear(tail) {
        tail
    } else if clear(start) {
        start
    } else {
        head
    }
}

// Keep the silhouette at play height, not a fixed screen-space icon.
fn half_width(height: f32) -> f32 {
    (height * 0.00071).clamp(0.0036, 0.021)
}

pub(super) fn draw(impacts: &mut Impacts, frame: &Frame, alpha: f32, muzzles: &mut Muzzles) {
    let view = frame.view;
    let Some(player) = view.player_view.as_deref() else {
        return;
    };
    let mut drawn = 0;
    let height = frame.span;
    let w = half_width(height);
    // The authored arrow measures 0.391 and the quarrel 0.281 at the
    // last held key. At inspection distance keep those same proportions.
    let distant = ((height - 6.) / 14.).clamp(0., 1.);
    for shot in &view.projectiles {
        let (start, raw) = sample(shot, alpha);
        if !frame.in_shot(raw, 4.5) {
            continue;
        }
        let movement = Vec3::new(shot.vx as f32, shot.vz as f32, shot.vy as f32) * 0.001;
        let issued = muzzles.issued(shot.id);
        let nock = issued.map(|(nock, _)| nock);
        let kind = nock.map_or(shot.kind, |n| n.appearance(shot.kind));
        let measured = |fallback| {
            nock.filter(|n| n.kind == kind)
                .map_or(fallback, |n| n.shaft.length())
        };
        let length = match kind {
            Kind::Spear => measured(0.744) + 0.30 * distant,
            Kind::Axe => measured(0.26) + 0.21 * distant,
            Kind::Arrow => measured(0.403) + 0.235 * distant,
            Kind::Bolt => measured(0.299) + 0.171 * distant,
            Kind::Boulder | Kind::Cannonball => 0.37,
            Kind::FireStream => 1.12,
        };
        let Some(sockets::Segment {
            head,
            direction,
            length,
            powder,
        }) = muzzles.place(shot.id, kind, raw, movement, length, alpha)
        else {
            continue;
        };
        let start = head - direction * head.distance(start).min(length);
        let tail = shaft(start, head, direction, length, |x, z| {
            player.is_visible(x, z)
        });
        if tail.distance_squared(head) < 0.001 {
            continue;
        }
        // A bridge sits above the underlying river in the simulation.
        let lift = Vec3::Y
            * deck_height(&frame.field.document, head.x, head.z)
                .map_or(0., |y| (y + 0.38 - head.y.min(tail.y)).max(0.));
        let shot_phase = ((shot.id as u32).wrapping_mul(0x9e37_79b9) >> 16) as f32
            * (std::f32::consts::TAU / 65536.);
        let phase = if let Some((weapon, tick)) = issued
            && weapon.kind == Kind::Axe
            && kind == Kind::Axe
        {
            // Start the short haft at the angle of the wrist. The bit
            // turns from this witnessed release, never from a random id.
            let angle = weapon.shaft.xz().length().atan2(weapon.shaft.y);
            let age = (view.tick.saturating_sub(tick) as f32 - (1. - alpha)).max(0.);
            angle + age * std::f32::consts::FRAC_PI_4
        } else {
            ((view.tick % 8) as f32 + alpha) * std::f32::consts::FRAC_PI_4 + shot_phase
        };
        if let Some(report) = powder {
            impacts.fire(frame, report);
        }
        let flight = Flight {
            musket: powder.is_some_and(|r| r.small),
            tail: tail + lift,
            head: head + lift,
            phase,
            w: match kind {
                Kind::Arrow | Kind::Bolt => w,
                Kind::Spear => w.max(0.005),
                _ => w.max(0.007),
            },
            hostile: Relation::of(view, shot.owner_id) == Relation::Hostile,
        };
        flight.paint(&mut impacts.filings, frame, kind);
        drawn += 1;
        if drawn == MAX_VISIBLE {
            break;
        }
    }
}

// Turn in the vertical plane of the observed segment. Both corners of the
// flared bit stay inside the horizontal interval already checked for fog.
fn axe(tail: Vec3, head: Vec3, phase: f32) -> [Vec3; 4] {
    let mid = tail.midpoint(head);
    let flat = (head - tail) * Vec3::new(1., 0., 1.);
    let rise = Vec3::Y * head.distance(tail);
    let (s, c) = phase.sin_cos();
    let haft = flat * s + rise * c;
    let bit = flat * c - rise * s;
    [
        mid - haft * 0.48,
        mid + haft * 0.29,
        mid + haft * 0.45 + bit * 0.18,
        mid + haft * 0.12 + bit * 0.22,
    ]
}

struct Flight {
    tail: Vec3,
    head: Vec3,
    phase: f32,
    w: f32,
    hostile: bool,
    musket: bool,
}

const WOOD: Vec4 = Vec4::new(0.047, 0.027, 0.017, 1.);
const BRASS: Vec4 = Vec4::new(1.51, 1.05, 0.48, 1.);

impl Flight {
    fn paint(&self, metal: &mut Filings, frame: &Frame, kind: Kind) {
        let Self {
            tail,
            head,
            phase,
            w,
            hostile,
            musket,
        } = *self;
        let at = |t| tail.lerp(head, t);
        let feather = if hostile {
            Vec4::new(0.61, 0.117, 0.042, 0.98)
        } else {
            Vec4::new(0.39, 0.61, 0.83, 0.98)
        };
        let edge = if hostile {
            BRASS
        } else {
            Vec4::new(1.42, 1.57, 1.66, 1.)
        };
        let half = |a, b| Vec2::new(a, b) * w;
        if !frame.reduced && kind != Kind::FireStream {
            self.shadow(metal, frame, kind);
        }
        match kind {
            Kind::Axe => {
                let [butt, eye, toe, heel] = axe(tail, head, phase);
                metal.ribbon(frame, butt, eye, half(1.2, 1.65), WOOD, feather);
                metal.ribbon(frame, eye, toe, half(1.3, 3.4), WOOD, edge);
                metal.ribbon(frame, eye, heel, half(1.5, 3.7), WOOD, edge);
                metal.ribbon(frame, toe, heel, half(2.1, 2.8), edge, BRASS);
            }
            Kind::FireStream => metal.siphon(frame, tail, head, phase),
            Kind::Boulder | Kind::Cannonball => {
                // Two cut faces and a rolling bevel in the camera plane.
                let rock = kind == Kind::Boulder;
                let radius = if rock {
                    0.153
                } else if musket {
                    (1.57 * w).max(0.017)
                } else {
                    0.078
                };
                let up = frame.eye.cross(frame.right);
                let (s, c) = phase.sin_cos();
                let axis = if rock {
                    (up * c + frame.right * s) * 0.36 + up
                } else {
                    up
                };
                let centre = head;
                let p = |t: f32| centre + axis.normalize() * (t * radius);
                let dim = Vec4::new(0.012, 0.010, 0.008, 1.);
                let mid = if rock {
                    Vec4::new(0.15, 0.126, 0.095, 1.)
                } else {
                    Vec4::new(0.055, 0.059, 0.064, 1.)
                };
                metal.ribbon(
                    frame,
                    p(-1.),
                    p(-0.35),
                    Vec2::new(0.32, 0.98) * radius,
                    dim,
                    dim,
                );
                metal.ribbon(
                    frame,
                    p(-0.35),
                    p(0.51),
                    Vec2::new(0.98, 0.89) * radius,
                    dim,
                    mid,
                );
                metal.ribbon(
                    frame,
                    p(0.51),
                    p(0.94),
                    Vec2::new(0.89, 0.31) * radius,
                    mid,
                    mid.lerp(edge, 0.48),
                );
            }
            Kind::Arrow | Kind::Bolt | Kind::Spear => {
                let spear = kind == Kind::Spear;
                let width = if spear { 1.41 } else { 1. };
                // A tapered, short wake starts under the vanes. Vary the
                // specular catch per projectile, not per display frame.
                if !frame.reduced && w > 0.006 {
                    metal.ribbon(
                        frame,
                        tail,
                        at(0.82),
                        half(0., 2.1),
                        feather.with_w(0.),
                        edge.with_w(0.115),
                    );
                }
                metal.ribbon(frame, tail, at(0.90), half(1.16, 0.89) * width, WOOD, WOOD);
                if !spear {
                    metal.ribbon(
                        frame,
                        tail,
                        at(0.22),
                        half(2.31, 0.85),
                        feather,
                        feather.lerp(WOOD, 0.59),
                    );
                }
                let catch = if frame.reduced {
                    0.
                } else {
                    phase.sin().max(0.).powi(4)
                };
                let barb = at(if spear { 0.76 } else { 0.87 });
                let shoulder = at(if spear { 0.89 } else { 0.914 });
                let tip = edge * (1. + 0.68 * catch);
                let tall = if spear { 3.1 } else { 1.83 + 0.61 * catch };
                metal.ribbon(frame, barb, shoulder, half(0.62, tall), WOOD, edge);
                metal.ribbon(frame, shoulder, head, half(tall, 0.), edge, tip.with_w(1.));
            }
        }
    }

    fn shadow(&self, metal: &mut Filings, frame: &Frame, kind: Kind) {
        let heavy = !self.musket && matches!(kind, Kind::Boulder | Kind::Cannonball);
        let head = on_ground(frame.field, self.head.xz());
        let h = (self.head.y - head.y).max(0.);
        if h > 3.4 || water_surface(&frame.field.document, head.x, head.z).is_some() {
            return;
        }
        let tail = on_ground(frame.field, self.tail.xz());
        if (head.y - tail.y).abs() > 0.19 {
            return;
        }
        let span = if heavy { 0.10 } else { self.w * 1.59 };
        let k = if heavy { 0.49 } else { 0.29 };
        let shade = Vec4::new(0.017, 0.011, 0.01, k * (1. - h / 3.4));
        metal.ribbon(
            frame,
            tail,
            head,
            Vec2::new(0.31, 1.) * span,
            shade.with_w(0.),
            shade,
        );
    }
}

#[test]
fn shaft_stays_fine_when_zooming_in_and_never_becomes_an_icon() {
    assert_eq!(half_width(5.), 0.0036);
    assert!(half_width(18.) > half_width(12.));
    assert_eq!(half_width(84.), 0.021);
}

#[test]
fn turning_bit_never_extends_into_unobserved_tiles() {
    let a = Vec3::new(1.99, 0.3, 3.99);
    let b = Vec3::new(1.51, 0.7, 3.8);
    for step in 0..64 {
        for p in axe(a, b, step as f32 * std::f32::consts::TAU / 64.) {
            assert!((b.x..=a.x).contains(&p.x) && (b.z..=a.z).contains(&p.z));
        }
    }
}

#[test]
fn interpolated_arrow_follows_the_observed_arc_without_passing_the_last_sample() {
    let shot = Shot {
        id: 1,
        owner_id: 1,
        kind: Kind::Arrow,
        x: 2_000,
        y: 3_000,
        z: 1_000,
        vx: 500,
        vy: -250,
        vz: -500,
    };
    let (start, mid) = sample(&shot, 0.5);
    assert_eq!(start, Vec3::new(1.5, 1.5, 3.25));
    assert_eq!(mid, Vec3::new(1.75, 1.25, 3.125));
    assert_eq!(sample(&shot, 1.).1, Vec3::new(2., 1., 3.));
}

#[test]
fn a_long_shaft_cannot_poke_back_into_fog() {
    let head = Vec3::new(2.2, 1., 3.5);
    let start = head - Vec3::X * 0.1;
    let tail = shaft(start, head, Vec3::X, 0.73, |x, _| x >= 2);
    assert_eq!(tail, start);
    assert!(shaft(start, head, Vec3::X, 0.73, |_, _| true).x < 2.);
    assert_eq!(
        shaft(head - Vec3::X, head, Vec3::X, 0.73, |x, _| x >= 2),
        head
    );
    assert_eq!(shaft(start, head, Vec3::X, 0.73, |x, _| x != 2), head);
}
