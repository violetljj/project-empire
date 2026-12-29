//! Six independent, standard desktop AIs. Only the observer reads the world.
//! Run the ignored test with --nocapture. Optional EMPIRE_REALMS_SEED and
//! EMPIRE_REALMS_TICKS set the map seed and the observation ceiling, not a win.
//! EMPIRE_REALMS_REVEAL=explored tests known terrain instead of the FFA default.
//! EMPIRE_REALMS_ROTATE=0..5 rotates the fixed lineup left, never the map.
use empire_contracts::generated::{
    DiplomaticStance, ReplayPlayer, ReplayPlayerAiDifficulty, RevealMode, RulesetId, SIM_TPS,
    SimEvent, TermsKind,
};
use empire_host::skeleton_match::{PACKAGED_CATALOG, catalog, team_size};
use empire_sim::{
    batch::single_threaded,
    content::ContentRegistry,
    economy::residents::QuarterView,
    engine::{Engine, MatchConfig, World, open_replay, play_replay},
    mapgen::skeleton::generate_desktop,
};
use serde::Serialize;
use serde_json::json;
use std::{collections::BTreeMap, sync::Arc};

// Fixed lobby picks with the human seat handed to the same AI as its rivals.
const CIVS: [&str; 6] = [
    "aegis_kingdom",
    "steppe_khanate",
    "xuanyao_dynasty",
    "crescent_sultanate",
    "frostwolf_jarldom",
    "solaris_dominion",
];

fn open(seed: i64, reveal: RevealMode, rotation: usize) -> (Arc<ContentRegistry>, Engine) {
    let registry = Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    );
    let catalog = catalog(PACKAGED_CATALOG).unwrap();
    let atlas = catalog.iter().find(|m| m.id == "six_rivers").unwrap();
    let size = team_size(atlas, CIVS.len() as i32);
    assert_eq!(size, 1, "each seat must be its own team");
    let map = generate_desktop(&registry, atlas, seed, CIVS.len() as i32, false)
        .unwrap()
        .map;
    assert!(rotation < CIVS.len(), "EMPIRE_REALMS_ROTATE expects 0..5");
    let mut civs = CIVS;
    civs.rotate_left(rotation);
    let config = MatchConfig {
        seed,
        map,
        ruleset: Some(RulesetId::DesktopV1),
        reveal_mode: Some(reveal),
        players: civs
            .iter()
            .enumerate()
            .map(|(i, civ)| ReplayPlayer {
                player_id: i as i32,
                team: 1 + i as i32 / size,
                color_index: i as i32,
                civ_id: (*civ).into(),
                name: (*civ).into(),
                is_ai: true,
                ai_difficulty: Some(ReplayPlayerAiDifficulty::Standard),
            })
            .collect(),
        max_population_cap: None,
        victory_mode: None,
        diplomacy_locked: None,
        starting_age: None,
        starting_resources_mode: None,
        treaty_minutes: None,
        seasons_enabled: None,
        retain_history: Some(true),
    };
    let game = Engine::new_live(registry.clone(), config).unwrap();
    (registry, game)
}

#[test]
fn six_independent_realms_open_with_territory_and_unlocked_diplomacy() {
    single_threaded(|| {
        let (_, mut game) = open(1000, RevealMode::Normal, 0);
        game.step(&[]);
        let world = game.world();
        assert_eq!(world.map.player_starts.len(), CIVS.len());
        assert!(world.hegemony_targets().is_some());
        for (&seat, player) in &world.players {
            let view = game.player_view(seat).unwrap();
            assert!(!view.diplomacy_locked && !view.defeated);
            assert_eq!(view.other_players.len(), CIVS.len() - 1);
            assert!(view.other_players.iter().all(|p| p.team != player.team));
            assert!(
                world
                    .hegemony_progress(seat)
                    .unwrap()
                    .diplomacy
                    .total_regions
                    > 6
            );
        }
    });
}

#[derive(Default, Serialize)]
struct Seat {
    ages: BTreeMap<String, u32>,
    first_public_clock: Option<u32>,
    first_witness: Option<(u32, i32, i32, String)>,
    peak_region_milli: i32,
    peak_routes: i32,
    peak_economic_ticks: i32,
    peak_territorial_ticks: i32,
    peak_battle_ticks: i32,
    battle: Option<empire_sim::rules::BattleReport>,
}

// Only currently visible occupations between two other countries, never
// a stale flag remembered through the fog. Return owner, occupier and flag.
fn witnessed(world: &World, viewer: i32, owner: Option<i32>) -> Option<(i32, i32, String)> {
    world.region_views(viewer)?.into_iter().find_map(|r| {
        let title = r.owner_player_id?;
        let holder = r.controller_player_id?;
        (viewer != title
            && viewer != holder
            && title != holder
            && owner.is_none_or(|id| id == title)
            && world.is_visible(viewer, r.capture_tile.x, r.capture_tile.y))
        .then_some((title, holder, r.id))
    })
}

// A correlation, not a causal attribution. Exclude signatories with a clock
// of their own. Count only damage that the third party actually saw after
// the peace, not an order aimed in its direction or a pre-existing sighting.
#[derive(Serialize)]
struct Watch {
    signed: u32,
    parties: [i32; 2],
    until: u32,
    rival: i32,
    economic_left: Option<i32>,
    territorial_left: Option<i32>,
    battle_left: Option<i32>,
    visible_occupation: Option<String>,
    first_visible_hits: [Option<u32>; 2],
}

impl Watch {
    fn at_peace(world: &World, signed: u32, parties: [i32; 2], until: u32) -> Option<Self> {
        let (rival, economic_left, territorial_left, battle_left, visible_occupation) =
            if let Some(c) = world
                .hegemony_countdowns()
                .min_by_key(|c| (c.economy.into_iter().chain(c.land()).min(), c.player_id))
            {
                if world
                    .hegemony_countdowns()
                    .any(|c| parties.contains(&c.player_id))
                {
                    return None;
                }
                (c.player_id, c.economy, c.diplomacy, c.battle, None)
            } else {
                // With no public countdown, did one signatory see a third
                // player holding a flag belonging to the other signatory?
                let (_, rival, flag) = witnessed(world, parties[0], Some(parties[1]))
                    .or_else(|| witnessed(world, parties[1], Some(parties[0])))?;
                (rival, None, None, None, Some(flag))
            };
        Some(Self {
            signed,
            parties,
            until,
            rival,
            economic_left,
            territorial_left,
            battle_left,
            visible_occupation,
            first_visible_hits: [None; 2],
        })
    }
}

#[derive(Default, Serialize)]
struct Audit {
    seats: [Seat; CIVS.len()],
    offers: usize,
    accepted_peace: usize,
    accepted_other: usize,
    first_peace: Option<(u32, [i32; 2], u32)>,
    directed_changes: BTreeMap<String, usize>,
    rejections: BTreeMap<String, usize>,
    counterweights: Vec<Watch>,
}

impl Audit {
    fn record(&mut self, world: &World) {
        for c in world.hegemony_countdowns() {
            self.seats[c.player_id as usize]
                .first_public_clock
                .get_or_insert(world.tick);
        }
        for (i, s) in self.seats.iter_mut().enumerate() {
            if s.first_witness.is_none()
                && !world.players[&(i as i32)].defeated
                && let Some((owner, holder, flag)) = witnessed(world, i as i32, None)
            {
                s.first_witness = Some((world.tick, owner, holder, flag));
            }
            if let Some(b) = world.battle_report(i as i32) {
                s.peak_battle_ticks = s.peak_battle_ticks.max(b.held);
                s.battle = Some(b);
            }
            let p = world.hegemony_progress(i as i32).unwrap();
            s.peak_region_milli = s
                .peak_region_milli
                .max(p.diplomacy.controlled_region_milli.unwrap());
            s.peak_routes = s.peak_routes.max(p.economy.guarded_trade_routes);
            s.peak_economic_ticks = s.peak_economic_ticks.max(p.economy.held_ticks);
            s.peak_territorial_ticks = s
                .peak_territorial_ticks
                .max(p.diplomacy.held_ticks.unwrap());
        }
        for event in &world.events {
            match event {
                SimEvent::AgeAdvanced {
                    player_id,
                    new_age,
                    tick,
                } => {
                    self.seats[*player_id as usize]
                        .ages
                        .insert(format!("{new_age:?}"), *tick);
                }
                SimEvent::CommandRejected { reason, .. } => {
                    *self.rejections.entry(reason.clone()).or_default() += 1;
                }
                SimEvent::DiplomacyChanged { stance, .. } => {
                    *self
                        .directed_changes
                        .entry(format!("{stance:?}"))
                        .or_default() += 1;
                }
                SimEvent::TermsOffered { .. } => self.offers += 1,
                SimEvent::TermsResolved {
                    accepted: true,
                    kind: TermsKind::Peace,
                    subject_id,
                    other_id,
                    tick,
                    ..
                } => {
                    self.accepted_peace += 1;
                    let parties = [*subject_id, *other_id];
                    let until = world.players[subject_id].truces[other_id] as u32;
                    self.first_peace.get_or_insert((*tick, parties, until));
                    assert!(until > *tick);
                    assert_eq!(
                        world.players[subject_id].stance(*other_id),
                        DiplomaticStance::Neutral
                    );
                    if let Some(watch) = Watch::at_peace(world, *tick, parties, until) {
                        self.counterweights.push(watch);
                    }
                }
                SimEvent::TermsResolved { accepted: true, .. } => self.accepted_other += 1,
                _ => {}
            }
        }
        for watch in &mut self.counterweights {
            let rival = &world.players[&watch.rival];
            for (i, id) in watch.parties.iter().enumerate() {
                if let Some(&hit) = rival.last_visible_attacks.get(id)
                    && watch.signed < hit
                    && hit < watch.until
                {
                    watch.first_visible_hits[i].get_or_insert(hit);
                }
            }
        }
    }
}

fn advance(engine: &mut Engine) {
    engine.world_mut().events.clear();
    engine.step(&[]);
}

// Use exactly the history retained for a local player, not synthetic events
// inferred from the disappearance of buildings in a fogged player view.
fn neighborhoods(world: &World) -> Vec<QuarterView> {
    let city = world.residents.as_ref().unwrap();
    (0..CIVS.len() as i32)
        .map(|i| city.local_view(world, i).quarters)
        .collect()
}

// Report the fog-filtered list separately from the observer's actual flag
// count. The latter is by garrison, not discounted or grouped by overlord.
fn census(world: &World, audit: &Audit) {
    let flags = world.region_views(-1).unwrap();
    let ratings = world.power_ratings();
    let rows: Vec<_> = world
        .players
        .iter()
        .map(|(&id, p)| {
            let known = world.region_views(id).unwrap().len();
            let held = flags
                .iter()
                .filter(|r| r.controller_player_id == Some(id))
                .count();
            [known as i32, held as i32, p.population, ratings[&id].total]
        })
        .collect();
    println!(
        "{}",
        json!({"tick": world.tick, "flags": flags.len(),
        "known_held_pop_power":rows, "offers":audit.offers, "peace":audit.accepted_peace})
    );
}

#[test]
#[ignore = "six-seat long match, autonomous save fork and full command replay"]
fn diplomacy_and_trade_from_lobby_to_verdict() {
    single_threaded(|| {
        let seed = std::env::var("EMPIRE_REALMS_SEED").map_or(1000, |v| v.parse().unwrap());
        let limit =
            std::env::var("EMPIRE_REALMS_TICKS").map_or(60 * 60 * SIM_TPS, |v| v.parse().unwrap());
        assert!(limit >= 2);
        let reveal = match std::env::var("EMPIRE_REALMS_REVEAL").as_deref() {
            Ok("normal") | Err(std::env::VarError::NotPresent) => RevealMode::Normal,
            Ok("explored") => RevealMode::Explored,
            _ => panic!("expected normal or explored"),
        };
        let rotation = std::env::var("EMPIRE_REALMS_ROTATE").map_or(0, |v| v.parse().unwrap());
        let (registry, mut game) = open(seed, reveal, rotation);
        let civs: Vec<_> = game
            .world()
            .config
            .players
            .iter()
            .map(|p| p.civ_id.clone())
            .collect();
        println!(
            "{}",
            json!({"seed":seed, "reveal":reveal, "rotation":rotation, "civs":civs})
        );
        let mut audit = Audit::default();
        let mut fork = None;
        let mut fork_start = None;
        let mut verified = 0;
        while game.world().tick < limit
            && game.world().game_over.is_none()
            && !game.world().all_players_defeated
        {
            advance(&mut game);
            let w = game.world();
            audit.record(w);
            if w.tick == 5 * 60 * SIM_TPS
                || w.tick.is_multiple_of(10 * 60 * SIM_TPS)
                || w.game_over.is_some()
                || w.all_players_defeated
                || w.tick == limit
            {
                census(w, &audit);
            }
            if let Some(copy) = &mut fork {
                advance(copy);
                assert_eq!(
                    copy.take_replay_commands(),
                    game.take_replay_commands(),
                    "tick {}",
                    game.world().tick
                );
                verified += 1;
                if verified == 30 * SIM_TPS
                    || game.world().game_over.is_some()
                    || game.world().all_players_defeated
                    || game.world().tick == limit
                {
                    assert_eq!(copy.state_hash(), game.state_hash());
                    assert_eq!(neighborhoods(copy.world()), neighborhoods(game.world()));
                    fork = None;
                }
            } else if fork_start.is_none()
                && (audit.accepted_peace > 0 || w.tick >= (limit / 2).min(8 * 60 * SIM_TPS))
            {
                fork_start = Some(w.tick);
                let bytes = rmp_serde::to_vec_named(&game.capture_save().unwrap()).unwrap();
                let image = rmp_serde::from_slice(&bytes).unwrap();
                let copy = Engine::from_save(registry.clone(), image).unwrap();
                assert_eq!(copy.state_hash(), game.state_hash());
                fork = Some(copy);
            }
        }
        let w = game.world();
        let tape = game.export_replay().unwrap();
        println!(
            "{}",
            json!({
                "seed":seed, "reveal":reveal, "rotation":rotation, "civs":civs, "ticks":w.tick, "result":w.game_over,
                "hash": format!("{:08x}",game.state_hash()), "audit":audit, "fork":fork_start,
                "verified_ai_ticks":verified, "batches":tape.command_log.len(),
                "quarters": neighborhoods(w).into_iter().map(|q| json!(q)["history"].take()).collect::<Vec<_>>(),
            })
        );
        assert!(verified > 0);
        let mut replay = open_replay(registry, w.config.map.clone(), &tape).unwrap();
        replay.install_gameplay_systems();
        play_replay(&mut replay, &tape, w.tick).unwrap();
        assert_eq!(replay.state_hash(), game.state_hash());
        assert_eq!(replay.world().game_over, w.game_over);
        assert_eq!(neighborhoods(replay.world()), neighborhoods(w));
        println!(
            "Verified {} command replay checkpoints and final hash",
            tape.checksums.len()
        );
    });
}
