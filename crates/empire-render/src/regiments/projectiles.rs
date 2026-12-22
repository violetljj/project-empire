//! A short shaft with a light leading edge reads at strategy zoom. Nothing
//! persists or predicts a hit: a spent shot or a fog transition erases it.
use super::RegimentGizmos;
use crate::battlefield::deck_height;
use bevy::camera::primitives::{Frustum, Sphere};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::{ProjectileRenderState as Shot, ProjectileRenderStateKind as Kind};
use crate::marks::Relation;
use empire_host::runner::WorldView;

const MAX_VISIBLE: usize = 96;
const WARM_EDGE: Color = Color::linear_rgb(1.52, 1.21, 0.78);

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

pub(super) fn draw(
    gizmos: &mut Gizmos<RegimentGizmos>,
    field: &BattlefieldMap,
    view: &WorldView,
    alpha: f32,
    frustum: &Frustum,
) {
    let Some(player) = view.player_view.as_deref() else {
        return;
    };
    let mut drawn = 0;
    for shot in &view.projectiles {
        let (start, head) = sample(shot, alpha);
        if !frustum.intersects_sphere(
            &Sphere {
                center: head.into(),
                radius: 1.,
            },
            true,
        ) {
            continue;
        }
        let movement = Vec3::new(shot.vx as f32, shot.vz as f32, shot.vy as f32);
        let Some(direction) = movement.try_normalize() else {
            continue;
        };
        let length = match shot.kind {
            Kind::Spear => 0.87,
            Kind::Arrow => 0.73,
            Kind::Bolt => 0.56,
            Kind::Boulder | Kind::Cannonball => 0.42,
            Kind::FireStream => 0.93,
        };
        let tail = shaft(start, head, direction, length, |x, z| {
            player.is_visible(x, z)
        });
        if tail.distance_squared(head) < 0.001 {
            continue;
        }
        // The simulation uses the river tile's elevation; the actors on a
        // bridge stand higher. Lift the whole shaft together at deck level.
        let lift = Vec3::Y
            * deck_height(&field.document, head.x, head.z)
                .map_or(0., |deck| (deck + 0.38 - head.y.min(tail.y)).max(0.));
        let (tail, head) = (tail + lift, head + lift);
        let hostile = Relation::of(view, shot.owner_id) == Relation::Hostile;
        paint(gizmos, shot.kind, tail, head, hostile);
        drawn += 1;
        if drawn == MAX_VISIBLE {
            break;
        }
    }
}

fn paint(gizmos: &mut Gizmos<RegimentGizmos>, kind: Kind, tail: Vec3, head: Vec3, hostile: bool) {
    let timber = Color::srgba(0.21, 0.14, 0.09, 0.88);
    let (feather, point) = if hostile {
        (
            Color::srgba(0.85, 0.31, 0.15, 0.68),
            Color::srgb(1., 0.70, 0.39),
        )
    } else {
        (
            Color::srgba(0.76, 0.86, 0.93, 0.61),
            Color::srgb(1., 0.95, 0.77),
        )
    };
    match kind {
        Kind::FireStream => {
            gizmos.line_gradient(
                tail,
                head,
                Color::srgba(0.84, 0.17, 0.06, 0.15),
                Color::srgb(1., 0.65, 0.16),
            );
        }
        Kind::Boulder | Kind::Cannonball => {
            // A compact, dark mass capped by a sunlit edge, not an oversized arrow.
            let lift = Vec3::Y * if kind == Kind::Boulder { 0.1 } else { 0.06 };
            gizmos.line_gradient(tail, head, feather, timber);
            gizmos.line_gradient(tail.lerp(head, 0.48) + lift, head + lift, timber, point);
        }
        Kind::Arrow | Kind::Spear | Kind::Bolt => {
            let shoulder = tail.lerp(head, 0.59);
            gizmos.line_gradient(tail, shoulder, feather, timber);
            // A glint travels with the head, not where a target might be.
            // The short bevel stays strictly within the observed segment.
            if head.distance_squared(tail) > 0.16 {
                let edge = tail.lerp(head, 0.84);
                gizmos.line_gradient(shoulder, edge, timber, point);
                gizmos.line_gradient(edge, head, point, WARM_EDGE);
            } else {
                gizmos.line_gradient(shoulder, head, timber, point);
            }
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
    assert_eq!(shaft(head - Vec3::X, head, Vec3::X, 0.73, |x, _| x >= 2), head);
    assert_eq!(shaft(start, head, Vec3::X, 0.73, |x, _| x != 2), head);
}
