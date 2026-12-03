use crate::ai::{
    CombinedArms, OrderBudget, ScoutMemory, TacticalFrame, UnitMicro,
    battlefield::{distance_sq, movement_speed, square},
    has_tag, primary_weapon,
    scout_memory::position,
};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{AbilityDef, EntityActionState as Action, EntityKind};
use std::cmp::Reverse;

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct OpeningGuard {
    combined: CombinedArms,
}

impl OpeningGuard {
    pub fn run(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        micro: &mut UnitMicro,
        abilities: &[AbilityDef],
    ) {
        let scout = micro.scout_id;
        let field: Vec<_> = frame
            .army
            .iter()
            .copied()
            .filter(|unit| {
                scout != Some(unit.id)
                    && !micro.crews.boarding(unit.id)
                    && frame.definition(unit).is_some_and(|d| !has_tag(d, "siege"))
            })
            .collect();
        self.combined.regroup(frame, budget, micro, &field);
        micro.skirmish(frame, budget, &field);
        micro.activate_abilities(frame, budget, abilities);
        let Some(home) = frame.home.filter(|_| !frame.army.is_empty()) else {
            return;
        };
        let (alarm, immediate) = if frame.view.water_frozen {
            (12_000, 8000)
        } else {
            (10_000, 6300)
        };
        let near_home: Vec<_> = frame
            .enemies
            .near(&position(home), alarm)
            .into_iter()
            .copied()
            .filter(|enemy| distance_sq(home, enemy) < square(alarm))
            .collect();
        let invaders: Vec<_> = near_home
            .iter()
            .copied()
            .filter(|enemy| {
                frame.enemy_definition(enemy).is_some_and(|d| {
                    d.kind == EntityKind::Unit && d.combat.is_some() && d.gatherer.is_none()
                }) && (enemy.action == Action::Attacking
                    || distance_sq(home, enemy) < square(immediate))
            })
            .collect();
        let at_home = invaders.iter().copied().max_by_key(|enemy| {
            let priority = if frame
                .enemy_definition(enemy)
                .is_some_and(|d| has_tag(d, "siege") || has_tag(d, "monk"))
            {
                90
            } else {
                65
            };
            let wounds = i128::from(18) * i128::from(enemy.max_hp - enemy.hp)
                / i128::from(enemy.max_hp.max(1));
            (
                (priority + wounds) * 1_000_000 - distance_sq(home, enemy) / 5,
                Reverse(enemy.id),
            )
        });
        let worksite = if at_home.is_none() && frame.rules.micro_depth == 1 {
            worksite_threat(frame, home)
        } else {
            None
        };
        let Some(target) = at_home.or(worksite) else {
            return;
        };
        let troops = || {
            frame.army.iter().copied().filter(|unit| {
                (scout != Some(unit.id) || distance_sq(home, unit) < square(9000))
                    && frame.definition(unit).is_some_and(|d| !has_tag(d, "siege"))
            })
        };
        let mut defenders: Vec<_> = troops()
            .filter(|unit| {
                if worksite.is_some() {
                    distance_sq(target, unit) <= square(10_500)
                        && frame.safe_leg(&position(unit), &position(target))
                } else {
                    distance_sq(home, unit) < square(14_000)
                }
            })
            .collect();
        if defenders.is_empty() && worksite.is_none() {
            defenders.extend(troops());
        }
        defenders.sort_by_key(|unit| (distance_sq(target, unit), unit.id));
        defenders.truncate(if worksite.is_some() {
            3
        } else {
            (2 * invaders.len()).max(2)
        });
        if frame.rules.micro_depth == 0 {
            micro.focus(frame, budget, &defenders, target);
        } else {
            let worksite_targets = [target];
            let contacts = if worksite.is_some() {
                worksite_targets.as_slice()
            } else {
                &near_home
            };
            self.combined
                .engage(frame, budget, micro, &defenders, contacts, true);
        }
        budget.hold(&defenders.iter().map(|unit| unit.id).collect::<Vec<_>>());
    }
}

fn worksite_threat<'a>(frame: &TacticalFrame<'a>, home: &Unit) -> Option<&'a Unit> {
    frame
        .enemies
        .items()
        .iter()
        .copied()
        .filter(|enemy| {
            let Some(def) = frame.enemy_definition(enemy).filter(|d| {
                enemy.owner_id >= 0
                    && d.kind == EntityKind::Unit
                    && d.gatherer.is_none()
                    && !has_tag(d, "ship")
            }) else {
                return false;
            };
            let Some(weapon) = primary_weapon(def) else {
                return false;
            };
            let range = 5200.min(weapon.max_range_milli + 2600);
            frame.workers.iter().any(|worker| {
                matches!(worker.action, Action::Gathering | Action::Returning)
                    && distance_sq(worker, enemy) <= square(range)
            })
        })
        .min_by_key(|enemy| (distance_sq(home, enemy), enemy.id))
}

pub(super) fn choose_scout<'a>(
    frame: &TacticalFrame<'a>,
    memory: &ScoutMemory,
    micro: &mut UnitMicro,
) -> (Option<&'a Unit>, bool) {
    let mobile: Vec<_> = frame
        .army
        .iter()
        .copied()
        .filter(|e| {
            !micro.crews.boarding(e.id) && frame.definition(e).is_some_and(|d| !has_tag(d, "siege"))
        })
        .collect();
    if mobile.len() < frame.army.len() && mobile.len() <= 2 && memory.contacts().any(|e| !e.vacated)
    {
        micro.scout_id = None;
        return (None, false);
    }
    let light_horse = |u: &Unit| {
        frame
            .definition(u)
            .is_some_and(|d| has_tag(d, "light_cavalry"))
    };
    let reinforcement = mobile
        .iter()
        .any(|u| u.hp * 2 >= u.max_hp && light_horse(u));
    if let Some(previous) = mobile
        .iter()
        .copied()
        .find(|u| Some(u.id) == micro.scout_id && (u.hp * 4 >= u.max_hp || !reinforcement))
    {
        return (Some(previous), false);
    }
    if memory.campaign_contacts().any(|e| !e.vacated) && !mobile.iter().any(|u| light_horse(u)) {
        return (None, false);
    }
    let chosen = mobile
        .into_iter()
        .filter_map(|u| {
            let d = frame.definition(u)?;
            let rating =
                d.vision_radius_tiles * movement_speed(d) * if u.hp * 4 < u.max_hp { 1 } else { 4 };
            Some((u, rating))
        })
        .max_by_key(|(u, rating)| (*rating, Reverse(u.id)))
        .map(|(u, _)| u);
    micro.set_scout(chosen.map(|u| u.id));
    (chosen, true)
}
