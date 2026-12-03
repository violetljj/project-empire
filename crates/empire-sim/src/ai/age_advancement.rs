use super::battlefield::{distance_sq, movement_speed, square};
use super::resource_priorities::ceil_quotient;
use super::scout_memory::position;
use super::{OrderBudget, TacticalFrame};
use crate::engine::{PlayerView, VisibleEntityView as Unit};
use crate::math::{MILLI_TILE, dist_milli};
use empire_contracts::generated::{
    AgeDef, AgeId, EntityActionState, EntityDef, EntityKind, SimCommand, Vec2i,
};
use std::collections::BTreeSet;

pub struct LandmarkSite {
    pub landmark_tile: Vec2i,
    pub builder_ids: Vec<u32>,
}

pub struct AdvanceRequest<'a> {
    pub age: &'a AgeDef,
    pub branch_id: Option<&'a str>,
    pub town_center: &'a Unit,
    pub queue_available: bool,
    pub disabled: &'a BTreeSet<&'a str>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AdvanceMode {
    Landmark,
    Queue,
}

#[derive(Default, Clone, serde::Deserialize, serde::Serialize)]
pub struct AgeAdvancement {
    placement: Option<OrderedLandmark>,
    use_queue_for: Option<AgeId>,
}

#[derive(Clone, serde::Deserialize, serde::Serialize)]
struct OrderedLandmark {
    age: AgeId,
    definition: String,
    tick: u32,
}

impl AgeAdvancement {
    pub fn observe(&mut self, view: &PlayerView) {
        let Some(order) = self.placement.as_ref().filter(|o| view.tick > o.tick) else {
            return;
        };
        if order.age == view.age {
            self.placement = None;
        } else if !view
            .own_entities
            .iter()
            .any(|e| e.def_id == order.definition)
        {
            self.use_queue_for = Some(order.age);
            self.placement = None;
        }
    }

    pub fn pending(&self, view: &PlayerView, age: Option<&AgeDef>) -> bool {
        age.is_some_and(|age| {
            self.placement.as_ref().is_some_and(|o| o.age == age.id)
                || view.own_entities.iter().any(|unit| {
                    !unit.is_complete
                        && age.branches.iter().any(|branch| {
                            branch.landmark_building_id.as_deref() == Some(unit.def_id.as_str())
                        })
                })
        })
    }

    pub fn start(
        &mut self,
        frame: &TacticalFrame<'_>,
        budget: &mut OrderBudget<'_>,
        request: AdvanceRequest<'_>,
        mut place: impl FnMut(&EntityDef, &OrderBudget<'_>) -> Option<LandmarkSite>,
    ) -> Option<AdvanceMode> {
        let center = request.town_center;
        let age = request.age;
        if !budget.can_afford(&age.advance_cost) || !budget.available(center.id) {
            return None;
        }
        let command = |site: Option<LandmarkSite>| {
            let (landmark_tile, builder_ids) = site.map_or((None, None), |s| {
                (Some(s.landmark_tile), Some(s.builder_ids))
            });
            SimCommand::AdvanceAge {
                player_id: frame.view.player_id,
                queued: None,
                building_id: center.id,
                target_age: age.id,
                branch_id: request.branch_id.map(str::to_owned),
                landmark_tile,
                builder_ids,
            }
        };
        let landmark = age
            .branches
            .iter()
            .find(|branch| Some(branch.id.as_str()) == request.branch_id)
            .and_then(|branch| branch.landmark_building_id.as_deref())
            .filter(|id| !id.is_empty() && !request.disabled.contains(id));
        let depth = frame.rules.micro_depth;
        let can_build = depth >= 2
            || depth > 0
                && frame
                    .workers
                    .iter()
                    .filter(|w| {
                        distance_sq(w, center) <= square(6500)
                            && budget.available(w.id)
                            && frame.safe_leg(&position(w), &position(center))
                    })
                    .take(2)
                    .count()
                    == 2;
        if can_build
            && self.use_queue_for != Some(age.id)
            && let Some(id) = landmark
            && let Some(def) = frame.view.resolved_defs.get(id)
        {
            let ready = frame
                .own
                .items()
                .iter()
                .filter(|e| {
                    e.is_complete
                        && frame.definition(e).is_some_and(|d| {
                            d.kind == EntityKind::Building && d.age == frame.view.age
                        })
                })
                .count();
            if ready as i64 >= i64::from(age.required_previous_age_buildings)
                && let Some(site) = place(def, budget).filter(|site| {
                    !site.builder_ids.is_empty() && competitive_site(frame, budget, age, def, site)
                })
            {
                if !budget.issue(command(Some(site)), Some(&age.advance_cost)) {
                    return None;
                }
                self.placement = Some(OrderedLandmark {
                    age: age.id,
                    definition: id.to_owned(),
                    tick: frame.view.tick,
                });
                return Some(AdvanceMode::Landmark);
            }
        }
        (request.queue_available && budget.issue(command(None), Some(&age.advance_cost)))
            .then_some(AdvanceMode::Queue)
    }
}

fn competitive_site(
    frame: &TacticalFrame<'_>,
    budget: &OrderBudget<'_>,
    age: &AgeDef,
    def: &EntityDef,
    site: &LandmarkSite,
) -> bool {
    let x = site.landmark_tile.x * MILLI_TILE;
    let y = site.landmark_tile.y * MILLI_TILE;
    let right = x + def.footprint.tiles_x.unwrap_or(1) * MILLI_TILE;
    let bottom = y + def.footprint.tiles_y.unwrap_or(1) * MILLI_TILE;
    let travel = |unit: &Unit| {
        dist_milli(
            unit.x,
            unit.y,
            unit.x.clamp(x, right),
            unit.y.clamp(y, bottom),
        )
    };
    if frame.enemies.items().iter().any(|e| {
        frame.enemy_definition(e).is_some_and(|d| {
            d.gatherer.is_none()
                && d.combat.as_ref().is_some_and(|combat| {
                    combat.weapons.iter().any(|weapon| {
                        travel(e) <= i64::from(weapon.max_range_milli) + 2 * i64::from(MILLI_TILE)
                    })
                })
        })
    }) {
        return false;
    }
    let crew: Vec<_> = frame
        .workers
        .iter()
        .copied()
        .filter(|u| site.builder_ids.contains(&u.id) && budget.available(u.id))
        .collect();
    if crew.len() < 2 || frame.workers.len() - crew.len() < 2 {
        return false;
    }
    let mut arrivals: Vec<_> = crew
        .iter()
        .filter_map(|u| {
            let worker = frame.definition(u)?;
            let ticks = ceil_quotient(travel(u), i64::from(movement_speed(worker).max(1)));
            let power = worker.gatherer.as_ref()?.build_power_per_tick;
            Some((ticks, i64::from(power)))
        })
        .collect();
    arrivals.sort_by_key(|(ticks, _)| *ticks);
    let mut work = i64::from(def.build_ticks);
    let (mut power, mut ticks) = (0, 0);
    for (arrival, additional) in arrivals {
        let built = (arrival - ticks) * power;
        if power > 0 && work <= built {
            break;
        }
        work -= built;
        ticks = arrival;
        power += additional;
    }
    if power == 0 {
        return false;
    }
    let finish = ticks + ceil_quotient(work, power);
    let working = crew
        .iter()
        .filter(|u| u.action != EntityActionState::Idle)
        .count() as i64;
    finish + ceil_quotient(finish * working, frame.workers.len() as i64)
        <= i64::from(age.advance_ticks)
}
