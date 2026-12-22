//! A map jump is a request to look, not an order or network signal.
//! Remember the point the player chose, never an entity at that point.
use super::{PlacementGizmos, contact::Rim, on_ground};
use bevy::prelude::*;
use empire_client_core::{
    BattlefieldMap, InputPresentation, PlayerSettings, presentation::MapLocator,
};

const DURATION: f32 = 5.5;

#[derive(Default)]
pub(super) struct Sight {
    since: f32,
    point: Option<Vec2>,
    receipt: Option<u32>,
}

fn colour(age: f32) -> Option<(Color, Color)> {
    if !(0.0..DURATION).contains(&age) {
        return None;
    }
    let a = ((DURATION - age) * 1.6).min(1.);
    Some((
        Color::srgba(1., 0.90, 0.59, a),
        Color::srgba(0.09, 0.05, 0.01, a * 0.93),
    ))
}

pub(super) fn draw(
    field: Option<Res<BattlefieldMap>>,
    request: Res<MapLocator>,
    input: Option<Res<InputPresentation>>,
    camera: Query<(&GlobalTransform, &Camera, &Projection), With<Camera3d>>,
    (time, settings): (Res<Time>, Option<Res<PlayerSettings>>),
    mut sight: Local<Sight>,
    mut pen: Gizmos<PlacementGizmos>,
) {
    let (Some(field), Some(input)) = (field, input) else {
        sight.point = None;
        return;
    };
    let now = time.elapsed_secs();
    let receipt = input.order_echoes().last().map(|e| e.seq);
    if request.is_changed() {
        sight.point = request.0;
        sight.since = now;
        sight.receipt = receipt;
    }
    if field.is_changed() || receipt != sight.receipt || input.placement_def_id().is_some() {
        sight.point = None;
    }
    let Some(point) = sight.point else { return };
    let size = Vec2::new(field.document.width as f32, field.document.height as f32);
    if !point.is_finite() || point.min_element() < 0. || point.cmpge(size).any() {
        return;
    }
    let age = now - sight.since;
    let Some((gold, shade)) = colour(age) else {
        sight.point = None;
        return;
    };
    let high = settings.as_ref().is_some_and(|s| s.high_contrast);
    let distance = if settings.as_ref().is_some_and(|s| s.reduced_effects) {
        0.
    } else {
        7. * (1. - age / 0.24).max(0.).powi(2)
    };
    let centre = on_ground(&field, point.x, point.y);
    // Keep the diamond legible at both zoom limits. The dark outer rule
    // and ivory inner rule have separate radii; overlapping marks at the
    // same depth can obscure one another. The centre stays free for aiming.
    let view = camera.single().ok();
    let unit = Rim::new(view).width / 1.38;
    let (right, up) = view.map_or((Vec3::X, Vec3::Y), |(cam, _, _)| (*cam.right(), *cam.up()));
    for (axis, tangent) in [(right, up), (-right, up), (up, right), (-up, right)] {
        for (radius, ink) in [(24., shade), (21., gold)] {
            let apex = centre + axis * (unit * (radius + distance));
            let side = apex - axis * (unit * 8.);
            let span = tangent * (unit * 8.);
            pen.linestrip([side - span, apex, side + span], ink);
            if high {
                pen.line(apex + axis * (unit * 3.), apex + axis * (unit * 8.), ink);
            }
        }
    }
}

#[test]
fn location_hint_expires_without_polling_a_target() {
    assert!(colour(0.).is_some());
    assert!(colour(3.).is_some());
    assert!(colour(DURATION).is_none());
    assert!(colour(-1.).is_none());
}
