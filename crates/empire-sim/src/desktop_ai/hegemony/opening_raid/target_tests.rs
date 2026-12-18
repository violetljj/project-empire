use super::super::objective_tests::district_scene;
use super::*;
use crate::engine::PublicSeat;
use empire_contracts::generated::PlunderMechanicRewards;

#[test]
fn an_exposed_paying_target_beats_more_surveying_but_never_breaks_a_truce() {
    let mut view = district_scene().world().player_view(0).unwrap();
    view.other_players = vec![PublicSeat {
        player_id: 1,
        team: 1,
        civ_id: String::new(),
        age: AgeId::Dark,
        defeated: false,
        score: 0,
        war_weariness: 0,
        overlord_id: None,
        our_stance: DiplomaticStance::Enemy,
        their_stance: DiplomaticStance::Enemy,
        has_truce: false,
        power: 100,
    }];
    view.diplomacy.insert(1, DiplomaticStance::Enemy);
    let lead = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "militia")
        .unwrap()
        .clone();
    let mut target = lead.clone();
    target.id = 7000;
    target.owner_id = 1;
    target.x += 2400;
    target.hp = 1;
    view.visible_enemies = vec![target];
    let reward = |id: &str, trigger| PlunderMechanicRewards {
        trigger,
        target_def_ids: vec![id.into()],
        amount: 12,
        per_target_cooldown_ticks: 0,
    };
    let rule = PlunderMechanic {
        age_costs: vec![],
        rewards: vec![
            reward("militia", PlunderMechanicRewardsTrigger::KillUnit),
            reward("house", PlunderMechanicRewardsTrigger::DestroyBuilding),
            reward("farm", PlunderMechanicRewardsTrigger::RaidResource),
        ],
    };
    let choose = |view: &PlayerView, covered| {
        raid_target(view, &rule, &lead, false, |_| covered, None).map(|e| e.id)
    };
    assert_eq!(choose(&view, false), Some(7000));
    assert_eq!(choose(&view, true), None);
    view.visible_enemies[0].hp = lead.hp;
    assert_eq!(choose(&view, false), None);
    view.visible_enemies[0].def_id = "house".into();
    assert_eq!(choose(&view, false), Some(7000));
    let mut farm = view.visible_enemies[0].clone();
    farm.def_id = "farm".into();
    farm.id = 7001;
    view.visible_enemies.push(farm);
    assert_eq!(choose(&view, false), Some(7001));
    view.other_players[0].has_truce = true;
    assert_eq!(choose(&view, false), None);
}
