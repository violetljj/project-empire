use super::super::super::objective_tests::district_scene;
use super::super::{BTreeSet, CombatStance, SimCommand, groups};
use super::*;

fn raid_at_home() -> PlayerView {
    let mut view = district_scene().world().player_view(0).unwrap();
    let mut guard = view
        .own_entities
        .iter()
        .find(|e| soldier(&view, e))
        .unwrap()
        .clone();
    guard.id = 3;
    guard.x = 6_500;
    guard.y = 4_500;
    guard.regiment_id = None;
    guard.stance = CombatStance::Aggressive;
    let mut town = guard.clone();
    town.id = 1;
    town.x = 3_500;
    town.def_id = "town_center".into();
    let mut field = guard.clone();
    field.id = 2;
    field.x = 21_500;
    let mut enemy = guard.clone();
    enemy.id = 10;
    enemy.x = 9_500;
    enemy.owner_id = 1;
    view.visible_enemies = vec![enemy];
    view.regiments.clear();
    view.own_entities = vec![town, field, guard];
    view
}

#[test]
fn a_local_defender_intercepts_the_raider_and_the_other_column_is_free_to_break_the_clock() {
    let view = raid_at_home();
    let groups = groups::collect(&view, false, &BTreeSet::new());
    let intent = Intent {
        intercept: true,
        rival: Some(1),
        route: Some(Route::Diplomacy),
        ..Intent::default()
    };
    let mut commander = Orders::default();
    let mut issued = BTreeMap::new();
    let mut result = Tactical::default();
    commander.post_guards(&view, &groups, vec![], intent, &mut result, &mut issued);
    assert_eq!(result.claimed, BTreeSet::from([3]));
    assert!(
        matches!(&result.commands[..], [SimCommand::AttackTarget { entity_ids, target_entity_id: 10, .. }] if entity_ids == &[3])
    );
}

#[test]
fn the_last_interceptor_can_defend_a_fresh_race_but_never_misses_the_final_push() {
    let mut view = raid_at_home();
    let pick = |v: &PlayerView, remaining, reserve| {
        let groups = groups::collect(v, false, &BTreeSet::from([reserve]));
        let mobile: Vec<_> = groups.iter().collect();
        local_relief(v, &mobile, &BTreeMap::new(), 0, remaining)
    };
    let fresh = Some(600 * SIM_TPS as i32);
    assert_eq!(pick(&view, fresh, 2), Some((0, 10)));
    assert_eq!(pick(&view, Some(30 * SIM_TPS as i32), 2), None);
    assert_eq!(pick(&view, None, 2), None);
    assert_eq!(
        pick(&view, fresh, 3),
        None,
        "do not recall a distant column"
    );
    view.visible_enemies[0].def_id = "villager".into();
    assert_eq!(pick(&view, fresh, 2), None);
    view.visible_enemies.clear();
    view.own_entities[0].town_bell_active = true;
    assert_eq!(
        pick(&view, fresh, 2),
        None,
        "a bell is not a visible target"
    );
}
