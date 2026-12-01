use crate::ai::{
    CombinedArms, MarchOrder, OrderBudget, ScoutMemory, TacticalFrame, UnitMicro, assault_size,
    battlefield::{distance_sq, square},
    breaks_buildings, can_storm, clear_siege_shot, escorted, has_tag, primary_weapon,
    scout_memory::position,
    structure_priority,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{dist_milli, normalize_milli};
use empire_contracts::generated::{EntityActionState as Action, EntityKind, FormationType, Vec2i};
use std::{cmp::Reverse, collections::BTreeSet};

#[derive(Default)]
pub(super) struct OpeningMuster {
    deployed: BTreeSet<u32>,
    assembling_since: Option<u32>,
    combined: CombinedArms,
}

impl OpeningMuster {
    pub fn gather(
        &mut self,
        frame: &TacticalFrame<'_>,
        memory: &ScoutMemory,
        budget: &mut OrderBudget<'_>,
        orders: &mut UnitMicro,
        scout: Option<u32>,
    ) {
        let Some(home) = frame.home else {
            return;
        };
        let force: Vec<_> = frame
            .army
            .iter()
            .copied()
            .filter(|u| Some(u.id) != scout)
            .collect();
        if frame.rules.micro_depth == 0 && force.len() >= (frame.rules.attack_size + 2) as usize {
            let mut guards: Vec<_> = force
                .iter()
                .copied()
                .filter(|u| {
                    u.action == Action::Idle
                        && distance_sq(u, home) <= square(5200)
                        && !self.deployed.contains(&u.id)
                        && !siege(frame, u)
                })
                .collect();
            guards.sort_by_key(|u| (distance_sq(home, u), u.id));
            budget.hold(&guards.iter().take(2).map(|u| u.id).collect::<Vec<_>>());
        }
        let known: Vec<_> = memory
            .campaign_contacts()
            .filter(|mark| !mark.vacated)
            .collect();
        let objective = memory.objective.as_ref().or_else(|| {
            known.iter().copied().min_by_key(|mark| {
                (
                    Reverse(structure_priority(frame.enemy_definition(&mark.entity))),
                    distance_sq(home, &mark.entity),
                    mark.entity.id,
                )
            })
        });
        let Some(mark) = objective else {
            return;
        };
        let objective = &mark.entity;
        self.deployed.retain(|id| force.iter().any(|u| u.id == *id));
        let old: Vec<_> = force
            .iter()
            .copied()
            .filter(|u| self.deployed.contains(&u.id))
            .collect();
        if old.len() < 2 && !old.iter().any(|u| siege(frame, u)) {
            self.deployed.clear();
        }
        let retired_guards: Vec<_> = old.iter().copied().filter(|u| !siege(frame, u)).collect();
        for gun in force.iter().filter(|u| siege(frame, u)) {
            if escorted(gun, &retired_guards) {
                self.deployed.insert(gun.id);
            }
        }
        let recruits: Vec<_> = force
            .iter()
            .copied()
            .filter(|u| !self.deployed.contains(&u.id) && budget.available(u.id))
            .collect();
        let direction = normalize_milli(objective.x - home.x, objective.y - home.y);
        let stride = (dist_milli(home.x, home.y, objective.x, objective.y) / 2).min(6300) as i32;
        let forward = Vec2i {
            x: home.x + direction.0 * stride / 1000,
            y: home.y + direction.1 * stride / 1000,
        };
        let origin = position(home);
        let rally = recruits
            .iter()
            .copied()
            .find(|u| breaks_buildings(frame.definition(u)))
            .or_else(|| recruits.iter().copied().find(|u| siege(frame, u)))
            .map(position)
            .filter(|gun| frame.safe_leg(&origin, gun))
            .unwrap_or_else(|| {
                if frame.safe_leg(&origin, &forward) {
                    forward
                } else {
                    origin
                }
            });
        let assembly: Vec<_> = recruits
            .iter()
            .copied()
            .filter(|u| {
                crate::ai::battlefield::distance_to_point(u, &rally) <= square(5300)
                    || distance_sq(u, home) > square(5200)
                        && distance_sq(u, objective) < distance_sq(home, objective)
            })
            .collect();
        let target_size = assault_size(frame.view.age, frame.profile) as usize;
        let now = frame.view.tick;
        if assembly.len() >= 4 {
            self.assembling_since.get_or_insert(now);
        } else {
            self.assembling_since = None;
        }
        let last_stand = frame.workers.is_empty()
            && !known.iter().any(|s| {
                frame.enemy_definition(&s.entity).is_some_and(|d| {
                    d.kind == EntityKind::Building
                        && d.combat
                            .as_ref()
                            .is_some_and(|arms| !arms.weapons.is_empty())
                })
            });
        let defenders = known
            .iter()
            .filter(|s| {
                now - s.last_seen_tick < 360
                    && distance_sq(&s.entity, objective) <= square(8000)
                    && frame.enemy_definition(&s.entity).is_some_and(|d| {
                        d.kind == EntityKind::Unit && d.gatherer.is_none() && d.combat.is_some()
                    })
            })
            .count();
        let raid = frame.rules.micro_depth >= 2
            && defenders == 0
            && now - mark.last_seen_tick <= 160
            && frame.enemy_definition(objective).is_some_and(|d| {
                d.gatherer.is_some()
                    || d.production.is_some()
                    || d.drop_off_resources.as_ref().is_some_and(|r| !r.is_empty())
                    || d.resource_node.as_ref().is_some_and(|r| r.is_farm)
            })
            && frame.safe_leg(&rally, &position(objective));
        let required = if last_stand {
            frame.rules.attack_size as usize
        } else if raid && old.is_empty() {
            target_size.min(5)
        } else {
            target_size
        };
        let radius = if frame.view.age == empire_contracts::generated::AgeId::Imperial {
            6500
        } else {
            4800
        };
        for lead in &assembly {
            let column: Vec<_> = assembly
                .iter()
                .copied()
                .filter(|u| distance_sq(u, lead) <= square(radius))
                .collect();
            let engines = column.iter().filter(|u| siege(frame, u)).count();
            let troops = column.len() - engines;
            let siege_opening = engines > 0
                && troops >= 4
                && troops >= 2 * defenders
                && self
                    .assembling_since
                    .is_some_and(|since| now - since >= 900);
            if (!siege_opening
                && column.len() < required
                && !(engines > 0 && troops >= 2 && frame.workers.is_empty()))
                || (engines > 0 && troops < 2)
            {
                continue;
            }
            self.deployed.extend(column.iter().map(|u| u.id));
            self.assembling_since = None;
            break;
        }
        let column: Vec<_> = force
            .iter()
            .copied()
            .filter(|u| self.deployed.contains(&u.id))
            .collect();
        self.advance(frame, budget, orders, &column, objective);
        let mustering: Vec<_> = recruits
            .into_iter()
            .filter(|unit| {
                !self.deployed.contains(&unit.id)
                    && !siege(frame, unit)
                    && (crate::ai::battlefield::distance_to_point(unit, &rally) > square(1700)
                        || unit.action == Action::Attacking)
            })
            .collect();
        orders.move_units(
            frame,
            budget,
            &mustering,
            MarchOrder {
                key: "muster",
                target: &rally,
                assault: false,
                formation: FormationType::Box,
                interval: 160,
            },
        );
    }

    fn advance(
        &self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        orders: &mut UnitMicro,
        column: &[&Unit],
        objective: &Unit,
    ) {
        let Some(lead) = column
            .iter()
            .min_by_key(|u| (distance_sq(u, objective), u.id))
        else {
            return;
        };
        let origin = position(lead);
        let troops: Vec<_> = column
            .iter()
            .copied()
            .filter(|u| !siege(frame, u))
            .collect();
        let siege_ready = column
            .iter()
            .any(|u| siege(frame, u) && escorted(u, &troops));
        for &gun in column
            .iter()
            .filter(|u| siege(frame, u) && escorted(u, &troops))
        {
            let Some(weapon) = frame.definition(gun).and_then(primary_weapon) else {
                continue;
            };
            let reach = weapon.max_range_milli + 2500;
            let fort = frame
                .enemies
                .near(&position(gun), reach)
                .into_iter()
                .copied()
                .filter(|e| {
                    let distance = distance_sq(gun, e);
                    distance <= square(reach)
                        && distance >= square(weapon.min_range_milli)
                        && frame
                            .enemy_definition(e)
                            .is_some_and(|d| d.kind == EntityKind::Building)
                        && clear_siege_shot(frame, gun, e)
                })
                .max_by_key(|e| {
                    let def = frame.enemy_definition(e);
                    (
                        e.id == objective.id,
                        def.and_then(primary_weapon).is_some(),
                        structure_priority(def),
                        Reverse(distance_sq(gun, e)),
                        Reverse(e.id),
                    )
                });
            if let Some(fort) = fort {
                orders.focus(frame, budget, &[gun], fort);
                budget.hold(&[gun.id]);
            }
        }
        let contacts: Vec<_> = frame
            .enemies
            .near(&origin, 7300)
            .into_iter()
            .copied()
            .filter(|e| {
                e.owner_id >= 0
                    && distance_sq(lead, e) <= square(7300)
                    && (siege_ready || can_storm(frame, column, e))
                    && frame.forts.safe_leg(&origin, &position(e), Some(e.id))
            })
            .collect();
        if !contacts.is_empty() {
            if frame.rules.micro_depth == 0 {
                if let Some(target) = contacts.iter().min_by_key(|e| (distance_sq(lead, e), e.id)) {
                    orders.focus(frame, budget, column, target);
                }
            } else {
                self.combined
                    .engage(frame, budget, orders, column, &contacts, false);
            }
        }
        let target = position(objective);
        let approaching: Vec<_> = column
            .iter()
            .copied()
            .filter(|u| budget.available(u.id) && (!siege(frame, u) || escorted(u, &troops)))
            .collect();
        let breach = (siege_ready || can_storm(frame, column, objective)).then_some(objective.id);
        let target = if frame.forts.safe_leg(&origin, &target, breach) {
            target
        } else {
            let Some(post) = frame.forts.observation_post(
                frame.view.map_width,
                frame.view.map_height,
                &origin,
                &target,
            ) else {
                return;
            };
            post
        };
        orders.move_units(
            frame,
            budget,
            &approaching,
            MarchOrder {
                key: "field-assault",
                target: &target,
                assault: true,
                formation: FormationType::Line,
                interval: 160,
            },
        );
    }
}

fn siege(frame: &TacticalFrame<'_>, unit: &Unit) -> bool {
    frame.definition(unit).is_some_and(|d| has_tag(d, "siege"))
}
