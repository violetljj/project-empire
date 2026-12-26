use std::collections::BTreeMap;

use empire_contracts::generated::{
    CityNeed, EntityActionState as Action, EntityKind, ProductionQueueItemViewKind as Kind, Vec2i,
    WorkplaceOutput, WorkplaceStopReason,
};

use super::{House, Resident, Residents, Workplace, alive};
use crate::{
    economy::{
        gathering::{distance_sq, has_tag},
        world_helpers::{building_rect, placement, point},
    },
    engine::{Roster, World},
    rules::on_civ_unit_spawn,
};

mod market;
mod moving;
#[cfg(test)]
mod tests;

#[derive(Default)]
struct BirthBudget {
    capacity: i32,
    used: i32,
    training: Vec<i32>,
}

impl BirthBudget {
    fn free_slots(self, limit: i32) -> i32 {
        let mut free = self.capacity.min(limit) - self.used;
        // Production visits hosts in roster order. Only a whole, currently
        // deployable head gets a claim; an oversized one must not starve homes.
        for cost in self.training {
            if cost > 0 && cost <= free {
                free -= cost;
            }
        }
        free
    }
}

impl Residents {
    pub(super) fn discover(&mut self, world: &World) {
        self.people.retain(|&id, person| {
            world.entities.get(id).is_some_and(|e| {
                alive(e)
                    && e.owner_id == person.owner
                    && (e.def_id == self.rules.resident_def_id || person.draft.is_some())
            })
        });
        self.homes.retain(|&id, home| {
            world.entities.get(id).is_some_and(|e| {
                let def = world.get_def_for_entity(e);
                alive(e)
                    && e.is_complete
                    && e.owner_id == home.owner
                    && def.kind == EntityKind::Building
                    && has_tag(def, &self.rules.house_tag)
            })
        });
        self.jobs.retain(|&id, job| {
            let still_workshop = world.entities.get(id).is_some_and(|e| {
                alive(e)
                    && e.is_complete
                    && e.owner_id == job.owner
                    && e.def_id == job.def_id
                    && world.get_def_for_entity(e).kind == EntityKind::Building
            });
            // Only a completed workshop was in jobs. Cancelling a foundation
            // and temporarily packing a mobile workshop are not losses.
            if !still_workshop
                && world
                    .entities
                    .get(id)
                    .is_none_or(|e| !alive(e) || e.owner_id != job.owner)
                && self.rules.workplaces.get(&job.def_id).is_some_and(|rule| {
                    rule.resource == empire_contracts::generated::ResourceType::Wood
                })
            {
                self.lost_timber.insert(job.owner);
            }
            still_workshop
        });
        for e in world
            .entities
            .roster(crate::engine::Roster::Owned)
            .filter(|e| {
                alive(e)
                    && e.is_complete
                    && world.players.get(&e.owner_id).is_some_and(|p| !p.defeated)
            })
        {
            let def = world.get_def_for_entity(e);
            if e.def_id == self.rules.resident_def_id {
                self.people
                    .get_or_insert_with(e.id, || Resident::new(e.owner_id, None));
            } else if def.kind == EntityKind::Building {
                if has_tag(def, &self.rules.house_tag) {
                    self.homes.get_or_insert_with(e.id, || House {
                        owner: e.owner_id,
                        tier: 0,
                        needs: Vec::new(),
                        birth_ticks: 0,
                        upgrade_ticks: 0,
                        tax_ticks: 0,
                        receipt: None,
                        receipt_steps: None,
                        census: None,
                        last_update: world.tick,
                    });
                }
                if let Some(rule) = self.rules.workplace(def)
                    && !self.jobs.contains_key(&e.id)
                {
                    self.jobs.insert(
                        e.id,
                        Workplace {
                            owner: e.owner_id,
                            def_id: e.def_id.clone(),
                            slots: rule.slots,
                            priority: rule.priority,
                            assigned: 0,
                            attendance: Default::default(),
                            output: WorkplaceOutput::Stopped,
                            stop_reason: Some(WorkplaceStopReason::NoWorkers),
                        },
                    );
                    if rule.resource == empire_contracts::generated::ResourceType::Wood {
                        self.lost_timber.remove(&e.owner_id);
                    }
                    if rule.slots > 0 {
                        self.reset_birth_calm(e.owner_id);
                    }
                }
            }
        }
    }

    fn house_occupancy(&mut self, world: &World) -> BTreeMap<u32, i32> {
        let mut occupied = BTreeMap::new();
        for person in self.people.values_mut() {
            person.home = person
                .home
                .filter(|id| self.homes.get(id).is_some_and(|h| h.owner == person.owner));
            if let Some(home) = person.home {
                *occupied.entry(home).or_default() += 1;
            }
        }
        for (&id, person) in self.people.iter_mut().filter(|(_, p)| p.home.is_none()) {
            let Some(actor) = world.entities.get(id) else {
                continue;
            };
            let closest = self
                .homes
                .iter()
                .filter(|(id, house)| {
                    house.owner == person.owner
                        && occupied.get(id).copied().unwrap_or(0)
                            < self.rules.tiers[house.tier].capacity
                })
                .filter_map(|(&id, _)| {
                    Some((
                        distance_sq(&point(actor), &point(world.entities.get(id)?)),
                        id,
                    ))
                })
                .min();
            if let Some((_, id)) = closest {
                person.home = Some(id);
                *occupied.entry(id).or_default() += 1;
            }
        }
        occupied
    }

    pub(super) fn grow_homes(&mut self, world: &mut World) -> bool {
        let plans = self.birth_plans(world);
        let occupied = self.house_occupancy(world);
        let mut markets = BTreeMap::<i32, Vec<Vec2i>>::new();
        let mut defenses = BTreeMap::<i32, Vec<Vec2i>>::new();
        // World temporarily lends us its resident state. Mirror the live
        // population census here, counting homes below *after* all tier changes.
        let mut budgets = BTreeMap::<i32, BirthBudget>::new();
        for e in world
            .entities
            .roster(Roster::Owned)
            .filter(|e| e.action != Action::Dead)
        {
            let def = world.get_def_for_entity(e);
            let budget = budgets.entry(e.owner_id).or_default();
            budget.used += def.population_cost;
            if !e.is_complete {
                continue;
            }
            if !self.homes.contains_key(&e.id) {
                budget.capacity += def.population_provided;
            }
            if let Some(head) = e.production_queue.first()
                && head.kind == Kind::Unit
                && e.production_payments.first().is_some_and(Option::is_some)
                && !crate::mechanics::packable::packing(world, e.id)
                && crate::economy::unit_available(world, &world.players[&e.owner_id], &head.id)
                && let Some(unit) = world.definition(e.owner_id, &head.id)
            {
                budget
                    .training
                    .push(crate::regiments::training_population(world, unit));
            }
            if !alive(e) {
                continue;
            }
            if has_tag(def, &self.rules.market_tag) {
                markets.entry(e.owner_id).or_default().push(point(e));
            }
            if self
                .rules
                .protection_tags
                .iter()
                .any(|tag| has_tag(def, tag))
            {
                defenses.entry(e.owner_id).or_default().push(point(e));
            }
        }
        let mut changed = false;
        let mut ready = Vec::new();
        for (&id, home) in &mut self.homes {
            let building = world.entities.get(id).expect("live house");
            let home_at = point(building);
            let elapsed = world.tick.saturating_sub(home.last_update);
            home.last_update = world.tick;
            if home.receipt.as_ref().is_some_and(|r| {
                world.tick.saturating_sub(r.tick) >= 45 * empire_contracts::generated::SIM_TPS
            }) {
                home.receipt = None;
                home.receipt_steps = None;
            }
            let seat = &world.players[&home.owner];
            if seat.defeated {
                continue;
            }
            let food = seat.resources.food;
            let count = occupied.get(&id).copied().unwrap_or(0);
            home.needs.clear();
            if food < self.rules.food_threshold {
                home.needs.push(CityNeed::Food);
            }
            if !covered(
                markets.get(&home.owner),
                &home_at,
                self.rules.market_radius_milli,
            ) {
                home.needs.push(CityNeed::Market);
            }
            if !covered(
                defenses.get(&home.owner),
                &home_at,
                self.rules.protection_radius_milli,
            ) {
                home.needs.push(CityNeed::Protection);
            }
            let tier = &self.rules.tiers[home.tier];
            if count > 0
                && home.tier + 1 < self.rules.tiers.len()
                && 3 - home.needs.len() as i32 >= tier.required_needs
            {
                home.upgrade_ticks += elapsed;
                if home.upgrade_ticks >= tier.upgrade_ticks {
                    home.tier += 1;
                    home.upgrade_ticks = 0;
                    changed = true;
                }
            } else {
                home.upgrade_ticks = 0;
            }
            let tier = &self.rules.tiers[home.tier];
            let def = world.get_def_for_entity(building);
            budgets.entry(home.owner).or_default().capacity += super::support(
                tier.capacity,
                def,
                &world.base_defs[&def.id],
                self.rules.company_housing_tag.as_deref(),
            );
            if count > 0 && crate::mechanics::ward::rule(world, home.owner).is_none() {
                home.tax_ticks += elapsed;
                let payments = home.tax_ticks / self.rules.tax_interval_ticks;
                home.tax_ticks %= self.rules.tax_interval_ticks;
                world
                    .players
                    .get_mut(&home.owner)
                    .expect("house owner")
                    .resources
                    .gold += payments as i32 * tier.tax_gold;
                if payments > 0
                    && let Some(analytics) = &mut world.analytics
                {
                    analytics.treasury_mut(home.owner).housing_tax +=
                        i64::from(payments) * i64::from(tier.tax_gold);
                }
            } else {
                home.tax_ticks = 0;
            }
            if food <= 0 || count >= tier.capacity {
                home.birth_ticks = 0;
                home.census = None;
                continue;
            }
            let interval = super::birth_pacing::interval(
                tier.birth_interval_ticks,
                plans.get(&home.owner).map_or(1000, |p| p.factor),
            );
            let progress_limit = if self.rules.birth_pacing.is_some() {
                interval.max(home.birth_ticks)
            } else {
                interval
            };
            home.census = Some((interval, None));
            home.birth_ticks = home.birth_ticks.saturating_add(elapsed).min(progress_limit);
            if home.birth_ticks >= interval {
                ready.push((id, home.owner));
            }
        }
        if ready.is_empty() {
            return changed;
        }
        let limit = world.config.max_population_cap.unwrap_or(200);
        let mut slots: BTreeMap<_, _> = budgets
            .into_iter()
            .map(|(owner, budget)| (owner, budget.free_slots(limit)))
            .collect();
        let mut births = BTreeMap::<i32, i32>::new();
        // One shared pool for all ready homes. Give the first family in a
        // vacant dwelling precedence; never evict a resident or reset a ready
        // clock when an industry closes. Player production keeps its seats.
        if self
            .rules
            .birth_pacing
            .as_ref()
            .is_some_and(|r| r.jobs_per_helper.is_some())
        {
            ready
                .sort_unstable_by_key(|&(id, _)| (occupied.get(&id).copied().unwrap_or(0) > 0, id));
        }
        // Stable house order. Charge a slot and consume the timer only after a
        // successful spawn, so cancellation or a vacancy can release it at once.
        for (id, owner) in ready {
            let home = self.homes.get_mut(&id).expect("live house");
            let (_, issue) = home.census.as_mut().expect("ready census interval");
            if plans
                .get(&owner)
                .is_some_and(|p| births.get(&owner).copied().unwrap_or(0) >= p.places)
            {
                *issue = Some("pacing");
                continue;
            }
            let free = slots.get_mut(&owner).expect("live house budget");
            if let Some(unit) = world.definition(owner, &self.rules.resident_def_id)
                && unit.population_cost <= *free
            {
                let cost = unit.population_cost;
                let Some(newborn) = spawn_resident(world, id, owner, &self.rules.resident_def_id)
                else {
                    *issue = Some("arrival");
                    continue;
                };
                *free -= cost;
                home.birth_ticks = 0;
                self.people.insert(newborn, Resident::new(owner, Some(id)));
                *births.entry(owner).or_default() += 1;
                changed = true;
            } else {
                *issue = Some("reserved");
            }
        }
        for (owner, count) in births {
            if let Some(pacing) = self.birth_pacing.get_mut(&owner) {
                pacing.record_births(world.tick, count);
            }
        }
        changed
    }
}

fn covered(sites: Option<&Vec<Vec2i>>, home: &Vec2i, radius: i32) -> bool {
    sites.is_some_and(|positions| {
        positions
            .iter()
            .any(|at| distance_sq(home, at) <= u128::from(radius.unsigned_abs()).pow(2))
    })
}

fn spawn_resident(world: &mut World, home: u32, owner: i32, def_id: &str) -> Option<u32> {
    let house = world.entities.get(home)?;
    let bounds = building_rect(house, world.get_def_for_entity(house))?;
    let mask = world.definition(owner, def_id)?.footprint.passability_mask;
    let team = Some(world.players[&owner].team);
    let exit = (bounds.y - 1..=bounds.y + bounds.height)
        .flat_map(|y| (bounds.x - 1..=bounds.x + bounds.width).map(move |x| (x, y)))
        .filter(|&(x, y)| {
            x < bounds.x
                || x >= bounds.x + bounds.width
                || y < bounds.y
                || y >= bounds.y + bounds.height
        })
        .filter(|&(x, y)| world.nav.is_walkable(x, y, mask, team, None))
        .min_by_key(|&(x, y)| {
            // The closest legal tile may be sealed on all four sides. Prefer
            // the street, but don't cancel births in a small enclosed court.
            let room = crate::nav::frontage::yard_space((x, y), |(ax, ay), (bx, by)| {
                world.nav.is_walkable(bx, by, mask, team, None)
                    && !world.nav.is_step_blocked_by_railing(ax, ay, bx, by)
            });
            (
                std::cmp::Reverse(room),
                distance_sq(
                    &point(house),
                    &crate::economy::world_helpers::tile_center(x, y),
                ),
                y,
                x,
            )
        })?;
    let id = world
        .spawn_entity_at_tile(&placement(def_id.into(), owner, exit.0, exit.1), true)
        .ok()?;
    on_civ_unit_spawn(world, owner, id);
    Some(id)
}
