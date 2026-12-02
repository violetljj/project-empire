use super::battlefield::{distance_sq, square};
use super::harvest_scores::RESOURCE_ORDER;
use super::resource_priorities::{ceil_quotient, resource_parts};
use super::{HarvestSource, KnownHarvestJobs, OrderBudget, TacticalFrame, has_tag, lumber_crew};
use crate::engine::VisibleEntityView as Unit;
use empire_contracts::generated::{
    EntityActionState as Action, EntityDef, EntityKind, ResourceBundle, ResourceType, SIM_TPS,
};
use std::collections::BTreeMap;

pub(super) struct Proposal<'a> {
    pub definition: &'a EntityDef,
    pub anchor: Option<&'a Unit>,
}

pub(super) fn infrastructure<'a>(
    frame: &'a TacticalFrame<'a>,
    budget: &OrderBudget<'_>,
    sources: &[HarvestSource<'a>],
    jobs: &dyn KnownHarvestJobs,
    buildings: &[&'a EntityDef],
    demand: &ResourceBundle,
    extra_yard: Option<&'a EntityDef>,
) -> Option<Proposal<'a>> {
    let home = frame.home?;
    let food: Vec<_> = sources
        .iter()
        .filter(|s| s.kind == ResourceType::Food && s.haul_squared <= square(12_000))
        .collect();
    let farms: Vec<_> = frame
        .own
        .items()
        .iter()
        .copied()
        .filter(|e| frame.definition(e).is_some_and(is_farm))
        .collect();
    let total: i64 = resource_parts(demand).into_iter().sum();
    let population = frame.workers.len() as i64;
    let wanted = if total > 0 {
        ceil_quotient(population * i64::from(demand.food), total).max(1)
    } else {
        ceil_quotient(population, 2).max(1)
    };
    let worker = frame.workers.first().and_then(|w| frame.definition(w));
    let basket = worker
        .and_then(|d| d.gatherer.as_ref())
        .map_or(10, |g| g.carry_capacity);
    let seats: i64 = food
        .iter()
        .filter(|s| !s.farm && s.haul <= 6500)
        .map(|s| {
            i64::from(if basket == 0 {
                s.capacity
            } else {
                s.capacity
                    .min(s.node.resource_remaining.unwrap_or(0) / (4 * basket))
            })
        })
        .sum();
    let viable = seats + farms.len() as i64;
    let field = if viable < wanted && farms.iter().all(|f| f.is_complete) {
        buildings
            .iter()
            .copied()
            .find(|d| is_farm(d))
            .filter(|d| d.cost.as_ref().is_some_and(|c| budget.can_afford(c)))
            .map(|farm| {
                let mut drops = frame.own.items().iter().copied().filter(|e| {
                    e.is_complete
                        && frame
                            .definition(e)
                            .is_some_and(|d| drops_off(d, ResourceType::Food))
                });
                let depot = if farms.len() < 5 {
                    drops.find(|e| frame.definition(e).is_some_and(|d| has_tag(d, "drop_off")))
                } else {
                    drops.min_by_key(|e| {
                        farms
                            .iter()
                            .filter(|f| distance_sq(e, f) <= square(7000))
                            .count()
                    })
                };
                Proposal {
                    definition: farm,
                    anchor: Some(depot.unwrap_or(home)),
                }
            })
    } else {
        None
    };
    if field.is_some() && viable < 3 {
        return field;
    }
    if let Some(definition) = extra_yard
        && (field.is_none() || budget.funds().food >= 400)
    {
        return Some(Proposal {
            definition,
            anchor: None,
        });
    }
    if frame.workers.len() < 4 {
        return field;
    }
    let villager = worker.filter(|d| d.gatherer.is_some() && d.locomotion.is_some())?;
    let camp = choose_camp(&CampSearch {
        frame,
        budget,
        sources,
        jobs,
        buildings,
        demand,
        villager,
        wanted,
        food,
    });
    if camp.as_ref().is_some_and(|c| {
        drops_off(c.definition, ResourceType::Wood) || frame.rules.micro_depth >= 2 && viable >= 5
    }) {
        return camp;
    }
    field.or(camp)
}

struct CampSearch<'a, 's, 'b> {
    frame: &'a TacticalFrame<'a>,
    budget: &'s OrderBudget<'b>,
    sources: &'s [HarvestSource<'a>],
    jobs: &'s dyn KnownHarvestJobs,
    buildings: &'s [&'a EntityDef],
    demand: &'s ResourceBundle,
    villager: &'a EntityDef,
    wanted: i64,
    food: Vec<&'s HarvestSource<'a>>,
}

fn choose_camp<'a>(search: &CampSearch<'a, '_, '_>) -> Option<Proposal<'a>> {
    let CampSearch {
        frame,
        budget,
        sources,
        jobs,
        buildings,
        demand,
        villager,
        wanted,
        food,
    } = search;
    let has_logging_camp = frame.own.items().iter().any(|e| {
        frame
            .definition(e)
            .is_some_and(|d| has_tag(d, "drop_off") && drops_off(d, ResourceType::Wood))
    });
    let planned = lumber_crew(
        frame.rules,
        frame.view.age,
        frame.workers.len(),
        budget.funds(),
        Some(villager.cost.as_ref().map_or(0, |c| c.food)),
    ) as i64;
    let mut active: BTreeMap<_, i64> = BTreeMap::new();
    for unit in &frame.workers {
        if matches!(unit.action, Action::Gathering | Action::Returning)
            && let Some(node) = jobs.node(unit.id)
        {
            *active.entry(node).or_default() += 1;
        }
    }
    let camps: Vec<_> = buildings
        .iter()
        .copied()
        .filter(|d| has_tag(d, "drop_off") && d.cost.as_ref().is_some_and(|c| budget.can_afford(c)))
        .collect();
    if camps.is_empty() {
        return None;
    }
    let local_food: i64 = food
        .iter()
        .filter(|s| s.haul < 1800 && !s.farm)
        .map(|s| i64::from(s.node.resource_remaining.unwrap_or(0)))
        .sum();
    let gatherer = villager.gatherer.as_ref()?;
    let speed = i64::from(villager.locomotion.as_ref()?.speed_milli_per_tick.max(1));
    let capacity = i64::from(gatherer.carry_capacity);
    let rate = |kind| {
        i64::from(
            gatherer
                .gather_per_tick_milli
                .get(resource_key(kind))
                .copied()
                .unwrap_or(20),
        )
    };
    let house_price = buildings
        .iter()
        .find(|d| has_tag(d, "house"))
        .and_then(|d| d.cost.as_ref())
        .map_or(0, |c| c.wood);
    let mut best = None;
    let mut best_score = 0;
    for source in *sources {
        let log = !has_logging_camp
            && planned >= 2
            && source.kind == ResourceType::Wood
            && source.haul_squared <= square(14_000);
        let hunt = frame.rules.micro_depth >= 2
            && source.kind == ResourceType::Food
            && source.haul_squared <= square(12_000)
            && *wanted >= 3
            && frame
                .definition(source.node)
                .is_some_and(|d| has_tag(d, "huntable"));
        if (!log && !hunt && !active.contains_key(&source.node.id))
            || source.farm
            || source.haul_squared < square(frame.rules.camp_distance)
        {
            continue;
        }
        let radius = if source.kind == ResourceType::Wood {
            4300
        } else {
            6500
        };
        if frame.own.items().iter().any(|d| {
            distance_sq(d, source.node) < square(radius)
                && frame.definition(d).is_some_and(|def| {
                    def.kind == EntityKind::Building
                        && drops_off(def, source.kind)
                        && (!d.is_complete || has_tag(def, "drop_off"))
                })
        }) {
            continue;
        }
        let Some(camp) = camps
            .iter()
            .copied()
            .find(|def| drops_off(def, source.kind))
        else {
            continue;
        };
        let mut reserves = 0;
        let mut steady_crew = 0;
        let mut available = 0;
        for patch in sources
            .iter()
            .filter(|p| p.kind == source.kind && distance_sq(p.node, source.node) <= square(4500))
        {
            reserves += i64::from(patch.node.resource_remaining.unwrap_or(0));
            steady_crew += active.get(&patch.node.id).copied().unwrap_or(0);
            available += i64::from(patch.capacity);
        }
        if log && steady_crew == 0 {
            continue;
        }
        let potential = if log {
            planned.min(steady_crew + 2)
        } else if hunt {
            *wanted
        } else {
            0
        };
        let crew = steady_crew.max(potential.min(available));
        let work_rate = (rate(source.kind) * i64::from(source.rate_pct) / 100).max(1);
        let cycle =
            ceil_quotient(1000 * capacity, work_rate) + ceil_quotient(2 * source.haul, speed);
        let competing_food = if hunt { local_food } else { 0 };
        let horizon =
            (i64::from(360 * SIM_TPS) - 1000 * competing_food / (crew * work_rate).max(1)).max(0);
        let trips = (reserves / capacity.max(1)).min(crew * horizon / cycle.max(1));
        let savings = 2 * (source.haul - 1000).max(0) / speed * trips;
        let Some(cost) = camp.cost.as_ref() else {
            continue;
        };
        let price: i64 = RESOURCE_ORDER
            .into_iter()
            .zip(resource_parts(cost))
            .map(|(kind, units)| ceil_quotient(1000 * units, rate(kind).max(1)))
            .sum();
        let abundant = field(demand, source.kind) > 2 * demand.wood
            && budget.funds().wood >= cost.wood + 2 * house_price;
        let effort = ceil_quotient(
            i64::from(camp.build_ticks),
            i64::from(gatherer.build_power_per_tick.max(1)),
        );
        let score = savings
            - if abundant {
                ceil_quotient(price, 2)
            } else {
                price
            }
            - effort;
        if score > best_score {
            best_score = score;
            best = Some(Proposal {
                definition: camp,
                anchor: Some(source.node),
            });
        }
    }
    best
}

pub(super) fn is_farm(def: &EntityDef) -> bool {
    def.resource_node.as_ref().is_some_and(|node| node.is_farm)
}

pub(super) fn drops_off(d: &EntityDef, kind: ResourceType) -> bool {
    d.drop_off_resources
        .as_ref()
        .is_some_and(|items| items.contains(&kind))
}

pub(super) fn housing_reserve<'a>(
    frame: &TacticalFrame<'_>,
    buildings: &[&'a EntityDef],
) -> Option<&'a EntityDef> {
    if frame.rules.micro_depth == 0 {
        return None;
    }
    let house = buildings
        .iter()
        .copied()
        .find(|d| has_tag(d, "house") && d.population_provided > 0 && d.cost.is_some())?;
    let (mut complete, mut pending) = (0, 0);
    for site in frame.own.items() {
        let supply = frame.definition(site).map_or(0, |d| d.population_provided);
        if site.is_complete {
            complete += supply;
        } else {
            pending += supply;
        }
    }
    let cap = frame.view.population_cap;
    (complete <= cap && cap + pending - frame.view.population <= house.population_provided)
        .then_some(house)
}

fn field(amount: &ResourceBundle, resource: ResourceType) -> i32 {
    match resource {
        ResourceType::Food => amount.food,
        ResourceType::Wood => amount.wood,
        ResourceType::Gold => amount.gold,
        ResourceType::Stone => amount.stone,
    }
}

fn resource_key(resource: ResourceType) -> &'static str {
    match resource {
        ResourceType::Food => "food",
        ResourceType::Wood => "wood",
        ResourceType::Gold => "gold",
        ResourceType::Stone => "stone",
    }
}
