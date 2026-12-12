use std::collections::BTreeMap;

use empire_contracts::generated::{
    CityNeed, EntityKind, Vec2i, WorkplaceOutput, WorkplaceStopReason,
};

use super::{House, Resident, Residents, Workplace, alive};
use crate::{
    economy::{
        gathering::{distance_sq, has_tag},
        world_helpers::{building_rect, placement, point},
    },
    engine::World,
    rules::on_civ_unit_spawn,
};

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
            world.entities.get(id).is_some_and(|e| {
                alive(e)
                    && e.is_complete
                    && e.owner_id == job.owner
                    && e.def_id == job.def_id
                    && world.get_def_for_entity(e).kind == EntityKind::Building
            })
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
                    .entry(e.id)
                    .or_insert_with(|| Resident::new(e.owner_id, None));
            } else if def.kind == EntityKind::Building {
                if has_tag(def, &self.rules.house_tag) {
                    self.homes.entry(e.id).or_insert_with(|| House {
                        owner: e.owner_id,
                        tier: 0,
                        needs: Vec::new(),
                        birth_ticks: 0,
                        upgrade_ticks: 0,
                        tax_ticks: 0,
                        last_update: world.tick,
                    });
                }
                if let Some(rule) = self.rules.workplace(def)
                    && let std::collections::btree_map::Entry::Vacant(entry) = self.jobs.entry(e.id)
                {
                    entry.insert(Workplace {
                        owner: e.owner_id,
                        def_id: e.def_id.clone(),
                        slots: rule.slots,
                        priority: rule.priority,
                        assigned: 0,
                        output: WorkplaceOutput::Stopped,
                        stop_reason: Some(WorkplaceStopReason::NoWorkers),
                    });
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
        let factors = self.birth_factors(world);
        let mut occupied = self.house_occupancy(world);
        let mut markets = BTreeMap::<i32, Vec<Vec2i>>::new();
        let mut defenses = BTreeMap::<i32, Vec<Vec2i>>::new();
        for e in world
            .entities
            .iter()
            .filter(|e| alive(e) && e.is_complete && e.owner_id >= 0)
        {
            let def = world.get_def_for_entity(e);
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
        let mut births = BTreeMap::<i32, i32>::new();
        for (&id, home) in &mut self.homes {
            let home_at = point(world.entities.get(id).expect("live house"));
            let elapsed = world.tick.saturating_sub(home.last_update);
            home.last_update = world.tick;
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
            } else {
                home.tax_ticks = 0;
            }
            if food <= 0 || count >= tier.capacity {
                home.birth_ticks = 0;
                continue;
            }
            let interval = super::birth_pacing::interval(
                tier.birth_interval_ticks,
                factors.get(&home.owner).copied().unwrap_or(1000),
            );
            let progress_limit = if self.rules.birth_pacing.is_some() {
                interval.max(home.birth_ticks)
            } else {
                interval
            };
            home.birth_ticks = home.birth_ticks.saturating_add(elapsed).min(progress_limit);
            if home.birth_ticks >= interval
                && world.players[&home.owner].population
                    + births.get(&home.owner).copied().unwrap_or(0)
                    < world.config.max_population_cap.unwrap_or(i32::MAX)
                && let Some(newborn) =
                    spawn_resident(world, id, home.owner, &self.rules.resident_def_id)
            {
                home.birth_ticks = 0;
                self.people
                    .insert(newborn, Resident::new(home.owner, Some(id)));
                *births.entry(home.owner).or_default() += 1;
                *occupied.entry(id).or_default() += 1;
                changed = true;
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
            (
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
