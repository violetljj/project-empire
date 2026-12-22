//! Briefly show the actual open mouth of a witnessed breach. The report
//! tells us where a wall fell; it says nothing about the ground behind it.
use super::{Frame, PreviewGizmos, on_ground};
use bevy::prelude::*;
use empire_contracts::generated::{SIM_TPS, SimEvent, SimEventTacticalCalloutKind as Call};
use empire_host::{
    input::routes::{Access, KnownGround},
    runtime::TickEvents,
};

const LIFE: f32 = 2.65;
const CLEARANCE: f32 = 0.29;

#[derive(Clone, Copy, Debug)]
struct Mouth {
    across: Vec2,
    left: u8,
    right: u8,
    shoulders: u8,
}

/// Find the narrow axis. Every indicated tile must be open on both
/// approaches, not just underneath the shattered wall. Stop at fog.
fn measure(at: Vec2, access: impl Fn(Vec2) -> Access) -> Option<Mouth> {
    let axis = |along: Vec2| {
        let across = along.perp();
        let section = |d: f32| {
            let centre = at + across * d;
            if access(centre) != Access::Clear {
                return false;
            }
            [-1., 1.]
                .into_iter()
                .all(|v| access(centre + along * v) == Access::Clear)
        };
        if !section(0.) {
            return None;
        }
        let reach = |sign: f32| (1..=3).take_while(|&n| section(n as f32 * sign)).count() as u8;
        let (left, right) = (reach(-1.), reach(1.));
        let shoulders = [-1. - left as f32, 1. + right as f32]
            .into_iter()
            .filter(|d| access(at + across * *d) == Access::Blocked)
            .count() as u8;
        // An open courtyard has no known neck to measure. Do not turn
        // the probe radius, a field edge or fog into a fictitious gate.
        (shoulders > 0).then_some(Mouth {
            across,
            left,
            right,
            shoulders,
        })
    };
    [Vec2::X, Vec2::Y]
        .into_iter()
        .filter_map(axis)
        .max_by_key(|m| (m.shoulders, 6 - m.left - m.right))
}

struct Gap {
    at: Vec2,
    time: f32,
    width: Option<Mouth>,
}

#[derive(Default)]
pub(super) struct Breaches {
    gaps: Vec<Gap>,
    measured: Option<u32>,
}

impl Breaches {
    pub(super) fn draw(
        &mut self,
        ink: &mut Gizmos<PreviewGizmos>,
        frame: &Frame,
        reports: &[TickEvents],
    ) {
        let now = frame.now;
        self.gaps
            .retain(|g| now - g.time < LIFE && frame.visible(g.at));
        for event in reports.iter().flat_map(|r| &r.events) {
            let SimEvent::TacticalCallout {
                tick,
                kind: Call::WallBreach,
                x,
                y,
                ..
            } = event
            else {
                continue;
            };
            let at = Vec2::new(x.div_euclid(1000) as f32, y.div_euclid(1000) as f32) + 0.5;
            let time = *tick as f32 / SIM_TPS as f32;
            if !frame.visible(at) || !(-0.25..LIFE).contains(&(now - time)) {
                continue;
            }
            if self.gaps.len() >= 4 {
                self.gaps.remove(0);
            }
            self.gaps.push(Gap {
                at,
                time,
                width: None,
            });
            self.measured = None;
        }
        if self.gaps.is_empty() {
            return;
        }
        if self.measured != Some(frame.view.tick) {
            self.measured = Some(frame.view.tick);
            let ground = KnownGround::new(frame.view);
            for gap in &mut self.gaps {
                gap.width = ground
                    .as_ref()
                    .and_then(|terrain| measure(gap.at, |p| terrain.access(p, CLEARANCE)));
            }
        }
        for gap in &self.gaps {
            let Some(mouth) = gap.width else { continue };
            let centre = on_ground(frame.field, gap.at);
            if !frame.in_shot(centre, 4.) {
                continue;
            }
            let age = now - gap.time;
            let strength = (age * 6.).min((LIFE - age) * 2.1).clamp(0., 0.94);
            let brass = Color::srgba(1., 0.78, 0.34, strength);
            let line = mouth.across;
            let through = line.perp();
            let ground = |p| on_ground(frame.field, p);
            for d in [-0.38 - mouth.left as f32, 0.38 + mouth.right as f32] {
                let centre = gap.at + line * d;
                let edge = line * (0.18 * d.signum());
                for side in [-1., 1.] {
                    let shoulder = centre + through * (0.64 * side);
                    ink.linestrip(
                        [ground(centre), ground(shoulder), ground(shoulder - edge)],
                        brass,
                    );
                }
            }
            for i in -(mouth.left as i32)..=mouth.right as i32 {
                let foot = gap.at + line * i as f32;
                ink.line(
                    ground(foot - through * 0.18),
                    ground(foot + through * 0.18),
                    Color::srgba(1., 0.95, 0.77, strength * 0.87),
                );
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use Access::*;

    #[test]
    fn do_not_mark_a_collapsed_wall_without_an_observed_exit() {
        for obstruction in [Blocked, Unknown] {
            let terrain = |p: Vec2| {
                if p.x == 0. && p.y != 0. {
                    Blocked
                } else if p.x > 0. {
                    obstruction
                } else {
                    Clear
                }
            };
            assert!(measure(Vec2::ZERO, terrain).is_none());
        }
        assert!(measure(Vec2::ZERO, |_| Clear).is_none());
    }

    #[test]
    fn widening_an_open_breach_adds_only_known_clear_lanes() {
        for open in 1..=4 {
            let wall = |p: Vec2| {
                if p.y == 0. && (p.x < 0. || p.x >= open as f32) {
                    Blocked
                } else {
                    Clear
                }
            };
            let gap = measure(Vec2::ZERO, wall).expect("witnessed gap");
            assert_eq!(gap.shoulders, 2);
            assert_eq!(gap.left + gap.right + 1, open);
            assert_eq!(gap.across.abs(), Vec2::X);
        }
    }
}
