use super::*;
use crate::engine::Engine;
use crate::regiments::tests::barracks_fixture_for;
use empire_contracts::generated::{MapEntityPlacement, RegimentView};

fn group(engine: &Engine) -> RegimentView {
    engine.player_view(0).unwrap().regiments.remove(0)
}

fn line(hold: bool) -> Engine {
    let (mut e, _) = barracks_fixture_for(|c| {
        c.retain_history = Some(true);
        for i in 0..8 {
            c.map.placements.push(MapEntityPlacement {
                def_id: "spearman".into(),
                owner_id: 0,
                tile_x: 11 + i % 2,
                tile_y: 14 + i / 2,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            });
        }
    });
    if hold {
        e.step(&[SimCommand::SetStance {
            player_id: 0,
            queued: None,
            entity_ids: vec![group(&e).members[0] as u32],
            stance: CombatStance::StandGround,
        }]);
    }
    e
}

fn break_line(hold: bool) -> Engine {
    let mut e = line(hold);
    for id in group(&e).members.into_iter().take(4) {
        casualty(e.world_mut(), id as u32, Some((19_000, 15_500)));
        e.world_mut().kill_entity(id as u32);
    }
    e.step(&[]);
    assert_eq!(group(&e).state, RegimentState::Wavering);
    e
}

#[test]
fn only_the_wounded_owner_sees_the_true_rear_and_deadline() {
    let mut e = line(false);
    let g = group(&e);
    let cue = |e: &Engine, viewer| {
        let w = e.world();
        w.regiments
            .as_ref()
            .unwrap()
            .withdrawal(w, viewer, g.id as u32)
    };
    assert!(cue(&e, 0).is_none());
    for (index, id) in g.members.iter().copied().take(4).enumerate() {
        // The first threat was hidden: back away from our own facing.
        // Subsequent strikes from another angle must not disclose a target.
        let threat = (index > 0).then_some((11_000, 7_000));
        casualty(e.world_mut(), id as u32, threat);
        e.world_mut().kill_entity(id as u32);
        if index == 1 {
            assert_eq!(cue(&e, 0).unwrap().remaining_ticks, None);
        }
    }
    let snapshot = cue(&e, 0).unwrap();
    assert!(cue(&e, 1).is_none());
    assert_eq!(snapshot.rear, (-1000, 0));
    assert_eq!(snapshot.remaining_ticks, Some(snapshot.warning_ticks));
    assert_eq!(snapshot.remaining_milli, snapshot.rally_milli);
    e.step(&[move_to(&e, 5_000)]);
    let leaving = cue(&e, 0).unwrap();
    assert!(leaving.withdrawing);
    assert_eq!(leaving.remaining_ticks, Some(snapshot.warning_ticks - 1));
    for _ in 0..snapshot.warning_ticks {
        e.step(&[]);
    }
    assert!(cue(&e, 0).is_none());
    let held = break_line(true);
    let held_view = held.world();
    let warning = held_view
        .regiments
        .as_ref()
        .unwrap()
        .withdrawal(held_view, 0, group(&held).id as u32)
        .unwrap();
    assert_eq!(warning.remaining_ticks, Some(2 * warning.warning_ticks - 1));
}

fn move_to(e: &Engine, x: i32) -> SimCommand {
    SimCommand::Move {
        player_id: 0,
        queued: None,
        entity_ids: vec![group(e).members[0] as u32],
        target: Vec2i { x, y: 16_000 },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

#[test]
fn pull_back_before_the_break_saves_the_line_but_feinting_does_not() {
    for feint in [false, true] {
        let mut e = break_line(false);
        let x = group(&e).center.x;
        e.step(&[move_to(&e, 6_000)]);
        assert_eq!(group(&e).state, RegimentState::Withdrawing);
        if feint {
            e.step(&[move_to(&e, 18_000)]);
            assert_eq!(group(&e).state, RegimentState::Wavering);
        }
        for _ in 0..54 {
            e.step(&[]);
        }
        let g = group(&e);
        assert_eq!(g.state == RegimentState::Routing, feint);
        if !feint {
            assert!(g.center.x < x - 900);
            assert_ne!(g.state, RegimentState::Wavering);
        }
    }
}
#[test]
fn standing_fast_buys_time_then_a_single_real_move_is_issued_and_control_returns() {
    let mut e = break_line(true);
    for _ in 0..60 {
        e.step(&[]);
    }
    assert_eq!(group(&e).state, RegimentState::Wavering);
    let at = group(&e).center.x;
    for _ in 0..52 {
        e.step(&[]);
    }
    assert_eq!(group(&e).state, RegimentState::Routing);
    assert!(group(&e).center.x < at);
    // A player's course correction still works during flight. No forced
    // attack, repeated auto-orders or duplicate moves in the command log.
    let x = group(&e).center.x;
    e.step(&[move_to(&e, 17_000)]);
    for _ in 0..70 {
        e.step(&[]);
    }
    assert!(group(&e).center.x > x);
    assert_ne!(group(&e).state, RegimentState::Routing);
    assert_eq!(e.export_replay().unwrap().command_log.len(), 2);
}

#[test]
fn restoring_a_shaken_regiment_preserves_the_break_tick_and_march() {
    let mut original = break_line(false);
    for _ in 0..17 {
        original.step(&[]);
    }
    let saved = original.capture_save().unwrap();
    let mut restored = Engine::from_save(original.world().registry.clone(), saved).unwrap();
    let mut saw_break = false;
    for _ in 0..120 {
        original.step(&[]);
        restored.step(&[]);
        assert_eq!(original.state_hash(), restored.state_hash());
        saw_break |= group(&restored).state == RegimentState::Routing;
    }
    assert!(saw_break);
}

#[test]
fn two_front_losses_in_one_tick_neither_rally_nor_erase_distance_already_walked() {
    let mut e = break_line(false);
    let command = move_to(&e, 4_500);
    let roster = group(&e);
    let key = roster.id as u32;
    let members: Vec<u32> = roster.members.iter().map(|&id| id as u32).collect();
    let w = e.world_mut();
    // Four survivors, two at the back and two on an exposed flank.
    for (&id, (x, y)) in members.iter().zip([
        (9_000, 11_000),
        (9_000, 13_000),
        (15_000, 14_000),
        (16_000, 16_000),
    ]) {
        let unit = w.entities.get_mut(id).unwrap();
        unit.x = x;
        unit.y = y;
        unit.action = Action::Moving;
    }
    w.regiments
        .as_mut()
        .unwrap()
        .groups
        .get_mut(&key)
        .unwrap()
        .cohesion
        .rear = (-1000, 0);
    crate::regiments::clear_order_contact(w, &command);
    for &id in &members {
        w.entities.get_mut(id).unwrap().x -= 350;
    }
    for &victim in &members[2..] {
        // As in apply_impact, the victim has zero HP but is not marked dead yet.
        w.entities.get_mut(victim).unwrap().hp = 0;
        casualty(w, victim, Some((19_000, 12_000)));
        w.kill_entity(victim);
    }
    let mut army = w.regiments.take().unwrap();
    army.refresh(w);
    let shock = &army.groups[&key].cohesion;
    assert_eq!(shock.losses, 6);
    assert_eq!(shock.withdrawal, Some((9_000, 12_000)));
    for &id in &members[..2] {
        w.entities.get_mut(id).unwrap().x -= 549;
    }
    army.refresh(w);
    assert_eq!(army.groups[&key].state, RegimentState::Withdrawing);
    for &id in &members[..2] {
        w.entities.get_mut(id).unwrap().x -= 1;
    }
    army.refresh(w);
    assert!(army.groups[&key].cohesion.clear());
}
