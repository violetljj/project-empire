use crate::ai::{
    CombinedArms, MarchOrder, OrderBudget, ScoutMemory, TacticalFrame, UnitMicro, assault_size,
    battlefield::{distance_sq, square},
    breaks_buildings, escorted, has_tag,
    scout_memory::position,
    structure_priority,
};
use crate::engine::VisibleEntityView as Unit;
use crate::math::{dist_milli, normalize_milli};
use empire_contracts::generated::{EntityActionState as Action, EntityKind, FormationType, Vec2i};
use std::{cmp::Reverse, collections::BTreeSet};
#[path = "endgame_sweep.rs"]
mod endgame_sweep;
#[path = "field_advance.rs"]
mod field;
#[path = "siege_column.rs"]
mod siege_column;
use crate::ai::Posture;

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct OpeningMuster {
    deployed: BTreeSet<u32>,
    sweep: endgame_sweep::EndgameSweep,
    assembling_since: Option<u32>,
    combined: CombinedArms,
}

impl OpeningMuster {
    pub fn withdraw_from_forts(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        micro: &mut UnitMicro,
        home: &Unit,
    ) {
        let home = position(home);
        for fort in frame.forts.forts() {
            let exposed = crate::ai::exposed_at_fort(frame, budget, fort);
            if exposed.is_empty() {
                continue;
            }
            let from = crate::ai::combined_arms::center(&exposed);
            let target = if frame.safe_leg(&from, &home) {
                home.clone()
            } else {
                crate::ai::unit_micro::away_from_point(
                    frame,
                    &from,
                    &fort.position,
                    fort.radius + 1600,
                )
            };
            micro.move_units(
                frame,
                budget,
                &exposed,
                MarchOrder {
                    key: &format!("withdraw-fort-{}", fort.id),
                    target: &target,
                    assault: false,
                    formation: FormationType::Box,
                    interval: 80,
                },
            );
            for unit in exposed {
                self.deployed.remove(&unit.id);
                budget.hold(&[unit.id]);
            }
        }
        micro.hold_withdrawing(frame, budget);
    }

    pub fn gather(
        &mut self,
        frame: &TacticalFrame<'_>,
        memory: &ScoutMemory,
        budget: &mut OrderBudget<'_>,
        orders: &mut UnitMicro,
        scout: Option<u32>,
        posture: Posture,
    ) {
        let Some(home) = frame.home else {
            return;
        };
        let force: Vec<_> = frame
            .army
            .iter()
            .copied()
            .filter(|u| Some(u.id) != scout && !orders.crews.boarding(u.id))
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
            self.sweep.run(frame, memory, budget, orders, &force, home);
            return;
        };
        self.sweep.release(&mut self.deployed);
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
        let opening = assault_size(frame.view.age, frame.profile) as usize;
        let massing = matches!(
            frame.view.age,
            empire_contracts::generated::AgeId::Castle
                | empire_contracts::generated::AgeId::Imperial
        ) && frame.workers.len() >= 28
            && force.len() >= 40;
        let target_size = if massing {
            (force.len() * 2 / 3).clamp(40, 100)
        } else {
            opening
        };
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
        } else if massing
            && (self
                .assembling_since
                .is_some_and(|since| now - since >= 900)
                || frame.view.population_cap - frame.view.population < 3)
        {
            opening.min(target_size)
        } else if !massing && raid && old.is_empty() {
            target_size.min(5)
        } else {
            target_size
        };
        let radius = if target_size >= 20 { 6500 } else { 4800 };
        for lead in &assembly {
            let column: Vec<_> = assembly
                .iter()
                .copied()
                .filter(|u| distance_sq(u, lead) <= square(radius))
                .collect();
            let engines = column.iter().filter(|u| siege(frame, u)).count();
            let strength = column.len()
                + column
                    .iter()
                    .map(|u| orders.crews.size(u.id))
                    .sum::<usize>();
            let troops = column.len() - engines;
            let siege_opening = engines > 0
                && troops >= 4
                && troops >= 2 * defenders
                && self
                    .assembling_since
                    .is_some_and(|since| now - since >= 900);
            if (!siege_opening
                && strength < required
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
        let column = siege_column::detach(frame, memory, budget, orders, column);
        let depth = frame.rules.micro_depth;
        let mounted: Vec<_> = column
            .iter()
            .copied()
            .filter(|u| frame.definition(u).is_some_and(|d| has_tag(d, "cavalry")))
            .take(5.min(column.len() / 3))
            .collect();
        let raid_target = if posture != Posture::Defend
            && (depth >= 2 || depth > 0 && posture == Posture::Raid)
            && column.len() >= (frame.rules.attack_size + 2) as usize
            && mounted.len() >= 4
        {
            known
                .iter()
                .filter(|s| {
                    frame
                        .enemy_definition(&s.entity)
                        .is_some_and(|d| d.gatherer.is_some())
                })
                .min_by_key(|s| (distance_sq(mounted[0], &s.entity), s.entity.id))
                .map(|s| &s.entity)
        } else {
            None
        };
        if raid_target.is_some() {
            field::Advance {
                memory,
                objective,
                raid: raid_target,
            }
            .run(frame, budget, orders, &self.combined, &mounted);
        }
        let available: Vec<_> = column
            .into_iter()
            .filter(|u| {
                budget.available(u.id)
                    && (raid_target.is_none() || !mounted.iter().any(|r| r.id == u.id))
            })
            .collect();
        let columns = if depth >= 2 {
            crate::ai::march_columns(&available, Some(&position(objective)))
        } else {
            vec![available]
        };
        for units in columns {
            field::Advance {
                memory,
                objective,
                raid: None,
            }
            .run(frame, budget, orders, &self.combined, &units);
        }
    }
}

fn siege(frame: &TacticalFrame<'_>, unit: &Unit) -> bool {
    frame.definition(unit).is_some_and(|d| has_tag(d, "siege"))
}
