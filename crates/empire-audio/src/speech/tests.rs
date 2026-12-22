use super::*;
use crate::feedback::Feedback;
use bevy::prelude::World;
use empire_client_core::{HostRuntime, InputPresentation, OrderEchoMode};
use empire_contracts::generated::{SimCommand, Vec2i};
use std::{
    collections::BTreeSet,
    time::{Duration, Instant},
};

fn session() -> HostRuntime {
    empire_host::scenarios::spawn(
        "naval_review",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap()
    .0
    .into()
}

#[test]
fn a_quick_patrol_answers_for_its_own_units_even_if_selection_changes() {
    let host = session();
    let view = host.sample_view().current;
    let seat = view.player_view.as_ref().unwrap();
    let unit = |name| {
        seat.own_entities
            .iter()
            .find(|e| e.def_id == name)
            .unwrap()
            .id
    };
    let horse = unit("scout_cavalry");
    let villager = unit("villager");
    let mut world = World::new();
    world.init_resource::<InputPresentation>();
    let publish = |world: &mut World, id| {
        InputPresentation::update(
            world.resource_mut::<InputPresentation>(),
            &BTreeSet::from([id]),
            None,
            None,
            &[],
            Some(&host),
        );
    };
    let mut feedback = Feedback::default();
    let start = Instant::now();
    let mut sample = |world: &World, ms| {
        feedback.sample(
            world.resource::<InputPresentation>(),
            &view,
            start + Duration::from_millis(ms),
        )[2]
    };
    publish(&mut world, horse);
    assert_eq!(sample(&world, 0), None);
    let patrol = |id| SimCommand::Move {
        player_id: seat.player_id,
        entity_ids: vec![id],
        target: Vec2i { x: 8000, y: 8000 },
        queued: None,
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    };
    host.submit_with_echo(patrol(horse), OrderEchoMode::Patrol)
        .unwrap();
    host.submit_with_echo(patrol(villager), OrderEchoMode::FollowUp)
        .unwrap();
    publish(&mut world, villager);
    assert_eq!(sample(&world, 90), Some("say.patrol.horse"));
    assert_eq!(sample(&world, 600), None);
    publish(&mut world, horse);
    assert_eq!(sample(&world, 650), None);
    assert_eq!(sample(&world, 831), Some("say.select.horse"));
    assert_eq!(sample(&world, 2000), None);
}

#[test]
fn a_minute_of_orders_keeps_the_first_answer_and_skips_the_chorus() {
    let host = session();
    let view = host.sample_view().current;
    let mut speech = Speech::default();
    let order = Some("say.move.foot");
    let mut spoken = Vec::new();
    for i in 0..300 {
        if let Some(id) = speech.choose(&view, &[], order, i as f64 * 0.2) {
            spoken.push((i, id));
        }
    }
    assert_eq!(spoken, [(0, "say.move.foot")]);
    assert_eq!(speech.choose(&view, &[], order, 61.5), order);
    assert_eq!(speech.choose(&view, &[], order, 64.1), None);
    let rejection = Signal {
        id: "ui.reject",
        source: 1,
        at: None,
    };
    assert_eq!(speech.choose(&view, &[rejection], order, 68.), None);
    assert_eq!(speech.choose(&view, &[], order, 70.), order);
}

#[test]
fn a_damaged_local_worker_gets_one_report_not_a_chorus() {
    let host = session();
    let view = host.sample_view().current;
    let player = view.player_view.as_ref().unwrap();
    let worker = player
        .own_entities
        .iter()
        .find(|e| e.def_id == "villager")
        .unwrap()
        .id;
    let hit = Signal {
        id: "unit.hit",
        source: worker,
        at: None,
    };
    let alarm = Signal {
        id: "alert.under_attack",
        source: 0,
        at: None,
    };
    assert_eq!(raid(&view, &[alarm]), None);
    assert_eq!(raid(&view, &[hit]), None);
    assert_eq!(
        raid(
            &view,
            &[
                alarm,
                Signal {
                    source: u32::MAX,
                    ..hit
                }
            ]
        ),
        None
    );
    let mut speech = Speech::default();
    let order = Some("say.move.foot");
    assert_eq!(
        speech.choose(&view, &[hit, alarm], order, 0.),
        Some("say.warn.workers")
    );
    assert_eq!(speech.choose(&view, &[], order, 1.), None);
    assert_eq!(speech.choose(&view, &[hit, alarm], None, 5.), None);
    assert_eq!(speech.choose(&view, &[], order, 6.), order);
    assert_eq!(speech.choose(&view, &[], order, 7.), None);
    assert_eq!(speech.choose(&view, &[], Some("say.select.foot"), 9.), None);
    let mut observer = (*view).clone();
    observer.observing = true;
    assert_eq!(speech.choose(&observer, &[hit, alarm], order, 50.), None);
    assert_eq!(reply(&observer, &[worker], None), None);
}
