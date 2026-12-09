#[path = "settlement_districts.rs"]
mod districts;

use super::super::opening_infrastructure::{drops_off, housing_reserve, infrastructure, is_farm};
use super::super::opening_plan::{OpeningCatalog, OpeningPlan};
use super::super::resource_priorities::resource_parts;
use super::super::{
    BasePlanner, BuildRequest, EconomyManager, HarvestSource, KnownHarvestJobs, OrderBudget,
    TacticalFrame, has_tag,
};
use empire_contracts::generated::{AgeId, EntityDef, ProsperityTierDef, ResourceType};

pub(super) struct Sites<'a, 'frame> {
    pub sources: &'a [HarvestSource<'frame>],
    pub market: Option<&'frame EntityDef>,
    pub tiers: &'a [ProsperityTierDef],
}

pub(super) fn develop<'a>(
    frame: &'a TacticalFrame<'a>,
    budget: &mut OrderBudget<'_>,
    base: &mut BasePlanner,
    economy: &mut EconomyManager,
    sites: Sites<'_, 'a>,
    config: &OpeningCatalog<'a>,
    plan: &OpeningPlan<'a>,
) {
    let house = economy.housing(frame, &config.buildings);
    let screen = plan.age_site;
    let field = economy.food_security(frame, budget, &config.buildings, sites.sources);
    let build =
        |base: &mut BasePlanner, budget: &mut OrderBudget<'_>, definition, anchor, inner_city| {
            base.build(
                frame,
                budget,
                BuildRequest {
                    definition,
                    buildable: &config.buildings,
                    anchor,
                    inner_city,
                    field_builders: None,
                    jobs: Some(economy.jobs()),
                    scouted_shore: None,
                },
            )
        };
    let spare = frame.view.population_cap - frame.view.population;
    if let Some((farm, anchor)) = field
        && (house.is_none() || spare > 1)
        && (screen.is_none()
            || frame.own.items().iter().any(|e| {
                frame.definition(e).is_some_and(|d| {
                    has_tag(d, "military")
                        && d.production
                            .as_ref()
                            .is_some_and(|p| !p.trainable_ids.is_empty())
                })
            }))
        && build(base, budget, farm, Some(anchor), false)
    {
        return;
    }
    if let Some(monastery) = plan.first_monastery
        && (house.is_none() || spare > 2)
        && build(base, budget, monastery, None, false)
    {
        return;
    }
    if let Some((yard, cost)) = screen.and_then(|yard| Some((yard, yard.cost.as_ref()?)))
        && (house.is_none() || spare > 2)
        && (build(base, budget, yard, None, false)
            || budget.funds().wood < cost.wood
                && frame
                    .workers
                    .iter()
                    .any(|w| economy.jobs().job(w.id) == Some(ResourceType::Wood)))
    {
        return;
    }
    if house.is_some_and(|house| build(base, budget, house, None, false)) {
        return;
    }
    if let Some(wonder) = plan.civic.filter(|d| has_tag(d, "wonder"))
        && build(base, budget, wonder, None, false)
    {
        return;
    }
    let infrastructure = infrastructure(
        frame,
        budget,
        sites.sources,
        economy.jobs(),
        &config.buildings,
        &plan.demand.weights,
        economy.extra_yard(frame, budget, config),
    );
    let worker_food = frame
        .workers
        .first()
        .and_then(|w| frame.definition(w)?.cost.as_ref())
        .map_or(0, |c| c.food);
    let (priority_camp, opening_camp, emergency_food) =
        infrastructure
            .as_ref()
            .map_or((false, false, false), |project| {
                let is_depot = |d| has_tag(d, "drop_off");
                let depot = is_depot(project.definition);
                let wood = depot && drops_off(project.definition, ResourceType::Wood);
                let first_mine = frame.rules.micro_depth >= 2
                    && depot
                    && drops_off(project.definition, ResourceType::Gold)
                    && !frame.own.items().iter().any(|site| {
                        frame
                            .definition(site)
                            .is_some_and(|def| is_depot(def) && drops_off(def, ResourceType::Gold))
                    });
                let food_short =
                    is_farm(project.definition) && budget.funds().food < 2 * worker_food;
                let first_depot = depot
                    && frame.workers.len() <= plan.age_workers
                    && !frame
                        .own
                        .items()
                        .iter()
                        .any(|site| frame.definition(site).is_some_and(is_depot));
                let opening = frame.rules.micro_depth > 0
                    && plan.threat.is_none()
                    && (food_short || first_depot);
                (wood || first_mine, opening, food_short)
            });
    let project = infrastructure
        .as_ref()
        .map(|site| (site.definition, site.anchor));
    let reserves = housing_reserve(frame, &config.buildings);
    let market_reserve = sites
        .market
        .and_then(|d| d.cost.as_ref())
        .filter(|_| {
            frame.resources.reports().any(|resource| {
                frame
                    .definition(resource)
                    .and_then(|d| d.resource_node.as_ref())
                    .is_some_and(|node| node.resource_type == ResourceType::Wood)
            })
        })
        .map_or(0, |cost| cost.wood);
    let urgent_yard = plan.yard.filter(|yard| {
        frame.profile.is_some()
            && (plan.siege_goal > 0 && has_tag(yard, "siege_production")
                || (plan.threat.is_some() || !plan.vulnerable_units.is_empty())
                    && yard.production.as_ref().is_some_and(|p| {
                        p.trainable_ids
                            .iter()
                            .any(|id| plan.counter_units.contains(id))
                    }))
    });
    let signature = config
        .nation
        .and_then(|n| n.civilization.unique_building_id.as_deref());
    let unique = |d: &EntityDef| {
        config
            .nation
            .is_some_and(|n| n.unique_buildings.contains(&d.id))
    };
    let additional = |d: &EntityDef| Some(d.id.as_str()) != signature && unique(d);
    let invest = |base: &mut BasePlanner,
                  budget: &mut OrderBudget<'_>,
                  definition: &'a EntityDef,
                  anchor,
                  inner_city| {
        if additional(definition) && plan.civic.is_none_or(|d| d.id != definition.id) {
            return false;
        }
        let is_market = sites
            .market
            .is_some_and(|market| market.id == definition.id);
        let timber_camp = !additional(definition) && drops_off(definition, ResourceType::Wood);
        if !is_market
            && market_reserve > 0
            && !timber_camp
            && definition.cost.as_ref().is_some_and(|cost| {
                cost.wood > 0 && budget.funds().wood < cost.wood + market_reserve
            })
        {
            return false;
        }
        if !timber_camp
            && urgent_yard.is_none_or(|d| d.id != definition.id)
            && !definition
                .production
                .as_ref()
                .is_some_and(|p| p.can_advance_age)
            && let (Some(reserve), Some(cost)) = (plan.siege_reserve, definition.cost.as_ref())
            && resource_parts(cost)
                .into_iter()
                .zip(resource_parts(reserve))
                .zip(resource_parts(budget.funds()))
                .any(|((cost, required), available)| cost > 0 && available < cost + required)
        {
            return false;
        }
        if !is_market
            && urgent_yard.is_none_or(|d| d.id != definition.id)
            && plan.threat.is_none()
            && let Some(reserve) =
                reserves.filter(|house| definition.population_provided < house.population_provided)
            && let (Some(cost), Some(upcoming)) = (definition.cost.as_ref(), reserve.cost.as_ref())
            && resource_parts(cost)
                .into_iter()
                .zip(resource_parts(upcoming))
                .zip(resource_parts(budget.funds()))
                .any(|((cost, upcoming), stock)| stock < cost + upcoming)
        {
            return false;
        }
        build(base, budget, definition, anchor, inner_city)
    };
    if sites
        .market
        .is_some_and(|market| invest(base, budget, market, None, false))
        || urgent_yard.is_some_and(|yard| invest(base, budget, yard, None, false))
    {
        return;
    }
    let needs_field = frame.view.age == AgeId::Feudal
        && plan.age_ready
        && plan.threat.is_none()
        && frame.workers.len() >= plan.age_workers
        && plan
            .age
            .is_some_and(|a| budget.funds().food < a.advance_cost.food)
        && frame
            .workers
            .iter()
            .filter(|w| economy.jobs().job(w.id) == Some(ResourceType::Food))
            .count()
            * 3
            < frame.workers.len();
    if let Some((farm, anchor)) = project.filter(|(d, _)| needs_field && is_farm(d))
        && build(base, budget, farm, anchor, false)
    {
        return;
    }
    if let Some((camp, anchor)) = project.filter(|_| priority_camp)
        && invest(base, budget, camp, anchor, false)
    {
        return;
    }
    let district = districts::district(frame, budget, config, plan);
    let civic = plan.civic.map(|d| {
        (
            d,
            districts::civic_anchor(frame, d, signature, additional(d)),
        )
    });
    let fort = plan.frontier_defense.filter(|d| has_tag(d, "castle"));
    let frontier_anchor = plan.threat.or(plan.fort);
    let early = [
        district
            .filter(|d| d.activates_hub)
            .map(|d| (d.def, d.anchor)),
        civic.filter(|(d, _)| additional(d)),
        fort.map(|d| (d, frontier_anchor)),
        district
            .filter(|d| !d.activates_hub)
            .map(|d| (d.def, d.anchor)),
        civic.filter(|(d, _)| {
            Some(d.id.as_str()) == signature || plan.posture == crate::ai::Posture::Sacred
        }),
        plan.yard
            .filter(|d| {
                frame.workers.len() >= 12
                    && crate::ai::market_exchange::forming_wave(frame)
                    && d.production
                        .as_ref()
                        .is_some_and(|p| !p.trainable_ids.is_empty())
            })
            .map(|d| (d, None)),
        project.filter(|_| opening_camp),
    ];
    for (def, anchor) in early.into_iter().flatten() {
        if invest(base, budget, def, anchor, false) {
            return;
        }
    }
    let urban = districts::prosperity(frame, budget, config, plan, sites.tiers);
    let duplicate = plan
        .yard
        .is_some_and(|yard| frame.own.items().iter().any(|e| e.def_id == yard.id));
    if duplicate
        && !plan.age_ready
        && urban
            .is_some_and(|(d, _)| d.age == frame.view.age && invest(base, budget, d, None, true))
    {
        return;
    }
    if plan
        .yard
        .is_some_and(|yard| invest(base, budget, yard, None, false))
        || fort.is_none()
            && plan
                .frontier_defense
                .is_some_and(|d| invest(base, budget, d, frontier_anchor, false))
        || civic.is_some_and(|(d, anchor)| !unique(d) && invest(base, budget, d, anchor, false))
    {
        return;
    }
    let industry = plan
        .yard
        .or(plan.first_producer)
        .and_then(|d| d.cost.as_ref());
    let funds = resource_parts(budget.funds());
    let leaves_industry = |d: &EntityDef| {
        industry.is_none_or(|price| {
            resource_parts(price)
                .into_iter()
                .zip(d.cost.as_ref().map_or([0; 4], resource_parts))
                .zip(funds)
                .all(|((industrial, cost), stock)| cost == 0 || stock - cost >= industrial)
        })
    };
    let urban = urban.filter(|(d, _)| leaves_industry(d));
    if let Some((d, true)) = urban
        && !emergency_food
        && invest(base, budget, d, None, true)
    {
        return;
    }
    if let Some((d, anchor)) = project
        && (emergency_food || leaves_industry(d))
        && invest(base, budget, d, anchor, false)
    {
        return;
    }
    if let Some((d, _)) = urban {
        invest(base, budget, d, None, true);
    }
}
