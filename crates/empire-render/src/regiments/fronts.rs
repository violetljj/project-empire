//! Rank marks use depth-tested, short strokes. Never stretch an engagement line
//! across an empty lane just because two members share a bounding box.
use super::{Body, Frame, Ranks, RegimentGizmos, facing_dir, on_ground};
use bevy::prelude::*;
use empire_contracts::generated::{
    DesktopEntityActivity as Activity, RegimentArchetype as Kind, RegimentState as State, RegimentView,
};

fn stroke<const N: usize>(ink: &mut Gizmos<RegimentGizmos>, frame: &Frame, path: [Vec2; N], colour: Color) {
    if path.iter().all(|&p| frame.visible(p)) {
        ink.linestrip(path.map(|v| on_ground(frame.field, v)), colour);
    }
}

/// A soldier is covered only by somebody ahead in his own file. On a bent
/// front the entire wing should not vanish because one pikeman is farther out.
fn exposed(p: Vec2, forward: Vec2, points: &[(Vec2, f32)]) -> bool {
    !points.iter().any(|&(other, radius)| {
        let delta = other - p;
        delta.dot(forward) > 0.25 && delta.dot(forward.perp()).abs() < (radius + 0.16).clamp(0.39, 0.55)
    })
}

fn line(ink: &mut Gizmos<RegimentGizmos>, frame: &Frame, body: &Body, points: &[(Vec2, f32)], tint: Color, braced: bool) {
    for &(p, radius) in points {
        if !exposed(p, body.forward, points) {
            continue;
        }
        let base = p + body.forward * (radius + 0.13);
        let wing = body.right * radius.clamp(0.22, 0.35);
        if braced {
            let tip = base + body.forward * 0.16;
            stroke(ink, frame, [base - wing, tip - wing * 0.28, tip + wing * 0.28, base + wing], tint);
            let point = tip + body.forward * 0.22;
            if frame.visible(tip) && frame.visible(point) {
                ink.line_gradient(
                    on_ground(frame.field, tip),
                    on_ground(frame.field, point) + Vec3::Y * 0.10,
                    tint,
                    Color::srgba(1., 0.94, 0.72, 0.88),
                );
            }
        } else {
            // The line has folded in on itself. This persists only for the
            // simulated block; the strike itself stays put in impacts.rs.
            let back = base - body.forward * 0.12;
            stroke(ink, frame, [base - wing, back, base + wing], Color::srgba(1., 0.48, 0.22, tint.alpha()));
        }
    }
}

/// Put the advance cue ahead of an actual rider on the leading edge. The
/// empty centre of a split formation is frequently on a wall or in the river.
fn spearhead(points: &[(Vec2, f32)], body: &Body) -> Option<Vec2> {
    let ideal = body.at(0., 1.);
    points.iter().map(|&(p, r)| p + body.forward * (r + 0.18)).min_by(|a, b| {
        a.distance_squared(ideal).total_cmp(&b.distance_squared(ideal))
    })
}

fn charge(ink: &mut Gizmos<RegimentGizmos>, frame: &Frame, body: &Body, points: &[(Vec2, f32)], tint: Color) {
    let Some(head) = spearhead(points, body) else { return };
    for phase in [0., 0.5] {
        let t = (frame.now * 1.65 + phase).fract();
        let tip = head + body.forward * (0.33 + t * 0.74);
        let wing = body.right * (0.48 - 0.19 * t);
        let back = tip - body.forward * 0.31;
        stroke(ink, frame, [back - wing, tip, back + wing], tint.with_alpha(tint.alpha() * (1. - t * t)));
    }
}

pub(super) fn draw(
    ink: &mut Gizmos<RegimentGizmos>,
    frame: &Frame,
    regiment: &RegimentView,
    ranks: &Ranks,
    body: &Body,
    bearer: Transform,
    tint: Color,
) {
    let p = bearer.translation.xz();
    let ahead = (bearer.rotation * Vec3::Z).xz().normalize_or_zero();
    let right = ahead.perp();
    match regiment.state {
        State::Braced | State::ChargeBlocked => {
            line(ink, frame, body, &ranks.points, tint, regiment.state == State::Braced);
        }
        State::Charging => charge(ink, frame, body, &ranks.points, tint),
        State::Wavering => {
            // Two amber shoulders pull apart under the swaying standard.
            let pulse = (frame.now * 7. + regiment.id as f32).sin();
            for side in [-1., 1.] {
                let edge = right * side;
                let at = p + edge * (0.53 + 0.068 * pulse);
                let colour = Color::srgba(1., 0.74, 0.26, 0.78 + 0.16 * pulse);
                stroke(ink, frame, [at - ahead * 0.28, at + edge * 0.13, at + ahead * 0.28], colour);
            }
        }
        State::Withdrawing => {
            // Two unbroken, level ranks follow the colours. No speculative
            // destination arrow: withdrawal can be ordered before turning.
            for distance in [0.46, 0.70] {
                let at = p - ahead * distance;
                let rim = right * 0.43;
                stroke(ink, frame, [at - rim, at, at + rim], tint);
            }
        }
        State::Routing | State::Engaged => {
            let routed = regiment.state == State::Routing;
            if !routed && regiment.archetype == Kind::Archer {
                return;
            }
            for &id in &regiment.members {
                let Some((actor, radius)) = ranks.live.get(&(id as u32)) else { continue };
                let Ok(i) = frame.view.entities.binary_search_by_key(&(id as u32), |e| e.id) else { continue };
                let unit = &frame.view.entities[i];
                let pos = actor.translation.xz();
                let dir = facing_dir(unit.facing_milli_deg);
                if routed && unit.activity == Activity::Move {
                    // Short, staggered heel marks instead of a single rank.
                    let heel = pos - dir * (*radius + 0.07);
                    let len = 0.20 + 0.075 * (id & 3) as f32;
                    stroke(ink, frame, [heel, heel - dir * len], Color::srgba(0.98, 0.54, 0.25, 0.68));
                } else if !routed && unit.activity == Activity::Attack {
                    // Engaged can include a far-away target order. Only actual
                    // attackers contribute to this edge, at their own facing.
                    let at = pos + dir * (*radius + 0.14);
                    let shoulder = dir.perp() * 0.20;
                    stroke(ink, frame, [at - shoulder, at + shoulder], tint.with_alpha(tint.alpha() * 0.74));
                }
            }
        }
        _ => {}
    }
}

#[test]
fn a_bent_wing_keeps_its_rim_and_a_split_charge_does_not_point_through_the_gap() {
    let ranks = [(Vec2::new(-2., 2.), 0.3), (Vec2::new(-2., 1.), 0.3), (Vec2::new(2., 0.), 0.3)];
    assert!(exposed(ranks[0].0, Vec2::Y, &ranks));
    assert!(!exposed(ranks[1].0, Vec2::Y, &ranks));
    assert!(exposed(ranks[2].0, Vec2::Y, &ranks));
    let body = Body::around(&ranks, Vec2::Y, 0.45).unwrap();
    let head = spearhead(&ranks, &body).unwrap();
    assert!(head.x < -1.9 && head.y > 2.);
}
