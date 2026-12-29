//! An observation sheet for the current pair of *seat views*. One index per
//! frame, built only if there are active combatants that need it. No live
//! simulation lookups, remembered actors, hidden targets or enemy cooldowns.
use super::super::{EntityView, Frame, WorldView};
use crate::marks::Relation;
use bevy::math::Vec2;
use std::{cell::OnceCell, collections::HashMap};

#[derive(Default)]
pub(in crate::actors::motion) struct Sight {
    arrows: OnceCell<HashMap<u32, u32>>,
    flights: OnceCell<HashMap<u32, f32>>,
    wounds: OnceCell<Vec<Mark>>,
}

pub(super) fn shown(view: &WorldView, unit: &EntityView) -> bool {
    view.player_view
        .as_deref()
        .is_some_and(|p| p.is_visible(unit.x.div_euclid(1000), unit.y.div_euclid(1000)))
}

fn point(unit: &EntityView) -> Vec2 {
    Vec2::new(unit.x as f32, unit.y as f32)
}

#[derive(Clone, Copy)]
struct Mark {
    at: Vec2,
    radius: f32,
    owner: i32,
    side: Relation,
}

impl Mark {
    fn front(self, unit: &EntityView, side: Relation, forward: Vec2, reach: f32) -> bool {
        // Two soldiers of the same colour cannot provide a witness for
        // each other. Do not fire on a friendly unit's change of health.
        if self.owner == unit.owner_id
            || matches!(side, Relation::Own | Relation::Allied)
                && matches!(self.side, Relation::Own | Relation::Allied)
        {
            return false;
        }
        let gap = self.at - point(unit);
        let along = gap.dot(forward);
        let lateral = gap.perp_dot(forward).abs();
        // A pronounced turn or someone falling in the next file should
        // not complete this blade's swing. Leave room for a building face.
        let wall = self.radius > 500.;
        let shoulder = if wall {
            self.radius
        } else {
            (self.radius * 0.60).clamp(60., 195.)
        };
        let reach = if wall {
            reach + unit.radius_milli as f32
        } else {
            reach
        };
        along > 0. && along <= reach + self.radius + 55. && lateral <= shoulder
    }
}

fn losses(before: &WorldView, view: &WorldView) -> Vec<Mark> {
    let mut old = before.entities.iter().peekable();
    let mut marks = Vec::new();
    for unit in &view.entities {
        while old.next_if(|v| v.id < unit.id).is_some() {}
        let Some(then) = old.next_if(|v| v.id == unit.id) else {
            continue;
        };
        if unit.hp_permille < then.hp_permille
            && unit.owner_id == then.owner_id
            && shown(view, unit)
            && shown(before, then)
        {
            marks.push(Mark {
                at: point(unit),
                radius: unit.radius_milli as f32,
                owner: unit.owner_id,
                side: Relation::of(view, unit.owner_id),
            });
        }
    }
    marks.sort_unstable_by(|a, b| a.at.x.total_cmp(&b.at.x));
    marks
}

impl Sight {
    pub(super) fn launch(&self, view: &WorldView, id: u32) -> Option<u32> {
        if view.launches.is_empty() {
            return None;
        }
        let launches = self.arrows.get_or_init(|| {
            let mut issued = HashMap::<u32, u32>::with_capacity(view.launches.len());
            for launch in &view.launches {
                let tick = issued.entry(launch.source).or_default();
                *tick = (*tick).max(launch.tick);
            }
            issued
        });
        launches.get(&id).copied()
    }

    // Only the first *completed* step of an already visible flight.
    // This can tune the next draw, never reveal the current target.
    pub(super) fn elevation(&self, view: &WorldView, id: u32) -> Option<f32> {
        self.flights
            .get_or_init(|| {
                let mut out = HashMap::new();
                // A re-entering flight can carry a newer presentation ID
                // than a more recent shot. Never assume those IDs are sorted.
                let shots: HashMap<_, _> = view.projectiles.iter().map(|s| (s.id, s)).collect();
                for a in &view.launches {
                    if a.tick.checked_add(1) != Some(view.tick) {
                        continue;
                    }
                    if let Some(shot) = shots.get(&a.shot) {
                        let run = (shot.vx as f32).hypot(shot.vy as f32);
                        if run > 0. {
                            out.entry(a.source)
                                .or_insert_with(|| (shot.vz as f32).atan2(run));
                        }
                    }
                }
                out
            })
            .get(&id)
            .copied()
    }

    // A simultaneous loss directly under the raised weapon can pace the
    // visible action. It is not an attribution of damage: no point, ID,
    // hit effect or direction is carried back out of this function.
    pub(super) fn clash(&self, f: &Frame, unit: &EntityView, reach: i32) -> bool {
        let marks = self.wounds.get_or_init(|| losses(f.previous, f.current));
        if marks.is_empty() {
            return false;
        }
        let x = unit.x as f32;
        let left = marks.partition_point(|p| p.at.x < x - 4000.);
        let right = marks.partition_point(|p| p.at.x <= x + 4000.);
        if left == right {
            return false;
        }
        let forward = Vec2::from_angle((unit.facing_milli_deg as f32 * 0.001).to_radians());
        let side = Relation::of(f.current, unit.owner_id);
        marks[left..right]
            .iter()
            .any(|mark| mark.front(unit, side, forward, reach as f32))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_host::runner::Launch;

    #[test]
    fn repeated_or_burst_flights_have_one_observed_release_per_source() {
        let shot = |source, tick| Launch {
            source,
            tick,
            shot: 7,
            origin: [0; 3],
        };
        let view = WorldView {
            launches: vec![shot(13, 6), shot(4, 2), shot(13, 6), shot(13, 3)],
            ..Default::default()
        };
        let sight = Sight::default();
        assert_eq!(sight.launch(&view, 13), Some(6));
        assert_eq!(sight.launch(&view, 4), Some(2));
        assert_eq!(sight.launch(&view, 7), None);
    }

    #[test]
    fn next_draw_uses_the_first_visible_tangent_not_an_incoming_or_falling_shot() {
        use empire_contracts::generated::{
            ProjectileRenderState as Shot, ProjectileRenderStateKind as Kind,
        };
        let release = |shot, source, tick| Launch {
            shot,
            source,
            tick,
            origin: [0; 3],
        };
        let fly = |id, vz| Shot {
            id,
            owner_id: 1,
            kind: Kind::Arrow,
            x: 300,
            y: 400,
            z: 800,
            vx: -300,
            vy: 400,
            vz,
        };
        let view = WorldView {
            tick: 42,
            launches: vec![
                release(8, 9, 38),
                release(11, 4, 41),
                release(12, 4, 41),
                release(13, 8, 42),
            ],
            projectiles: vec![fly(8, -460), fly(10, 390), fly(11, 250), fly(12, 350)],
            ..Default::default()
        };
        let sight = Sight::default();
        assert!((sight.elevation(&view, 4).unwrap() - 0.5_f32.atan()).abs() < 0.0001);
        assert_eq!(sight.elevation(&view, 9), None);
        assert_eq!(sight.elevation(&view, 8), None);
    }

    #[test]
    fn no_swing_into_a_loss_behind_the_actor_across_files_or_out_of_reach() {
        let guard = EntityView {
            owner_id: 1,
            radius_milli: 280,
            ..Default::default()
        };
        let edge = Mark {
            at: Vec2::X * 700.,
            radius: 260.,
            owner: 0,
            side: Relation::Own,
        };
        let sees = |mark: Mark| mark.front(&guard, Relation::Hostile, Vec2::X, 440.);
        assert!(sees(edge));
        for at in [Vec2::NEG_X * 300., Vec2::new(570., 240.), Vec2::X * 860.] {
            assert!(!sees(Mark { at, ..edge }));
        }
        assert!(!sees(Mark { owner: 1, ..edge }));
        assert!(!edge.front(&guard, Relation::Allied, Vec2::X, 440.));
    }
}
