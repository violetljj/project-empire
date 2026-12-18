use super::super::objective_tests::district_scene;
use super::*;

fn patrol() -> PlayerView {
    let engine = district_scene();
    let mut view = engine.world().player_view(0).unwrap();
    view.own_entities.retain(|e| e.def_id == "militia");
    let actor = &mut view.own_entities[0];
    actor.regiment_id = None;
    actor.stance = CombatStance::Aggressive;
    actor.action = EntityActionState::Moving;
    view.regiments.clear();
    view
}

#[test]
fn levies_on_opposite_banks_are_not_a_single_squad() {
    let mut view = patrol();
    for (id, dx) in [(70001, 2000), (70002, -14000)] {
        let mut unit = view.own_entities[0].clone();
        unit.id = id;
        unit.x += dx;
        view.own_entities.push(unit);
    }
    let groups = groups::collect(&view, false, &BTreeSet::new());
    assert_eq!(
        groups.iter().map(|g| g.members.len()).collect::<Vec<_>>(),
        [2, 1]
    );
}

fn advance(view: &PlayerView, orders: &mut Orders, x: i32) -> Vec<SimCommand> {
    let groups = groups::collect(view, false, &BTreeSet::new());
    let mut previous = std::mem::take(&mut orders.issued);
    let mut result = Tactical::default();
    orders.issue(
        view,
        &groups[0],
        Task::Advance(Vec2i { x, y: 14500 }),
        &mut result,
        &mut previous,
    );
    assert!(result.claimed.contains(&groups[0].members[0]));
    result.commands
}

#[test]
fn moving_squad_keeps_its_path_but_obeys_a_new_goal_and_retries_real_stalls() {
    let mut view = patrol();
    let mut orders = Orders::default();
    assert!(matches!(
        advance(&view, &mut orders, 3500).as_slice(),
        [SimCommand::AttackMove { .. }]
    ));
    view.tick += RETRY + 1;
    // Sideways progress around an obstacle must count, not only direct closure.
    view.own_entities[0].y += 1100;
    assert!(advance(&view, &mut orders, 3500).is_empty());
    view.tick += 1;
    assert_eq!(advance(&view, &mut orders, 8500).len(), 1);
    view.tick += RETRY + 1;
    assert_eq!(advance(&view, &mut orders, 8500).len(), 1);
}

#[test]
fn an_unreachable_marker_is_cooled_even_during_interception() {
    let mut view = patrol();
    let mut orders = Orders::default();
    let group = groups::collect(&view, false, &BTreeSet::new());
    let at = Vec2i { x: 2500, y: 16500 };
    let region = "frontier".to_owned();
    orders.capture = Some(CaptureAttempt {
        region: region.clone(),
        at: at.clone(),
        started: 0,
        stalled_since: None,
        best_gap: None,
    });
    orders.issue(
        &view,
        &group[0],
        Task::Take {
            region: region.clone(),
            at,
        },
        &mut Tactical::default(),
        &mut BTreeMap::new(),
    );
    let issued = std::mem::take(&mut orders.issued);
    for tick in [32, 64, 64 + 20 * SIM_TPS] {
        view.tick = tick;
        let groups = groups::collect(&view, false, &BTreeSet::new());
        orders.review_capture(&view, &groups, &issued);
    }
    assert!(orders.capture.is_none());
    assert!(orders.resume_capture.contains_key(&region));
    let flags = view.regions.as_mut().unwrap();
    let r = flags.iter_mut().find(|r| r.id == region).unwrap();
    r.controller_player_id = Some(1);
    let pick = target(
        &view,
        &[],
        Intent {
            intercept: true,
            rival: Some(1),
            ..Intent::default()
        },
        &orders.resume_capture,
        None,
        None,
    );
    assert!(!matches!(pick, Some((Task::Take{region:id,..},_)) if region==id));
}
