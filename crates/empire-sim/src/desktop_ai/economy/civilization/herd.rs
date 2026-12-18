use std::{cmp::Reverse, collections::BTreeSet};

use empire_contracts::generated::{AgeId, HerdMechanicPastures, SimCommand, WorkplaceOutput};

use super::{Sites, VisibleEntityView, mounted, slaughter_due, square};

pub(in crate::desktop_ai::economy) fn food_reserve(age: AgeId) -> i32 {
    if (age as u8) >= AgeId::Castle as u8 {
        680
    } else {
        350
    }
}

// A site can be staffed but still busy with an earlier batch. Count its
// catchment for planning; only an open site can accept the next command.
struct Flock<'a> {
    stock: Vec<&'a VisibleEntityView>,
    shops: Vec<&'a VisibleEntityView>,
    radius_sq: i64,
    surplus: usize,
}

impl<'a> Flock<'a> {
    fn observe(sites: &'a Sites, recipe: &HerdMechanicPastures, keep: usize) -> Option<Self> {
        let kind = &recipe.livestock_def_id;
        let free = sites.city.free_herd.get(kind)?;
        let available = sites
            .city
            .reservable_livestock
            .get(kind)
            .copied()
            .unwrap_or(free.len());
        let surplus = available.min(free.len()).saturating_sub(keep);
        if surplus == 0 {
            return None;
        }
        let mut stock = Vec::new();
        let mut shops = Vec::new();
        for e in sites.view.own_entities.iter().filter(|e| e.hp > 0) {
            if e.def_id == *kind && free.contains(&e.id) {
                stock.push(e);
            } else if e.is_complete
                && recipe.slaughter_site_def_ids.contains(&e.def_id)
                && matches!(
                    sites.city.places.get(&e.id).and_then(|place| place.output),
                    Some(WorkplaceOutput::Normal | WorkplaceOutput::Slowed)
                )
            {
                shops.push(e);
            }
        }
        Some(Self {
            stock,
            shops,
            radius_sq: i64::from(recipe.capture_radius_milli).pow(2),
            surplus,
        })
    }

    fn processable(&self) -> usize {
        // Count an animal only once even in overlapping catchments. A
        // distant breeder can satisfy the reserve, but cannot become meat.
        self.stock
            .iter()
            .filter(|animal| {
                self.shops
                    .iter()
                    .any(|shop| square(animal, shop) <= self.radius_sq)
            })
            .take(self.surplus)
            .count()
    }
}

/// A pasture produces multiple herds, not one farm's delivery stream. Keep
/// capacity for the food reserve, a full company of mounts and one rotating
/// pasture. Full yards while food is low indicate a processing bottleneck.
pub(in crate::desktop_ai::economy) fn needs_pasture(sites: &Sites, id: &str, number: i32) -> bool {
    let Some(herd) = sites.city.rules.as_ref().and_then(|r| r.herd.as_ref()) else {
        return true;
    };
    if number < 2 {
        return true;
    }
    let target = i64::from(food_reserve(sites.view.age));
    let mut stock = i64::from(sites.view.resources.food);
    if stock >= target {
        return false;
    }
    let mut yield_per_yard = 0_i64;
    let mut reserved = 0_i64;
    let mut counted = BTreeSet::new();
    for recipe in herd
        .pastures
        .iter()
        .filter(|r| r.pasture_def_id == id && r.food_per_animal > 0)
    {
        let kind = &recipe.livestock_def_id;
        let value = i64::from(recipe.food_per_animal);
        yield_per_yard += i64::from(recipe.capacity) * value;
        if !counted.insert(kind) {
            continue;
        }
        let keep = mounted::reserve_animals(sites, kind).max(1);
        reserved += keep as i64 * value;
        if let Some(flock) = Flock::observe(sites, recipe, keep) {
            stock += value * flock.processable() as i64;
            if stock >= target {
                return false;
            }
        }
    }
    yield_per_yard > 0 && i64::from(number - 1) * yield_per_yard < target + reserved
}

pub(in crate::desktop_ai::economy) fn slaughter(sites: &Sites) -> Option<SimCommand> {
    let view = sites.view;
    let rules = &sites.city.rules.as_ref()?.herd.as_ref()?.pastures;
    if !slaughter_due(view.tick) || sites.city.open_slaughter_sites.is_empty() {
        return None;
    }
    let food_target = mounted::food_target(sites, food_reserve(view.age))?;
    if view.resources.food >= food_target {
        return None;
    }
    let mut best = None;
    for recipe in rules.iter().filter(|r| r.food_per_animal > 0) {
        let kind = &recipe.livestock_def_id;
        let keep = mounted::reserve_animals(sites, kind).max(1);
        let Some(flock) = Flock::observe(sites, recipe, keep) else {
            continue;
        };
        let need = ((food_target - view.resources.food) as usize)
            .div_ceil(recipe.food_per_animal as usize);
        let limit = flock.surplus.min(3).min(need);
        for shop in &flock.shops {
            if !sites.city.open_slaughter_sites.contains(&shop.id) {
                continue;
            }
            let livestock_ids: Vec<_> = flock
                .stock
                .iter()
                .filter(|animal| square(animal, shop) <= flock.radius_sq)
                .take(limit)
                .map(|animal| animal.id as i32)
                .collect();
            // Prefer meat stock before remounts, then the fuller batch.
            let rank = (
                sites.city.reservable_livestock.contains_key(kind),
                Reverse(recipe.food_per_animal),
                Reverse(livestock_ids.len()),
                shop.id,
            );
            if !livestock_ids.is_empty() && best.as_ref().is_none_or(|(key, _)| rank < *key) {
                best = Some((
                    rank,
                    SimCommand::SlaughterHerd {
                        player_id: view.player_id,
                        queued: None,
                        building_id: shop.id,
                        livestock_ids,
                    },
                ));
            }
        }
    }
    best.map(|(_, command)| command)
}
