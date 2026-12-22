//! A tactical retreat can start before the first casualty. In that case the
//! regiment looks like an ordinary marching company on subsequent beats.
use super::{
    Assignment, BTreeSet, Battle, CombatStance, Controller, Mission, Personality, PlayerView,
    RegimentRules, RegimentView, distance, strategy,
};
use empire_contracts::generated::{EntityActionState, RegimentState, SIM_TPS, SimCommand};
use serde::{Deserialize, Serialize};

const PEEL_OFF: u32 = 2 * SIM_TPS;
const REGROUP: u32 = 8 * SIM_TPS;

#[derive(Clone, Copy, Debug, Deserialize, Serialize)]
pub(super) struct Regroup {
    foe: i32,
    pub(super) until: u32,
}

/// Keep the original opponent and a hard deadline across arrival at a
/// friendly post. Neither Hold nor a retry on the same escape extends it.
pub(super) fn regroup(
    battle: &Battle,
    group: &RegimentView,
    personality: Personality,
    mission: &Mission,
    prior: Option<&Assignment>,
) -> Option<Regroup> {
    let ongoing = prior
        .and_then(|a| a.regroup)
        .filter(|r| battle.view.tick < r.until);
    match mission {
        Mission::Retreat(_) if prior.is_none_or(|a| !matches!(a.mission, Mission::Retreat(_))) => {
            ongoing.or_else(|| {
                strategy::immediate_enemy(battle, group, personality).map(|enemy| Regroup {
                    foe: enemy.id,
                    until: battle.view.tick.saturating_add(REGROUP),
                })
            })
        }
        Mission::Retreat(_) | Mission::Hold(_, _) | Mission::Guard(_) => ongoing,
        _ => None,
    }
}

impl Regroup {
    pub(super) fn threatened(
        self,
        view: &PlayerView,
        rules: &RegimentRules,
        group: &RegimentView,
        personality: Personality,
    ) -> bool {
        if view.tick >= self.until
            || !view
                .visible_enemies
                .iter()
                .any(|actor| actor.regiment_id == Some(self.foe))
        {
            return false;
        }
        // The extra two tiles avoid alternating at the contact boundary.
        // A fleeing foe, a broken formation or a changed matchup releases us.
        let range = 9000 + 5 * i64::from(personality.aggression_permille.min(1000));
        view.regiments
            .iter()
            .find(|foe| foe.id == self.foe)
            .is_some_and(|foe| {
                distance(&group.center, &foe.center) <= range.pow(2)
                    && strategy::outmatched(rules, group, foe, personality)
            })
    }
}

impl Controller {
    /// The deputy has already written its proposal to the assignment ledger.
    /// A scout with a standing pass-through order need not run from every
    /// stronger regiment it sees. Cancel only this tick's unissued Move and
    /// forget the proposal too, so a real emergency can get a new order.
    pub(in crate::desktop_ai) fn defer_scout_recall(
        &mut self,
        view: &PlayerView,
        scout: u32,
        orders: &mut Vec<SimCommand>,
    ) {
        let Ok(i) = view
            .own_entities
            .binary_search_by_key(&scout, |actor| actor.id)
        else {
            return;
        };
        let rider = &view.own_entities[i];
        let Some(key) = rider.regiment_id else { return };
        let Some(Assignment {
            mission: Mission::Retreat(destination),
            last_order,
            ..
        }) = self.assignments.get(&key)
        else {
            return;
        };
        if *last_order != view.tick
            || rider.stance != CombatStance::NoAttack
            || rider.hp <= rider.max_hp / 2
            || !view.regiments.iter().any(|g| {
                g.id == key
                    && g.members == [scout as i32]
                    && !matches!(
                        g.state,
                        RegimentState::Routing
                            | RegimentState::Withdrawing
                            | RegimentState::Wavering
                            | RegimentState::ChargeBlocked
                    )
            })
        {
            return;
        }
        if let Some(index) = orders.iter().rposition(|order| matches!(order,
            SimCommand::Move { entity_ids, target, .. } if entity_ids.as_slice() == [scout] && target == destination
        )) {
            orders.remove(index);
            self.assignments.remove(&key);
        }
    }

    /// Give a moving column a brief head start before a field planner can
    /// reclaim it. This is a claim, not a repeated command: the tactical
    /// controller may still change its mission if the escape is blocked.
    pub(in crate::desktop_ai) fn reserve_withdrawals(
        &self,
        view: &PlayerView,
        rules: &RegimentRules,
        reserved: &mut BTreeSet<u32>,
    ) {
        if !view.military_delegated {
            return;
        }
        for group in &view.regiments {
            let Some(assignment) = self.assignments.get(&group.id) else {
                continue;
            };
            if assignment
                .regroup
                .is_some_and(|r| r.threatened(view, rules, group, self.personality))
            {
                reserved.extend(group.members.iter().map(|&id| id as u32));
                continue;
            }
            let Assignment {
                mission: Mission::Retreat(at),
                last_order,
                ..
            } = assignment
            else {
                continue;
            };
            if group.stance != CombatStance::NoAttack
                || view.tick.saturating_sub(*last_order) >= PEEL_OFF
                || distance(&group.center, at) <= 1800_i64.pow(2)
            {
                continue;
            }
            // Check members, not just the group's state. A wavering company
            // can still be in motion. A unit stopped on a post is available.
            let moving = group.members.iter().any(|&id| {
                view.own_entities
                    .binary_search_by_key(&(id as u32), |e| e.id)
                    .is_ok_and(|i| {
                        let unit = &view.own_entities[i];
                        unit.hp > 0
                            && unit.garrisoned_in_id.is_none()
                            && (unit.action == EntityActionState::Moving
                                || *last_order == view.tick)
                    })
            });
            if moving {
                reserved.extend(group.members.iter().map(|&id| id as u32));
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
    };
    use empire_contracts::generated::{
        DiplomaticStance, RegimentState, RegionView, RevealMode, RulesetId, TerrainType, Vec2i,
    };
    use serde_json::{Value, json};
    use std::sync::Arc;

    fn riders(with_spears: bool) -> (PlayerView, Arc<RegimentRules>) {
        let mut fixture: Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.map.terrain.fill(TerrainType::Grass);
        config.map.placements = (0..4)
            .map(|i| {
                serde_json::from_value(json!({
                    "defId":"scout_cavalry","ownerId":0,"tileX":10,"tileY":10+i
                }))
                .unwrap()
            })
            .collect();
        if with_spears {
            let mut rival = config.players[0].clone();
            rival.player_id = 1;
            rival.team = 1;
            config.players.push(rival);
            config.reveal_mode = Some(RevealMode::Visible);
            for x in 9..13 {
                config.map.placements.push(
                    serde_json::from_value(json!({
                        "defId":"spearman","ownerId":1,"tileX":x,"tileY":6
                    }))
                    .unwrap(),
                );
            }
        }
        let registry = Arc::new(
            ContentRegistry::from_json(include_bytes!(
                "../../../../empire-client/src/host/registry.generated.json"
            ))
            .unwrap(),
        );
        let mut engine = Engine::new(registry, config).unwrap();
        if with_spears {
            engine
                .world_mut()
                .players
                .get_mut(&0)
                .unwrap()
                .diplomacy
                .insert(1, DiplomaticStance::Enemy);
            engine.world_mut().update_fog();
        }
        let mut view = engine.player_view(0).unwrap();
        view.military_delegated = true;
        (
            view,
            engine.world().regiments.as_ref().unwrap().rules.clone(),
        )
    }

    #[test]
    fn four_riders_can_break_contact_without_locking_a_scout_or_freezing_the_army() {
        let (mut view, rules) = riders(false);
        let group = &mut view.regiments[0];
        let ids: BTreeSet<_> = group.members.iter().map(|&id| id as u32).collect();
        assert_eq!(ids.len(), 4);
        group.stance = CombatStance::NoAttack;
        group.state = RegimentState::Moving;
        let key = group.id;
        let at = Vec2i { x: 2500, y: 2500 };
        let mut controller = Controller::default();
        controller.assignments.insert(
            key,
            Assignment {
                mission: Mission::Retreat(at.clone()),
                last_order: 80,
                regroup: None,
            },
        );
        let claim = |view: &PlayerView, ai: &Controller| {
            let mut result = BTreeSet::new();
            ai.reserve_withdrawals(view, &rules, &mut result);
            result
        };
        view.tick = 96;
        assert!(claim(&view, &controller).is_empty());
        for actor in &mut view.own_entities {
            if ids.contains(&actor.id) {
                actor.stance = CombatStance::NoAttack;
                actor.action = EntityActionState::Moving;
            }
        }
        // No fresh stance order on either beat. Keep the entire company.
        assert_eq!(claim(&view, &controller), ids);
        view.regiments[0].state = RegimentState::Wavering;
        view.tick = 112;
        assert_eq!(claim(&view, &controller), ids);
        view.tick = 80 + PEEL_OFF;
        assert!(claim(&view, &controller).is_empty());
        view.tick = 104;
        view.military_delegated = false;
        assert!(claim(&view, &controller).is_empty());
        view.military_delegated = true;
        let mut arrived = view.clone();
        arrived.regiments[0].center = at.clone();
        assert!(claim(&arrived, &controller).is_empty());
        controller.assignments.get_mut(&key).unwrap().mission = Mission::Scout(at);
        assert!(claim(&view, &controller).is_empty());
    }

    #[test]
    fn a_reformed_company_at_a_safe_flag_can_fight_again_without_visiting_its_exact_center() {
        let (mut view, rules) = riders(false);
        let flag = |id: &str, x, y, owner| RegionView {
            id: id.into(),
            name: id.into(),
            capture_tile: Vec2i { x, y },
            owner_player_id: owner,
            controller_player_id: owner,
            values: Vec::new(),
            occupied_value_permille: None,
            capture: None,
        };
        view.regions = Some(vec![
            flag("home", 17, 15, Some(0)),
            flag("front", 4, 3, None),
        ]);
        let group = &mut view.regiments[0];
        group.center = Vec2i { x: 19008, y: 16775 };
        group.stance = CombatStance::NoAttack;
        group.state = RegimentState::Moving;
        let key = group.id;
        let mut ai = Controller::new(Personality {
            guard_fraction_permille: 0,
            ..Personality::default()
        });
        ai.assignments.insert(
            key,
            Assignment {
                mission: Mission::Retreat(Vec2i { x: 17500, y: 15500 }),
                last_order: 7744,
                regroup: Some(Regroup {
                    foe: 4890,
                    until: 7744 + REGROUP,
                }),
            },
        );
        view.tick = 7744 + REGROUP - 1;
        assert!(ai.decide(&view, &rules).commands.is_empty());
        view.tick += 1;
        let mut far = view.clone();
        far.regiments[0].center.x += 6000;
        assert!(ai.clone().decide(&far, &rules).commands.is_empty());
        let commands = ai.decide(&view, &rules).commands;
        assert!(commands.iter().any(|c| matches!(
            c,
            SimCommand::SetStance {
                stance: CombatStance::Aggressive,
                ..
            }
        )));
        assert!(matches!(&ai.assignments[&key].mission, Mission::Capture(id, _) if id == "front"));
    }

    #[test]
    fn a_post_is_not_a_revolving_door_back_into_the_same_spears() {
        let (mut view, rules) = riders(true);
        view.tick = 80;
        view.regions = Some(vec![RegionView {
            id: "ford".into(),
            name: "ford".into(),
            capture_tile: Vec2i { x: 10, y: 15 },
            owner_player_id: Some(0),
            controller_player_id: Some(0),
            values: Vec::new(),
            occupied_value_permille: None,
            capture: None,
        }]);
        let mut ai = Controller::default();
        let retreats = ai.decide(&view, &rules).retreats;
        let [retreat] = retreats.as_slice() else {
            panic!("Expected a cavalry withdrawal: {retreats:?}");
        };
        let id = retreat.regiment_id;
        let riders = view.regiments.iter_mut().find(|g| g.id == id).unwrap();
        riders.center = retreat.destination.clone();
        riders.stance = CombatStance::NoAttack;
        let expected: BTreeSet<_> = riders.members.iter().map(|&m| m as u32).collect();
        // The retreat is over but the same spears are visible just beyond
        // immediate contact. A field formation must not scout between beats.
        let mut edge = view.clone();
        let mut field = ai.clone();
        let range = 7000 + 5 * i32::from(ai.personality.aggression_permille.min(1000));
        let rival = edge.regiments.iter_mut().find(|g| g.id != id).unwrap();
        rival.center.x = retreat.destination.x;
        rival.center.y = retreat.destination.y - range - 1000;
        edge.tick += 32;
        let battle = Battle::observe(&edge);
        assert!(
            strategy::immediate_enemy(&battle, &battle.own_regiments[0], ai.personality).is_none()
        );
        field.decide(&edge, &rules);
        assert!(matches!(
            field.assignments[&id].mission,
            Mission::Hold(_, _)
        ));
        let mut kept = BTreeSet::new();
        field.reserve_withdrawals(&edge, &rules, &mut kept);
        assert_eq!(kept, expected);
        edge.tick = 80 + REGROUP;
        field.decide(&edge, &rules);
        let mut expired = BTreeSet::new();
        field.reserve_withdrawals(&edge, &rules, &mut expired);
        assert!(expired.is_empty());

        view.tick += 64;
        ai.decide(&view, &rules);
        assert!(matches!(ai.assignments[&id].mission, Mission::Hold(_, _)));
        let claim = |v: &PlayerView| {
            let mut set = BTreeSet::new();
            ai.reserve_withdrawals(v, &rules, &mut set);
            set
        };
        assert_eq!(claim(&view), expected);
        let mut lost = view.clone();
        lost.visible_enemies.clear();
        assert!(claim(&lost).is_empty());
        let mut opportunity = view.clone();
        opportunity
            .regiments
            .iter_mut()
            .find(|g| g.id != id)
            .unwrap()
            .state = RegimentState::Routing;
        assert!(claim(&opportunity).is_empty());
        // Arrival and the transition to Hold must not renew the deadline.
        view.tick = 80 + REGROUP;
        assert!(claim(&view).is_empty());
    }
}
