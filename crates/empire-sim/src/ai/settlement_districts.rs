use crate::ai::battlefield::{distance_sq, square};
use crate::ai::opening_infrastructure::is_farm;
use crate::ai::opening_plan::{OpeningCatalog, OpeningPlan};
use crate::ai::resource_priorities::resource_parts;
use crate::ai::scout_memory::position;
use crate::ai::{OrderBudget, Posture, TacticalFrame, has_tag};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    AgeId, EntityActionState, EntityDef, EntityKind, ProsperityTierDef, ResourceType,
};
use std::collections::{BTreeMap, BTreeSet};

#[derive(Clone, Copy)]
pub(super) struct Site<'a> {
    pub def: &'a EntityDef,
    pub anchor: Option<&'a Unit>,
    pub activates_hub: bool,
}

pub(super) fn district<'a>(
    frame: &'a TacticalFrame<'a>,
    budget: &OrderBudget<'_>,
    config: &OpeningCatalog<'a>,
    plan: &OpeningPlan<'_>,
) -> Option<Site<'a>> {
    let home = frame.home?;
    let profile = frame.profile?;
    let signature = config.nation?.civilization.unique_building_id.as_deref()?;
    if plan.threat.is_some() || plan.posture == Posture::Defend || frame.workers.len() < 3 {
        return None;
    }
    let def = config
        .buildings
        .iter()
        .copied()
        .find(|d| d.id == signature)?;
    let aura = def.building_aura.as_ref()?;
    let cost = def.cost.as_ref()?;
    let own = frame.own.items();
    let copies: Vec<_> = own.iter().copied().filter(|e| e.def_id == def.id).collect();
    if copies.iter().any(|e| !e.is_complete) {
        return None;
    }
    let Some(&hub) = copies.first() else {
        if !budget.can_afford(cost) {
            return None;
        }
        let anchor = if aura.mining_gather_pct.unwrap_or(0) != 0 && def.drop_off_resources.is_some()
        {
            frame
                .resources
                .reports()
                .filter(|e| {
                    let kind = frame
                        .definition(e)
                        .and_then(|d| d.resource_node.as_ref())
                        .map(|node| node.resource_type);
                    matches!(kind, Some(ResourceType::Gold | ResourceType::Stone))
                        && e.resource_remaining.unwrap_or(0) > 0
                        && distance_sq(e, home) <= square(12000)
                        && frame.safe_leg(&position(home), &position(e))
                })
                .min_by_key(|e| (distance_sq(e, home), e.id))
        } else {
            None
        };
        return Some(Site {
            def,
            anchor,
            activates_hub: false,
        });
    };
    let radius = square(aura.radius_tiles * 1000);
    let mut site = Site {
        def,
        anchor: None,
        activates_hub: false,
    };
    if aura.is_domestic_trade_hub == Some(true)
        && profile.trade_bias >= 60
        && !own.iter().any(|e| {
            e.id != hub.id
                && e.action != EntityActionState::Dead
                && frame.definition(e).is_some_and(|d| has_tag(d, "market"))
                && distance_sq(e, hub) >= square(8000)
        })
    {
        site.def = config.buildings.iter().copied().find(|d| {
            has_tag(d, "market")
                && !d
                    .building_aura
                    .as_ref()
                    .is_some_and(|a| a.is_domestic_trade_hub == Some(true))
        })?;
        site.activates_hub = true;
    } else if aura.farm_gold_per_deposit.unwrap_or(0) != 0 {
        let farms: Vec<_> = own
            .iter()
            .filter(|e| frame.definition(e).is_some_and(is_farm) && distance_sq(e, hub) <= radius)
            .collect();
        if farms.len() >= (frame.workers.len() / 4).min(6) || farms.iter().any(|f| !f.is_complete) {
            return None;
        }
        site.def = config.buildings.iter().copied().find(|d| is_farm(d))?;
        site.anchor = Some(hub);
        site.activates_hub = farms.is_empty();
    } else if aura.gold_per_nearby_distinct_building.unwrap_or(0) != 0 {
        let kinds: BTreeSet<_> = own
            .iter()
            .filter(|e| {
                e.id != hub.id
                    && distance_sq(e, hub) <= radius
                    && frame
                        .definition(e)
                        .is_some_and(|d| d.kind == EntityKind::Building)
            })
            .map(|e| e.def_id.as_str())
            .collect();
        if kinds.len() >= (frame.workers.len() / 2 + 2).min(10) {
            return None;
        }
        site.def = config
            .buildings
            .iter()
            .copied()
            .filter_map(|d| {
                let cost = d.cost.as_ref()?;
                if config.nation?.unique_buildings.contains(&d.id)
                    || kinds.contains(d.id.as_str())
                    || !budget.can_afford(cost)
                {
                    return None;
                }
                let utility = d.prosperity_points.unwrap_or(0)
                    + 6 * i32::from(
                        d.production
                            .as_ref()
                            .is_some_and(|p| !p.researchable_ids.is_empty()),
                    )
                    + 4 * i32::from(
                        d.production
                            .as_ref()
                            .is_some_and(|p| !p.trainable_ids.is_empty()),
                    )
                    + 3 * i32::from(d.drop_off_resources.as_ref().is_some_and(|r| !r.is_empty()));
                let score = 1000 * i64::from(utility)
                    / resource_parts(cost).into_iter().sum::<i64>().max(1);
                (score > 0).then_some((std::cmp::Reverse(score), d.id.as_str(), d))
            })
            .min_by_key(|(score, id, _)| (*score, *id))
            .map(|(_, _, d)| d)?;
        site.anchor = Some(hub);
    } else {
        if frame.view.age == AgeId::Dark
            || copies.len() >= profile.unique_building_target_count as usize
        {
            return None;
        }
        if aura.network_scale_per_copy_pct.unwrap_or(0) != 0
            && frame.workers.len() >= 3 * (copies.len() + 1)
        {
            let beneficiaries = own
                .iter()
                .copied()
                .chain(frame.resources.reports())
                .filter(|e| {
                    frame.definition(e).is_some_and(|d| {
                        is_farm(d)
                            || d.resource_node.as_ref().is_some_and(|r| {
                                matches!(r.resource_type, ResourceType::Stone | ResourceType::Gold)
                                    && e.resource_remaining.unwrap_or(0) > 0
                            })
                            || has_tag(d, "military")
                                && d.production
                                    .as_ref()
                                    .is_some_and(|p| !p.trainable_ids.is_empty())
                    })
                })
                .take(copies.len())
                .count();
            if beneficiaries < copies.len() {
                return None;
            }
        } else if frame.workers.len() < 4 * copies.len()
            || !aura
                .spawn_entity_def_id
                .as_ref()
                .and_then(|id| frame.view.resolved_defs.get(id))
                .is_some_and(|d| has_tag(d, "herdable"))
        {
            return None;
        }
    }
    let price = site.def.cost.as_ref()?;
    if !budget.can_afford(price) {
        return None;
    }
    if let Some(age) = plan.age
        && plan.age_ready
        && frame.workers.len() >= plan.age_workers
    {
        let stock = resource_parts(budget.funds());
        let advance = resource_parts(&age.advance_cost);
        if stock.iter().zip(advance).all(|(s, a)| 4 * s >= 3 * a)
            && resource_parts(price)
                .iter()
                .zip(stock)
                .zip(advance)
                .any(|((&c, s), a)| c > 0 && s - c < a)
        {
            return None;
        }
    }
    Some(site)
}

fn local_points(def: &EntityDef, copies: i32) -> i32 {
    let points = def.prosperity_points.unwrap_or(0);
    if has_tag(def, "house") {
        8.min(4.min(copies) * points)
    } else {
        2.min(copies) * points
    }
}

pub(super) fn civic_anchor<'a>(
    frame: &'a TacticalFrame<'a>,
    def: &EntityDef,
    signature: Option<&str>,
    additional: bool,
) -> Option<&'a Unit> {
    if Some(def.id.as_str()) == signature || has_tag(def, "market") {
        return None;
    }
    let aura = def.building_aura.as_ref();
    let own = frame.own.items();
    if additional {
        let home = frame.home?;
        if aura.is_some_and(|a| a.mining_gather_pct.unwrap_or(0) != 0)
            && let Some(mine) = frame
                .resources
                .reports()
                .filter(|e| {
                    frame
                        .definition(e)
                        .and_then(|d| d.resource_node.as_ref())
                        .is_some_and(|r| {
                            matches!(r.resource_type, ResourceType::Gold | ResourceType::Stone)
                        })
                        && e.resource_remaining.unwrap_or(0) > 0
                        && distance_sq(e, home) <= square(16000)
                        && frame.safe_leg(&position(home), &position(e))
                })
                .min_by_key(|e| (distance_sq(e, home), e.id))
        {
            return Some(mine);
        }
        if has_tag(def, "defense") {
            let enemy = frame
                .enemies
                .items()
                .iter()
                .copied()
                .filter(|e| {
                    frame
                        .enemy_definition(e)
                        .is_some_and(|d| d.combat.is_some())
                })
                .min_by_key(|e| (distance_sq(e, home), e.id));
            let objective = frame
                .view
                .visible_objectives
                .iter()
                .filter(|e| {
                    frame.definition(e).is_some_and(|d| {
                        d.is_trade_waystation == Some(true) || has_tag(d, "sacred_site")
                    })
                })
                .min_by_key(|e| (distance_sq(e, home), e.id));
            if let Some(site) = enemy.or(objective) {
                return Some(site);
            }
        }
        let infantry = aura.is_some_and(|a| a.infantry_heal_per_interval.unwrap_or(0) != 0);
        if has_tag(def, "defense")
            || infantry
            || aura.is_some_and(|a| {
                a.military_train_pct.unwrap_or(0) != 0 || a.unit_attack_pct.unwrap_or(0) != 0
            })
        {
            let yard = own
                .iter()
                .copied()
                .filter(|e| {
                    e.is_complete
                        && frame.definition(e).is_some_and(|d| {
                            has_tag(d, "military")
                                && d.production.as_ref().is_some_and(|p| {
                                    p.trainable_ids.iter().any(|id| {
                                        frame.view.resolved_defs.get(id).is_some_and(|u| {
                                            u.combat.is_some()
                                                && !has_tag(u, "ship")
                                                && (!infantry || has_tag(u, "infantry"))
                                        })
                                    })
                                })
                        })
                        && distance_sq(e, home) <= square(16000)
                        && frame.safe_leg(&position(home), &position(e))
                })
                .min_by_key(|e| (distance_sq(e, home), e.id));
            if yard.is_some() {
                return yard;
            }
        }
        return Some(home);
    }
    let aura = aura?;
    if aura.farm_bonus_pct.unwrap_or(0) != 0
        && let Some(farm) = own
            .iter()
            .copied()
            .find(|e| frame.definition(e).is_some_and(is_farm))
    {
        return Some(farm);
    }
    if aura.military_train_pct.unwrap_or(0) != 0
        && frame.army.len() >= frame.rules.attack_size as usize
    {
        return own.iter().copied().find(|e| {
            frame
                .definition(e)
                .and_then(|d| d.production.as_ref())
                .is_some_and(|p| {
                    p.trainable_ids.iter().any(|id| {
                        frame
                            .view
                            .resolved_defs
                            .get(id)
                            .is_some_and(|u| has_tag(u, "military"))
                    })
                })
        });
    }
    None
}

pub(super) fn prosperity<'a>(
    frame: &TacticalFrame<'_>,
    budget: &OrderBudget<'_>,
    config: &OpeningCatalog<'a>,
    plan: &OpeningPlan<'_>,
    tiers: &[ProsperityTierDef],
) -> Option<(&'a EntityDef, bool)> {
    if frame.rules.micro_depth == 0
        || tiers.is_empty()
        || plan.threat.is_some()
        || frame.view.age == AgeId::Dark
        || frame.workers.len() < 6
    {
        return None;
    }
    let own = frame.own.items();
    let centers: Vec<_> = own
        .iter()
        .copied()
        .filter(|e| {
            e.is_complete
                && frame
                    .definition(e)
                    .is_some_and(|d| has_tag(d, "town_center"))
        })
        .collect();
    if centers.is_empty() {
        return None;
    }
    let mut counts = BTreeMap::new();
    for e in own {
        if frame
            .definition(e)
            .is_some_and(|d| d.prosperity_points.unwrap_or(0) != 0)
            && centers.iter().any(|tc| distance_sq(tc, e) <= square(9000))
        {
            *counts.entry(e.def_id.as_str()).or_insert(0) += 1;
        }
    }
    let score: i32 = counts
        .iter()
        .map(|(id, copies)| local_points(config.definitions[id], *copies))
        .sum();
    let kinds = counts.len() as i32;
    let next = tiers
        .iter()
        .find(|t| score < t.min_score || kinds < 2 * t.tier - 1)?;
    let missing_kinds = (2 * next.tier - 1 - kinds).max(0);
    let gap = (next.min_score - score).max(0);
    let advance = plan
        .age
        .filter(|_| plan.age_ready && frame.workers.len() >= plan.age_workers)
        .map(|a| resource_parts(&a.advance_cost))
        .unwrap_or([0; 4]);
    config
        .buildings
        .iter()
        .copied()
        .filter_map(|def| {
            let cost = resource_parts(def.cost.as_ref()?);
            if def.prosperity_points.unwrap_or(0) == 0
                || has_tag(def, "house")
                || cost
                    .iter()
                    .zip(resource_parts(budget.funds()))
                    .zip(advance)
                    .any(|((&c, s), a)| s < c || c > 0 && s - c < a)
            {
                return None;
            }
            let copies = *counts.get(def.id.as_str()).unwrap_or(&0);
            let additional = gap.min(local_points(def, copies + 1) - local_points(def, copies));
            let diversity = if copies == 0 && missing_kinds > 0 {
                next.min_score
            } else {
                0
            };
            let prerequisite = if !plan.age_ready
                && def.age == frame.view.age
                && (additional != 0 || diversity != 0)
            {
                4
            } else {
                0
            };
            let reaches = additional >= gap && missing_kinds <= i32::from(copies == 0);
            let benefit =
                additional + diversity + prerequisite + i32::from(reaches) * next.min_score;
            let price = cost.iter().sum::<i64>() + i64::from((def.build_ticks + 19) / 20);
            let rate = 1000 * i64::from(benefit) / price.max(1);
            (rate > 0).then_some((std::cmp::Reverse(rate), def.id.as_str(), def, reaches))
        })
        .min_by_key(|(rate, id, _, _)| (*rate, *id))
        .map(|(_, _, def, reaches)| (def, reaches))
}
