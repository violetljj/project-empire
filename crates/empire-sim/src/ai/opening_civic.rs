use super::{OpeningCatalog, OrderBudget, Posture, TacticalFrame, has_tag};
use crate::ai::{military::trained_units, resource_priorities::resource_parts};
use empire_contracts::generated::{AgeId, EntityDef, SIM_TPS, VictoryCountdownKind};
use std::collections::BTreeSet;

pub(super) fn observed_sacred_target(frame: &TacticalFrame<'_>) -> bool {
    frame
        .resources
        .sacred()
        .chain(&frame.view.visible_objectives)
        .any(|e| {
            frame
                .enemy_definition(e)
                .is_some_and(|d| has_tag(d, "sacred_site") || has_tag(d, "relic"))
        })
}

pub(in crate::ai) fn needs_monk(frame: &TacticalFrame<'_>) -> bool {
    frame.profile.is_some_and(|p| {
        p.preferred_unit_tags.iter().any(|tag| tag == "monk") && frame.army.len() >= 2
    }) || observed_sacred_target(frame)
        || frame.army.len() >= 2 * frame.rules.attack_size as usize
        || frame
            .army
            .iter()
            .any(|u| i64::from(u.hp) * 100 < i64::from(u.max_hp) * 85)
}

pub(super) fn first_monastery<'a>(
    frame: &TacticalFrame<'_>,
    budget: &OrderBudget<'_>,
    config: &OpeningCatalog<'a>,
    existing: &BTreeSet<&str>,
) -> Option<&'a EntityDef> {
    let nation = config.nation?;
    let trains_monk = |d: &EntityDef| {
        trained_units(
            d,
            frame.view.age,
            Some(&nation.civilization.unique_unit_id),
            &config.disabled,
            &config.definitions,
        )
        .iter()
        .any(|u| has_tag(u, "monk"))
    };
    // An unfinished local replacement already counts as the first producer.
    if frame.workers.is_empty()
        || frame.home.is_none()
        || existing
            .iter()
            .any(|id| config.definitions.get(id).is_some_and(|d| trains_monk(d)))
    {
        return None;
    }
    let stock = budget.funds();
    config
        .buildings
        .iter()
        .copied()
        .filter(|d| trains_monk(d))
        .filter_map(|d| Some((d, d.cost.as_ref()?)))
        .filter(|(_, c)| stock.food >= c.food && stock.gold >= c.gold && stock.stone >= c.stone)
        .min_by_key(|(_, c)| {
            (
                stock.wood < c.wood,
                resource_parts(c).into_iter().sum::<i64>(),
            )
        })
        .filter(|(_, c)| {
            stock.wood >= c.wood
                || super::has_income(frame, empire_contracts::generated::ResourceType::Wood)
        })
        .map(|(d, _)| d)
}

pub(super) fn project<'a>(
    frame: &TacticalFrame<'_>,
    budget: &OrderBudget<'_>,
    config: &OpeningCatalog<'a>,
    posture: Posture,
    existing: &BTreeSet<&str>,
    observed_victory_clock: bool,
) -> Option<&'a EntityDef> {
    let worker = *frame.workers.first()?;
    let nation = config.nation?;
    // Let one Imperial teammate fund the alternative victory while the other keeps
    // fielding troops. Select the sponsor using only public seats, not allied stockpiles.
    if observed_victory_clock
        && frame.view.age == AgeId::Imperial
        && frame.view.tick >= 20 * 60 * SIM_TPS
        && frame
            .view
            .victory_countdown
            .as_ref()
            .is_none_or(|clock| clock.kind == VictoryCountdownKind::SacredSites)
        && frame.workers.len() >= 4
        && frame.army.len() >= 2 * frame.rules.attack_size as usize
    {
        let mut allies = frame
            .view
            .other_players
            .iter()
            .filter(|seat| {
                seat.team == frame.view.team
                    && !seat.defeated
                    && frame.view.allied_player_ids.contains(&seat.player_id)
            })
            .peekable();
        if allies.peek().is_some()
            && !allies
                .any(|seat| seat.age == AgeId::Imperial && seat.player_id < frame.view.player_id)
            && let Some(wonder) = config
                .buildings
                .iter()
                .copied()
                .find(|d| has_tag(d, "wonder"))
            && !existing.contains(wonder.id.as_str())
            && !frame
                .view
                .allied_entities
                .iter()
                .any(|site| site.def_id == wonder.id)
        {
            return Some(wonder);
        }
    }
    let signature_id = nation.civilization.unique_building_id.as_deref();
    let missing = || {
        config.buildings.iter().copied().filter(|d| {
            !existing.contains(d.id.as_str())
                && d.cost.as_ref().is_some_and(|c| budget.can_afford(c))
                && (Some(d.id.as_str()) == signature_id || !nation.unique_buildings.contains(&d.id))
        })
    };
    let signature = missing().find(|d| Some(d.id.as_str()) == signature_id);
    if signature.is_some() && posture != Posture::Sacred {
        return signature;
    }
    if frame.rules.micro_depth > 0
        && needs_monk(frame)
        && let Some(monastery) = missing().find(|d| {
            trained_units(
                d,
                frame.view.age,
                Some(&nation.civilization.unique_unit_id),
                &config.disabled,
                &config.definitions,
            )
            .iter()
            .any(|u| has_tag(u, "monk"))
        })
    {
        return Some(monastery);
    }
    if signature.is_some() {
        return signature;
    }
    if frame.home.is_some()
        && frame.workers.len() >= 3
        && posture != Posture::Defend
        && matches!(frame.view.age, AgeId::Castle | AgeId::Imperial)
    {
        let worker_cost = frame
            .definition(worker)
            .and_then(|w| w.cost.as_ref())
            .map_or([0; 4], resource_parts);
        let additional = nation
            .civilization
            .extra_unique_building_ids
            .iter()
            .flatten()
            .find_map(|id| {
                config.buildings.iter().copied().find(|d| {
                    d.id == *id
                        && Some(id.as_str()) != signature_id
                        && !existing.contains(id.as_str())
                        && d.cost.as_ref().is_some_and(|cost| {
                            resource_parts(cost)
                                .into_iter()
                                .zip(worker_cost)
                                .zip(resource_parts(budget.funds()))
                                .all(|((bill, crew), stock)| bill + crew <= stock)
                        })
                })
            });
        if additional.is_some() {
            return additional;
        }
    }
    if frame.rules.micro_depth > 0 {
        let markets: Vec<_> = frame
            .own
            .items()
            .iter()
            .filter_map(|e| frame.definition(e))
            .filter(|d| has_tag(d, "market"))
            .collect();
        let hub = markets.iter().any(|d| {
            d.building_aura
                .as_ref()
                .is_some_and(|a| a.is_domestic_trade_hub == Some(true))
        });
        let stock = resource_parts(budget.funds());
        let imbalanced = stock.iter().any(|&n| n > 750) && stock[..3].iter().any(|&n| n < 120);
        if (markets.is_empty() && imbalanced || markets.len() == 1 && hub)
            && let Some(market) = missing().find(|d| has_tag(d, "market"))
        {
            return Some(market);
        }
    }
    let has_farm = frame.own.items().iter().any(|e| {
        frame
            .definition(e)
            .is_some_and(|d| d.resource_node.as_ref().is_some_and(|r| r.is_farm))
    });
    let drill_yard = frame.own.items().iter().any(|e| {
        frame
            .definition(e)
            .and_then(|d| d.production.as_ref())
            .is_some_and(|p| {
                p.trainable_ids.iter().any(|id| {
                    config
                        .definitions
                        .get(id.as_str())
                        .is_some_and(|u| has_tag(u, "military"))
                })
            })
    });
    missing().find(|d| {
        d.building_aura.as_ref().is_some_and(|a| {
            a.farm_bonus_pct.unwrap_or(0) != 0 && has_farm
                || a.military_train_pct.unwrap_or(0) != 0
                    && drill_yard
                    && frame.army.len() >= frame.rules.attack_size as usize
                || a.build_speed_pct.unwrap_or(0) != 0 && frame.workers.len() >= 12
        })
    })
}
