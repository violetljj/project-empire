//! Reuse the seat's command card, never its population, stock or offers.
//! The exact mechanics gate is checked on every visit: a temple can fall
//! or a branch can unlock units without changing the player's age.
use std::{
    collections::{BTreeMap, BTreeSet},
    fmt,
    sync::{Arc, Weak},
};

use super::{CityView, EntityKind, PlayerView, World, mechanics, tagged};
use crate::content::ContentRegistry;
use empire_contracts::generated::{CivMechanics, LivestockCost, ResourceType};

pub(super) struct Entries {
    pub(super) available: BTreeSet<String>,
    pub(super) blocked: BTreeSet<String>,
    pub(super) unavailable_recruits: BTreeSet<String>,
    pub(super) rules: Option<Arc<CivMechanics>>,
    pub(super) livestock_costs: BTreeMap<String, LivestockCost>,
    pub(super) workplaces: BTreeMap<String, ResourceType>,
}

struct Card {
    owner: i32,
    civ: String,
    registry: Weak<ContentRegistry>,
    definitions: Weak<crate::engine::Catalogue>,
    locked: Vec<String>,
    entries: Option<Entries>,
}

#[derive(Default)]
pub(crate) struct MenuCache {
    card: Option<Box<Card>>,
    #[cfg(test)]
    reused: bool,
}

impl Clone for MenuCache {
    fn clone(&self) -> Self {
        Self::default()
    }
}

impl fmt::Debug for MenuCache {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("MenuCache").finish_non_exhaustive()
    }
}

impl MenuCache {
    pub(crate) fn observe(&mut self, world: &World, view: &PlayerView) -> Option<CityView> {
        super::observe_with(world, view, Some(self))
    }

    pub(crate) fn recycle(&mut self, city: CityView) {
        if let Some(card) = &mut self.card {
            card.entries = Some(Entries {
                available: city.available,
                blocked: city.blocked,
                unavailable_recruits: city.unavailable_recruits,
                rules: city.rules,
                livestock_costs: city.livestock_costs,
                workplaces: city.workplaces,
            });
        }
    }
}

pub(super) fn project(
    world: &World,
    view: &PlayerView,
    cache: Option<&mut MenuCache>,
) -> Option<Entries> {
    let owner = view.player_id;
    let player = &world.players[&owner];
    let rules = mechanics::rules(world, owner);
    let residents = world.residents.as_ref()?;
    let restrictions = || mechanics::unavailable_ids(world, owner, false);
    if let Some(cache) = cache {
        #[cfg(test)]
        {
            cache.reused = false;
        }
        // Residents and mechanics can be reattached independently of the
        // registry. Compare their actual recipe data before reuse.
        let current = |entries: &Entries| {
            entries.rules.as_deref() == rules.map(|r| &r.mechanics)
                && rules.map_or_else(
                    || entries.livestock_costs.is_empty(),
                    |r| r.livestock_costs == entries.livestock_costs,
                )
                && residents.workplace_kinds().eq(entries
                    .workplaces
                    .iter()
                    .map(|(id, &kind)| (id.as_str(), kind)))
        };
        // Weak identities survive neither Arc::make_mut nor a registry swap.
        // The disabled and exclusive lists come from the matching civ row;
        // the remaining unit_available gates are exactly the restrictions.
        // Compare them in rule order (including duplicates). A reordered list
        // can cost a rebuild but can never hide a changed restriction.
        if let Some(card) = &mut cache.card
            && card.owner == owner
            && card.civ == view.civ_id
            && card.civ == player.civ_id
            && card.registry.ptr_eq(&Arc::downgrade(&world.registry))
            && card
                .definitions
                .ptr_eq(&Arc::downgrade(&view.resolved_defs))
            && restrictions().eq(card.locked.iter().map(String::as_str))
            && let Some(entries) = card.entries.take().filter(current)
        {
            #[cfg(test)]
            {
                cache.reused = true;
            }
            return Some(entries);
        }
        cache.card = (view.civ_id == player.civ_id).then(|| {
            Box::new(Card {
                owner,
                civ: view.civ_id.clone(),
                registry: Arc::downgrade(&world.registry),
                definitions: Arc::downgrade(&view.resolved_defs),
                locked: restrictions().map(str::to_owned).collect(),
                entries: None,
            })
        });
    }
    let locked: BTreeSet<_> = restrictions().collect();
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
                && !locked.contains(def.id.as_str())
                && world.registry.exclusives.building_allowed(civ, &def.id)
        })
        .map(|def| def.id.clone())
        .collect();
    // Shared producer menus include other civilizations' unique recruits.
    let unavailable_recruits: BTreeSet<_> = view
        .resolved_defs
        .values()
        .filter(|d| {
            d.kind == EntityKind::Unit && !crate::economy::unit_available(world, player, &d.id)
        })
        .map(|d| d.id.clone())
        .collect();
    Some(Entries {
        available,
        rules: rules.map(|r| Arc::new(r.mechanics.clone())),
        livestock_costs: rules.map_or_else(BTreeMap::new, |r| r.livestock_costs.clone()),
        workplaces: residents
            .workplace_kinds()
            .map(|(id, kind)| (id.to_owned(), kind))
            .collect(),
        blocked: locked
            .into_iter()
            .chain(disabled)
            .map(str::to_owned)
            .chain(unavailable_recruits.iter().cloned())
            .collect(),
        unavailable_recruits,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::desktop_ai::economy::signature_tests::opening_with_rival;

    fn compare(w: &World, seat: i32, cache: &mut MenuCache, expected_hit: bool) -> CityView {
        let view = w.desktop_player_view(seat).unwrap();
        let warm = cache.observe(w, &view).unwrap();
        assert_eq!(cache.reused, expected_hit);
        let cold = view.desktop_city.unwrap();
        assert_eq!(format!("{warm:?}"), format!("{cold:?}"));
        cache.recycle(warm);
        cold
    }

    #[test]
    fn rules_workplaces_and_mount_recipes_are_reused_only_when_equal() {
        let engine = opening_with_rival("herd", false);
        let w = engine.world();
        let view = w.player_view(0).unwrap();
        let mut cache = MenuCache::default();
        let initial = cache.observe(w, &view).unwrap();
        let rules = initial.rules.as_ref().unwrap().clone();
        cache.recycle(initial);
        let mut city = cache.observe(w, &view).unwrap();
        assert!(Arc::ptr_eq(&rules, city.rules.as_ref().unwrap()));
        assert!(!city.livestock_costs.is_empty());
        city.livestock_costs.clear();
        cache.recycle(city);
        compare(w, 0, &mut cache, false);
        let mut city = cache.observe(w, &view).unwrap();
        assert!(!city.workplaces.is_empty());
        city.workplaces.clear();
        cache.recycle(city);
        compare(w, 0, &mut cache, false);
        let mut city = cache.observe(w, &view).unwrap();
        Arc::make_mut(city.rules.as_mut().unwrap()).herd = None;
        cache.recycle(city);
        compare(w, 0, &mut cache, false);
        compare(w, 0, &mut cache, true);
    }

    #[test]
    fn temple_and_exclusive_gates_stay_on_their_own_command_cards() {
        let engine = opening_with_rival("stagedBuilding", false);
        let w = engine.world();
        let (locked, techs) = mechanics::unavailable_content(w, 0);
        assert!(locked.contains("jaguar_warrior") && techs.contains("ut_dawn_procession"));
        assert!(!locked.contains("ut_dawn_procession") && !techs.contains("jaguar_warrior"));
        for id in w.players[&0].resolved_defs.keys() {
            assert_eq!(
                locked.contains(id),
                !mechanics::influence::available(w, 0, id),
                "{id}"
            );
        }
        let (locked, techs) = mechanics::unavailable_content(w, -1);
        assert!(locked.is_empty() && techs.is_empty());
    }

    #[test]
    fn menus_follow_live_gates_and_content_but_never_reuse_stock_or_prices() {
        let mut engine = opening_with_rival("ward", true);
        let w = engine.world_mut();
        let mut cache = MenuCache::default();
        let first = compare(w, 0, &mut cache, false);
        assert!(first.unavailable_recruits.contains("skirmisher"));
        assert!(!first.available.contains("imperial_academy"));
        let (locked, techs) = mechanics::unavailable_content(w, 0);
        assert!(locked.contains("skirmisher") && techs.contains("wheelbarrow"));
        assert!(!locked.contains("wheelbarrow") && !techs.contains("skirmisher"));
        w.market_prices.wood += 20;
        w.players.get_mut(&0).unwrap().resources.gold += 40;
        let second = compare(w, 0, &mut cache, true);
        assert_ne!(first.quotes.wood, second.quotes.wood);
        // Change the public choice only, without touching age or definitions.
        w.players
            .get_mut(&0)
            .unwrap()
            .chosen_age_branches
            .insert("feudal".into(), "civil_court".into());
        let new = compare(w, 0, &mut cache, false);
        assert!(!new.unavailable_recruits.contains("skirmisher"));
        assert!(new.available.contains("imperial_academy"));
        let (locked, techs) = mechanics::unavailable_content(w, 0);
        assert!(!locked.contains("skirmisher") && !techs.contains("wheelbarrow"));
        assert!(locked.contains("scout_cavalry") && techs.contains("frontier_signal_fires"));
        compare(w, 0, &mut cache, true);
        Arc::make_mut(&mut w.players.get_mut(&0).unwrap().resolved_defs)
            .get_mut("house")
            .unwrap()
            .cost = None;
        let changed = compare(w, 0, &mut cache, false);
        assert!(!changed.available.contains("house"));
        w.registry = Arc::new(w.registry.as_ref().clone());
        compare(w, 0, &mut cache, false);
        compare(w, 0, &mut cache.clone(), false);
        compare(w, 1, &mut cache, false);
        compare(w, 0, &mut cache, false);
    }
}
