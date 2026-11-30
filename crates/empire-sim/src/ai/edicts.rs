use super::battlefield::{distance_sq, movement_speed, square};
use super::resource_priorities::resource_parts;
use super::{CountdownMode, OrderBudget, Posture, TacticalFrame, age_rank, has_tag};
use empire_contracts::generated::{
    AgeDef, EntityActionState as Action, ResourceType, RoyalEdictDef, SIM_TPS,
};
use std::cmp::Reverse;
use std::collections::BTreeSet;

pub struct EdictSituation<'a> {
    pub posture: Posture,
    pub advance: Option<&'a AgeDef>,
    pub busy_yards: usize,
    pub crisis: Option<CountdownMode>,
    pub disabled: &'a BTreeSet<&'a str>,
}

pub fn choose_edict<'a>(
    frame: &TacticalFrame<'_>,
    budget: &OrderBudget<'_>,
    edicts: &'a [RoyalEdictDef],
    situation: EdictSituation<'_>,
) -> Option<&'a RoyalEdictDef> {
    let EdictSituation {
        posture,
        advance: age,
        busy_yards,
        crisis,
        disabled,
    } = situation;
    let view = frame.view;
    if view.active_edict_id.is_some() || view.edict_cooldown_ticks > 0 {
        return None;
    }
    let fighting = frame
        .army
        .iter()
        .filter(|u| u.action == Action::Attacking)
        .count() as i64;
    let home_threats: Vec<_> = frame
        .enemies
        .items()
        .iter()
        .copied()
        .filter(|e| {
            frame
                .home
                .is_some_and(|home| distance_sq(home, e) < square(9000))
                && frame
                    .enemy_definition(e)
                    .is_some_and(|d| d.combat.is_some() && d.gatherer.is_none())
        })
        .collect();
    let emergency = posture == Posture::Defend
        && (home_threats.len() >= 2
            || home_threats.iter().any(|e| {
                frame
                    .enemy_definition(e)
                    .is_some_and(|d| has_tag(d, "siege"))
            }));
    let funded = frame
        .own
        .items()
        .iter()
        .filter(|e| {
            e.is_complete
                && view.population < view.population_cap
                && frame.definition(e).is_some_and(|d| {
                    has_tag(d, "military")
                        && d.production.as_ref().is_some_and(|p| {
                            p.trainable_ids.iter().any(|id| {
                                view.resolved_defs.get(id).is_some_and(|d| {
                                    has_tag(d, "military")
                                        && !disabled.contains(id.as_str())
                                        && age_rank(d.age) <= age_rank(view.age)
                                        && d.cost.as_ref().is_some_and(|c| budget.can_afford(c))
                                })
                            })
                        })
                })
        })
        .count() as i64;
    let reinforcements = fighting > 0
        || emergency
        || matches!(posture, Posture::Raid | Posture::Siege)
        || posture == Posture::Defend && home_threats.len() > frame.army.len();
    let busy = busy_yards as i64;
    let training = 3 * busy
        + if reinforcements {
            (funded - busy).max(0)
        } else {
            0
        };
    let moving = frame
        .army
        .iter()
        .filter(|e| e.action == Action::Moving)
        .count() as i64;
    let gold_speed: i64 = frame
        .own
        .items()
        .iter()
        .filter(|e| {
            e.action == Action::Trading
                && e.trade_cargo_resource.unwrap_or(ResourceType::Gold) == ResourceType::Gold
        })
        .filter_map(|e| frame.definition(e).filter(|d| has_tag(d, "trade")))
        .map(|d| i64::from(movement_speed(d)))
        .sum();
    let sites = view
        .visible_objectives
        .iter()
        .filter(|e| {
            e.sacred_owner_id == Some(view.player_id)
                && frame
                    .enemy_definition(e)
                    .is_some_and(|d| has_tag(d, "sacred_site"))
        })
        .count() as i64;
    let works = frame.own.items().iter().filter(|e| !e.is_complete).count() as i64;
    edicts
        .iter()
        .filter(|edict| edict.prestige_cost <= view.prestige)
        .filter_map(|edict| {
            let effect = &edict.effects;
            let cost = i64::from(edict.prestige_cost);
            let weapon_boost =
                i64::from(effect.attack_cooldown_pct) + 10 * i64::from(effect.armor_add);
            if let Some(crisis) = crisis {
                let levy: i64 = edict
                    .spawn_units_at_tc
                    .iter()
                    .filter(|batch| {
                        view.resolved_defs
                            .get(&batch.def_id)
                            .is_some_and(|d| d.combat.is_some())
                    })
                    .map(|batch| i64::from(batch.count))
                    .sum();
                let weight = (frame.army.len() as i64).max(1);
                let marching = if crisis == CountdownMode::Assault {
                    weight
                } else {
                    weight / 2
                };
                let utility = weight * weapon_boost
                    + marching * i64::from(effect.unit_speed_pct)
                    + training * i64::from(effect.train_speed_pct)
                    + 90 * levy;
                let score = 100 * utility / cost.max(1);
                return (score > 0).then_some((edict, score));
            }
            let combat = if emergency { fighting.max(4) } else { fighting };
            let levy: i64 = edict
                .spawn_units_at_tc
                .iter()
                .map(|batch| i64::from(batch.count))
                .sum();
            let mut utility = combat * weapon_boost + if emergency { 75 * levy } else { 0 };
            utility += training * i64::from(effect.train_speed_pct)
                + if reinforcements {
                    (moving + busy) * i64::from(effect.unit_speed_pct)
                } else {
                    0
                };
            let duration = i64::from(edict.duration_ticks);
            let gold = gold_speed * duration * 24 / 20_000 + sites * duration / 20;
            utility += gold * i64::from(effect.gold_income_multiplier_pct) / 100;
            utility += works * i64::from(effect.build_speed_pct)
                + frame.workers.len() as i64 * i64::from(effect.gather_rate_pct) / 2;
            let amounts = edict
                .grant_resources
                .as_ref()
                .map_or([0; 4], resource_parts);
            let bill = age.map_or([0; 4], |age| resource_parts(&age.advance_cost));
            let balances = resource_parts(&view.resources);
            let mut missing = false;
            let mut covers = true;
            for i in 0..4 {
                let gap = (bill[i] - balances[i]).max(0);
                utility += gap.min(amounts[i]);
                missing |= gap > 0;
                covers &= balances[i] + amounts[i] >= bill[i];
            }
            if let Some(age) = age
                && edict.grant_resources.is_some()
                && missing
                && covers
            {
                utility += i64::from(age.advance_ticks) / i64::from(SIM_TPS);
            }
            let score = 100 * utility / cost;
            (utility >= cost && score > 0).then_some((edict, score))
        })
        .min_by(|(a, x), (b, y)| {
            Reverse(x)
                .cmp(&Reverse(y))
                .then_with(|| a.id.encode_utf16().cmp(b.id.encode_utf16()))
        })
        .map(|(edict, _)| edict)
}
