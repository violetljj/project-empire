#[path = "naval_coast.rs"]
mod coast;
use super::battlefield::{distance_sq, square};
use super::resource_priorities::ceil_quotient;
use super::scout_memory::position;
use super::{
    BasePlanner, BuildRequest, KnownHarvestJobs, OrderBudget, ScoutMemory, TacticalFrame, has_tag,
};
use crate::engine::VisibleEntityView as Unit;
use crate::nav::WATER;
use empire_contracts::generated::{
    EntityDef, EntityDefFootprintPlacementRule, EntityKind, ResourceType, Vec2i,
};
use std::collections::BTreeSet;

#[path = "fishing_fleet.rs"]
mod fishing;
use fishing::{FishingFleet, FishingWaters};
#[path = "naval_landing.rs"]
mod landing;
#[path = "naval_patrol.rs"]
mod patrol;
#[path = "naval_production.rs"]
mod production;

pub(super) type PortResearch<'a> = dyn FnMut(&mut OrderBudget<'_>, &Unit, bool) -> bool + 'a;

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub(super) struct HarborSurvey {
    fishing: FishingFleet,
    shipyards: production::Shipyards,
    patrol: patrol::Patrol,
    landings: landing::Landings,
    evidence: BTreeSet<u32>,
    ports_found: usize,
    probes: usize,
    probe_after: u32,
    coast: Option<ScoutPosition>,
    coast_after: u32,
}

struct DockSite<'a> {
    port: &'a EntityDef,
    ports: usize,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct ScoutPosition {
    id: u32,
    here: Vec2i,
    since: u32,
}

impl HarborSurvey {
    pub fn launch_pioneer<'a>(
        &mut self,
        frame: &'a TacticalFrame<'a>,
        budget: &mut OrderBudget<'_>,
        base: &mut BasePlanner,
        memory: &'a ScoutMemory,
        yard: &HarborOptions<'_>,
        mut research: impl FnMut(&mut OrderBudget<'_>, &Unit, bool) -> bool,
    ) {
        let docks: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| frame.definition(e).is_some_and(is_port))
            .collect();
        let fleet: Vec<_> = frame
            .own
            .items()
            .iter()
            .copied()
            .filter(|e| {
                frame
                    .definition(e)
                    .is_some_and(|d| d.kind == EntityKind::Unit && has_tag(d, "ship"))
            })
            .collect();
        let fishermen = fleet
            .iter()
            .filter(|u| frame.definition(u).is_some_and(|d| d.gatherer.is_some()))
            .count();
        let fish: Vec<_> = frame
            .resources
            .fish()
            .filter(|u| {
                u.resource_remaining.unwrap_or(0) > 0
                    && frame.definition(u).is_some_and(|d| {
                        has_tag(d, "fish")
                            && d.resource_node
                                .as_ref()
                                .is_some_and(|r| r.resource_type == ResourceType::Food)
                    })
            })
            .collect();
        let hostile: Vec<_> = memory
            .contacts()
            .filter(|s| {
                !s.vacated
                    && frame.enemy_definition(&s.entity).is_some_and(|d| {
                        is_port(d)
                            || d.footprint.placement_rule
                                == Some(EntityDefFootprintPlacementRule::ShoreLand)
                            || has_tag(d, "ship")
                    })
            })
            .map(|s| &s.entity)
            .collect();
        let enemy_port = hostile.iter().any(|u| {
            frame
                .enemy_definition(u)
                .is_some_and(|d| d.kind == EntityKind::Building)
        });
        let local: Vec<_> = frame.home.map_or_else(Vec::new, |home| {
            fish.iter()
                .copied()
                .filter(|u| distance_sq(u, home) <= square(12_000))
                .collect()
        });
        let home_fishery = local.len() >= 2
            && local
                .iter()
                .any(|u| frame.definition(u).is_some_and(open_water));
        let enemies: Vec<_> = memory
            .contacts()
            .filter(|s| {
                !super::treaty_active(frame.view)
                    && !s.vacated
                    && frame.view.tick - s.last_seen_tick <= 1000
                    && frame
                        .enemy_definition(&s.entity)
                        .is_some_and(fishing::fighting_ship)
            })
            .map(|s| &s.entity)
            .collect();
        let reserve = if enemy_port || !enemies.is_empty() {
            0
        } else {
            defense_timber(frame, yard, yard.screen_timber)
        };
        let operating_docks: Vec<_> = docks.iter().copied().filter(|u| u.is_complete).collect();
        if docks.is_empty() && fleet.is_empty() && fish.is_empty() && hostile.is_empty() {
            return;
        }
        let maritime = !fleet.is_empty() || !hostile.is_empty();
        if maritime {
            for &host in frame.own.items() {
                if host.is_complete
                    && frame
                        .definition(host)
                        .is_some_and(|d| super::naval_building(d) && !is_port(d))
                {
                    research(budget, host, true);
                }
            }
        }
        let navy: Vec<_> = fleet
            .iter()
            .copied()
            .filter(|u| frame.definition(u).is_some_and(fishing::fighting_ship))
            .collect();
        let mut waters = FishingWaters {
            docks: &operating_docks,
            ships: &fleet,
            schools: &fish,
            enemies: &enemies,
            navy: &navy,
            enemy_port,
            maritime,
            need_ferry: false,
            unique_units: yard.unique_units,
            reserve,
            home_fishery,
            disabled: yard.disabled,
        };
        if !super::treaty_active(frame.view) && !yard.crisis {
            waters.need_ferry = self.landings.run(frame, budget, memory, &waters);
            if waters.need_ferry {
                waters.reserve = 0;
            }
        }
        let reserve = waters.reserve;
        self.shipyards.settle(frame, &waters);
        self.fishing.run(frame, budget, &waters);
        if !docks.is_empty() {
            self.shipyards
                .produce(frame, budget, &waters, fishermen, &mut research);
            let fort = yard.buildings.iter().copied().find(|d| {
                d.footprint.placement_rule == Some(EntityDefFootprintPlacementRule::ShoreLand)
                    && d.combat.as_ref().is_some_and(|c| !c.weapons.is_empty())
            });
            if let (Some(&leading), Some(fort)) = (operating_docks.first(), fort)
                && !frame.own.items().iter().any(|u| u.def_id == fort.id)
                && (enemies.len() >= 2 || fishermen >= 3 && navy.len() >= 2 && !hostile.is_empty())
            {
                base.build(
                    frame,
                    budget,
                    BuildRequest {
                        definition: fort,
                        buildable: yard.buildings,
                        anchor: Some(leading),
                        inner_city: false,
                        field_builders: None,
                        jobs: Some(yard.jobs),
                        scouted_shore: None,
                    },
                );
            }
        }
        let port = yard.buildings.iter().copied().find(|d| is_port(d));
        if let Some(port) = port {
            let price = port.cost.as_ref().map_or(0, |c| c.wood);
            let first =
                docks.is_empty() && (home_fishery || budget.funds().wood >= reserve + price);
            let second = !yard.crisis
                && docks.len() == 1
                && fishermen >= 3
                && (fish.len() >= 2 || enemies.len() >= 3)
                && budget.funds().wood >= price + 100 + reserve;
            if first || second {
                self.try_dock(
                    frame,
                    budget,
                    base,
                    yard,
                    DockSite {
                        port,
                        ports: docks.len(),
                    },
                    fish.iter().chain(&fleet).chain(&hostile).copied(),
                );
            }
        }
        if !super::treaty_active(frame.view) {
            self.patrol.run(frame, budget, memory, &waters);
        }
    }

    fn try_dock<'a>(
        &mut self,
        frame: &TacticalFrame<'a>,
        budget: &mut OrderBudget<'_>,
        base: &mut BasePlanner,
        yard: &HarborOptions<'_>,
        site: DockSite<'_>,
        observations: impl Iterator<Item = &'a Unit>,
    ) {
        let DockSite { port, ports } = site;
        let Some(home) = frame.home.filter(|_| !frame.workers.is_empty()) else {
            return;
        };
        let price = port.cost.as_ref().map_or(0, |cost| cost.wood);
        let deep = |unit: &Unit| {
            frame
                .definition(unit)
                .is_some_and(|def| has_tag(def, "ship") || is_port(def) || open_water(def))
        };
        let mut viable: Vec<_> = observations
            .filter(|u| {
                let reach = if deep(u) { 15_000 } else { 6500 };
                frame.workers.iter().any(|worker| {
                    distance_sq(worker, u) <= square(reach)
                        && frame.safe_leg(&position(worker), &position(u))
                })
            })
            .collect();
        viable.sort_by_key(|u| (distance_sq(home, u), u.id));
        let Some(&nearest) = viable.first() else {
            return;
        };
        let strong: Vec<_> = viable.iter().copied().filter(|u| deep(u)).collect();
        if ports != self.ports_found || strong.iter().any(|u| !self.evidence.contains(&u.id)) {
            self.probes = 0;
            self.probe_after = 0;
        }
        self.ports_found = ports;
        self.evidence.extend(strong.iter().map(|u| u.id));
        if frame.view.tick < self.probe_after
            || strong.is_empty() && budget.funds().wood < price + 50
        {
            return;
        }
        let anchor = viable
            .into_iter()
            .find(|u| !deep(u) && frame.definition(u).is_some_and(|d| has_tag(d, "fish")))
            .unwrap_or(nearest);
        if base.build(
            frame,
            budget,
            BuildRequest {
                definition: port,
                buildable: yard.buildings,
                anchor: Some(anchor),
                inner_city: false,
                field_builders: None,
                jobs: Some(yard.jobs),
                scouted_shore: None,
            },
        ) {
            self.probes += 1;
            let exhausted = self.probes >= if strong.is_empty() { 4 } else { 7 };
            let delay = if exhausted {
                self.probes = 0;
                if strong.is_empty() { 3600 } else { 1200 }
            } else {
                20.max(frame.rules.cadence) as u32
            };
            self.probe_after = frame.view.tick + delay;
        }
    }
}

pub(super) struct HarborOptions<'a> {
    pub buildings: &'a [&'a EntityDef],
    pub jobs: &'a dyn KnownHarvestJobs,
    pub crisis: bool,
    pub screen_timber: Option<i32>,
    pub unique_units: Option<&'a BTreeSet<String>>,
    pub disabled: &'a BTreeSet<&'a str>,
}

fn is_port(def: &EntityDef) -> bool {
    def.kind == EntityKind::Building
        && def.production.is_some()
        && (has_tag(def, "dock")
            || def.footprint.placement_rule == Some(EntityDefFootprintPlacementRule::Coastal))
}

fn open_water(def: &EntityDef) -> bool {
    has_tag(def, "fish") && def.footprint.passability_mask & WATER != 0
}

fn defense_timber(
    frame: &TacticalFrame<'_>,
    options: &HarborOptions<'_>,
    screen: Option<i32>,
) -> i32 {
    let Some(home) = frame
        .home
        .filter(|_| frame.rules.micro_depth >= 2 && !super::treaty::treaty_active(frame.view))
    else {
        return 0;
    };
    if !frame.resources.reports().any(|u| {
        u.resource_remaining.unwrap_or(0) > 0
            && distance_sq(u, home) <= square(14_000)
            && frame.definition(u).is_some_and(|d| {
                !has_tag(d, "fish")
                    && d.resource_node
                        .as_ref()
                        .is_some_and(|res| res.resource_type == ResourceType::Food)
            })
    }) || frame.army.len() >= 6.max(ceil_quotient(frame.workers.len() as i64, 3) as usize)
    {
        return 0;
    }
    let yards: Vec<_> = options
        .buildings
        .iter()
        .copied()
        .filter(|d| {
            !is_port(d)
                && d.cost.is_some()
                && d.production.as_ref().is_some_and(|p| {
                    !p.can_advance_age
                        && p.trainable_ids.iter().any(|id| {
                            !options.disabled.contains(id.as_str())
                                && frame.view.resolved_defs.get(id).is_some_and(|u| {
                                    !has_tag(u, "ship")
                                        && u.combat.is_some()
                                        && u.gatherer.is_none()
                                })
                        })
                })
        })
        .collect();
    let Some(wood) = yards
        .iter()
        .filter_map(|d| d.cost.as_ref().map(|cost| cost.wood))
        .min()
    else {
        return 0;
    };
    let established = frame
        .own
        .items()
        .iter()
        .filter(|u| yards.iter().any(|d| u.def_id == d.id))
        .count() as i32;
    let goal = if frame.workers.len() >= 10 { 2 } else { 1 };
    let house = options
        .buildings
        .iter()
        .find(|d| has_tag(d, "house"))
        .and_then(|d| d.cost.as_ref())
        .map_or(0, |c| c.wood);
    (goal - established).max(0) * screen.unwrap_or(wood) + 2 * house
}
