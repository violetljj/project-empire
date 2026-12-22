use super::super::Issued;
use super::*;

fn passage() -> (Orders, PlayerView) {
    let mut view = super::super::super::objective_tests::district_scene()
        .world()
        .player_view(0)
        .unwrap();
    view.regiments.clear();
    view.diplomacy.insert(1, DiplomaticStance::Enemy);
    let mut archer = view
        .own_entities
        .iter()
        .find(|e| e.def_id == "militia")
        .unwrap()
        .clone();
    archer.id = 101;
    archer.regiment_id = None;
    archer.def_id = "skirmisher".into();
    archer.action = EntityActionState::Attacking;
    archer.stance = CombatStance::Aggressive;
    archer.target_entity_id = Some(104);
    archer.x = 14500;
    archer.y = 11500;
    let mut ram = archer.clone();
    ram.id = 102;
    ram.x = 15260;
    ram.def_id = "battering_ram".into();
    ram.target_entity_id = Some(103);
    let mut fort = ram.clone();
    fort.id = 103;
    fort.owner_id = 1;
    fort.def_id = "town_center".into();
    fort.x = 6500;
    let mut camp = fort.clone();
    camp.id = 104;
    camp.def_id = "lumber_camp".into();
    camp.x = 10500;
    view.own_entities = vec![archer, ram];
    view.visible_enemies = vec![fort, camp];
    let mut orders = Orders::default();
    orders.issued.insert(
        101,
        Issued {
            task: Task::Advance(Vec2i { x: 6500, y: 11500 }),
            tick: 0,
            start: 0,
            retries: 0,
            at: None,
            members: vec![101, 105],
        },
    );
    (orders, view)
}

fn wait(orders: &mut Orders, view: &mut PlayerView) {
    let mut out = vec![];
    for _ in 0..3 {
        orders.clear_lane(view, &mut out);
        assert!(out.is_empty());
        view.tick += SIM_TPS;
    }
}

#[test]
fn a_pinned_engine_asks_only_its_loose_archer_to_step_aside_once() {
    let (mut orders, mut v) = passage();
    wait(&mut orders, &mut v);
    let mut out = vec![SimCommand::AttackMove {
        player_id: 0,
        entity_ids: vec![101, 105],
        queued: None,
        target: Vec2i { x: 6500, y: 11500 },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }];
    let encoded = serde_json::to_vec(&orders).unwrap();
    let mut loaded: Orders = serde_json::from_slice(&encoded).unwrap();
    loaded.clear_lane(&v, &mut out);
    assert!(
        matches!(out.as_slice(),[
        SimCommand::AttackMove{entity_ids:march,..},
        SimCommand::Move{entity_ids:yielding,target,..}
    ]if march==&[105] && yielding==&[101] && target.x==14500 && target.y.abs_diff(11500)==1000),
        "{out:?}"
    );
    out.clear();
    v.tick += SIM_TPS;
    loaded.clear_lane(&v, &mut out);
    assert!(out.is_empty());
}

#[test]
fn a_column_making_progress_or_fighting_defenders_keeps_its_orders() {
    let (mut orders, mut v) = passage();
    wait(&mut orders, &mut v);
    let expect_quiet = |changed: &PlayerView| {
        let mut out = vec![];
        orders.clone().clear_lane(changed, &mut out);
        assert!(out.is_empty(), "{out:?}");
    };
    let mut changed = v.clone();
    changed.own_entities[1].y += 450;
    expect_quiet(&changed);
    for cause in 0..10 {
        let mut changed = v.clone();
        match cause {
            0 => changed.own_entities[0].regiment_id = Some(1),
            1 => changed.own_entities[0].stance = CombatStance::StandGround,
            2 => changed.own_entities[0].guard_target_id = Some(102),
            3 => changed.own_entities[0].queued_waypoints = true,
            4 => changed.own_entities[1].attack_cooldown_ticks = 1,
            5 => changed.treaty_remaining_ticks = 5,
            6 => changed.visible_enemies.clear(),
            7 => changed.visible_enemies[1].def_id = "militia".into(),
            8 => changed.own_entities[0].x = 16020,
            _ => {
                let mut enemy = changed.own_entities[0].clone();
                enemy.x -= 1800;
                enemy.owner_id = 1;
                enemy.id = 106;
                changed.visible_enemies.push(enemy);
            }
        }
        expect_quiet(&changed);
    }
    let mut stop = vec![SimCommand::Stop {
        player_id: 0,
        queued: None,
        entity_ids: vec![101],
    }];
    orders.clear_lane(&v, &mut stop);
    assert!(matches!(stop.as_slice(), [SimCommand::Stop { .. }]));
}
