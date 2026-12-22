use std::{
    collections::{BTreeMap, BTreeSet},
    sync::Arc,
};

use empire_contracts::generated::{
    DesktopHudMechanics, EntityActionState, EntityDef, EntityKind, LivestockCost, ResidentState,
    ResourceBundle, ResourceType, SimCommand, SimCommandMarketTradeAction, Vec2i,
};

use crate::{
    economy::residents::{CityEntityView, CityPlayerView},
    engine::{PlayerView, World},
    mechanics,
};

#[cfg(test)]
mod recruit_tests;

#[derive(Clone, Debug)]
pub(crate) struct CityView {
    pub city: CityPlayerView,
    pub(super) population_limit: i32,
    pub(super) recruit_limit: usize,
    pub(super) recruit_reserve_percent: i32,
    pub places: BTreeMap<u32, CityEntityView>,
    pub can_call_militia: bool,
    pub seeking_shelter: BTreeSet<u32>,
    pub levies: BTreeMap<u32, i32>,
    pub(super) cart_wood: i32,
    pub workplaces: BTreeMap<String, ResourceType>,
    pub(super) quotes: empire_contracts::generated::MarketPrices,
    pub available: BTreeSet<String>,
    pub blocked: BTreeSet<String>,
    pub(super) unavailable_recruits: BTreeSet<String>,
    pub(super) studies: Vec<super::study::Study>,
    pub(super) standard_age: Option<(
        empire_contracts::generated::AgeId,
        empire_contracts::generated::ResourceBundle,
    )>,
    pub mechanics: Option<DesktopHudMechanics>,
    pub rules: Option<Arc<empire_contracts::generated::CivMechanics>>,
    pub livestock_costs: BTreeMap<String, LivestockCost>,
    pub reservable_livestock: BTreeMap<String, usize>,
    pub(super) free_herd: BTreeMap<String, BTreeSet<u32>>,
    pub(super) open_slaughter_sites: BTreeSet<u32>,
    pub(super) idle_workers: Vec<u32>,
    /// Stationary, empty-handed workers and their own reserved post. Only
    /// computer seats lend a worker; a human's deputy cannot take one off duty.
    pub(super) relief_posts: Vec<(u32, u32)>,
    pub(super) trading_homes: BTreeSet<u32>,
    pub(super) stopped_workers: Vec<(u32, Vec2i)>,
}

pub(crate) fn observe(world: &World, view: &PlayerView) -> Option<CityView> {
    let residents = world.residents.as_ref()?;
    let owner = view.player_id;
    let (blocked, _) = mechanics::unavailable_content(world, owner);
    let civs = world.registry.table("civilizations").unwrap_or_default();
    let exclusive = |row: &serde_json::Value, id: &str| {
        row["uniqueBuildingId"] == id
            || row["extraUniqueBuildingIds"]
                .as_array()
                .into_iter()
                .flatten()
                .any(|extra| extra == id)
    };
    let civ = world.table_row("civilizations", &view.civ_id)?;
    let disabled: BTreeSet<_> = civ["disabledEntityIds"]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(|id| id.as_str())
        .collect();
    let available = view
        .resolved_defs
        .values()
        .filter(|def| {
            def.kind == EntityKind::Building
                && def.cost.is_some()
                && !def.is_trade_waystation.unwrap_or(false)
                && !tagged(def, "age_landmark")
                && !disabled.contains(def.id.as_str())
                && !blocked.contains(&def.id)
                && (exclusive(civ, &def.id) || !civs.iter().any(|other| exclusive(other, &def.id)))
        })
        .map(|def| def.id.clone())
        .collect();
    let mut seeking_shelter = BTreeSet::new();
    let mut levies = BTreeMap::new();
    let mut cart_wood = 0_i32;
    let mut idle_workers = Vec::new();
    let mut relief_posts = Vec::new();
    let mut trading_homes = BTreeSet::new();
    let player = &world.players[&owner];
    let mut stopped_workers = Vec::new();
    let places = view
        .own_entities
        .iter()
        .filter_map(|e| {
            let info = residents.entity_view(e.id);
            if let Some(group) = info.draft_group_id {
                levies.insert(e.id, group);
            }
            // Only the home of our own dispatched cart. A route is not
            // proof of a paid return or of activity at the other end.
            if e.hp > 0
                && e.action == EntityActionState::Trading
                && let Some(cart) = world.entities.get(e.id)
                && let Some(home) = cart.trade_home_market_id
            {
                trading_homes.insert(home);
                if e.trade_cargo_resource == Some(ResourceType::Wood) {
                    // The trade subsystem stores the selected commodity's
                    // amount here, including for a non-gold shipment.
                    cart_wood = cart_wood.saturating_add(cart.trade_gold_carried.max(0));
                }
            }
            // The public resident state changes when the shelter order starts,
            // before the worker acquires a garrisoned_in_id at the door.
            if e.garrisoned_in_id.is_none() && info.resident_state == Some(ResidentState::Sheltered)
            {
                seeking_shelter.insert(e.id);
            }
            if e.hp > 0 && e.garrisoned_in_id.is_none() && !e.queued_waypoints {
                if info.resident_state == Some(ResidentState::Idle) {
                    idle_workers.push(e.id);
                } else if player.is_ai
                    && info.resident_state == Some(ResidentState::Working)
                    && e.action == EntityActionState::Idle
                    && e.carry_amount == 0
                    && let Some(post) = residents.reserved_workplace(e.id)
                {
                    relief_posts.push((e.id, post));
                } else if matches!(
                    info.resident_state,
                    Some(ResidentState::Working | ResidentState::Hauling)
                ) && matches!(
                    e.action,
                    EntityActionState::Moving | EntityActionState::Building
                ) && let Some(actor) = world.entities.get(e.id)
                    && actor
                        .previous_velocity
                        .as_ref()
                        .is_some_and(|v| v.x == 0 && v.y == 0)
                    && let Some(waypoint) = actor.waypoints.first()
                {
                    stopped_workers.push((e.id, waypoint.clone()));
                }
            }
            (info.workers.is_some() || info.house_tier.is_some()).then_some((e.id, info))
        })
        .collect();
    let rules = mechanics::civilization_rules(world, owner);
    // Shared producer menus include other civilizations' unique recruits.
    // Ask the training gate once per unit before any planner ranks their costs.
    let unavailable_recruits: BTreeSet<_> = view
        .resolved_defs
        .values()
        .filter(|d| {
            d.kind == EntityKind::Unit && !crate::economy::unit_available(world, player, &d.id)
        })
        .map(|d| d.id.clone())
        .collect();
    let livestock_costs = rules
        .as_ref()
        .map_or_else(BTreeMap::new, |rules| rules.livestock_costs.clone());
    // Overlapping catchments can see the same animals. Use the player's
    // uncommitted IDs, not the HUD's nearest five or a guessed free subset.
    let herd = rules.as_ref().and_then(|r| r.mechanics.herd.as_ref());
    let mut free_herd: BTreeMap<String, BTreeSet<u32>> = BTreeMap::new();
    if let Some(herd) = herd {
        for recipe in herd.pastures.iter().filter(|r| r.food_per_animal > 0) {
            let kind = &recipe.livestock_def_id;
            free_herd.entry(kind.clone()).or_insert_with(|| {
                mechanics::herd::reinforcement_animals(world, owner, kind, usize::MAX)
                    .into_iter()
                    .collect()
            });
        }
    }
    let reservable_livestock = livestock_costs
        .values()
        .map(|cost| cost.livestock_def_id.as_str())
        .collect::<BTreeSet<_>>()
        .into_iter()
        .map(|id| {
            (
                id.to_owned(),
                free_herd.get(id).map_or_else(
                    || mechanics::herd::reservable_count(world, owner, id),
                    BTreeSet::len,
                ),
            )
        })
        .collect();
    // The player's existing command card returns no choices for a busy
    // butcher. Only consult it on beats that can place a slaughter order.
    let open_slaughter_sites = if herd.is_some() && super::civilization::slaughter_due(view.tick) {
        world
            .slaughter_choices(owner)
            .into_iter()
            .filter_map(|(id, choices)| (!choices.is_empty()).then_some(id))
            .collect()
    } else {
        BTreeSet::new()
    };
    let profile = crate::desktop_ai::difficulty::Profile::for_seat(&world.config.players, owner);
    Some(CityView {
        city: residents.local_view(world, owner),
        population_limit: world.config.max_population_cap.unwrap_or(200),
        recruit_limit: profile.recruit_limit,
        recruit_reserve_percent: profile.recruit_reserve_percent,
        quotes: crate::economy::effective_market_prices(
            &world.market_prices,
            view.doctrine_id
                .as_deref()
                .and_then(|id| world.table_row("doctrines", id))
                .is_some_and(|row| row["marketNoPricePenalty"].as_bool() == Some(true)),
        ),
        places,
        can_call_militia: !unavailable_recruits.contains(residents.militia_def_id()),
        seeking_shelter,
        levies,
        cart_wood,
        workplaces: residents
            .workplace_kinds()
            .map(|(id, kind)| (id.to_owned(), kind))
            .collect(),
        available,
        blocked: blocked
            .into_iter()
            .chain(disabled.into_iter().map(str::to_owned))
            .chain(unavailable_recruits.iter().cloned())
            .collect(),
        unavailable_recruits,
        studies: rules
            .as_ref()
            .filter(|r| r.mechanics.patent.is_some())
            .map_or_else(Vec::new, |r| {
                super::study::offers(world, view, &r.mechanics)
            }),
        standard_age: rules
            .as_ref()
            .filter(|r| r.mechanics.fortification.is_some() && r.mechanics.age_progress.is_none())
            .and_then(|_| super::study::standard_age(world, view)),
        mechanics: mechanics::hud(world, owner),
        rules: rules
            .as_ref()
            .map(|rules| Arc::new(rules.mechanics.clone())),
        livestock_costs,
        reservable_livestock,
        free_herd,
        open_slaughter_sites,
        idle_workers,
        relief_posts,
        trading_homes,
        stopped_workers,
    })
}

pub(super) fn tagged(def: &EntityDef, name: &str) -> bool {
    def.tags.iter().any(|tag| tag == name)
}

impl CityView {
    /// Prices already visible to this player. This reserves payment only:
    /// sales and purchases must settle before a deputy spends their yield.
    pub(in crate::desktop_ai) fn order_cost(&self, order: &SimCommand) -> Option<ResourceBundle> {
        use SimCommandMarketTradeAction as Trade;
        let mut bill = ResourceBundle {
            food: 0,
            wood: 0,
            stone: 0,
            gold: 0,
        };
        match order {
            SimCommand::MarketTrade {
                action,
                resource,
                amount: 100,
                ..
            } => {
                let (stock, price) = match resource {
                    ResourceType::Food => (&mut bill.food, self.quotes.food),
                    ResourceType::Wood => (
                        &mut bill.wood,
                        self.city.relief_wood_gold.unwrap_or(self.quotes.wood),
                    ),
                    ResourceType::Stone => (&mut bill.stone, self.quotes.stone),
                    ResourceType::Gold => return None,
                };
                match action {
                    Trade::Buy => bill.gold = price,
                    Trade::Sell => *stock = 100,
                }
            }
            SimCommand::HireMercenaries {
                offer_id, round, ..
            } => {
                let board = self.mechanics.as_ref()?.mercenary.as_ref()?;
                if *round != board.round {
                    return None;
                }
                bill.gold = board.offers.iter().find(|o| o.id == *offer_id)?.gold_cost;
            }
            SimCommand::LevyDistrict { building_id, .. } => {
                // The quoted price covers the district's whole contingent,
                // not one soldier at the training rate.
                return self
                    .mechanics
                    .as_ref()?
                    .districts
                    .as_ref()?
                    .iter()
                    .find(|d| d.entity_id == *building_id && d.entity_ids.is_empty())
                    .map(|d| d.cost.clone());
            }
            SimCommand::Subvert {
                mode,
                target_entity_id,
                target_player_id,
                patron_player_id,
                ..
            } => {
                bill.gold = self
                    .mechanics
                    .as_ref()?
                    .subvert
                    .as_ref()?
                    .quotes
                    .iter()
                    .find(|q| {
                        q.mode == *mode
                            && q.target_entity_id == *target_entity_id
                            && q.target_player_id == *target_player_id
                            && q.patron_player_id == *patron_player_id
                    })?
                    .gold_cost;
            }
            SimCommand::RefitUnit {
                entity_id,
                to_def_id,
                ..
            } => {
                return self
                    .mechanics
                    .as_ref()?
                    .refits
                    .as_ref()?
                    .iter()
                    .find(|q| q.entity_id == *entity_id && q.to_def_id == *to_def_id)
                    .map(|q| q.resources.clone());
            }
            SimCommand::Research { tech_id, .. } => {
                return self.studies.iter().find_map(|study| study.quote(tech_id));
            }
            SimCommand::AdvanceAge { target_age, .. } => {
                use empire_contracts::generated::{AdvancingAge, AgeId};
                if let Some((age, price)) = &self.standard_age {
                    return (age == target_age).then(|| price.clone());
                }
                // Progress points can qualify a seat for an immediate purchase.
                // Only the public price, not the progress threshold, debits gold.
                let age = match target_age {
                    AgeId::Dark => return None,
                    AgeId::Feudal => AdvancingAge::Feudal,
                    AgeId::Castle => AdvancingAge::Castle,
                    AgeId::Imperial => AdvancingAge::Imperial,
                };
                bill.gold = self
                    .rules
                    .as_ref()?
                    .age_progress
                    .as_ref()?
                    .transitions
                    .iter()
                    .find(|stage| stage.target_age == age)?
                    .gold_cost?;
            }
            _ => return None,
        }
        Some(bill)
    }
}
