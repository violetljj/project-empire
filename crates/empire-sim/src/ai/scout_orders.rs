use super::{MarchOrder, UnitMicro, away};
use crate::ai::abilities::ability_matches;
use crate::ai::battlefield::{distance_sq, distance_to_point, movement_speed, square};
use crate::ai::scout_memory::position;
use crate::ai::{
    OrderBudget, ScoutMemory, ScoutingDestination, TacticalFrame, advance_interval, primary_weapon,
};
use crate::engine::VisibleEntityView;
use crate::math::{cos_deg_milli, normalize_milli, sin_deg_milli};
use empire_contracts::generated::{
    AbilityDef, EntityActionState as Action, EntityKind, FormationType, SimCommand, Vec2i,
};

impl UnitMicro {
    pub fn scout(
        &mut self,
        frame: &TacticalFrame<'_>,
        memory: &ScoutMemory,
        budget: &mut OrderBudget<'_>,
        unit: &VisibleEntityView,
        home: &VisibleEntityView,
    ) -> Option<ScoutingDestination> {
        if !budget.available(unit.id) {
            return None;
        }
        let advanced = frame.rules.micro_depth > 0;
        let hp = i64::from(unit.hp);
        let full_hp = i64::from(unit.max_hp);
        let here = position(unit);
        if advanced && hp * 4 < full_hp && memory.contacts().next().is_some() {
            let medic = Self::nearby_medic(frame, unit);
            let shelter = medic.unwrap_or(home);
            let point = position(shelter);
            if distance_sq(unit, shelter) > square(if medic.is_some() { 3600 } else { 4700 })
                && frame.safe_leg(&here, &point)
            {
                self.move_units(frame, budget, &[unit], order("recover-scout", &point, 100));
            }
            return None;
        }
        if advanced
            && hp * 2 >= full_hp
            && let Some(prey) = frame.enemies.nearest(
                &here,
                Some(7500),
                |enemy| {
                    frame
                        .enemy_definition(enemy)
                        .is_some_and(|def| def.gatherer.is_some())
                        && distance_sq(unit, enemy) < square(7500)
                        && frame.safe_leg(&here, &position(enemy))
                        && !frame.enemies.any(&position(enemy), 6500, |guard| {
                            frame.enemy_definition(guard).is_some_and(|d| {
                                d.kind == EntityKind::Unit
                                    && d.gatherer.is_none()
                                    && d.combat.is_some()
                            }) && distance_sq(guard, enemy) < square(6500)
                        })
                },
                |a, b| a.id < b.id,
            )
        {
            self.focus(frame, budget, &[unit], prey);
            return None;
        }
        let tick = frame.view.tick;
        let interval = advance_interval(frame.rules);
        if let Some((goal, last)) = &self.scout_goal {
            let elapsed = i64::from(tick) - i64::from(*last);
            if elapsed < i64::from(interval)
                && distance_to_point(unit, goal) > square(2200)
                && unit.action == Action::Moving
                || elapsed < i64::from(40.max(frame.rules.cadence))
            {
                return None;
            }
        }
        let frontier = memory.frontier(tick, &here, &position(home))?;
        if !self.move_units(
            frame,
            budget,
            &[unit],
            order(
                &format!("scout-{}", frontier.sector),
                &frontier.point,
                interval,
            ),
        ) {
            return None;
        }
        self.scout_goal = Some((frontier.point.clone(), tick));
        memory.record_destination(frontier.sector, tick);
        Some(frontier)
    }

    pub fn protect_scout(
        &mut self,
        frame: &TacticalFrame<'_>,
        memory: &ScoutMemory,
        budget: &mut OrderBudget<'_>,
        scout: &VisibleEntityView,
        skills: &[AbilityDef],
    ) -> Option<ScoutingDestination> {
        let here = position(scout);
        let fort = frame
            .forts
            .forts()
            .iter()
            .filter_map(|fort| {
                let distance = distance_to_point(scout, &fort.position);
                (distance < square(fort.radius)).then_some((distance, fort.id, &fort.position))
            })
            .min_by_key(|(distance, id, _)| (*distance, *id))
            .map(|(_, _, point)| point);
        let mobile = if frame.rules.micro_depth >= 1 {
            frame
                .enemies
                .nearest(
                    &here,
                    Some(frame.ranges.pursuit),
                    |enemy| pursues(frame, scout, enemy),
                    |a, b| a.id < b.id,
                )
                .copied()
        } else {
            None
        };
        let tick = frame.view.tick;
        if mobile.is_some()
            && scout.action == Action::Moving
            && self
                .orders
                .get(&scout.id)
                .is_some_and(|o| matches!(o.key.as_str(), "recall-scout" | "lure-under-cover"))
            && self
                .next_ability
                .get(&scout.id)
                .is_none_or(|&cooldown| tick >= cooldown)
            && let Some(sprint) = skills.iter().find(|a| {
                a.effects.speed_pct > 0
                    && frame
                        .definition(scout)
                        .is_some_and(|d| ability_matches(a, d))
            })
            && budget.issue(
                SimCommand::UseAbility {
                    player_id: frame.view.player_id,
                    queued: None,
                    entity_ids: vec![scout.id],
                    ability_id: sprint.id.clone(),
                },
                None,
            )
        {
            self.next_ability
                .insert(scout.id, tick + sprint.cooldown_ticks as u32);
        }
        if let (Some(threat), Some(home)) = (mobile, frame.home) {
            let distance = distance_sq(scout, home);
            if i64::from(scout.hp) * 4 <= i64::from(scout.max_hp) * 3 && distance <= square(8500) {
                let goal = away(frame, home, threat, 4200);
                if frame.safe_leg(&here, &goal) && distance_to_point(scout, &goal) > square(1200) {
                    self.move_units(
                        frame,
                        budget,
                        &[scout],
                        order("lure-under-cover", &goal, 32),
                    );
                }
                budget.hold(&[scout.id]);
                self.retreat_until = Some(tick + 80);
                return None;
            }
            if distance > square(7000) {
                self.retreat_until = Some(tick + advance_interval(frame.rules) as u32);
            }
        }
        let retreat = self.retreat_until.is_some_and(|until| until > tick);
        if fort.is_some()
            || retreat
                && frame
                    .home
                    .is_some_and(|home| distance_sq(scout, home) > square(5500))
        {
            let still_safe = scout.action == Action::Moving
                && self
                    .orders
                    .get(&scout.id)
                    .is_some_and(|o| o.key == "recall-scout")
                && self.scout_goal.as_ref().is_some_and(|(goal, last)| {
                    tick - last <= 120
                        && distance_to_point(scout, goal) > square(2000)
                        && frame.safe_leg(&here, goal)
                });
            let mobile_position = mobile.map(position);
            if !still_safe
                && let Some(home) = frame.home
                && let Some(best) = recall_leg(
                    frame,
                    &here,
                    &position(home),
                    mobile_position.as_ref().or(fort),
                )
                && self.move_units(frame, budget, &[scout], order("recall-scout", &best, 0))
            {
                self.scout_goal = Some((best, tick));
            }
            budget.hold(&[scout.id]);
        } else if frame.home.is_some() && retreat && mobile.is_some() {
            budget.hold(&[scout.id]);
        } else if let Some(home) = frame.home {
            if self
                .scout_goal
                .as_ref()
                .is_some_and(|(goal, _)| !frame.safe_leg(&here, goal))
            {
                self.scout_goal = None;
                return self.scout(frame, memory, budget, scout, home);
            }
            if distance_sq(home, scout) <= square(5500) {
                self.retreat_until = None;
            }
        }
        None
    }
}

fn order<'a>(key: &'a str, target: &'a Vec2i, interval: i32) -> MarchOrder<'a> {
    MarchOrder {
        key,
        target,
        assault: false,
        formation: FormationType::Line,
        interval,
    }
}

fn pursues(
    frame: &TacticalFrame<'_>,
    scout: &VisibleEntityView,
    enemy: &VisibleEntityView,
) -> bool {
    let Some(def) = frame.enemy_definition(enemy) else {
        return false;
    };
    let Some(weapon) = primary_weapon(def) else {
        return false;
    };
    if def.kind != EntityKind::Unit || def.gatherer.is_some() {
        return false;
    }
    let speed = movement_speed(def);
    let own_speed = frame
        .definition(scout)
        .and_then(|d| d.locomotion.as_ref())
        .map_or(1, |l| l.speed_milli_per_tick);
    let fast = speed * 10 >= own_speed * 8;
    let aggro = def.combat.as_ref().map_or(0, |c| c.aggro_range_milli);
    let reach = if fast {
        (aggro + speed * 18).max(weapon.max_range_milli + 3000)
    } else {
        weapon.max_range_milli + 2000
    };
    distance_sq(scout, enemy) < square(reach)
}

fn recall_leg(
    frame: &TacticalFrame<'_>,
    scout: &Vec2i,
    home: &Vec2i,
    danger: Option<&Vec2i>,
) -> Option<Vec2i> {
    let toward_home = normalize_milli(home.x - scout.x, home.y - scout.y);
    let evade = danger.map_or((0, 0), |p| normalize_milli(scout.x - p.x, scout.y - p.y));
    let mut best = None;
    for degrees in (0..360).step_by(30) {
        let point = Vec2i {
            x: (scout.x + cos_deg_milli(degrees) * 8)
                .min(frame.view.map_width * 1000 - 500)
                .max(500),
            y: (scout.y + sin_deg_milli(degrees) * 8)
                .min(frame.view.map_height * 1000 - 500)
                .max(500),
        };
        if !frame.safe_leg(scout, &point) {
            continue;
        }
        let dx = i64::from(point.x) - i64::from(scout.x);
        let dy = i64::from(point.y) - i64::from(scout.y);
        let score = dx * i64::from(2 * toward_home.0 + evade.0)
            + dy * i64::from(2 * toward_home.1 + evade.1);
        if best.as_ref().is_none_or(|(old, _)| score > *old) {
            best = Some((score, point));
        }
    }
    best.map(|(_, point)| point)
}
