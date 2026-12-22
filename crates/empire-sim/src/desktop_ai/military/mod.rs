pub(super) mod guard_post;
mod intel;
mod personality;
pub(super) mod recruitment;
mod reinforcement;
#[cfg(test)]
mod reinforcement_tests;
mod strategy;
mod withdrawal;

use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{CombatStance, RegimentState, RegimentView, SimCommand, Vec2i};
use serde::{Deserialize, Serialize};

use crate::{engine::PlayerView, regiments::config::RegimentRules};

use super::difficulty::Profile;

use intel::{Battle, distance, point};
pub use personality::Personality;
use strategy::{Mission, choose, movement_target, stationed};

pub const DECISION_TICKS: u32 = 8;

pub(super) fn decision_beat(tick: u32, owner: i32) -> bool {
    decision_beat_at(tick, owner, DECISION_TICKS)
}

pub(super) fn decision_beat_at(tick: u32, owner: i32, period: u32) -> bool {
    (tick + (owner.max(0) as u32 % 2) * (period / 2)).is_multiple_of(period)
}

#[derive(Clone, Debug, Deserialize, Serialize)]
struct Assignment {
    mission: Mission,
    last_order: u32,
    #[serde(default)]
    regroup: Option<withdrawal::Regroup>,
}

/// Assignment history prevents interrupting a formation that is already executing its orders.
#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub struct Controller {
    personality: Personality,
    assignments: BTreeMap<i32, Assignment>,
    #[serde(default)]
    reinforcements: reinforcement::Reinforcements,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Retreat {
    pub regiment_id: i32,
    pub destination: Vec2i,
}

#[derive(Default, Debug, PartialEq)]
pub struct Decision {
    pub commands: Vec<SimCommand>,
    pub retreats: Vec<Retreat>,
    /// Roster IDs present at their assigned defense or capture point.
    pub stationed: Vec<i32>,
}

impl Controller {
    pub fn new(personality: Personality) -> Self {
        Self {
            personality,
            assignments: BTreeMap::new(),
            reinforcements: Default::default(),
        }
    }

    pub(super) fn with_home_supply(mut self, required: bool) -> Self {
        self.reinforcements.home_only = required;
        self
    }

    pub fn should_decide(&self, tick: u32, owner: i32) -> bool {
        decision_beat(tick, owner)
    }

    pub(super) fn reset_orders(&mut self) {
        self.assignments.clear();
        self.reinforcements.reset_orders();
    }

    pub fn decide(&mut self, view: &PlayerView, rules: &RegimentRules) -> Decision {
        self.decide_at(
            view,
            rules,
            Profile::for_level(empire_contracts::generated::AIDifficulty::Standard),
            &[],
        )
    }

    pub(super) fn decide_at(
        &mut self,
        view: &PlayerView,
        rules: &RegimentRules,
        profile: Profile,
        prior: &[SimCommand],
    ) -> Decision {
        let mut result = Decision::default();
        if view.defeated || view.match_ended {
            return result;
        }
        let battle = Battle::observe(view);
        self.assignments
            .retain(|id, _| battle.own_regiments.iter().any(|group| group.id == *id));
        let guards = guards(&battle, self.personality);
        let protect_home = profile.protect_home(view.tick);
        let mut claims = BTreeSet::new();
        // A training or slaughter order reserves animals before a refill
        // resolves. Re-evaluate on the next military beat, without booking
        // an attempt against the same mounts or beds twice.
        if !prior.iter().any(|order| {
            matches!(
                order,
                SimCommand::Train { .. } | SimCommand::SlaughterHerd { .. }
            )
        }) && let Some(order) =
            self.reinforcements
                .order(&battle, rules, profile.order_retry_ticks)
        {
            result.commands.push(order);
        }
        for group in &battle.own_regiments {
            let prior = self.assignments.get(&group.id);
            let mission = choose(
                &battle,
                group,
                rules,
                self.personality,
                prior,
                protect_home || guards.contains(&group.id),
                &claims,
            );
            let Some(mut mission) = mission else { continue };
            if !protect_home
                && matches!(mission, Mission::Guard(_))
                && let Some(cover) = guard_post::cover(&battle, group, &claims)
            {
                mission = cover;
            }
            if stationed(&battle, &mission, group) {
                result.stationed.push(group.id);
            }
            if let Mission::Capture(id, _) = &mission {
                claims.insert(id.clone());
            }
            if protect_home && battle.town.is_none()
                || !will_issue(&battle, group, &mission, prior, profile)
            {
                continue;
            }
            if let Mission::Retreat(target) = &mission
                && prior.is_none_or(|entry| !matches!(entry.mission, Mission::Retreat(_)))
            {
                result.retreats.push(Retreat {
                    regiment_id: group.id,
                    destination: target.clone(),
                });
            }
            issue(
                &mut result.commands,
                &battle,
                group,
                &mission,
                prior.is_none(),
            );
            let regroup = withdrawal::regroup(&battle, group, self.personality, &mission, prior);
            self.assignments.insert(
                group.id,
                Assignment {
                    mission,
                    last_order: view.tick,
                    regroup,
                },
            );
        }
        result
    }
}

fn guards(battle: &Battle, personality: Personality) -> BTreeSet<i32> {
    let Some(town) = battle.town else {
        return BTreeSet::new();
    };
    let at = point(town);
    let mut groups: Vec<_> = battle
        .own_regiments
        .iter()
        .map(|group| (distance(&at, &group.center), group.id))
        .collect();
    groups.sort_unstable();
    let number =
        (groups.len() * usize::from(personality.guard_fraction_permille.min(1000))).div_ceil(1000);
    groups.into_iter().take(number).map(|(_, id)| id).collect()
}

fn will_issue(
    battle: &Battle,
    group: &RegimentView,
    next: &Mission,
    old: Option<&Assignment>,
    profile: Profile,
) -> bool {
    let Some(old) = old else { return true };
    let elapsed = battle.view.tick - old.last_order;
    if let (Mission::Engage(a), Mission::Engage(b))
    | (Mission::Relief(_, Some(a)), Mission::Relief(_, Some(b))) = (next, &old.mission)
        && distance(a, b) <= profile.retarget_distance.pow(2)
        && elapsed < profile.order_retry_ticks
    {
        return false;
    }
    if next != &old.mission {
        return true;
    }
    // scouting_goal ages the original probe out after 15 seconds. Reissuing
    // the same target every six seconds would restart that clock forever.
    if matches!(next, Mission::Scout(_) | Mission::Relief(_, None)) {
        return false;
    }
    // A patrol may have taken the company after its guard order was
    // planned. Once released and idle away from home, allow the normal
    // retry interval below instead of assuming it is still on station.
    if matches!(next, Mission::Guard(_)) && stationed(battle, next, group) {
        return group.stance != CombatStance::Defensive && elapsed >= profile.order_retry_ticks;
    }
    if movement_target(battle, next, group)
        || matches!(
            group.state,
            RegimentState::Charging | RegimentState::Engaged | RegimentState::Moving
        )
    {
        return false;
    }
    elapsed >= profile.order_retry_ticks * 3 / 4
}

fn issue(
    commands: &mut Vec<SimCommand>,
    battle: &Battle,
    group: &RegimentView,
    mission: &Mission,
    first: bool,
) {
    let player_id = battle.view.player_id;
    let entity_ids: Vec<_> = group
        .members
        .iter()
        .filter_map(|&id| u32::try_from(id).ok())
        .collect();
    if entity_ids.is_empty() {
        return;
    }
    let stance = match mission {
        Mission::Retreat(_) => CombatStance::NoAttack,
        Mission::Guard(_) | Mission::Relief(_, _) => CombatStance::Defensive,
        Mission::Hold(_, _) => CombatStance::StandGround,
        _ => CombatStance::Aggressive,
    };
    if group.stance != stance {
        commands.push(SimCommand::SetStance {
            player_id,
            queued: None,
            entity_ids: entity_ids.clone(),
            stance,
        });
    }
    if first && group.id < 0 {
        commands.push(SimCommand::SetFormation {
            player_id,
            queued: None,
            entity_ids: entity_ids.clone(),
            formation: group.formation,
        });
    }
    let post = match mission {
        Mission::Relief(_, None) => {
            // Halt only a failed march through the friendly line. A soldier
            // already defending an inner point should not drop that target.
            if group.stance == CombatStance::NoAttack && group.state == RegimentState::Moving {
                commands.push(SimCommand::Stop {
                    player_id,
                    queued: None,
                    entity_ids,
                });
            }
            return;
        }
        Mission::Guard(_) if stationed(battle, mission, group) => {
            if matches!(group.state, RegimentState::Moving | RegimentState::Charging) {
                commands.push(SimCommand::Stop {
                    player_id,
                    queued: None,
                    entity_ids,
                });
            }
            return;
        }
        Mission::Guard(_) => {
            let Some(target) = battle
                .town
                .and_then(|town| guard_post::approach(battle.view, town, &group.center))
            else {
                return;
            };
            target
        }
        Mission::Hold(_, target) if group.center == *target => return,
        Mission::Retreat(target) | Mission::Hold(_, target) => target.clone(),
        Mission::Clear(target) => {
            commands.push(SimCommand::AttackTarget {
                player_id,
                queued: None,
                entity_ids,
                target_entity_id: *target,
            });
            return;
        }
        Mission::Engage(target)
        | Mission::Relief(_, Some(target))
        | Mission::Capture(_, target)
        | Mission::Scout(target) => {
            commands.push(SimCommand::AttackMove {
                player_id,
                queued: None,
                entity_ids,
                target: target.clone(),
                formation: Some(group.formation),
                line_end: None,
                facing_milli_deg: None,
            });
            return;
        }
    };
    commands.push(SimCommand::Move {
        player_id,
        queued: None,
        entity_ids,
        target: post,
        formation: Some(group.formation),
        line_end: None,
        facing_milli_deg: None,
    });
}

pub struct SeatJob<'a> {
    pub controller: &'a mut Controller,
    pub view: &'a PlayerView,
}

/// Workers only receive disclosed seat inputs. Results are always returned in seat order.
pub fn for_seats<T: Send>(
    jobs: Vec<SeatJob<'_>>,
    run: impl Fn(&mut Controller, &PlayerView) -> T + Sync,
) -> Vec<(i32, T)> {
    let mut results = std::thread::scope(|scope| {
        let run = &run;
        let jobs: Vec<_> = jobs
            .into_iter()
            .map(|job| {
                (
                    job.view.player_id,
                    scope.spawn(move || run(job.controller, job.view)),
                )
            })
            .collect();
        jobs.into_iter()
            .map(|(id, job)| (id, job.join().expect("military seat worker panicked")))
            .collect::<Vec<_>>()
    });
    results.sort_by_key(|(id, _)| *id);
    results
}

#[cfg(test)]
mod retreat_tests {
    use super::*;
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
    };
    use empire_contracts::generated::{RevealMode, RulesetId, TerrainType};
    use serde_json::{Value, json};
    use std::sync::Arc;

    #[test]
    fn task_282_regression_regiment_resumes_defense_at_town_perimeter() {
        let mut fixture: Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.reveal_mode = Some(RevealMode::Visible);
        config.map.terrain.fill(TerrainType::Grass);
        config.map.elevation.fill(0);
        config.map.placements = serde_json::from_value(json!([
            {"defId":"town_center","ownerId":0,"tileX":8,"tileY":8},
            {"defId":"spearman","ownerId":0,"tileX":12,"tileY":9},
            {"defId":"spearman","ownerId":0,"tileX":12,"tileY":10}
        ]))
        .unwrap();
        let registry = Arc::new(
            ContentRegistry::from_json(include_bytes!(
                "../../../../empire-client/src/host/registry.generated.json"
            ))
            .unwrap(),
        );
        let mut engine = Engine::new(registry, config).unwrap();
        for actor in engine.world_mut().entities.iter_mut() {
            if actor.def_id == "spearman" {
                actor.stance = CombatStance::NoAttack;
            }
        }
        let view = engine.player_view(0).unwrap();
        let battle = Battle::observe(&view);
        let [group] = battle.own_regiments.as_slice() else {
            panic!("expected the two retreating spearman to form one group");
        };
        let town = battle.town.unwrap();
        assert_eq!(group.stance, CombatStance::NoAttack);
        assert_eq!(group.center.x - town.x, 2500);
        let mut controller = Controller::new(Personality {
            guard_fraction_permille: 1000,
            ..Personality::default()
        });
        controller.assignments.insert(
            group.id,
            Assignment {
                mission: Mission::Retreat(point(town)),
                last_order: 0,
                regroup: None,
            },
        );

        let rules = &engine.world().regiments.as_ref().unwrap().rules;
        let commands = controller.decide(&view, rules).commands;
        assert!(
            commands.iter().any(|order| matches!(
                order,
                SimCommand::SetStance {
                    stance: CombatStance::Defensive,
                    ..
                }
            )),
            "{commands:?}"
        );
        assert!(
            commands
                .iter()
                .all(|order| matches!(order, SimCommand::SetStance { .. })),
            "{commands:?}"
        );

        // The perimeter is a valid post. No repeat order until a patrol
        // has actually carried this regiment away from home.
        let mut released = view.clone();
        released.tick = 240;
        released.regiments[0].stance = CombatStance::Defensive;
        assert!(controller.decide(&released, rules).commands.is_empty());
        released.regiments[0].center.x += 7_000;
        let returning = controller.decide(&released, rules).commands;
        let [SimCommand::Move { target, .. }] = returning.as_slice() else {
            panic!("expected a return to the town perimeter: {returning:?}");
        };
        assert!(distance(&point(town), target) <= guard_post::STATION_RADIUS.pow(2));
        assert!((town.x - target.x).abs() > 2000 || (town.y - target.y).abs() > 2000);
        released.tick += 240;
        released.regiments[0].center = target.clone();
        assert!(controller.decide(&released, rules).commands.is_empty());
    }
}
