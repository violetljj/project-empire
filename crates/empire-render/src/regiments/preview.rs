//! The dragged line is a plan, not a promise that everyone will get there.
//! Solid rings indicate known space, short breaks unknown space, crosses
//! blocked slots. A nearby empty lozenge proposes space, not a teleport.
use super::{ActorMark, BattleReports, BattlefieldMap, PreviewGizmos, WARM, on_ground};
use bevy::prelude::*;
use empire_client_core::InputPresentation;
use empire_host::input::routes::{Access, KnownGround, line_slots};
use std::f32::consts::{FRAC_PI_2, TAU};

const MISSING: Color = Color::srgba(0.89, 0.88, 0.84, 0.52);
const CLOSED: Color = Color::linear_rgb(2.35, 0.33, 0.10);
const OPEN: Color = Color::linear_rgb(0.47, 1.40, 1.21);

/// Uniform-rank fallback for review fixtures without a player view.
pub(super) fn drawn_line_slots(start: Vec2, end: Vec2, count: usize, radius: f32) -> Vec<Vec2> {
    let delta = end - start;
    let length = delta.length();
    if count == 0 || length < 1e-3 {
        return Vec::new();
    }
    let behind = -Vec2::new(-delta.y, delta.x) / length;
    let pitch = 1.0_f32.max(2.0 * radius + 0.3);
    let columns = 1 + (length / pitch) as usize;
    let rows = count.div_ceil(columns);
    let mut slots = Vec::with_capacity(count);
    for row in 0..rows {
        let len = (row + 1) * count / rows - row * count / rows;
        for i in 0..len {
            let along = if len == 1 {
                0.5
            } else {
                i as f32 / (len - 1) as f32
            };
            slots.push(start + delta * along + behind * (pitch * row as f32));
        }
    }
    slots
}

pub(super) fn draw(
    presentation: Option<Res<InputPresentation>>,
    field: Option<Res<BattlefieldMap>>,
    reports: Res<BattleReports>,
    actors: Query<&ActorMark>,
    camera: Query<(&GlobalTransform, &Camera, &Projection), With<Camera3d>>,
    mut ink: Gizmos<PreviewGizmos>,
) {
    let (Some(input), Some(field)) = (presentation, field) else {
        return;
    };
    let Some((start, end)) = input.formation_line() else {
        return;
    };
    let selected = input.selected_ids();
    let (mut count, mut radius) = (0, 0.0_f32);
    for mark in &actors {
        if mark.unit && mark.hp > 0 && selected.binary_search(&mark.id).is_ok() {
            count += 1;
            radius = radius.max(mark.radius);
        }
    }
    let Some(forward) = (end - start).perp().try_normalize() else {
        return;
    };
    let sample = &reports.sample;
    let ground = sample
        .as_ref()
        .and_then(|s| KnownGround::new(&s.current))
        .map(|ground| ground.for_selection(selected));
    let access = |p: Vec2| {
        ground
            .as_ref()
            .map_or(Access::Unknown, |g| g.access(p, radius))
    };
    let at = |p: Vec2| {
        if sample
            .as_ref()
            .and_then(|s| s.current.player_view.as_deref())
            .is_some_and(|v| !v.is_visible(p.x.floor() as i32, p.y.floor() as i32))
        {
            // The cursor still has a bearing through unexplored fog, not
            // a terrain profile or a hidden bridge deck.
            Vec3::new(p.x, super::LIFT, p.y)
        } else {
            on_ground(&field, p)
        }
    };
    let pewter = WARM.with_alpha(0.85);
    let steps = (start.distance(end) / 0.43).ceil().max(1.) as usize;
    let mut blocked = Vec::new();
    let mut span = None;
    let mut crossings = Vec::new();
    for i in 0..steps {
        let a = start.lerp(end, i as f32 / steps as f32);
        let b = start.lerp(end, (i + 1) as f32 / steps as f32);
        let midpoint = a.midpoint(b);
        let space = access(midpoint);
        if space == Access::Blocked {
            span.get_or_insert(i);
        } else if let Some(first) = span.take() {
            crossings.push(first..i);
        }
        match space {
            Access::Clear => ink.line(at(a), at(b), pewter),
            Access::Blocked => ink.line(at(a), at(midpoint), CLOSED),
            Access::Unknown => ink.line(at(a), at(midpoint), MISSING),
        }
    }
    if let Some(first) = span {
        crossings.push(first..steps);
    }
    // Keep the facing independent of which side of the line is reachable.
    let mid = start.midpoint(end);
    let tip = mid + forward * 1.1;
    let side = forward.perp() * 0.3;
    for from in [
        mid,
        tip - forward * 0.35 + side,
        tip - forward * 0.35 - side,
    ] {
        ink.line(at(from), at(tip), pewter);
    }
    let mut suggestions = Vec::<Vec2>::new();
    let spot = Quat::from_rotation_x(FRAC_PI_2);
    let mut plan = Vec::new();
    if let Some(view) = sample
        .as_ref()
        .map(|s| &s.current)
        .filter(|v| v.player_view.is_some())
    {
        plan = line_slots(view, selected, start, end);
    } else {
        plan.extend(
            drawn_line_slots(start, end, count, radius)
                .into_iter()
                .map(|pos| (0, pos)),
        );
    }
    let slots: Vec<_> = plan.iter().map(|&(_, pos)| pos).collect();
    for (id, slot) in plan {
        let size = sample
            .as_ref()
            .and_then(|s| {
                let units = &s.current.entities;
                units
                    .binary_search_by_key(&id, |e| e.id)
                    .ok()
                    .map(|i| units[i].radius_milli as f32 / 1000.)
            })
            .unwrap_or(radius);
        let spot_radius = size.max(0.22);
        let p = at(slot);
        match ground
            .as_ref()
            .map_or(Access::Unknown, |g| g.access(slot, size))
        {
            Access::Clear => {
                ink.circle(Isometry3d::new(p, spot), spot_radius, WARM.with_alpha(0.68))
                    .resolution(16);
            }
            Access::Unknown => {
                for sector in 0..4 {
                    ink.linestrip(
                        (0..=3).map(|i| {
                            let angle = TAU * (sector * 5 + i) as f32 / 20.;
                            at(slot + Vec2::from_angle(angle) * spot_radius)
                        }),
                        MISSING,
                    );
                }
            }
            Access::Blocked => {
                blocked.push(p);
                if suggestions.len() < 3
                    && let Some(alt) = ground.as_ref().and_then(|g| g.alternative(slot, size))
                    && free_hint(alt, &slots, &suggestions, radius.max(spot_radius))
                {
                    suggestions.push(alt);
                    let side = at(alt);
                    ink.line_gradient(
                        p.lerp(side, 0.3),
                        p.lerp(side, 0.7),
                        CLOSED.with_alpha(0.4),
                        OPEN.with_alpha(0.65),
                    );
                    ink.linestrip(
                        (0..=4).map(|i| {
                            at(alt + Vec2::from_angle(FRAC_PI_2 * i as f32) * spot_radius)
                        }),
                        OPEN,
                    );
                }
            }
        }
    }
    let Ok((pose, camera, Projection::Orthographic(ortho))) = camera.single() else {
        return;
    };
    let Some(size) = camera.physical_viewport_size() else {
        return;
    };
    let pixel = ortho.area.height() / size.y.max(1) as f32;
    // A wall can cut a line between two legal seats. One crossing per
    // contiguous run, exactly on an observed sample (never inside fog).
    for run in crossings {
        let center = run.start + run.len() / 2;
        let pos = start.lerp(end, (center as f32 + 0.5) / steps as f32);
        let p = at(pos);
        if blocked
            .iter()
            .all(|other| other.distance_squared(p) > (pixel * 14.).powi(2))
        {
            blocked.push(p);
        }
    }
    for p in blocked {
        obstruction(&mut ink, p, pose.right() * pixel, pose.up() * pixel);
    }
}

// Camera-facing, constant weight. Ground-space red dashes alone disappear
// against pale stone and the existing buildings on either side of a gate.
fn obstruction(ink: &mut Gizmos<PreviewGizmos>, p: Vec3, right: Vec3, up: Vec3) {
    let dark = Color::srgb(0.09, 0.03, 0.01);
    let strokes = [right - up, right + up];
    // Bevy's 3D gizmos write depth with a strict Greater test. Draw the
    // gold first; an overlapping dark stroke can otherwise win even though
    // this group is biased all the way to the camera.
    for axis in strokes {
        let arm = axis * 5.4;
        ink.line(p - arm, p + arm, Color::linear_rgb(3.1, 1.04, 0.08));
    }
    for (axis, normal) in [(strokes[0], strokes[1]), (strokes[1], strokes[0])] {
        let arm = axis * 6.4;
        for offset in [-1.3, 1.3] {
            let center = p + normal * offset;
            ink.line(center - arm, center + arm, dark);
        }
    }
}

fn free_hint(point: Vec2, seats: &[Vec2], used: &[Vec2], size: f32) -> bool {
    seats
        .iter()
        .chain(used)
        .all(|pos| point.distance_squared(*pos) > (size * 2.).powi(2))
}

#[test]
fn reverse_drag_turns_the_rear_and_hints_dont_compete_with_open_slots() {
    let slots = drawn_line_slots(Vec2::X * 2., Vec2::ZERO, 6, 0.25);
    assert!(slots[3..].iter().all(|p| p.y > 0.99));
    assert!(!free_hint(Vec2::new(1., 1.1), &slots, &[], 0.25));
    assert!(!free_hint(Vec2::Y * 2., &slots, &[Vec2::Y * 2.2], 0.25));
    assert!(free_hint(Vec2::Y * 2., &slots, &[], 0.25));
    assert!(drawn_line_slots(Vec2::ZERO, Vec2::ZERO, 1, 0.2).is_empty());
}
