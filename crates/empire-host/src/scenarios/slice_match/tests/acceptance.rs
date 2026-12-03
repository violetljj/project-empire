mod profile;
mod raid;
mod pool {
    include!(concat!(
        env!("CARGO_MANIFEST_DIR"),
        "/../empire-sim/tests/support/long_matches.rs"
    ));
}

use std::{
    collections::{BTreeMap, BTreeSet, VecDeque},
    error::Error,
    io,
    path::{Path, PathBuf},
    sync::{Arc, Mutex},
    time::Instant,
};

use empire_contracts::generated::{
    DiplomaticOffer, MapDocument, RegimentArchetype, ReplayDocument, ResourceType, SIM_TPS,
    SimCommandSetDelegationModule as Module, SimEvent,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, World, open_replay, play_replay},
    regiments::RegimentRules,
};
use serde::Serialize;

use crate::replay::FileSaves;

use super::{SeatTiming, TEST_REGISTRY, opening, toggle};
use raid::Raid;

const MINUTE: u32 = 60 * SIM_TPS;
const RAID_AT: u32 = 8 * MINUTE;
const LIMIT: u32 = 45 * MINUTE;
const SAMPLE_EVERY: u32 = 10 * SIM_TPS;
const VICTIM: i32 = 0;

#[derive(Clone, Copy, Debug, Default, Serialize)]
struct Production {
    food: i32,
    gold: i32,
}

impl Production {
    fn since(self, before: Self) -> Self {
        Self {
            food: self.food - before.food,
            gold: self.gold - before.gold,
        }
    }

    fn has_baseline(self) -> bool {
        self.food > 0 || self.gold > 0
    }

    fn restored_from(self, baseline: Self) -> bool {
        baseline.has_baseline()
            && (baseline.food <= 0 || self.food * 5 >= baseline.food * 4)
            && (baseline.gold <= 0 || self.gold * 5 >= baseline.gold * 4)
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct ResultRow {
    seed: i64,
    ticks: u32,
    hash: u32,
    victory: Option<SimEvent>,
    army_and_city_losses: usize,
    settlements: Vec<DiplomaticOffer>,
    installments: usize,
    cessations: usize,
    rejected: Vec<SimEvent>,
    raid: Raid,
    p50_ns: [u128; 3],
    p99_ns: [u128; 3],
    active_beat_p50_ns: [u128; 3],
    active_beat_p99_ns: [u128; 3],
}

fn terms(events: &[SimEvent]) -> (Vec<DiplomaticOffer>, usize, usize) {
    let mut offers = BTreeMap::new();
    let mut paid = BTreeSet::<i32>::new();
    let mut signed = BTreeMap::new();
    let mut by_payment = BTreeMap::new();
    let mut installments = 0;
    let mut cessions = 0;
    for event in events {
        match event {
            SimEvent::TermsOffered { offer, .. } => {
                offers.insert(offer.id, offer);
            }
            SimEvent::TermsResolved {
                offer_id,
                subject_id,
                other_id,
                accepted: true,
                ..
            } => {
                if let Some(&offer) = offers.get(offer_id)
                    && let Some(regional) = offer.regional_terms.as_ref()
                {
                    if let Some(ids) = &regional.cede_region_ids {
                        cessions += ids.len();
                    }
                    for payment in regional.tribute_by_region.iter().flatten() {
                        by_payment
                            .entry((*subject_id, *other_id, payment.gold))
                            .or_insert_with(BTreeSet::new)
                            .insert(*offer_id);
                    }
                    signed.insert(*offer_id, offer.clone());
                }
            }
            SimEvent::TributeSent {
                from_player_id,
                to_player_id,
                resource: ResourceType::Gold,
                net_amount,
                ..
            } if *net_amount > 0
                && let Some(ids) =
                    by_payment.get(&(*from_player_id, *to_player_id, *net_amount)) =>
            {
                installments += 1;
                paid.extend(ids.iter().copied());
            }
            _ => {}
        }
    }
    signed.retain(|id, offer| {
        paid.contains(id)
            || offer
                .regional_terms
                .as_ref()
                .and_then(|terms| terms.cede_region_ids.as_ref())
                .is_some_and(|regions| !regions.is_empty())
    });
    (signed.into_values().collect(), cessions, installments)
}

fn live_totals(world: &World, extras: Production) -> Production {
    let stock = &world
        .analytics
        .as_ref()
        .expect("slice analytics")
        .seat_totals(VICTIM)
        .expect("player seat")
        .resources_collected;
    Production {
        food: stock.food + extras.food,
        gold: stock.gold + extras.gold,
    }
}

enum Job {
    Match(i64),
    Replay(Box<Tape>),
}

struct Tape {
    seed: i64,
    end_tick: u32,
    hash: u32,
    registry: Arc<ContentRegistry>,
    map: Arc<MapDocument>,
    doc: ReplayDocument,
}

impl Tape {
    fn verify(self) -> Result<(), io::Error> {
        let mut engine =
            open_replay(self.registry, (*self.map).clone(), &self.doc).map_err(io::Error::other)?;
        engine.install_gameplay_systems();
        play_replay(&mut engine, &self.doc, self.end_tick).map_err(io::Error::other)?;
        assert_eq!(engine.state_hash(), self.hash, "seed {} replay", self.seed);
        eprintln!("seed {} replay reproduced {:08x}", self.seed, self.hash);
        Ok(())
    }
}

fn play(
    folder: &Path,
    seed: i64,
    limit: u32,
    scripted_raid: bool,
    recovery_only: bool,
    replay: bool,
    profile: Option<&profile::Profile>,
) -> Result<(ResultRow, Option<Job>), Box<dyn Error>> {
    let (registry, config) = opening(TEST_REGISTRY, seed)?;
    let registry = Arc::new(registry);
    let rules = RegimentRules::from_registry(&registry)?;
    let regiment_def = &rules.profile(RegimentArchetype::LightCavalry).def_id;
    let mut engine = Engine::new_live(Arc::clone(&registry), config)?;
    if let Some(profile) = profile {
        profile.install(&mut engine);
    }
    let start_orders = [Module::Economy, Module::Military, Module::Diplomacy]
        .map(|module| toggle(VICTIM, module, true));
    let times: [Mutex<SeatTiming>; 3] = Default::default();
    let sample = |seat: i32, before: bool| {
        let now = Instant::now();
        let mut timing = times[seat as usize].lock().expect("seat timing");
        if before {
            timing.start = Some(now);
        } else {
            let start = timing.start.take().expect("decision start");
            timing.nanos.push((now - start).as_nanos());
            if let Some(profile) = profile {
                profile.decision(seat as usize, start, now);
            }
        }
    };
    let mut raid = Raid::default();
    let mut special_production = Production::default();
    let mut windows = VecDeque::new();
    let mut first_event = engine.world().events.len();
    while engine.world().tick < limit
        && engine.world().game_over.is_none()
        && (!recovery_only || engine.world().tick < raid.recovery_stop())
    {
        let old_tick = engine.world().tick;
        let orders = if old_tick == 0 {
            start_orders.to_vec()
        } else if scripted_raid {
            raid.commands(engine.world(), regiment_def)
        } else {
            Vec::new()
        };
        if let Some(profile) = profile {
            profile.start_tick();
        }
        engine.step_with_ai_observer(&orders, &sample);
        if let Some(profile) = profile {
            profile.end_tick();
        }
        let world = engine.world();
        if world.tick != old_tick + 1 {
            return Err(io::Error::other(format!("seed {seed} stalled at tick {old_tick}")).into());
        }
        let events = &world.events[first_event..];
        first_event += events.len();
        for event in events {
            match event {
                SimEvent::HerdSlaughtered {
                    player_id: VICTIM,
                    food,
                    ..
                } => special_production.food += food,
                SimEvent::EstateTithePaid {
                    player_id: VICTIM,
                    resource: ResourceType::Gold,
                    amount,
                    ..
                } => {
                    special_production.gold += amount;
                }
                _ => {}
            }
        }
        raid.observe_attack(world, events);
        if scripted_raid
            && world.tick.is_multiple_of(SAMPLE_EVERY)
            && (MINUTE..=raid.recovery_deadline()).contains(&world.tick)
        {
            let total = live_totals(world, special_production);
            windows.push_back((world.tick, total));
            if let Some(&(earlier, baseline)) = windows.front()
                && world.tick - earlier == MINUTE
            {
                let rate = total.since(baseline);
                windows.pop_front();
                if world.tick == RAID_AT {
                    raid.before = rate;
                } else if world.tick > RAID_AT {
                    raid.observe_output(world.tick, rate);
                }
            }
        }
    }
    let world = engine.world();
    let (settlements, cessations, installments) = terms(&world.events);
    let mut row = ResultRow {
        seed,
        ticks: world.tick,
        hash: engine.state_hash(),
        victory: world.game_over.clone(),
        army_and_city_losses: world
            .events
            .iter()
            .filter(|event| {
                matches!(
                    event,
                    SimEvent::EntityDied {
                        owner_id: 0..=2,
                        ..
                    }
                )
            })
            .count(),
        settlements,
        installments,
        cessations,
        raid,
        rejected: world
            .events
            .iter()
            .filter(|event| matches!(event, SimEvent::CommandRejected { .. }))
            .cloned()
            .collect(),
        p50_ns: [0; 3],
        p99_ns: [0; 3],
        active_beat_p50_ns: [0; 3],
        active_beat_p99_ns: [0; 3],
    };
    for (seat, timing) in times.into_iter().enumerate() {
        let mut active = timing.into_inner().expect("seat timing").nanos;
        if active.is_empty() {
            continue;
        }
        active.sort_unstable();
        let upper = |pct: usize, len: usize| (len * pct).div_ceil(100);
        row.active_beat_p50_ns[seat] = active[upper(50, active.len()) - 1];
        row.active_beat_p99_ns[seat] = active[upper(99, active.len()) - 1];
        let all = world.tick as usize;
        let inactive = all.saturating_sub(active.len());
        let percentile = |p| {
            upper(p, all)
                .checked_sub(inactive + 1)
                .map_or(0, |at| active[at])
        };
        row.p50_ns[seat] = percentile(50);
        row.p99_ns[seat] = percentile(99);
    }
    let doc = engine.export_replay()?;
    FileSaves::write_replay(&folder.join(format!("seed-{seed}.replay.json")), &doc)?;
    FileSaves::write(
        &folder.join(format!("seed-{seed}.map.json")),
        &serde_json::to_vec(&*world.map)?,
    )?;
    FileSaves::write(
        &folder.join(format!("seed-{seed}.json")),
        &serde_json::to_vec_pretty(&row)?,
    )?;
    eprintln!(
        "seed {seed} {} ticks {:08x} {} settlements, {} cessions, {} payments, {} rejects, raid contact {:?} and {} hits, gross {}/{}, recovery {:?}, active p99 ns {:?}",
        row.ticks,
        row.hash,
        row.settlements.len(),
        row.cessations,
        row.installments,
        row.rejected.len(),
        row.raid.first_contact,
        row.raid.damaged.len(),
        row.raid.before.food,
        row.raid.before.gold,
        row.raid.restored_at,
        row.active_beat_p99_ns,
    );
    let follow_up = replay.then(|| {
        Job::Replay(Box::new(Tape {
            seed,
            end_tick: world.tick,
            hash: row.hash,
            registry,
            map: Arc::clone(&world.map),
            doc,
        }))
    });
    Ok((row, follow_up))
}

#[test]
#[ignore = "ten scripted raids through the recovery window; full runs also verify two replays"]
fn ten_unattended_matches() -> Result<(), Box<dyn Error>> {
    run_suite(true)
}

#[test]
#[ignore = "ten matched Blackwood games with only AI combat and diplomacy"]
fn ten_autonomous_terms_matches() -> Result<(), Box<dyn Error>> {
    run_suite(false)
}

fn run_suite(scripted_raid: bool) -> Result<(), Box<dyn Error>> {
    let explicit_limit = std::env::var("EMPIRE_P5_TICKS")
        .ok()
        .map(|s| s.parse::<u32>())
        .transpose()?;
    let recovery_only = scripted_raid && explicit_limit.is_none();
    let limit = explicit_limit.unwrap_or(LIMIT);
    let target = std::env::var_os("EMPIRE_P5_OUT")
        .map(PathBuf::from)
        .unwrap_or_else(|| {
            let folder = if !scripted_raid {
                "autonomous"
            } else if recovery_only {
                "raid"
            } else {
                "full-raid"
            };
            Path::new(env!("CARGO_MANIFEST_DIR"))
                .join("../../tmp/task-260")
                .join(folder)
        });
    std::fs::create_dir_all(&target)?;
    let selected = std::env::var("EMPIRE_P5_SEED")
        .ok()
        .map(|s| s.parse::<i64>())
        .transpose()?;
    let jobs: Vec<_> = (1000..1010)
        .filter(|seed| selected.is_none_or(|s| *seed == s))
        .map(Job::Match)
        .collect();
    assert!(!jobs.is_empty(), "no requested Blackwood seed");
    let mut rows = pool::run_matches(jobs, |job| {
        empire_sim::batch::single_threaded(|| match job {
            Job::Match(seed) => {
                let replay = scripted_raid
                    && !recovery_only
                    && limit == LIMIT
                    && [1000, 1004].contains(&seed);
                match play(
                    &target,
                    seed,
                    limit,
                    scripted_raid,
                    recovery_only,
                    replay,
                    None,
                ) {
                    Ok((row, next)) => (Ok(Some(row)), next),
                    Err(error) => (Err(io::Error::other(error.to_string())), None),
                }
            }
            Job::Replay(tape) => (tape.verify().map(|()| None), None),
        })
    })
    .into_iter()
    .collect::<Result<Vec<_>, _>>()?
    .into_iter()
    .flatten()
    .collect::<Vec<_>>();
    rows.sort_by_key(|row| row.seed);
    FileSaves::write(
        &target.join("suite.json"),
        &serde_json::to_vec_pretty(&rows)?,
    )?;
    if limit == LIMIT && selected.is_none() {
        let settled = rows
            .iter()
            .filter(|row| !row.settlements.is_empty())
            .count();
        let recovered = rows
            .iter()
            .filter(|row| row.raid.recovered_or_maintained())
            .count();
        let contact = rows
            .iter()
            .filter(|row| row.raid.first_contact.is_some())
            .count();
        let errors: usize = rows.iter().map(|row| row.rejected.len()).sum();
        assert!(rows.iter().all(|row| row.victory.is_some()
            || row.ticks
                == if recovery_only {
                    row.raid.recovery_stop()
                } else {
                    LIMIT
                }));
        assert!(
            rows.iter()
                .all(|row| row.p99_ns.iter().all(|&ns| ns < 500_000))
        );
        assert_eq!(errors, 0, "rejected commands");
        if scripted_raid {
            assert!(
                recovered >= 8 && contact == rows.len(),
                "recovered={recovered}/10 actual raids={contact}/10",
            );
        } else {
            assert!(settled >= 6, "autonomous settlements={settled}/10");
        }
    }
    Ok(())
}
