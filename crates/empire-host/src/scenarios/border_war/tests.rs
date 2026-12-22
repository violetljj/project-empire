use empire_sim::engine::{open_replay, play_replay};

mod branch;

use super::*;
use crate::{
    blackwood,
    hud::HudState,
    runner::{SimRunner, WorldView},
};

#[test]
fn truce_expiry_allows_but_does_not_order_a_new_war() {
    use crate::hud::{CancelGate, HudAction};
    use empire_contracts::generated::DesktopHudActionRequest;
    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    config.diplomacy_locked = Some(false);
    config.ruleset = Some(RulesetId::DesktopV1);
    config.map = field(config.seed);
    for seat in &mut config.players {
        seat.is_ai = false;
        seat.ai_difficulty = None;
    }
    let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
    for (us, them) in [(0, 1), (1, 0)] {
        let p = engine.world_mut().players.get_mut(&us).unwrap();
        p.diplomacy.insert(them, DiplomaticStance::Neutral);
        p.truces.insert(them, 2);
    }
    let mut runner = EngineRunner::new(engine, 0);
    let mut frame = WorldView::default();
    let request = DesktopHudActionRequest {
        action_id: "terms/1/declare".into(),
        slot: None,
        name: None,
    };
    let read = |f: &WorldView| HudState::for_frame(f, &[], None).unwrap();
    let mut gate = CancelGate::default();
    runner.tick(&[]);
    frame.tick = runner.engine().world().tick;
    runner.write_view(&mut frame);
    let protected = read(&frame);
    assert!(
        protected
            .payload()
            .actions
            .iter()
            .any(|a| a.id == request.action_id && !a.enabled && a.label == "停战至 00:01")
    );
    assert!(protected.resolve(&request, &mut gate).is_none());
    runner.tick(&[]);
    frame.tick = runner.engine().world().tick;
    runner.write_view(&mut frame);
    assert!(frame.truce_ends.is_empty());
    assert_eq!(
        runner.engine().world().players[&0].stance(1),
        DiplomaticStance::Neutral
    );
    for scenario in 0..5 {
        let mut denied = frame.clone();
        let p = Arc::make_mut(denied.player_view.as_mut().unwrap());
        let seat = p
            .other_players
            .iter_mut()
            .find(|r| r.player_id == 1)
            .unwrap();
        match scenario {
            0 => p.diplomacy_locked = true,
            1 => p.overlord_id = Some(1),
            2 => seat.overlord_id = Some(0),
            3 => seat.our_stance = DiplomaticStance::Ally,
            _ => p.treaty_remaining_ticks = 8,
        }
        assert!(read(&denied).resolve(&request, &mut gate).is_none());
    }
    let ready = read(&frame);
    let Some(HudAction::Command(
        order @ SimCommand::SetDiplomacy {
            player_id: 0,
            target_player_id: 1,
            stance: DiplomaticStance::Enemy,
            ..
        },
    )) = ready.resolve(&request, &mut gate)
    else {
        panic!("missing war order")
    };
    runner.tick(std::slice::from_ref(order));
    frame.tick = runner.engine().world().tick;
    runner.write_view(&mut frame);
    assert_eq!(
        runner.engine().world().players[&0].stance(1),
        DiplomaticStance::Enemy
    );
    let battle = read(&frame);
    assert!(battle.resolve(&request, &mut gate).is_none());
    assert!(
        battle
            .payload()
            .actions
            .iter()
            .any(|a| a.id == "terms/1/peace")
    );
}

#[test]
fn reciprocal_offer_waits_for_a_real_reply_and_swaps_both_titles() {
    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    let mut runner = crate::scenarios::create_runner("border_exchange", registry, config).unwrap();
    for _ in 0..=ACCEPT_TICK {
        runner.tick(&[]);
    }
    let world = runner.engine().world();
    let offer = &world.terms_offers[&1];
    let terms = offer.regional_terms.as_ref().unwrap();
    assert_eq!(
        terms.cede_region_ids.as_deref().unwrap(),
        ["west_bank", "east_gate"]
    );
    let holders = |w: &empire_sim::engine::World| {
        [0, 1].map(|i| {
            let flag = w.witnessed_flag(0, i).unwrap();
            (flag.owner, flag.controller)
        })
    };
    assert_eq!(holders(world), [(Some(0), Some(1)), (Some(1), Some(0))]);
    runner.tick(&[SimCommand::RespondTerms {
        player_id: 0,
        offer_id: 1,
        accept: true,
        queued: None,
    }]);
    assert_eq!(
        holders(runner.engine().world()),
        [(Some(1), Some(1)), (Some(0), Some(0))]
    );
}

#[test]
fn border_war_cedes_named_region_and_replays_twice() {
    fn crossing(world: &empire_sim::engine::World) -> (Option<i32>, Option<i32>) {
        let region = world
            .region_views(0)
            .unwrap()
            .into_iter()
            .find(|region| region.name == "东岸关口")
            .unwrap();
        (region.controller_player_id, region.owner_player_id)
    }

    let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    let mut runner = crate::scenarios::create_runner("border_war", registry, config).unwrap();
    assert_eq!(crossing(runner.engine().world()), (Some(1), Some(1)));
    for _ in 0..=OFFER_TICK {
        runner.tick(&[]);
    }
    let world = runner.engine().world();
    assert_eq!(crossing(world), (Some(0), Some(1)));
    let offer = &world.terms_offers[&1];
    assert_eq!(
        offer
            .regional_terms
            .as_ref()
            .unwrap()
            .cede_region_ids
            .as_deref()
            .unwrap(),
        ["east_gate"],
    );
    let mut frame = WorldView {
        tick: world.tick,
        ..WorldView::default()
    };
    runner.write_view(&mut frame);
    let hud = HudState::for_frame(&frame, &[], None).unwrap();
    assert!(
        hud.payload()
            .regions
            .as_ref()
            .unwrap()
            .iter()
            .any(|region| region.name == "东岸关口")
    );
    assert!(hud.payload().hegemony_progress.is_some());
    let live: serde_json::Value = serde_json::from_str(&hud.wire()).unwrap();
    assert!(
        live["diplomacy"]["truceTicks"]
            .as_i64()
            .is_some_and(|t| t > 0)
    );
    assert!(
        live["flagGuards"]
            .as_object()
            .is_some_and(|counts| !counts.is_empty())
    );
    assert!(
        live.get("journal").is_none(),
        "archive withheld until outcome"
    );
    assert!(
        hud.payload()
            .actions
            .iter()
            .any(|action| action.id == "terms/1/true" && action.label.contains("割让东岸关口"))
    );
    for _ in OFFER_TICK + 1..=ACCEPT_TICK + SIM_TPS {
        runner.tick(&[]);
    }

    let engine = runner.engine();
    let world = engine.world();
    assert_eq!(crossing(world), (Some(0), Some(0)));
    assert!(empire_sim::rules::has_truce(
        &world.players[&0],
        1,
        world.tick
    ));
    assert!(world.game_over.is_none() && world.players.values().all(|player| !player.defeated));
    let replay = engine.export_replay().unwrap();
    let final_hash = engine.state_hash();
    for repeat in 1..=2 {
        let mut playback =
            open_replay(Arc::clone(&world.registry), (*world.map).clone(), &replay).unwrap();
        playback.install_gameplay_systems();
        play_replay(&mut playback, &replay, world.tick).unwrap();
        assert_eq!(crossing(playback.world()), (Some(0), Some(0)));
        assert_eq!(playback.state_hash(), final_hash);
        eprintln!("border_war replay {repeat}: {final_hash:08x}");
    }
}

/// A pressure, withdrawal and relief on an ordinary command tape. Do not
/// manufacture a journal or award a kill just because the enemy walked away.
#[test]
fn a_real_defense_names_one_visible_sentinel_at_the_reproducible_tick() {
    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    config.reveal_mode = Some(RevealMode::Visible);
    config.retain_history = Some(true);
    config.diplomacy_locked = Some(false);
    config.map = field(config.seed);
    for seat in &mut config.players {
        seat.is_ai = false;
        seat.ai_difficulty = None;
    }
    for e in config
        .map
        .placements
        .iter_mut()
        .filter(|e| e.def_id == "spearman")
    {
        e.tile_x = if e.owner_id == 0 { 8 } else { 13 };
    }
    let engine = Engine::new_live(Arc::new(registry), config).unwrap();
    let [guards, visitors] = [0, 1].map(|owner| {
        engine
            .world()
            .entities
            .iter()
            .filter(|e| e.owner_id == owner && e.def_id == "spearman")
            .map(|e| e.id)
            .collect::<Vec<_>>()
    });
    let mut orders = Vec::new();
    for (seat, company) in [(0, &guards), (1, &visitors)] {
        orders.push(SimCommand::SetDiplomacy {
            player_id: seat,
            target_player_id: 1 - seat,
            stance: DiplomaticStance::Enemy,
            queued: None,
        });
        orders.push(SimCommand::SetStance {
            player_id: seat,
            entity_ids: company.clone(),
            stance: CombatStance::StandGround,
            queued: None,
        });
    }
    let mut runner = EngineRunner::new(engine, 0);
    runner.schedule_commands(0, orders);
    runner.schedule_commands(3 * SIM_TPS, vec![march(1, visitors, 19, LANE_Y)]);
    let mut contested = 0;
    let mut clear = 0;
    let mut recorded = None;
    for t in 0..12 * SIM_TPS {
        runner.tick(&[]);
        let w = runner.engine().world();
        let flag = w.witnessed_flag(0, 0).unwrap();
        assert_eq!(flag.controller, Some(0));
        if flag.contested {
            contested += 1;
        }
        if flag.hostile_present {
            clear = 0;
        } else {
            clear += 1;
        }
        if clear == 2 * SIM_TPS && contested >= SIM_TPS {
            let (id, name) = w.local_flag_witness(0, 0).unwrap();
            assert!(guards.contains(&id));
            recorded = Some(
                serde_json::json!({"tick":t,"kind":"defended","title":format!("守住西岸林地 · 旗下{name} #{id}"),"at":[9500,20500]}),
            );
        }
    }
    let w = runner.engine().world();
    let moments: Vec<_> = serde_json::to_value(runner.recorded_moments())
        .unwrap()
        .as_array()
        .unwrap()
        .iter()
        .filter(|m| m["kind"] == "defended")
        .cloned()
        .collect();
    assert!(
        contested >= SIM_TPS && clear >= 2 * SIM_TPS,
        "contested={contested} clear={clear}"
    );
    assert_eq!(moments, [recorded.unwrap()]);
    let tape = runner.engine().export_replay().unwrap();
    let mut playback = open_replay(Arc::clone(&w.registry), (*w.map).clone(), &tape).unwrap();
    playback.install_gameplay_systems();
    play_replay(&mut playback, &tape, w.tick).unwrap();
    assert_eq!(playback.state_hash(), runner.engine().state_hash());
    eprintln!(
        "sentinel: pressure={contested} clear={clear} hash={} {:?}",
        playback.state_hash(),
        moments
    );
}
