//! House real work and whole companies, not a fixed margin below the population cap.
use empire_contracts::generated::{
    EntityDef, EntityKind, ProductionQueueItemViewKind, WorkplaceStopReason,
};

use super::{CityView, PlayerView, Sites, inventory, tagged, tagged_any};
use crate::{economy::contains, regiments::regiment_cost};

pub(super) fn batch_beds(unit: &EntityDef) -> i32 {
    unit.population_cost
        .saturating_mul(unit.regiment.as_ref().map_or(1, |r| r.size))
}

/// Beds and resource price for one complete purchase. The enlistment gate
/// requires those beds now; the construction planner can provide them later.
pub(in crate::desktop_ai) fn muster_quote(
    view: &PlayerView,
    city: &CityView,
    unit: &EntityDef,
) -> Option<(i32, i32)> {
    if unit.kind != EntityKind::Unit
        || unit.age as u8 > view.age as u8
        || city.blocked.contains(&unit.id)
        // Leave the actual herd reservation to the mounted company planner.
        || unit.livestock_cost.is_some()
        || city.livestock_costs.contains_key(&unit.id)
    {
        return None;
    }
    if let Some(rules) = &city.rules {
        let hud = city.mechanics.as_ref();
        // Earned fame unlocks an age; only unspent fame pays for a hero.
        if let Some(fame) = &rules.fame
            && fame.hero_def_id == unit.id
            && hud?.fame.as_ref()?.balance < fame.hero_fame_cost
        {
            return None;
        }
        if let Some(chain) = &rules.chain
            && let Some(charge) = chain.unit_costs.iter().find(|c| c.id == unit.id)
        {
            let size = unit.regiment.as_ref().map_or(1, |r| r.size);
            if hud?.chain.as_ref()?.arms < charge.arms.saturating_mul(size) {
                return None;
            }
        }
    }
    let regiment = regiment_cost(unit);
    let cost = regiment.as_ref().or(unit.cost.as_ref())?;
    contains(&view.resources, cost).then_some((
        batch_beds(unit),
        cost.food + cost.wood + cost.stone + cost.gold,
    ))
}

fn pending(sites: &Sites) -> bool {
    sites.view.own_entities.iter().any(|e| {
        e.hp > 0
            && !e.is_complete
            && sites
                .view
                .resolved_defs
                .get(&e.def_id)
                .is_some_and(|d| tagged(d, "house"))
    })
}

pub(in crate::desktop_ai::economy) fn can_expand(sites: &Sites) -> bool {
    sites.view.population_cap < sites.city.population_limit && !pending(sites)
}

/// Real vacancies need both a residential bed and a population slot. Do not
/// replace temporarily sheltered/drafted residents or fill a blocked worksite.
fn civilian_need(city: &CityView, room: i32) -> (i32, bool) {
    let people = &city.city.resident_counts;
    let standby = people.idle + people.sheltered + people.drafted;
    let residents = standby + people.working + people.hauling;
    let mut beds = 0;
    let mut vacancies = 0;
    for place in city.places.values() {
        beds += place.capacity.unwrap_or(0);
        if place.stop_reason != Some(WorkplaceStopReason::Blocked)
            && let Some(post) = &place.workers
        {
            vacancies += (post.slots - post.assigned).max(0);
        }
    }
    let target = city.city.workforce_target.unwrap_or(i32::MAX);
    let hires = (vacancies - standby).min(target - residents).clamp(0, room);
    (hires, hires > 0 && residents + hires > beds)
}

fn queued_beds(view: &PlayerView, city: &CityView, room: i32) -> i32 {
    let mut held = 0;
    for producer in &view.own_entities {
        if producer.hp > 0
            && producer.is_complete
            && let Some(head) = producer.production_queue.first()
            && head.kind == ProductionQueueItemViewKind::Unit
            && !city.unavailable_recruits.contains(&head.id)
            && let Some(unit) = view.resolved_defs.get(&head.id)
        {
            // Only the head can deploy. A tail behind it, or a batch that
            // could not fit even at the match limit, is not a current claim.
            let beds = batch_beds(unit);
            if beds <= room - held {
                held += beds;
            }
        }
    }
    held
}

fn next_batch(sites: &Sites, free: i32, room: i32) -> bool {
    let (view, city) = (sites.view, sites.city);
    let needs_room = |beds: i32| beds > 0 && beds > free && beds <= room;
    if let Some(rule) = city.rules.as_ref().and_then(|r| r.district.as_ref())
        && let Some(unit) = view.resolved_defs.get(&rule.unit_def_id)
        && needs_room(unit.population_cost * rule.unit_count)
        && city
            .mechanics
            .as_ref()
            .and_then(|hud| hud.districts.as_ref())
            .is_some_and(|districts| {
                districts
                    .iter()
                    .any(|d| d.entity_ids.is_empty() && contains(&view.resources, &d.cost))
            })
    {
        return true;
    }

    // All menus share the same stock. Plan for at most one more affordable
    // purchase, never the sum of a barracks' mutually exclusive choices.
    let landing = city.rules.as_ref().and_then(|r| r.landing_buff.as_ref());
    view.own_entities
        .iter()
        .filter(|e| e.hp > 0 && e.is_complete && e.production_queue.is_empty())
        .filter_map(|e| view.resolved_defs.get(&e.def_id)?.production.as_ref())
        .flat_map(|p| &p.trainable_ids)
        .filter_map(|id| view.resolved_defs.get(id))
        .any(|unit| {
            needs_room(batch_beds(unit))
                && (tagged(unit, "military") && !tagged(unit, "naval")
                    || landing.is_some_and(|rule| {
                        unit.garrison.is_some()
                            && tagged_any(unit, &rule.transport_tags)
                            && inventory(view, &unit.id) == 0
                    }))
                && muster_quote(view, city, unit).is_some()
        })
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(in crate::desktop_ai::economy) enum Need {
    Current,
    Reinforcement,
}

pub(in crate::desktop_ai::economy) fn demand(sites: &Sites) -> Option<Need> {
    let (view, city) = (sites.view, sites.city);
    let room = city.population_limit - view.population;
    if room <= 0 || pending(sites) {
        return None;
    }
    let (hires, missing_home) = civilian_need(city, room);
    if missing_home {
        return Some(Need::Current);
    }
    let free = view.population_cap - view.population;
    if free >= room {
        return None;
    }
    let held = queued_beds(view, city, room);
    let needed = (hires + held).min(room);
    if needed > 0 && needed > free {
        return Some(Need::Current);
    }
    (view.military_delegated && needed < room && next_batch(sites, free - needed, room - needed))
        .then_some(Need::Reinforcement)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::desktop_ai::economy::{
        settlement,
        signature_tests::{opening_with_rival, place_for},
        town,
    };
    use empire_contracts::generated::{
        AgeId, ProductionQueueItemView, SimCommand, WorkPriority, WorkersView,
    };

    fn wants_home(view: &PlayerView) -> bool {
        demand(&Sites::observe(view, view.desktop_city.as_ref().unwrap())).is_some()
    }

    #[test]
    fn only_an_affordable_whole_company_can_request_the_last_bed() {
        let mut engine = opening_with_rival("herd", false);
        let barracks = place_for(&mut engine, "barracks", 0, 15, 6);
        let mut view = engine.world().desktop_player_view(0).unwrap();
        view.age = AgeId::Feudal;
        view.military_delegated = true;
        let troop = &view.resolved_defs["spearman"];
        view.resources = regiment_cost(troop).unwrap();
        let size = batch_beds(troop);
        assert!(size > 1);
        view.population_cap = view.population + size;
        assert!(!wants_home(&view));
        view.population_cap -= 1;
        assert!(wants_home(&view));
        view.resources.wood -= 1;
        assert!(!wants_home(&view));
        view.resources.wood += 1;
        view.military_delegated = false;
        assert!(!wants_home(&view));

        // A real order still receives housing from the economy deputy.
        // Neither a second purchase nor the price already spent is required.
        view.resources.food = 0;
        let head = ProductionQueueItemView {
            kind: ProductionQueueItemViewKind::Unit,
            id: troop.id.clone(),
            branch_id: None,
            progress_ticks: 1,
            total_ticks: 100,
        };
        view.own_entities
            .iter_mut()
            .find(|e| e.id == barracks)
            .unwrap()
            .production_queue = vec![head; 2];
        assert!(wants_home(&view));
        view.population_cap += 1;
        assert!(!wants_home(&view));
        view.population_cap -= 2;
        view.desktop_city.as_mut().unwrap().population_limit = view.population_cap + 1;
        assert!(
            !wants_home(&view),
            "this batch cannot fit even with more houses"
        );
    }

    #[test]
    fn actual_work_not_a_full_population_bar_drives_civil_housing() {
        let mut engine = opening_with_rival("landingBuff", false);
        let lumber = place_for(&mut engine, "lumber_camp", 0, 15, 6);
        let house = place_for(&mut engine, "house", 0, 5, 8);
        let mut view = engine.world().desktop_player_view(0).unwrap();
        view.military_delegated = false;
        view.population = 164;
        view.population_cap = 164;
        let city = view.desktop_city.as_mut().unwrap();
        city.population_limit = 200;
        city.city.resident_counts.idle = 100;
        let mill = city.places.entry(lumber).or_default();
        mill.workers = Some(WorkersView {
            assigned: 0,
            slots: 1,
            priority: WorkPriority::Normal,
        });
        assert!(!wants_home(&view));
        let city = view.desktop_city.as_mut().unwrap();
        city.city.resident_counts.idle = 0;
        city.city.workforce_target = Some(20);
        assert!(wants_home(&view));
        view.resources.wood = 60;
        let choose = |v: &PlayerView| {
            settlement::build(
                &Sites::observe(v, v.desktop_city.as_ref().unwrap()),
                town(v).unwrap(),
            )
        };
        assert!(matches!(choose(&view),
            Some(SimCommand::Build {building_def_id, ..}) if building_def_id=="house"));
        view.fog = vec![1; view.fog.len()].into();
        assert!(choose(&view).is_none(), "explored is not visible");
        view.own_entities
            .iter_mut()
            .find(|e| e.id == house)
            .unwrap()
            .is_complete = false;
        assert!(!wants_home(&view));
        view.own_entities
            .iter_mut()
            .find(|e| e.id == house)
            .unwrap()
            .is_complete = true;
        view.desktop_city
            .as_mut()
            .unwrap()
            .places
            .get_mut(&lumber)
            .unwrap()
            .stop_reason = Some(WorkplaceStopReason::Blocked);
        assert!(!wants_home(&view));
    }
}
