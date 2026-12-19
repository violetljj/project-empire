//! Selected feet follow the ground and the bridge surface, not a screen-space
//! overlay. The command flash remains independent of simulation and pathfinding.
use super::{WARM, on_ground};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::sync::LazyLock;

#[derive(Default, Reflect, GizmoConfigGroup)]
pub(super) struct Footmarks;

pub(super) fn tint(map: &BattlefieldMap, owner: Option<i32>, count: usize, open: f32) -> Color {
    use crate::lab::TEAM_COLOURS;
    let seat = map.seats.iter().find(|s| Some(s.player_id) == owner);
    let tint = seat.map_or(WARM, |s| {
        TEAM_COLOURS[s.color_index.max(0) as usize % TEAM_COLOURS.len()]
    });
    let c = tint.to_srgba();
    // Keep enough of the seat colour to identify the army on pale stone.
    // A light wash of ivory keeps even dark standards visible in shade.
    let opacity = if count > 5 { 0.76 } else { 0.88 };
    Color::srgba(
        c.red * 0.51 + 0.49,
        c.green * 0.51 + 0.48,
        c.blue * 0.51 + 0.47,
        opacity * (1.0 - 0.42 * open),
    )
}

pub(super) fn ring(ink: &mut Gizmos<Footmarks>, map: &BattlefieldMap, at: Vec2, radius: f32, tint: Color) {
    // Use a tangent plane for the small footprint. Four terrain taps, not
    // one per segment. A river bank cannot tip the ring off a bridge deck.
    static RIM: LazyLock<[Vec2; 21]> =
        LazyLock::new(|| std::array::from_fn(|i| Vec2::from_angle((i % 20) as f32 * std::f32::consts::TAU / 20.)));
    let base = on_ground(map, at.x, at.y);
    let slope = |axis| {
        let p: Vec2 = at + axis * radius;
        let q: Vec2 = at - axis * radius;
        let rise = on_ground(map, p.x, p.y).y - on_ground(map, q.x, q.y).y;
        (0.5 * rise).clamp(-0.38 * radius, 0.38 * radius)
    };
    let tilt = Vec2::new(slope(Vec2::X), slope(Vec2::Y));
    ink.linestrip(
        RIM.iter()
            .map(|&p| base + Vec3::new(p.x * radius, tilt.dot(p), p.y * radius)),
        tint,
    );
}

/// Origin, plot radius and flag, in tiles.
pub(super) type Rally = (Vec2, f32, Vec2);
pub(super) type RallyView<'w, 's> = (
    Query<'w, 's, &'static GlobalTransform, With<Camera3d>>,
    Local<'s, Vec<Rally>>,
);

/// Called only for selected buildings. An army selection never scans
/// the town and an enemy building cannot reveal its owner's rally point.
pub(super) fn collect_flag(view: &empire_host::runner::WorldView, id: u32, rallies: &mut Vec<Rally>) {
    let Some(player) = &view.player_view else { return };
    let Ok(i) = player.own_entities.binary_search_by_key(&id, |e| e.id) else {
        return;
    };
    let e = &player.own_entities[i];
    let Some(point) = &e.rally_point else { return };
    let tiles = |x: i32, y: i32| Vec2::new(x as f32, y as f32) / 1000.0;
    let radius = e.footprint_tiles_x.unwrap_or(1).max(e.footprint_tiles_y.unwrap_or(1)) as f32 / 2.;
    add_destination(rallies, tiles(e.x, e.y), radius, tiles(point.x, point.y));
}

/// Several buildings may share a flag. Draw one thread from the closest.
fn add_destination(rallies: &mut Vec<Rally>, from: Vec2, radius: f32, dest: Vec2) {
    let next = (from, radius, dest);
    if let Some(item) = rallies.iter_mut().find(|r| r.2 == dest) {
        if from.distance_squared(dest) < item.0.distance_squared(dest) {
            *item = next;
        }
    } else {
        rallies.push(next);
    }
}

pub(super) fn trail(cue: Option<(Vec2, f32)>, flag: Vec2, now: f32) -> f32 {
    let Some((to, given)) = cue else { return 0. };
    // Compare only against the player's actual, assigned flag. The straight
    // thread is a brief acknowledgement of that order, not an inferred route.
    let age = now - given;
    if !(0.0..0.88).contains(&age) || to.distance_squared(flag) > 0.01 {
        return 0.;
    }
    ((0.88 - age) / 0.58).min(1.) * 0.62
}

pub(super) fn leader(
    ink: &mut Gizmos<Footmarks>,
    map: &BattlefieldMap,
    from: Vec2,
    radius: f32,
    flag: Vec2,
    strength: f32,
) {
    let delta = flag - from;
    let length = delta.length();
    let mut t = radius + 0.35;
    if length <= t + 0.35 {
        return;
    }
    let direction = delta / length;
    while t < length - 0.3 {
        let a = from + direction * t;
        let b = from + direction * (t + 0.37).min(length - 0.3);
        ink.line(
            on_ground(map, a.x, a.y),
            on_ground(map, b.x, b.y),
            WARM.with_alpha(strength),
        );
        t += 0.68;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn shared_flag_keeps_one_leader_nearest_the_target() {
        let mut points = Vec::new();
        for x in [12., 6., 11.] {
            add_destination(&mut points, Vec2::new(x, 0.), 1., Vec2::ZERO);
        }
        add_destination(&mut points, Vec2::X, 1., Vec2::Y);
        assert_eq!(points.len(), 2);
        assert_eq!(points[0].0.x, 6.);
    }

    #[test]
    fn stale_unrelated_and_merely_selected_flags_have_no_trail() {
        let cue = Some((Vec2::ZERO, 2.));
        assert_eq!(trail(None, Vec2::ZERO, 2.), 0.);
        assert_eq!(trail(cue, Vec2::X, 2.1), 0.);
        assert!(trail(cue, Vec2::ZERO, 2.1) > trail(cue, Vec2::ZERO, 2.7));
        assert_eq!(trail(cue, Vec2::ZERO, 2.9), 0.);
    }
}
