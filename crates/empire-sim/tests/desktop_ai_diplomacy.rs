#[path = "desktop_ai_military/fixture.rs"]
mod fixture;

use std::{
    collections::{BTreeMap, BTreeSet},
    error::Error,
    path::PathBuf,
    sync::Arc,
    time::Instant,
};

use empire_contracts::generated::{
    DiplomaticOffer, SIM_TPS, SimCommand, SimEvent, TickCommandBundle,
};
use empire_sim::{
    content::ContentRegistry,
    desktop_ai::{diplomacy, military},
    engine::{Engine, MatchConfig},
    regiments::config::RegimentRules,
};
use serde::Serialize;

const LIMIT: u32 = 45 * 60 * SIM_TPS;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Report {
    ticks: u32,
    hash: u32,
    proposed: usize,
    offered: usize,
    responded: usize,
    responses_handled: usize,
    settlements: Vec<(u32, DiplomaticOffer)>,
    cessions: usize,
    installments: Vec<SimEvent>,
    regions: Vec<empire_contracts::generated::RegionView>,
    weariness: Vec<(i32, i32)>,
    p50_us: [u128; 4],
    p99_us: [u128; 4],
}

fn play(
    registry: Arc<ContentRegistry>,
    config: MatchConfig,
    rules: &RegimentRules,
    limit: u32,
) -> Result<(Report, Vec<TickCommandBundle>), Box<dyn Error>> {
    let mut engine = Engine::new_live(registry, config)?;
    let mut diplomats: [diplomacy::Controller; 4] = Default::default();
    let mut armies: [military::Controller; 4] = Default::default();
    let mut tape = Vec::new();
    let mut samples: [Vec<u128>; 4] = Default::default();
    while engine.world().tick < limit && engine.world().game_over.is_none() {
        let tick = engine.world().tick;
        let views: Vec<_> = armies
            .iter()
            .enumerate()
            .filter(|(seat, army)| army.should_decide(tick, *seat as i32))
            .filter_map(|(seat, _)| engine.player_view(seat as i32))
            .collect();
        let jobs = armies
            .iter_mut()
            .enumerate()
            .filter_map(|(seat, army)| {
                views
                    .iter()
                    .find(|view| view.player_id == seat as i32)
                    .map(|view| military::SeatJob {
                        controller: army,
                        view,
                    })
            })
            .collect();
        let mut orders: Vec<_> = military::for_seats(jobs, |army, view| army.decide(view, rules))
            .into_iter()
            .flat_map(|(_, orders)| orders.commands)
            .collect();
        for (seat, diplomat) in diplomats.iter_mut().enumerate() {
            if diplomat.should_decide(tick, seat as i32) {
                let view = engine.player_view(seat as i32).expect("active seat view");
                let start = Instant::now();
                let diplomacy = diplomat.decide(&view);
                samples[seat].push(start.elapsed().as_nanos());
                orders.extend(diplomacy);
            }
        }
        engine.step(&orders);
        if !orders.is_empty() {
            tape.push(TickCommandBundle {
                tick,
                commands: orders,
            });
        }
    }
    Ok((report(&engine, &tape, &mut samples), tape))
}

fn report(engine: &Engine, tape: &[TickCommandBundle], samples: &mut [Vec<u128>; 4]) -> Report {
    let mut proposed = 0;
    let mut responses = BTreeMap::new();
    for batch in tape {
        for command in &batch.commands {
            match command {
                SimCommand::ProposeTerms { .. } => proposed += 1,
                SimCommand::RespondTerms {
                    offer_id, accept, ..
                } => {
                    assert!(
                        responses.insert((batch.tick, *offer_id), *accept).is_none(),
                        "duplicate response"
                    );
                }
                _ => {}
            }
        }
    }
    let responded = responses.len();
    let mut offers = BTreeMap::<i32, &DiplomaticOffer>::new();
    let mut settlements = Vec::new();
    let mut cessions = 0;
    let mut payers = BTreeSet::new();
    let mut installments = Vec::new();
    for event in &engine.world().events {
        match event {
            SimEvent::TermsOffered { offer, .. } => {
                offers.insert(offer.id, offer);
            }
            SimEvent::TermsResolved {
                tick,
                offer_id,
                subject_id,
                other_id,
                accepted,
                ..
            } => {
                if let Some(expected) = responses.remove(&(*tick, *offer_id)) {
                    assert_eq!(
                        expected, *accepted,
                        "response {offer_id} was rejected at {tick}"
                    );
                }
                if *accepted {
                    let offer = offers[offer_id];
                    if let Some(terms) = &offer.regional_terms {
                        cessions += terms.cede_region_ids.as_ref().map_or(0, Vec::len);
                        if terms.tribute_by_region.is_some() {
                            payers.insert((*subject_id, *other_id));
                        }
                        settlements.push((*tick, offer.clone()));
                    }
                }
            }
            SimEvent::TributeSent {
                from_player_id,
                to_player_id,
                ..
            } if payers.contains(&(*from_player_id, *to_player_id)) => {
                installments.push(event.clone());
            }
            _ => {}
        }
    }
    let mut p50_us = [0; 4];
    let mut p99_us = [0; 4];
    for (seat, times) in samples
        .iter_mut()
        .enumerate()
        .filter(|(_, times)| !times.is_empty())
    {
        times.sort_unstable();
        let at = |percent: usize| times[(times.len() * percent).div_ceil(100) - 1] / 1000;
        p50_us[seat] = at(50);
        p99_us[seat] = at(99);
    }
    Report {
        ticks: engine.world().tick,
        hash: engine.state_hash(),
        proposed,
        offered: offers.len(),
        responded,
        responses_handled: responded - responses.len(),
        settlements,
        cessions,
        installments,
        regions: engine.world().region_views(-1).unwrap_or_default(),
        weariness: engine
            .world()
            .players
            .iter()
            .map(|(&id, player)| (id, player.war_weariness))
            .collect(),
        p50_us,
        p99_us,
    }
}

fn replay(
    registry: Arc<ContentRegistry>,
    config: MatchConfig,
    tape: &[TickCommandBundle],
    ticks: u32,
) -> Result<u32, Box<dyn Error>> {
    let mut engine = Engine::new_live(registry, config)?;
    let mut tape = tape.iter().peekable();
    while engine.world().tick < ticks {
        let orders = if tape
            .peek()
            .is_some_and(|batch| batch.tick == engine.world().tick)
        {
            tape.next()
                .expect("recorded command batch")
                .commands
                .as_slice()
        } else {
            &[]
        };
        engine.step(orders);
    }
    Ok(engine.state_hash())
}

#[test]
#[ignore = "five Blackwood military and diplomatic matches with two fixed-tape replays"]
fn diplomacy_blackwood_five_seeds() -> Result<(), Box<dyn Error>> {
    let registry = Arc::new(ContentRegistry::from_json(fixture::REGISTRY)?);
    let map = fixture::authored_map()?;
    let rules = RegimentRules::from_registry(&registry)?;
    let selected = std::env::var("EMPIRE_P3_SEED")
        .ok()
        .map(|seed| seed.parse::<i64>())
        .transpose()?;
    let limit = std::env::var("EMPIRE_P3_TICKS")
        .ok()
        .map(|ticks| ticks.parse::<u32>())
        .transpose()?
        .unwrap_or(LIMIT);
    let folder = std::env::var_os("EMPIRE_P3_OUT").map(PathBuf::from);
    if let Some(folder) = &folder {
        std::fs::create_dir_all(folder)?;
    }
    let configs: Vec<_> = (1..=5)
        .filter(|&seed| selected.is_none_or(|selected| selected == seed))
        .map(|seed| fixture::config(&registry, &map, &rules, seed))
        .collect::<Result<_, _>>()?;
    let reports = std::thread::scope(|scope| {
        let jobs: Vec<_> = configs
            .into_iter()
            .map(|config| {
                let registry = Arc::clone(&registry);
                let rules = &rules;
                let folder = folder.as_deref();
                scope.spawn(move || {
                    run_seed(
                        registry,
                        config,
                        rules,
                        limit,
                        folder,
                        selected.unwrap_or(2),
                    )
                    .map_err(|error| error.to_string())
                })
            })
            .collect();
        jobs.into_iter()
            .map(|job| job.join().expect("Blackwood seed worker"))
            .collect::<Result<Vec<_>, _>>()
    })?;
    if selected.is_none() && limit == LIMIT {
        let wars = reports
            .iter()
            .filter(|report| !report.settlements.is_empty())
            .count();
        let cessions: usize = reports.iter().map(|report| report.cessions).sum();
        let payments: usize = reports.iter().map(|report| report.installments.len()).sum();
        assert!(
            wars >= 3 && cessions > 0 && payments > 0,
            "settled seeds {wars}, cessions {cessions}, paid {payments}"
        );
    }
    Ok(())
}

fn run_seed(
    registry: Arc<ContentRegistry>,
    config: MatchConfig,
    rules: &RegimentRules,
    limit: u32,
    folder: Option<&std::path::Path>,
    replay_seed: i64,
) -> Result<Report, Box<dyn Error>> {
    let seed = config.seed;
    let (report, tape) = play(Arc::clone(&registry), config.clone(), rules, limit)?;
    println!(
        "seed {seed} tick {} hash {:08x} terms {}/{} responses {}/{} settlements {} cessions {} paid {} p99-us {:?}",
        report.ticks,
        report.hash,
        report.offered,
        report.proposed,
        report.responses_handled,
        report.responded,
        report.settlements.len(),
        report.cessions,
        report.installments.len(),
        report.p99_us,
    );
    if let Some(folder) = folder {
        std::fs::write(
            folder.join(format!("seed-{seed}.json")),
            serde_json::to_vec_pretty(&report)?,
        )?;
        std::fs::write(
            folder.join(format!("seed-{seed}-tape.json")),
            serde_json::to_vec(&serde_json::json!({"config":config,"commands":tape}))?,
        )?;
    }
    assert_eq!(
        report.offered, report.proposed,
        "silently rejected proposal for seed {seed}"
    );
    assert_eq!(
        report.responses_handled, report.responded,
        "silently rejected response for seed {seed}"
    );
    assert!(report.p99_us.into_iter().all(|p99| p99 < 500));
    if limit == LIMIT && seed == replay_seed {
        let run = || {
            replay(Arc::clone(&registry), config.clone(), &tape, report.ticks)
                .map_err(|error| error.to_string())
        };
        let (one, two) = std::thread::scope(|scope| {
            let one = scope.spawn(&run);
            let two = run();
            (one.join().expect("fixed-tape replay worker"), two)
        });
        assert_eq!([one?, two?], [report.hash; 2]);
        println!(
            "seed {seed} two fixed-tape replays matched {:08x}",
            report.hash
        );
    }
    Ok(report)
}
