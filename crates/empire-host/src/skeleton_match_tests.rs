use super::*;
use crate::blackwood::TEST_REGISTRY;

#[test]
fn grass_sea_six_independent_crowns_can_make_and_break_a_pact() {
    use crate::{
        EngineRunner,
        hud::{CancelGate, HudAction, HudState},
        runner::{SimRunner, WorldView},
    };
    use empire_contracts::generated::{DesktopHudActionRequest, DiplomaticStance, SimCommand};
    use empire_sim::engine::{Engine, open_replay, play_replay};
    use std::sync::Arc;

    fn frame(runner: &EngineRunner) -> WorldView {
        let mut frame = WorldView {
            tick: runner.engine().world().tick,
            ..Default::default()
        };
        runner.write_view(&mut frame);
        frame
    }
    fn click(frame: &WorldView, verb: &str) -> Option<SimCommand> {
        let hud = HudState::for_frame(frame, &[], None).unwrap();
        let request = DesktopHudActionRequest {
            action_id: format!("terms/5/{verb}"),
            slot: None,
            name: None,
        };
        match hud.resolve(&request, &mut CancelGate::default()) {
            Some(HudAction::Command(cmd)) => Some(cmd.clone()),
            _ => None,
        }
    }

    let settings = SkeletonMatch {
        skeleton: "grass_sea".into(),
        seats: 6,
        seed: 1000,
        ..SkeletonMatch::default()
    };
    let (registry, mut config) = opening_with_ruleset(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &settings,
        Some(RulesetId::DesktopV1),
    )
    .unwrap();
    config.retain_history = Some(true);
    chart_opening(&mut config);
    assert_eq!(config.reveal_mode, Some(RevealMode::Explored));
    assert_eq!(
        config.players.iter().map(|p| p.team).collect::<Vec<_>>(),
        [1, 2, 3, 4, 5, 6]
    );
    assert_eq!(config.players.iter().filter(|p| p.is_ai).count(), 5);
    let registry = Arc::new(registry);
    let engine = Engine::new_live(registry.clone(), config).unwrap();
    let mut runner = EngineRunner::new(engine, 0);
    let mut first = frame(&runner);
    let view = first.player_view.as_ref().unwrap();
    assert!(!view.diplomacy_locked && view.other_players.len() == 5);
    assert!(view.allied_player_ids.is_empty());
    let invitation = click(&first, "ally").unwrap();
    Arc::make_mut(first.player_view.as_mut().unwrap()).diplomacy_locked = true;
    assert!(click(&first, "ally").is_none());
    runner.tick(&[invitation]);
    assert!(!runner.engine().world().mutually_allied(0, 5));
    for _ in 0..128 {
        if runner.engine().world().mutually_allied(0, 5) {
            break;
        }
        runner.tick(&[]);
    }
    let allied = frame(&runner);
    assert_eq!(
        allied
            .player_view
            .as_ref()
            .unwrap()
            .allied_player_ids
            .iter()
            .copied()
            .collect::<Vec<_>>(),
        [5]
    );
    assert!(click(&allied, "declare").is_none());
    let saved = runner.engine().capture_save().unwrap();
    let copy = Engine::from_save(registry.clone(), saved).unwrap();
    assert_eq!(copy.state_hash(), runner.engine().state_hash());
    assert!(copy.world().mutually_allied(0, 5));
    assert_eq!(Rematch::from_engine(&copy, 0).unwrap().settings.seats, 6);
    runner.tick(&[click(&allied, "neutral").unwrap()]);
    assert!(!runner.engine().world().mutually_allied(0, 5));
    assert_eq!(
        runner.engine().world().players[&0].stance(5),
        DiplomaticStance::Neutral
    );
    runner.tick(&[click(&frame(&runner), "declare").unwrap()]);
    let world = runner.engine().world();
    assert_eq!(world.players[&0].stance(5), DiplomaticStance::Enemy);
    let tape = runner.engine().export_replay().unwrap();
    let mut copy = open_replay(registry, (*world.map).clone(), &tape).unwrap();
    copy.install_gameplay_systems();
    play_replay(&mut copy, &tape, world.tick).unwrap();
    assert_eq!(copy.state_hash(), runner.engine().state_hash());
}

#[test]
fn new_local_seats_get_the_landscape_but_not_the_enemy() {
    assert_chart(SkeletonMatch::default(), false);
}

#[test]
fn every_six_seat_skirmish_charts_the_land_even_on_reversed_starts() {
    for skeleton in ["six_rivers", "grass_sea"] {
        for reversed in [false, true] {
            let settings = SkeletonMatch {
                skeleton: skeleton.into(),
                seats: 6,
                seed: 1000,
                ..SkeletonMatch::default()
            };
            assert_chart(settings, reversed);
        }
    }
}

fn assert_chart(settings: SkeletonMatch, reversed: bool) {
    use empire_sim::rules::{EXPLORED, VISIBLE};

    let (registry, mut config) = opening_with_ruleset(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &settings,
        Some(RulesetId::DesktopV1),
    )
    .unwrap();
    assert_eq!(config.reveal_mode, None);
    if reversed {
        rematch::change_sides(&mut config).unwrap();
    }
    let (host, _) = spawn_local(registry, config, &settings, SimSpeed::Normal, true).unwrap();
    let replay = host
        .request_replay()
        .unwrap()
        .recv_timeout(std::time::Duration::from_secs(2))
        .unwrap();
    assert_eq!(replay.reveal_mode, Some(RevealMode::Explored));
    let frame = host.sample_view().current;
    let seat = frame.player_view.as_ref().unwrap();
    assert!(seat.fog.iter().all(|&v| matches!(v, EXPLORED | VISIBLE)));
    assert!(seat.fog.contains(&VISIBLE));
    assert!(seat.fog.contains(&EXPLORED));
    assert!(seat.visible_enemies.is_empty());
    assert!(frame.entities.iter().all(|actor| actor.owner_id <= 0));
    assert!(frame.remembered.iter().any(|a| {
        seat.resolved_defs[a.def_id.as_ref()]
            .tags
            .iter()
            .any(|t| t == "tree")
    }));
    for actor in frame.remembered.iter() {
        let def = &seat.resolved_defs[actor.def_id.as_ref()];
        assert_eq!(actor.owner_id, -1);
        assert_eq!(def.kind, empire_contracts::generated::EntityKind::Resource);
        assert!(def.wildlife_behavior.is_none());
        assert!(!seat.is_visible(actor.x as i32, actor.z as i32));
    }
    assert!(
        seat.discovered_resources
            .iter()
            .all(|a| seat.is_visible(a.x / 1000, a.y / 1000))
    );
}

fn env_config(vars: &[(&str, &str)]) -> io::Result<SkeletonMatch> {
    SkeletonMatch::from_values(|key| {
        Ok(vars
            .iter()
            .find(|(name, _)| *name == key)
            .map(|(_, value)| value.to_string()))
    })
}

#[test]
fn absent_choices_keep_old_picker_and_direct_launch_identical() {
    let old: SkeletonMatch = serde_json::from_str(
        r#"{"skeleton":"blackwood_pass","seed":1000,"seats":2,"competitive":false}"#,
    )
    .unwrap();
    assert_eq!(env_config(&[]).unwrap(), old);
    let default = skirmish_ruleset(Err(&env::VarError::NotPresent)).unwrap();
    let (_, config) =
        opening_with_ruleset(TEST_REGISTRY, PACKAGED_CATALOG, &old, Some(default)).unwrap();
    assert_eq!(
        opening(TEST_REGISTRY, PACKAGED_CATALOG, &old)
            .unwrap()
            .1
            .ruleset,
        None
    );
    assert_eq!(config.ruleset, Some(RulesetId::DesktopV1));
    assert!(config.map.territory.is_some());
    assert_eq!(config.players[0].civ_id, "aegis_kingdom");
    assert_eq!(config.players[0].ai_difficulty, None);
    assert_eq!(config.players[1].civ_id, "steppe_khanate");
    assert_eq!(
        config.players[1].ai_difficulty,
        Some(ReplayPlayerAiDifficulty::Standard)
    );
    let (_, legacy) = opening_with_ruleset(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &old,
        Some(skirmish_ruleset(Ok("legacy")).unwrap()),
    )
    .unwrap();
    assert_eq!(legacy.ruleset, Some(RulesetId::Legacy));
    assert_eq!(config.players, legacy.players);
}

#[test]
fn direct_and_picker_choices_reach_the_same_replay_roster() {
    let direct = env_config(&[
        ("EMPIRE_MAP_SKELETON", "twin_river_crossings"),
        ("EMPIRE_MAP_SEATS", "4"),
        ("EMPIRE_MAP_SEED", "1388"),
        (
            "EMPIRE_MAP_CIVS",
            "xuanyao_dynasty, random, ironforge_guild, random",
        ),
        ("EMPIRE_AI_DIFFICULTY", "casual,hard,grandmaster"),
    ])
    .unwrap();
    let picker: SkeletonMatch = serde_json::from_value(serde_json::json!({
        "skeleton":"twin_river_crossings","seed":1388,"seats":4,"competitive":false,
        "civs":["xuanyao_dynasty",null,"ironforge_guild",null],
        "difficulties":["casual","hard","grandmaster"]
    }))
    .unwrap();
    assert_eq!(direct, picker);
    let (_, config) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &direct).unwrap();
    let (_, repeated) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &picker).unwrap();
    assert_eq!(config.players, repeated.players);
    assert_eq!(config.players[0].civ_id, "xuanyao_dynasty");
    assert_eq!(config.players[2].civ_id, "ironforge_guild");
    assert_eq!(
        config.players.iter().map(|p| p.team).collect::<Vec<_>>(),
        [1, 1, 2, 2]
    );
    use ReplayPlayerAiDifficulty::{Casual, Grandmaster, Hard};
    assert_eq!(
        config
            .players
            .iter()
            .map(|p| p.ai_difficulty)
            .collect::<Vec<_>>(),
        [None, Some(Casual), Some(Hard), Some(Grandmaster)]
    );
    let mut fixed = direct;
    fixed.civs[1] = Some("solaris_dominion".into());
    let (_, other) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &fixed).unwrap();
    assert_eq!(config.map, other.map);
    assert_eq!(config.players[3], other.players[3]);
    fixed.civs[1] = None;
    fixed.seed += 1;
    let (_, rerolled) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &fixed).unwrap();
    assert!(
        config.players[1].civ_id != rerolled.players[1].civ_id
            || config.players[3].civ_id != rerolled.players[3].civ_id
    );
}

#[test]
fn invalid_direct_choices_fail_instead_of_silently_substituting_defaults() {
    for vars in [
        [("EMPIRE_MAP_CIVS", "random")],
        [("EMPIRE_MAP_CIVS", "random,")],
        [("EMPIRE_AI_DIFFICULTY", "hard,casual")],
        [("EMPIRE_AI_DIFFICULTY", "typo")],
    ] {
        assert_eq!(
            env_config(&vars).unwrap_err().kind(),
            io::ErrorKind::InvalidInput
        );
    }
    let bad = env_config(&[("EMPIRE_MAP_CIVS", "missing_civ,random")]).unwrap();
    assert_eq!(
        opening(TEST_REGISTRY, PACKAGED_CATALOG, &bad)
            .err()
            .unwrap()
            .kind(),
        io::ErrorKind::InvalidInput
    );
}

#[test]
fn casual_seat_defers_a_field_army_even_with_a_campaign_order() {
    use empire_contracts::generated::{
        AgeId, CampaignDirective, CampaignDirectiveKind, MapEntityPlacement, SimCommand,
    };
    use empire_sim::engine::Engine;
    use std::sync::Arc;

    let settings = env_config(&[("EMPIRE_AI_DIFFICULTY", "casual")]).unwrap();
    let (registry, mut config) = opening_with_ruleset(
        TEST_REGISTRY,
        PACKAGED_CATALOG,
        &settings,
        Some(RulesetId::Legacy),
    )
    .unwrap();
    config.starting_age = Some(AgeId::Feudal);
    let enemy = &config.map.player_starts[0];
    let order = CampaignDirective {
        kind: CampaignDirectiveKind::SeizeHold,
        x: enemy.tile_x * 1000 + 500,
        y: enemy.tile_y * 1000 + 500,
        radius_tiles: 2,
        avoid_castles: false,
        retreat_loss_pct: 50,
        issued_tick: 0,
        initial_army_count: 0,
    };
    let home = &config.map.player_starts[1];
    for offset in 0..8 {
        config.map.placements.push(MapEntityPlacement {
            def_id: "spearman".into(),
            owner_id: 1,
            tile_x: home.tile_x + offset % 4,
            tile_y: home.tile_y + 4 + offset / 4,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        });
    }
    let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
    engine
        .world_mut()
        .players
        .get_mut(&1)
        .unwrap()
        .campaign_directive = Some(order);
    // The last and first scheduled decisions on either side of 12:00 for this AI seat.
    let rules = empire_sim::ai::difficulty_rules(AIDifficulty::Casual);
    let phase = empire_sim::ai::cadence_phase(1, rules) as u32;
    let cadence = rules.cadence as u32;
    let after = (14_400_u32 - phase).div_ceil(cadence) * cadence + phase;
    for (tick, can_attack) in [(after - cadence, false), (after, true)] {
        engine.world_mut().tick = tick;
        engine.step(&[]);
        let army_moved = engine.take_replay_commands().iter().any(|cmd| {
            matches!(cmd, SimCommand::AttackMove { player_id: 1, entity_ids, .. }
                | SimCommand::Move { player_id: 1, entity_ids, .. } if entity_ids.len() >= 4)
        });
        assert_eq!(army_moved, can_attack, "field army at tick {tick}");
    }
}
