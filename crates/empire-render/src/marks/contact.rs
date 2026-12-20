//! Selected feet follow the ground and the bridge surface. Only a short
//! near-side glint survives occlusion, never a whole hoop over a roof.
use super::{PlacementGizmos, WARM, on_ground};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use std::sync::LazyLock;

#[derive(Default, Reflect, GizmoConfigGroup)]
pub(super) struct Footmarks;

pub(super) struct Selection {
    colour: Color,
    single: bool,
}

pub(super) fn tint(map: &BattlefieldMap, owner: Option<i32>, count: usize, open: f32) -> Selection {
    use crate::lab::TEAM_COLOURS;
    let seat = map.seats.iter().find(|s| Some(s.player_id) == owner);
    let tint = seat.map_or(WARM, |s| {
        TEAM_COLOURS[s.color_index.max(0) as usize % TEAM_COLOURS.len()]
    });
    let c = tint.to_srgba();
    // Keep the seat hue through the filmic curve. The headroom on acquisition
    // is deliberate: highlights roll off well before display white.
    let opacity = if count > 5 { 0.92 } else { 1. };
    let channel = |v: f32| (0.10 + v.powi(2) * 4.2 + 0.48 * open) * (1.0 + open);
    Selection {
        colour: Color::linear_rgba(channel(c.red), channel(c.green), channel(c.blue), opacity),
        single: count == 1,
    }
}

#[derive(Clone, Copy)]
pub(super) struct Rim {
    pub(super) width: f32,
    pub(super) near: Vec2,
}

impl Rim {
    pub(super) fn new(view: Option<(&GlobalTransform, &Camera, &Projection)>) -> Self {
        // A dark keyline about one pixel outside the lit stroke, even at close zoom.
        let mut rim = Self { width: 0.045, near: Vec2::Y };
        if let Some((transform, camera, lens)) = view {
            rim.near = transform.back().xz().normalize_or(Vec2::Y);
            if let Projection::Orthographic(ortho) = lens && let Some(size) = camera.physical_viewport_size() {
                rim.width = (1.38 * ortho.area.height() / size.y.max(1) as f32).min(0.10);
            }
        }
        rim
    }
}

pub(super) fn ring(
    ink: &mut Gizmos<Footmarks>,
    glints: &mut Gizmos<PlacementGizmos>,
    map: &BattlefieldMap,
    at: Vec2,
    radius: f32,
    rim: Rim,
    selection: Selection,
) {
    // A lone rider needs a clear margin outside its hooves even at distance.
    // Keep a formation's original footprints so adjacent rings stay distinct.
    let pixel = rim.width / 1.38;
    let single = selection.single;
    let radius = if single { (radius * 1.16).max((15. * pixel).min(0.87)) } else { radius };
    let tint = selection.colour;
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
    let point = |p: Vec2| base + Vec3::new(p.x * radius, tilt.dot(p), p.y * radius);
    // Separate the edge from bright dirt as well as dark grass. A small inward
    // stroke gives the single-unit mark more weight without widening every line.
    let outer = 1. + pixel * if single { 1.9 } else { 1.45 } / radius;
    let shadow = Color::srgba(0.022, 0.048, 0.092, if single { 0.93 } else { 0.81 });
    ink.linestrip(RIM.iter().map(|&p| point(p * outer)), shadow);
    ink.linestrip(RIM.iter().copied().map(point), tint);
    if single {
        let inner = 1. - pixel / radius;
        ink.linestrip(RIM.iter().map(|&p| point(p * inner)), tint);
    }

    // Keep the front crescent legible through a tree canopy. Only this arc,
    // never a full X-ray circle, can cross the silhouette of a building.
    let [r, g, b, _] = tint.to_linear().to_f32_array();
    let lift = if single { 1.35 } else { 0.28 };
    let light = Color::linear_rgba(r + lift, g + lift, b + lift, 1.);
    let span = if single { 4 } else { 3 };
    for (scale, colour) in [(outer, shadow), (1., light)] {
        let arc = |i: usize| point(rim.near.rotate(RIM[i % 20]) * scale);
        let tip = colour.with_alpha(0.);
        let (a, b) = (20 - span, 20 + span);
        glints.line_gradient(arc(a), arc(a + 1), tip, colour);
        glints.linestrip((a + 1..b).map(arc), colour);
        glints.line_gradient(arc(b - 1), arc(b), colour, tip);
    }
}

/// Origin, plot radius and flag, in tiles.
pub(super) type Rally = (Vec2, f32, Vec2);
pub(super) type RallyView<'w, 's> = (
    Query<'w, 's, (&'static GlobalTransform, &'static Camera, &'static Projection), With<Camera3d>>,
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
