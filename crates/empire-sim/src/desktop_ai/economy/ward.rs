use empire_contracts::generated::{
    AdvancingAge, AgeProgressSource, CityNeed, DesktopHudWard, EntityActionState, ResourceType,
    SimCommand, SimCommandMarketTradeAction, WardMechanicCombinations, WorkPriority,
};

use super::{
    placement::{Sites, tile},
    settlement::tagged_building,
};
use crate::engine::{PlayerView, VisibleEntityView};

fn completed(wards: &[DesktopHudWard], recipe: &WardMechanicCombinations) -> bool {
    wards
        .iter()
        .flat_map(|ward| &ward.combinations)
        .any(|combo| combo.id == recipe.id && combo.matched_tags.len() == combo.required_tags.len())
}

/// Only one layout consumes the wood budget at a time. Spending 80 wood on a
/// drill field whenever the treasury cannot yet pay for a market deadlocks a small city.
pub(super) fn civil_project<'a>(sites: &'a Sites) -> Option<&'a WardMechanicCombinations> {
    let rule = sites.city.rules.as_ref()?.ward.as_ref()?;
    let wards = sites.city.mechanics.as_ref()?.wards.as_ref()?;
    let recipe = rule
        .combinations
        .iter()
        .find(|r| r.required_tags.iter().any(|tag| tag == "house"))?;
    (!completed(wards, recipe)).then_some(recipe)
}

pub(super) fn complete_combination(
    sites: &Sites,
    center: &VisibleEntityView,
) -> Option<SimCommand> {
    let rule = sites.city.rules.as_ref()?.ward.as_ref()?;
    let wards = sites.city.mechanics.as_ref()?.wards.as_ref()?;
    let recipe =
        civil_project(sites).or_else(|| rule.combinations.iter().find(|r| !completed(wards, r)))?;
    if !sites.view.military_delegated
        && recipe.required_tags.iter().any(|tag| {
            tagged_building(sites, tag).is_some_and(|d| super::tagged(d, "vanguard_post"))
        })
    {
        return None;
    }
    let (cx, cy) = tile(center);
    let size = rule.grid_size_tiles;
    let mut candidates: Vec<_> = wards
        .iter()
        .filter_map(|ward| {
            let progress = ward
                .combinations
                .iter()
                .find(|combo| combo.id == recipe.id)?;
            let distance =
                (ward.tile_x + size / 2 - cx).abs() + (ward.tile_y + size / 2 - cy).abs();
            Some((
                std::cmp::Reverse(progress.matched_tags.len()),
                distance,
                ward,
                progress,
            ))
        })
        .collect();
    candidates.sort_by_key(|(matched, distance, ward, _)| {
        (*matched, *distance, ward.tile_y, ward.tile_x)
    });

    // Try a different plot if no missing component physically fits the leading ward.
    // But wait for an affordable component rather than repeatedly starting fresh wards.
    for (_, _, ward, progress) in candidates {
        let inside = |x, y| {
            (ward.tile_x..ward.tile_x + size).contains(&x)
                && (ward.tile_y..ward.tile_y + size).contains(&y)
        };
        let mut waiting = false;
        for tag in &progress.required_tags {
            if progress.matched_tags.contains(tag) {
                continue;
            }
            let Some(def) = tagged_building(sites, tag) else {
                waiting = true;
                continue;
            };
            if !sites.affords(def) {
                waiting = true;
                continue;
            }
            if sites.view.own_entities.iter().any(|site| {
                site.hp > 0
                    && !site.is_complete
                    && site.def_id == def.id
                    && inside(
                        (site.x - 500 * def.footprint.tiles_x.unwrap_or(1)).div_euclid(1000),
                        (site.y - 500 * def.footprint.tiles_y.unwrap_or(1)).div_euclid(1000),
                    )
            }) {
                return None;
            }
            if let Some(order) =
                sites.build_within_matching(def, center, size + 5, |plot| inside(plot.x, plot.y))
            {
                return Some(order);
            }
        }
        if waiting {
            return None;
        }
    }
    None
}

/// The usual two town markets can both miss the same occupied housing block.
pub(super) fn serve_uncovered_homes(sites: &Sites) -> Option<SimCommand> {
    sites.city.rules.as_ref()?.ward.as_ref()?;
    let progress = sites.city.mechanics.as_ref()?.age_progress.as_ref()?;
    if progress.target_age != AdvancingAge::Imperial
        || progress.current >= progress.threshold
        || !progress
            .sources
            .iter()
            .any(|s| s.kind == AgeProgressSource::Prosperity)
    {
        return None;
    }
    let market = tagged_building(sites, "market")?;
    let existing = sites
        .view
        .own_entities
        .iter()
        .filter(|e| e.hp > 0 && e.def_id == market.id);
    if existing.clone().take(2).count() < 2 || existing.clone().any(|e| !e.is_complete) {
        return None;
    }
    sites
        .view
        .own_entities
        .iter()
        .filter(|home| {
            home.hp > 0
                && sites.city.places.get(&home.id).is_some_and(|place| {
                    place.residents.is_some_and(|n| n > 0)
                        && place
                            .unmet_needs
                            .as_ref()
                            .is_some_and(|needs| needs.contains(&CityNeed::Market))
                })
                && !existing.clone().any(|market| {
                    i64::from(home.x - market.x).pow(2) + i64::from(home.y - market.y).pow(2)
                        <= 6_000_i64.pow(2)
                })
        })
        .find_map(|home| sites.build_within(market, home, 6))
}

pub(super) fn timber(sites: &Sites) -> Option<SimCommand> {
    sites.city.rules.as_ref()?.ward.as_ref()?;
    let view = sites.view;
    let affordable_target = tagged_building(sites, "market")
        .and_then(|def| def.cost.as_ref())
        .map_or(100, |cost| cost.wood);
    if view.resources.wood >= affordable_target {
        return None;
    }
    if view.resources.gold >= 300
        && view.own_entities.iter().any(|e| {
            e.hp > 0
                && e.is_complete
                && view
                    .resolved_defs
                    .get(&e.def_id)
                    .is_some_and(|def| def.tags.iter().any(|tag| tag == "market"))
        })
    {
        return Some(SimCommand::MarketTrade {
            player_id: view.player_id,
            queued: None,
            action: SimCommandMarketTradeAction::Buy,
            resource: ResourceType::Wood,
            amount: 100,
        });
    }
    let camp = view.own_entities.iter().find(|e| {
        e.hp > 0
            && e.is_complete
            && sites.city.workplaces.get(&e.def_id) == Some(&ResourceType::Wood)
    })?;
    let workers = sites.city.places.get(&camp.id)?.workers.as_ref()?;
    (workers.assigned < workers.slots && workers.priority != WorkPriority::High).then_some(
        SimCommand::SetWorkPriority {
            player_id: view.player_id,
            queued: None,
            building_id: camp.id,
            priority: WorkPriority::High,
        },
    )
}

pub(super) fn official(sites: &Sites) -> Option<SimCommand> {
    let rule = sites.city.rules.as_ref()?.ward.as_ref()?;
    let view = sites.view;
    let def = view.resolved_defs.get(&rule.official_def_id)?;
    if view.own_entities.iter().any(|e| {
        e.hp > 0
            && (e.def_id == def.id || e.production_queue.iter().any(|entry| entry.id == def.id))
    }) || def.age as u8 > view.age as u8
        || view.population + def.population_cost > view.population_cap
        || !sites.affords(def)
    {
        return None;
    }
    let building = view.own_entities.iter().find(|e| {
        e.hp > 0
            && e.is_complete
            && e.production_queue.is_empty()
            && view
                .resolved_defs
                .get(&e.def_id)
                .and_then(|d| d.production.as_ref())
                .is_some_and(|producer| producer.trainable_ids.contains(&def.id))
    })?;
    Some(SimCommand::Train {
        player_id: view.player_id,
        queued: None,
        building_id: building.id,
        unit_def_id: def.id.clone(),
        count: 1,
    })
}

pub(in crate::desktop_ai) fn protect(view: &PlayerView) -> Option<SimCommand> {
    let rule = view.desktop_city.as_ref()?.rules.as_ref()?.ward.as_ref()?;
    let official = view
        .own_entities
        .iter()
        .find(|e| e.hp > 0 && e.garrisoned_in_id.is_none() && e.def_id == rule.official_def_id)?;
    let distance = |e: &VisibleEntityView| {
        i64::from(e.x - official.x).pow(2) + i64::from(e.y - official.y).pow(2)
    };
    if !view
        .visible_enemies
        .iter()
        .any(|e| e.hp > 0 && distance(e) <= 10_000_i64.pow(2))
    {
        return None;
    }
    // Guard keeps following while the escort is idle or attacking. An empty
    // combat target does not mean the official needs a second escort.
    if view
        .own_entities
        .iter()
        .any(|e| e.hp > 0 && e.guard_target_id == Some(official.id))
    {
        return None;
    }
    let guard = view
        .own_entities
        .iter()
        .filter(|e| {
            e.hp > 0
                && e.is_complete
                && e.garrisoned_in_id.is_none()
                && e.guard_target_id.is_none()
                && e.action == EntityActionState::Idle
                && view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                    d.locomotion
                        .as_ref()
                        .is_some_and(|m| m.speed_milli_per_tick > 0)
                        && d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
                        && d.tags.iter().any(|tag| tag == "military")
                })
        })
        .min_by_key(|e| (distance(e), e.id))?;
    Some(SimCommand::Guard {
        player_id: view.player_id,
        queued: None,
        entity_ids: vec![guard.id],
        target_entity_id: official.id,
    })
}

#[test]
fn one_official_escort_survives_idle_and_is_replaced_after_release() {
    use super::signature_tests::{opening_with_rival, place_for};
    use empire_contracts::generated::DiplomaticStance;

    let mut engine = opening_with_rival("ward", true);
    let rule = crate::mechanics::civilization_mechanics(engine.world(), 0)
        .unwrap()
        .ward
        .unwrap();
    let official = place_for(&mut engine, &rule.official_def_id, 0, 14, 14);
    let escort = place_for(&mut engine, "spearman", 0, 15, 14);
    place_for(&mut engine, "spearman", 0, 16, 14);
    place_for(&mut engine, "spearman", 1, 20, 14);
    for (seat, rival) in [(0, 1), (1, 0)] {
        engine
            .world_mut()
            .players
            .get_mut(&seat)
            .unwrap()
            .diplomacy
            .insert(rival, DiplomaticStance::Enemy);
    }
    engine.world_mut().update_fog();
    let order = protect(&engine.world().desktop_player_view(0).unwrap()).unwrap();
    engine.step(&[order]);
    let view = engine.world().desktop_player_view(0).unwrap();
    let guard = view.own_entities.iter().find(|e| e.id == escort).unwrap();
    assert_eq!(guard.guard_target_id, Some(official));
    assert!(protect(&view).is_none());
    let rival = engine.player_view(1).unwrap();
    assert!(
        rival
            .visible_enemies
            .iter()
            .find(|e| e.id == escort)
            .unwrap()
            .guard_target_id
            .is_none()
    );
    engine.step(&[SimCommand::Stop {
        player_id: 0,
        queued: None,
        entity_ids: vec![escort],
    }]);
    assert!(protect(&engine.world().desktop_player_view(0).unwrap()).is_some());
}
