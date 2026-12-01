use super::super::opening_infrastructure::{drops_off, housing_reserve, infrastructure, is_farm};
use super::super::opening_plan::{OpeningCatalog, OpeningPlan};
use super::super::resource_priorities::resource_parts;
use super::super::{
    BasePlanner, BuildRequest, EconomyManager, HarvestSource, OrderBudget, TacticalFrame, has_tag,
};
use empire_contracts::generated::ResourceType;

pub(super) fn develop<'a>(
    frame: &'a TacticalFrame<'a>,
    budget: &mut OrderBudget<'_>,
    base: &mut BasePlanner,
    economy: &EconomyManager,
    sources: &[HarvestSource<'a>],
    config: &OpeningCatalog<'a>,
    plan: &OpeningPlan<'a>,
) {
    let house = economy.housing(frame, &config.buildings);
    let infrastructure = infrastructure(
        frame,
        budget,
        sources,
        economy.jobs(),
        &config.buildings,
        &plan.demand.weights,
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
        .map(|site| (site.definition, Some(site.anchor)));
    let reserves = housing_reserve(frame, &config.buildings);
    let industry = plan
        .yard
        .or(plan.first_producer)
        .and_then(|d| d.cost.as_ref());
    let payable_project = project.filter(|(d, _)| {
        emergency_food
            || industry.is_none_or(|price| {
                let cost = d.cost.as_ref().map_or([0; 4], resource_parts);
                cost.into_iter()
                    .zip(resource_parts(price))
                    .zip(resource_parts(budget.funds()))
                    .all(|((cost, industrial), stock)| cost == 0 || stock - cost >= industrial)
            })
    });
    let choices = [
        house.map(|d| (d, None)),
        project.filter(|_| priority_camp),
        plan.civic.map(|d| (d, None)),
        project.filter(|_| opening_camp && !priority_camp),
        plan.age_site.map(|d| (d, None)),
        plan.yard.map(|d| (d, None)),
        payable_project.filter(|_| !opening_camp && !priority_camp),
    ];
    for (definition, anchor) in choices.into_iter().flatten() {
        if plan.threat.is_none()
            && let Some(reserve) =
                reserves.filter(|house| definition.population_provided < house.population_provided)
            && let (Some(cost), Some(upcoming)) = (definition.cost.as_ref(), reserve.cost.as_ref())
            && resource_parts(cost)
                .into_iter()
                .zip(resource_parts(upcoming))
                .zip(resource_parts(budget.funds()))
                .any(|((cost, upcoming), stock)| stock < cost + upcoming)
        {
            continue;
        }
        if base.build(
            frame,
            budget,
            BuildRequest {
                definition,
                buildable: &config.buildings,
                anchor,
                inner_city: false,
                field_builders: None,
                jobs: Some(economy.jobs()),
                scouted_shore: None,
            },
        ) {
            break;
        }
    }
}
