use std::collections::{BTreeMap, VecDeque};

use empire_contracts::generated::SIM_TPS;

use super::{Residents, config::BirthPacingRule, sheltering};
use crate::{engine::World, math::StateHasher};

const POPULATION_WINDOW: u32 = 2 * 60 * SIM_TPS;
const NORMAL_RATE: u32 = 1000;

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
pub(super) struct BirthPacing {
    // Decreasing population peaks. The newest sample is always at the back.
    peaks: VecDeque<(u32, i32)>,
    surplus_since: Vec<Option<u32>>,
}

#[derive(Clone, Default, serde::Deserialize, serde::Serialize)]
struct Census {
    population: i32,
    standby: i32,
    vacancies: i32,
    sheltering: bool,
}

impl BirthPacing {
    fn record_population(&mut self, tick: u32, population: i32) {
        while self
            .peaks
            .back()
            .is_some_and(|&(at, count)| at == tick || count <= population)
        {
            self.peaks.pop_back();
        }
        self.peaks.push_back((tick, population));
    }

    pub(super) fn record_births(&mut self, tick: u32, newborns: i32) {
        let population = self.peaks.back().map_or(0, |&(_, count)| count);
        self.record_population(tick, population + newborns);
    }

    pub(super) fn reset_calm(&mut self) {
        self.surplus_since.fill(None);
    }

    fn factor(&mut self, rule: &BirthPacingRule, tick: u32, city: &Census) -> u32 {
        while self
            .peaks
            .front()
            .is_some_and(|&(at, _)| tick - at > POPULATION_WINDOW)
        {
            self.peaks.pop_front();
        }
        let recovering = self
            .peaks
            .front()
            .is_some_and(|&(_, peak)| city.population < peak);
        self.record_population(tick, city.population);

        let surplus = city.standby - city.vacancies;
        if recovering || city.sheltering || city.vacancies > 0 || surplus <= rule.reserve {
            self.reset_calm();
            return NORMAL_RATE;
        }
        self.surplus_since.resize(rule.slowdowns.len(), None);
        let mut factor = NORMAL_RATE;
        for (tier, since) in rule.slowdowns.iter().zip(&mut self.surplus_since) {
            if surplus < tier.surplus {
                *since = None;
            } else if tick - *since.get_or_insert(tick) >= rule.calm_ticks {
                factor = tier.factor_permille;
            }
        }
        factor
    }

    pub(super) fn write_hash(&self, h: &mut StateHasher) {
        h.write_int(self.peaks.len() as i32);
        for &(tick, population) in &self.peaks {
            h.write_int(tick as i32);
            h.write_int(population);
        }
        h.write_int(self.surplus_since.len() as i32);
        for since in &self.surplus_since {
            h.write_int(since.map_or(-1, |tick| tick as i32));
        }
    }
}

pub(super) fn interval(base: u32, factor_permille: u32) -> u32 {
    u32::try_from((u64::from(base) * u64::from(factor_permille)).div_ceil(u64::from(NORMAL_RATE)))
        .unwrap_or(u32::MAX)
}

impl Residents {
    pub(super) fn birth_factors(&mut self, world: &World) -> BTreeMap<i32, u32> {
        let Some(rule) = &self.rules.birth_pacing else {
            return BTreeMap::new();
        };
        let mut census: BTreeMap<_, _> = world
            .players
            .values()
            .filter(|seat| !seat.defeated)
            .map(|seat| (seat.player_id, Census::default()))
            .collect();
        let mut filled = BTreeMap::<u32, i32>::new();
        for (&id, person) in &self.people {
            let Some(city) = census.get_mut(&person.owner) else {
                continue;
            };
            let actor = world.entities.get(id).expect("living resident");
            city.population += 1;
            city.sheltering |= sheltering(actor);
            if let Some(job) = person.job.filter(|job| {
                self.jobs
                    .get(job)
                    .is_some_and(|post| post.owner == person.owner)
            }) {
                *filled.entry(job).or_default() += 1;
            } else if person.draft.is_none()
                && person.auto_foundation.is_none()
                && person.stroll.available(actor)
            {
                city.standby += 1;
            }
        }
        for (&id, job) in &self.jobs {
            if let Some(city) = census.get_mut(&job.owner) {
                city.vacancies += (job.slots - filled.get(&id).copied().unwrap_or(0)).max(0);
            }
        }
        self.birth_pacing
            .retain(|seat, _| census.contains_key(seat));
        census
            .into_iter()
            .map(|(owner, city)| {
                let factor = self
                    .birth_pacing
                    .entry(owner)
                    .or_default()
                    .factor(rule, world.tick, &city);
                (owner, factor)
            })
            .collect()
    }

    pub(super) fn reset_birth_calm(&mut self, owner: i32) {
        if let Some(pacing) = self.birth_pacing.get_mut(&owner) {
            pacing.reset_calm();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::economy::residents::config::BirthSlowdown;

    fn rule() -> BirthPacingRule {
        BirthPacingRule {
            reserve: 3,
            calm_ticks: 400,
            slowdowns: vec![
                BirthSlowdown {
                    surplus: 4,
                    factor_permille: 2000,
                },
                BirthSlowdown {
                    surplus: 7,
                    factor_permille: 3000,
                },
            ],
        }
    }

    #[test]
    fn each_surplus_tier_requires_its_own_calm_window_and_vacancies_cancel_it() {
        let mut pacing = BirthPacing::default();
        let rule = rule();
        let mut city = Census {
            population: 13,
            standby: 4,
            ..Default::default()
        };
        assert_eq!(pacing.factor(&rule, 0, &city), 1000);
        assert_eq!(pacing.factor(&rule, 399, &city), 1000);
        assert_eq!(pacing.factor(&rule, 400, &city), 2000);
        city.standby = 7;
        assert_eq!(pacing.factor(&rule, 401, &city), 2000);
        assert_eq!(pacing.factor(&rule, 800, &city), 2000);
        assert_eq!(pacing.factor(&rule, 801, &city), 3000);
        city.vacancies = 1;
        assert_eq!(pacing.factor(&rule, 802, &city), 1000);
        city.vacancies = 0;
        assert_eq!(pacing.factor(&rule, 803, &city), 1000);
        assert_eq!(pacing.factor(&rule, 1203, &city), 3000);
        city.sheltering = true;
        assert_eq!(pacing.factor(&rule, 1204, &city), 1000);
    }

    #[test]
    fn a_birth_peak_survives_until_replaced_or_outside_the_two_minute_window() {
        let mut pacing = BirthPacing::default();
        let rule = rule();
        let mut city = Census {
            population: 10,
            standby: 7,
            ..Default::default()
        };
        pacing.factor(&rule, 0, &city);
        pacing.record_births(0, 2);
        assert_eq!(pacing.factor(&rule, 400, &city), 1000);
        assert_eq!(pacing.factor(&rule, POPULATION_WINDOW, &city), 1000);
        assert_eq!(pacing.factor(&rule, POPULATION_WINDOW + 1, &city), 1000);
        assert_eq!(pacing.factor(&rule, POPULATION_WINDOW + 401, &city), 3000);

        city.population = 11;
        assert_eq!(pacing.factor(&rule, POPULATION_WINDOW + 402, &city), 3000);
        city.population = 10;
        assert_eq!(pacing.factor(&rule, POPULATION_WINDOW + 403, &city), 1000);
    }
}
