//! Observe a border occupation and negotiated peace using the ordinary command tape.
use std::{io, sync::Arc};

use empire_contracts::generated::{
    CombatStance, DiplomaticStance, MapDocument, MapRegion, MapTerritory, PlayerStartSlot,
    RegionValue, RegionValueKind, RevealMode, RulesetId, SIM_TPS, SimCommand,
    SimCommandProposeTermsKind, TerrainType, Vec2i, VictoryMode,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig},
    math::MILLI_TILE,
};

use super::Home;
use crate::EngineRunner;

const WIDTH: i32 = 48;
const HEIGHT: i32 = 40;
const CROSSING: i32 = 22;
const LANE_Y: i32 = 20;
const OFFER_TICK: u32 = 21 * SIM_TPS;
const ACCEPT_TICK: u32 = 25 * SIM_TPS;

fn field(seed: i64) -> MapDocument {
    use RegionValueKind::*;
    let regions = [
        ("west_bank", "西岸林地", CoreResource, 9, LANE_Y),
        (
            "east_gate",
            "东岸关口",
            TradeChokepoint,
            CROSSING + 1,
            LANE_Y,
        ),
        ("north_mine", "北坡矿区", RichMine, 16, 7),
        ("south_field", "南岸牧场", CoreResource, 29, 33),
    ]
    .into_iter()
    .map(|(id, name, kind, x, y)| MapRegion {
        id: id.into(),
        name: name.into(),
        capture_tile: Vec2i { x, y },
        values: vec![RegionValue {
            kind,
            tile: Vec2i { x, y },
        }],
        blockers: None,
    })
    .collect();
    let mut tile_region_indices = Vec::new();
    let mut terrain = Vec::new();
    for y in 0..HEIGHT {
        for x in 0..WIDTH {
            tile_region_indices.push(match y {
                0..=10 => 2,
                30.. => 3,
                _ => i32::from(x > CROSSING),
            });
            terrain.push(if x == CROSSING && !(17..=24).contains(&y) {
                TerrainType::ShallowWater
            } else {
                TerrainType::Grass
            });
        }
    }
    let mut map = MapDocument {
        format_version: 1,
        id: "border_war".into(),
        template_id: "border_war".into(),
        name: "边境议和".into(),
        seed,
        width: WIDTH,
        height: HEIGHT,
        elevation: vec![0; (WIDTH * HEIGHT) as usize],
        terrain,
        placements: Vec::new(),
        player_starts: [(10, LANE_Y), (39, LANE_Y)]
            .into_iter()
            .enumerate()
            .map(|(i, (x, y))| PlayerStartSlot {
                player_index: i as i32,
                tile_x: x,
                tile_y: y,
            })
            .collect(),
        bridges: None,
        territory: Some(MapTerritory {
            regions,
            tile_region_indices,
        }),
        triggers: Vec::new(),
    };
    let origin = Home { x: 0, y: 0 };
    for (side, x) in [(0, 15), (1, 29)] {
        for y in (18..=22).step_by(2) {
            origin.place(&mut map, "spearman", side, x, y);
        }
    }
    for (def, x, y) in [
        ("oak_tree", 7, 24),
        ("oak_tree", 8, 24),
        ("oak_tree", 8, 25),
        ("gold_mine", 16, 7),
        ("gold_mine", 40, 15),
        ("berry_bush", 29, 33),
    ] {
        origin.place(&mut map, def, -1, x, y);
    }
    map
}

fn march(player_id: i32, entity_ids: Vec<u32>, x: i32, y: i32) -> SimCommand {
    SimCommand::Move {
        player_id,
        entity_ids,
        queued: None,
        target: Vec2i {
            x: x * MILLI_TILE + MILLI_TILE / 2,
            y: y * MILLI_TILE + MILLI_TILE / 2,
        },
        formation: None,
        line_end: None,
        facing_milli_deg: None,
    }
}

pub(super) fn showcase(
    registry: ContentRegistry,
    mut config: MatchConfig,
) -> io::Result<EngineRunner> {
    config.map = field(config.seed);
    config.ruleset = Some(RulesetId::DesktopV1);
    config.victory_mode = Some(VictoryMode::Conquest);
    config.diplomacy_locked = Some(false);
    config.reveal_mode = Some(RevealMode::Visible);
    config.retain_history = Some(true);
    for player in &mut config.players {
        player.is_ai = false;
        player.ai_difficulty = None;
    }
    let engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
    let companies = [0, 1].map(|player_id| {
        engine
            .world()
            .entities
            .iter()
            .filter(|actor| actor.owner_id == player_id && actor.def_id == "spearman")
            .map(|actor| actor.id)
            .collect::<Vec<_>>()
    });
    let kickoff = [0, 1]
        .into_iter()
        .zip(&companies)
        .flat_map(|(seat, company)| {
            [
                SimCommand::SetDiplomacy {
                    player_id: seat,
                    target_player_id: 1 - seat,
                    stance: DiplomaticStance::Enemy,
                    queued: None,
                },
                SimCommand::SetStance {
                    player_id: seat,
                    entity_ids: company.clone(),
                    stance: CombatStance::Defensive,
                    queued: None,
                },
            ]
        })
        .collect();
    let [west, east] = companies;
    let mut runner = EngineRunner::new(engine, 0);
    runner.schedule_commands(0, kickoff);
    runner.schedule_commands(
        2 * SIM_TPS,
        vec![march(1, east, 35, 25), march(0, west, CROSSING + 1, LANE_Y)],
    );
    runner.schedule_commands(
        OFFER_TICK,
        vec![SimCommand::ProposeTerms {
            player_id: 1,
            target_player_id: 0,
            kind: SimCommandProposeTermsKind::Peace,
            subject_id: 1,
            queued: None,
        }],
    );
    // Both seats are scripted. Their only proposal is the first on the tape.
    runner.schedule_commands(
        ACCEPT_TICK,
        vec![SimCommand::RespondTerms {
            player_id: 0,
            offer_id: 1,
            accept: true,
            queued: None,
        }],
    );
    Ok(runner)
}

#[cfg(test)]
mod tests {
    use empire_sim::engine::{open_replay, play_replay};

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
}
