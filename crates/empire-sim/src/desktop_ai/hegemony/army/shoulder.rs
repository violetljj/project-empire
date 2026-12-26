//! Let a wheeled engine through a one-file opening. An attack-move to the
//! shoulder just reacquires the same building; a single ordinary move works.
#[cfg(test)]
mod tests;

use super::{
    BTreeSet, CombatStance, Deserialize, EntityActionState, Orders, PlayerView, SIM_TPS, Serialize,
    SimCommand, Task, Vec2i, conflicts, distance, keep_unclaimed, point, survey, tagged,
};
use crate::engine::VisibleEntityView as Actor;
use empire_contracts::generated::{DiplomaticStance, EntityKind};

#[derive(Clone, Debug, Deserialize, Serialize)]
pub(super) struct Contact {
    engine: u32,
    target: u32,
    marker: Vec2i,
    since: u32,
    last: u32,
    retry: u32,
}

fn free(unit: &Actor) -> bool {
    unit.hp > 0
        && unit.action == EntityActionState::Attacking
        && unit.stance == CombatStance::Aggressive
        && unit.regiment_id.is_none()
        && unit.guard_target_id.is_none()
        && unit.mounted_on_wall_id.is_none()
        && unit.garrisoned_in_id.is_none()
        && !unit.queued_waypoints
}

fn wall<'a>(v: &'a PlayerView, actor: &Actor) -> Option<&'a Actor> {
    let id = actor.target_entity_id?;
    v.visible_enemies.iter().find(|b| {
        b.id == id
            && b.hp > 0
            && v.diplomacy.get(&b.owner_id) == Some(&DiplomaticStance::Enemy)
            && v.resolved_defs
                .get(&b.def_id)
                .is_some_and(|def| def.kind == EntityKind::Building)
    })
}

fn radius(v: &PlayerView, u: &Actor) -> i32 {
    v.resolved_defs
        .get(&u.def_id)
        .and_then(|d| d.footprint.radius_milli)
        .unwrap_or(300)
}

fn points_at(origin: &Actor, end: &Actor, p: &Actor) -> bool {
    let x = i64::from(p.x) - i64::from(origin.x);
    let y = i64::from(p.y) - i64::from(origin.y);
    let dx = i64::from(end.x) - i64::from(origin.x);
    let dy = i64::from(end.y) - i64::from(origin.y);
    // Within a forward cone. Do not disturb a neighbour on the flank.
    dx * x + dy * y > (dx * y - dy * x).abs()
}

fn side(v: &PlayerView, engine: &Actor, shooter: &Actor) -> Option<Vec2i> {
    let (x, y) = (shooter.x / 1000, shooter.y / 1000);
    let (dx, dy) = if (engine.x - shooter.x).abs() > (engine.y - shooter.y).abs() {
        (0, 1)
    } else {
        (1, 0)
    };
    let mut choices = [(x - dx, y - dy), (x + dx, y + dy)].map(|(cx, cy)| {
        (v.is_visible(cx, cy) && super::super::road::traversable(v, cx, cy)).then_some((cx, cy))
    });
    survey::obstacles(
        v,
        |_| true,
        |left, top, width, height| {
            for site in &mut choices {
                if site.is_some_and(|(x, y)| {
                    (left..left + width).contains(&x) && (top..top + height).contains(&y)
                }) {
                    *site = None;
                }
            }
        },
    );
    choices
        .into_iter()
        .flatten()
        .map(|(x, y)| Vec2i {
            x: x * 1000 + 500,
            y: y * 1000 + 500,
        })
        .filter(|at| {
            !v.survey_actors().any(|u| {
                u.id != shooter.id
                    && u.hp > 0
                    && u.garrisoned_in_id.is_none()
                    && v.resolved_defs
                        .get(&u.def_id)
                        .is_some_and(|d| d.kind == EntityKind::Unit)
                    && distance(&point(u), at)
                        < i64::from(radius(v, u) + radius(v, shooter) + 125).pow(2)
            })
        })
        .min_by_key(|at| distance(&point(shooter), at))
}

fn step_aside(view: &PlayerView, orders: &mut Vec<SimCommand>, id: u32, target: Vec2i) -> bool {
    // A retreat, a queue, a new explicit target or a hand-off wins.
    let moving = BTreeSet::from([id]);
    let march = |c: &SimCommand| matches!(c, SimCommand::AttackMove { queued: None, .. });
    if orders.iter().any(|c| !march(c) && conflicts(c, &moving)) {
        return false;
    }
    orders.retain_mut(|c| !march(c) || keep_unclaimed(c, &moving));
    orders.push(SimCommand::Move {
        player_id: view.player_id,
        queued: None,
        entity_ids: vec![id],
        target,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    });
    true
}

impl Orders {
    fn escort(&self, v: &PlayerView, engine: &Actor, goal: &Actor) -> Option<(u32, Vec2i)> {
        if v.visible_enemies.iter().any(|e| {
            e.hp > 0
                && e.garrisoned_in_id.is_none()
                && distance(&point(engine), &point(e)) <= 3_500_i64.pow(2)
                && tagged(v, &e.def_id, "military")
        }) {
            return None;
        }
        for archer in &v.own_entities {
            if !free(archer)
                || distance(&point(engine), &point(archer))
                    > i64::from(radius(v, engine) + radius(v, archer) + 100).pow(2)
                || !points_at(engine, goal, archer)
                || !tagged(v, &archer.def_id, "ranged")
                || tagged(v, &archer.def_id, "siege")
                || !tagged(v, &archer.def_id, "military")
                || !self
                    .issued
                    .values()
                    .any(|p| matches!(p.task, Task::Advance(_)) && p.members.contains(&archer.id))
                || !wall(v, archer).is_some_and(|e| {
                    e.owner_id == goal.owner_id && !tagged(v, &e.def_id, "military")
                })
            {
                continue;
            }
            if let Some(target) = side(v, engine, archer) {
                return Some((archer.id, target));
            }
        }
        None
    }

    pub(in super::super) fn clear_lane(&mut self, v: &PlayerView, orders: &mut Vec<SimCommand>) {
        let previous = std::mem::take(&mut self.contacts);
        if v.treaty_remaining_ticks > 0 || v.defeated || v.match_ended || self.issued.is_empty() {
            return;
        }
        let mut made_room = false;
        for ram in &v.own_entities {
            if !free(ram)
                || ram.attack_cooldown_ticks != 0
                || !tagged(v, &ram.def_id, "siege")
                || !tagged(v, &ram.def_id, "melee")
                || tagged(v, &ram.def_id, "naval")
            {
                continue;
            }
            let Some(goal) = wall(v, ram) else { continue };
            if super::conquest::can_strike(v, ram, goal, 0) {
                continue;
            }
            let mut sample = previous
                .iter()
                .find(|p| {
                    p.engine == ram.id
                        && p.target == goal.id
                        && p.last.saturating_add(2 * SIM_TPS) >= v.tick
                        && distance(&p.marker, &point(ram)) <= 350_i64.pow(2)
                })
                .cloned()
                .unwrap_or_else(|| Contact {
                    engine: ram.id,
                    target: goal.id,
                    marker: point(ram),
                    since: v.tick,
                    last: v.tick,
                    retry: 0,
                });
            sample.last = v.tick;
            if !made_room
                && v.tick >= sample.since.saturating_add(3 * SIM_TPS)
                && v.tick >= sample.retry
            {
                sample.retry = v.tick.saturating_add(SIM_TPS);
                let engine = BTreeSet::from([ram.id]);
                let diverted = orders.iter().any(|command| {
                    conflicts(command, &engine)
                        && !matches!(command, SimCommand::AttackTarget {
                            target_entity_id, queued: None, ..
                        } if *target_entity_id == goal.id)
                });
                if !diverted
                    && let Some((id, target)) = self.escort(v, ram, goal)
                    && step_aside(v, orders, id, target)
                {
                    sample.retry = v.tick.saturating_add(10 * SIM_TPS);
                    made_room = true;
                }
            }
            self.contacts.push(sample);
        }
    }
}

#[test]
fn a_surveyed_tree_blocks_one_shoulder_and_a_live_unit_blocks_the_other() {
    use empire_contracts::map::MapEntityPlacement;
    let mut engine = super::super::objective_tests::district_scene();
    let w = engine.world_mut();
    let probe = |v: &PlayerView| {
        let mut shooter = v
            .own_entities
            .iter()
            .find(|e| e.def_id == "militia")
            .unwrap()
            .clone();
        shooter.x = 14_500;
        shooter.y = 11_500;
        let mut ram = shooter.clone();
        ram.x += 760;
        side(v, &ram, &shooter)
    };
    for (kind, owner_id, tile_y) in [("pine_tree", -1, 10), ("militia", 0, 12)] {
        w.spawn_entity_at_tile(
            &MapEntityPlacement {
                def_id: kind.into(),
                owner_id,
                tile_x: 14,
                tile_y,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            },
            true,
        )
        .unwrap();
        w.update_fog();
        let full = w.player_view(0).unwrap();
        let indexed = w.player_view_with_ratings(0, &w.power_ratings()).unwrap();
        assert!(indexed.surveyed_cells()(14, 10));
        assert_eq!(probe(&indexed), probe(&full));
        assert_eq!(
            probe(&full),
            (tile_y == 10).then_some(Vec2i {
                x: 14_500,
                y: 12_500
            })
        );
    }
}
