#[path = "desktop_ai_military/fixture.rs"]
mod fixture;

use std::{
    collections::{BTreeMap, BTreeSet},
    error::Error,
    path::PathBuf,
    sync::Arc,
    time::Instant,
};

use empire_contracts::generated::{RegimentState, SIM_TPS, SimEvent, TickCommandBundle};
use empire_sim::{
    content::ContentRegistry,
    desktop_ai::military::{Controller, Retreat, SeatJob, for_seats},
    engine::{Engine, MatchConfig},
    regiments::config::RegimentRules,
};
use serde::Serialize;

const LIMIT: u32 = 45 * 60 * SIM_TPS;

#[test]
fn military_beats_stagger_pairs_and_restore_the_same_schedule() -> Result<(), Box<dyn Error>> {
    let controller = Controller::default();
    let restored: Controller = serde_json::from_slice(&serde_json::to_vec(&controller)?)?;
    for tick in 0..32 {
        let active: Vec<_> = (0..4)
            .filter(|&seat| controller.should_decide(tick, seat))
            .collect();
        assert!(active.is_empty() || active == [0, 2] || active == [1, 3]);
        assert_eq!(
            active,
            (0..4)
                .filter(|&seat| restored.should_decide(tick, seat))
                .collect::<Vec<_>>()
        );
    }
    Ok(())
}

#[derive(Debug, Serialize)]
#[serde(rename_all = "camelCase")]
struct Report {
    seed: i64,
    ticks: u32,
    hash: u32,
    victory: Option<SimEvent>,
    camps: Vec<(u32, u32)>,
    captures: Vec<(u32, String, i32)>,
    retreats: Vec<(u32, i32, Retreat)>,
    idle_max_ticks: [u32; 4],
    p50_us: [u128; 4],
    p99_us: [u128; 4],
}

fn percentiles(samples: &mut [u128]) -> (u128, u128) {
    if samples.is_empty() {
        return (0, 0);
    }
    samples.sort_unstable();
    let at = |percent: usize| samples[(samples.len() * percent).div_ceil(100) - 1] / 1000;
    (at(50), at(99))
}

fn play(
    registry: Arc<ContentRegistry>,
    rules: &RegimentRules,
    config: MatchConfig,
    limit: u32,
) -> Result<(Report, Vec<TickCommandBundle>), Box<dyn Error>> {
    let seed = config.seed;
    let mut game = Engine::new_live(registry, config)?;
    let mut brains: [Controller; 4] = Default::default();
    let mut samples: [Vec<u128>; 4] = Default::default();
    let mut idle_since = BTreeMap::<i32, u32>::new();
    let mut report = Report {
        seed,
        ticks: 0,
        hash: 0,
        victory: None,
        camps: Vec::new(),
        captures: Vec::new(),
        retreats: Vec::new(),
        idle_max_ticks: [0; 4],
        p50_us: [0; 4],
        p99_us: [0; 4],
    };
    let mut tape = Vec::new();
    let mut neutral_camps: BTreeSet<_> = game
        .world()
        .entities
        .iter()
        .filter(|e| e.owner_id == -1 && e.def_id == "outpost")
        .map(|e| e.id)
        .collect();
    let mut owners: BTreeMap<_, _> = game
        .world()
        .region_views(-1)
        .unwrap_or_default()
        .into_iter()
        .map(|r| (r.id, r.owner_player_id))
        .collect();
    while game.world().tick < limit && game.world().game_over.is_none() {
        let tick = game.world().tick;
        let views: Vec<_> = brains
            .iter()
            .enumerate()
            .map(|(seat, brain)| {
                brain
                    .should_decide(tick, seat as i32)
                    .then(|| game.player_view(seat as i32))
                    .flatten()
            })
            .collect();
        let jobs = brains
            .iter_mut()
            .zip(&views)
            .rev()
            .filter_map(|(controller, view)| view.as_ref().map(|view| SeatJob { controller, view }))
            .collect();
        let choices = for_seats(jobs, |brain, view| {
            let now = Instant::now();
            let decision = brain.decide(view, rules);
            (decision, now.elapsed().as_nanos())
        });
        assert!(choices.windows(2).all(|pair| pair[0].0 < pair[1].0));
        let mut commands = Vec::new();
        for (owner, (decision, elapsed)) in choices {
            let seat = owner as usize;
            let view = views[seat]
                .as_ref()
                .expect("decision only for a visible seat");
            samples[seat].push(elapsed);
            report.retreats.extend(
                decision
                    .retreats
                    .into_iter()
                    .map(|retreat| (tick, owner, retreat)),
            );
            let own: BTreeSet<_> = view
                .own_entities
                .iter()
                .filter_map(|e| e.regiment_id)
                .collect();
            for group in view.regiments.iter().filter(|r| own.contains(&r.id)) {
                if group.state == RegimentState::Idle && !decision.stationed.contains(&group.id) {
                    let since = *idle_since.entry(group.id).or_insert(tick);
                    report.idle_max_ticks[seat] = report.idle_max_ticks[seat].max(tick - since);
                } else {
                    idle_since.remove(&group.id);
                }
            }
            commands.extend(decision.commands);
        }
        game.step(&commands);
        if !commands.is_empty() {
            tape.push(TickCommandBundle { tick, commands });
        }
        if tick.is_multiple_of(20) {
            let world = game.world();
            neutral_camps.retain(|&id| {
                if world.entities.get(id).is_none_or(|e| e.hp <= 0) {
                    report.camps.push((tick, id));
                    false
                } else {
                    true
                }
            });
            for district in world.region_views(-1).unwrap_or_default() {
                if let Some(owner) = district.owner_player_id
                    && owners.get(&district.id) != Some(&Some(owner))
                {
                    report.captures.push((tick, district.id.clone(), owner));
                }
                owners.insert(district.id, district.owner_player_id);
            }
        }
    }
    report.ticks = game.world().tick;
    report.hash = game.state_hash();
    report.victory = game.world().game_over.clone();
    for (index, data) in samples.iter_mut().enumerate() {
        (report.p50_us[index], report.p99_us[index]) = percentiles(data);
    }
    Ok((report, tape))
}

fn replay(
    registry: Arc<ContentRegistry>,
    config: MatchConfig,
    tape: &[TickCommandBundle],
    ticks: u32,
) -> Result<u32, Box<dyn Error>> {
    let mut game = Engine::new_live(registry, config)?;
    let mut tape = tape.iter().peekable();
    while game.world().tick < ticks {
        let orders = if tape
            .peek()
            .is_some_and(|bundle| bundle.tick == game.world().tick)
        {
            tape.next().expect("orders at boundary").commands.as_slice()
        } else {
            &[][..]
        };
        game.step(orders);
    }
    Ok(game.state_hash())
}

#[test]
#[ignore = "five four-seat Blackwood military matches with a 45-minute simulation cap"]
fn military_blackwood_five_seeds() -> Result<(), Box<dyn Error>> {
    let registry = Arc::new(ContentRegistry::from_json(fixture::REGISTRY)?);
    let map = fixture::authored_map()?;
    let rules = RegimentRules::from_registry(&registry)?;
    let selected = std::env::var("EMPIRE_P2_SEED")
        .ok()
        .map(|s| s.parse::<i64>())
        .transpose()?;
    let limit = std::env::var("EMPIRE_P2_TICKS")
        .ok()
        .map(|s| s.parse::<u32>())
        .transpose()?
        .unwrap_or(LIMIT);
    let folder = std::env::var_os("EMPIRE_P2_OUT").map(PathBuf::from);
    if let Some(folder) = &folder {
        std::fs::create_dir_all(folder)?;
    }
    let (mut camps, mut captures, mut retreats) = (0, 0, 0);
    let mut passed = true;
    for seed in (1..=5).filter(|&s| selected.is_none_or(|o| o == s)) {
        let config = fixture::config(&registry, &map, &rules, seed)?;
        let (report, tape) = play(Arc::clone(&registry), &rules, config.clone(), limit)?;
        println!(
            "seed {} tick {} hash {:08x} camps {} captures {} retreats {} idle {:?} p50-us {:?} p99-us {:?}",
            seed,
            report.ticks,
            report.hash,
            report.camps.len(),
            report.captures.len(),
            report.retreats.len(),
            report.idle_max_ticks,
            report.p50_us,
            report.p99_us
        );
        if let Some(folder) = &folder {
            std::fs::write(
                folder.join(format!("seed-{seed}.json")),
                serde_json::to_vec_pretty(&report)?,
            )?;
            std::fs::write(
                folder.join(format!("seed-{seed}-tape.json")),
                serde_json::to_vec(&serde_json::json!({"config":config,"commands":tape}))?,
            )?;
        }
        if limit != LIMIT {
            continue;
        }
        camps += report.camps.len();
        captures += report.captures.len();
        retreats += report.retreats.len();
        passed &= report
            .idle_max_ticks
            .into_iter()
            .all(|idle| idle <= 60 * SIM_TPS)
            && report.p99_us.into_iter().all(|p99| p99 < 500);
        if seed == selected.unwrap_or(1) {
            let (repeat, repeat_tape) = play(Arc::clone(&registry), &rules, config.clone(), limit)?;
            assert_eq!(
                report.hash, repeat.hash,
                "independent military decisions diverged"
            );
            assert_eq!(
                tape, repeat_tape,
                "parallel seat reduction changed the tape"
            );
            for _ in 0..2 {
                assert_eq!(
                    report.hash,
                    replay(Arc::clone(&registry), config.clone(), &tape, report.ticks)?
                );
            }
        }
    }
    if limit == LIMIT {
        if selected.is_none() {
            assert!(
                camps >= 3 && captures >= 5 && retreats >= 3,
                "camps {camps}, captures {captures}, retreats {retreats}"
            );
        }
        assert!(passed, "an idle or decision-time limit was exceeded");
    }
    Ok(())
}
