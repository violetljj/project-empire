//! cargo run --release -p empire-host --example regiment_clash
//! Prints one CSV line per fight, then the locked gates. Exit status is nonzero on a failed gate.
use std::{cmp::Ordering, io, sync::Arc};

use empire_contracts::generated::{
    EngagementVerdict as Verdict, RegimentArchetype as Kind, ReplayDocument, SIM_TPS, SimEvent,
};
use empire_host::{
    EngineRunner,
    hud::HudState,
    runner::{SimRunner, WorldView},
    scenarios::regiment_clash,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{World, open_replay, play_replay},
    math::{MILLI_TILE, dist_milli},
    regiments::RegimentRules,
};
use regiment_clash::Encounter;

const KINDS: [Kind; 4] = [
    Kind::Spear,
    Kind::Archer,
    Kind::LightCavalry,
    Kind::HeavyCavalry,
];
const REGISTRY: &[u8] = include_bytes!("../../empire-client/src/host/registry.generated.json");
const TIME_LIMIT: u32 = 120 * SIM_TPS;
const HALT_WINDOW: usize = 15;
type Position = Option<(i32, i32)>;

fn living(world: &World, members: &[u32]) -> usize {
    members
        .iter()
        .filter(|&&id| world.entities.get(id).is_some_and(|e| e.hp > 0))
        .count()
}

fn max_displacement(start: &[Position], end: &[Position]) -> i64 {
    start
        .iter()
        .zip(end)
        .filter_map(|(from, to)| {
            let (ax, ay) = (*from)?;
            let (bx, by) = (*to)?;
            Some(dist_milli(ax, ay, bx, by))
        })
        .max()
        .unwrap_or_default()
}

fn measured_halt(trail: &[Vec<Position>], event_tick: Option<usize>) -> bool {
    let Some(tick) = event_tick else { return false };
    if tick < HALT_WINDOW || tick + HALT_WINDOW >= trail.len() {
        return false;
    }
    let impact = &trail[tick];
    let after = &trail[tick + HALT_WINDOW];
    let before = max_displacement(&trail[tick - HALT_WINDOW], impact);
    let net = max_displacement(impact, after);
    // Check intermediate positions as well: moving away and returning is not a halt.
    let excursion = trail[tick + 1..=tick + HALT_WINDOW]
        .iter()
        .map(|sample| max_displacement(impact, sample))
        .max()
        .unwrap_or_default();
    let at_impact = impact.iter().flatten().count();
    let survivors = after.iter().flatten().count();
    println!(
        "showcase halt_window={HALT_WINDOW} ticks={}..{tick}..{} alive={at_impact}->{survivors} before_net_milli={before} after_net_milli={net} after_max_excursion_milli={excursion}",
        tick - HALT_WINDOW,
        tick + HALT_WINDOW
    );
    survivors > 0 && before >= i64::from(MILLI_TILE) && excursion == 0
}

fn check_showcase(registry: Arc<ContentRegistry>) -> io::Result<bool> {
    let mut runner = regiment_clash::showcase(registry)?;
    let world = runner.engine().world();
    let mut rosters = Vec::new();
    for (owner, kind) in [
        (0, Kind::Spear),
        (1, Kind::HeavyCavalry),
        (0, Kind::Archer),
        (1, Kind::LightCavalry),
    ] {
        let groups = runner
            .engine()
            .player_view(owner)
            .map(|v| v.regiments)
            .ok_or_else(|| io::Error::other("missing showcase regiments"))?;
        let group = groups
            .iter()
            .find(|g| {
                g.archetype == kind
                    && g.size as usize == g.members.len()
                    && world
                        .entities
                        .get(g.members[0] as u32)
                        .is_some_and(|e| e.owner_id == owner)
            })
            .ok_or_else(|| io::Error::other(format!("no full showcase regiment for {kind:?}")))?;
        let members: Vec<_> = group.members.iter().map(|&id| id as u32).collect();
        rosters.push((group.id, members));
    }
    let mut blocked_at = None;
    let mut trail = Vec::new();
    let mut archers_hit_at = None;
    let mut events = Vec::new();
    for _ in 0..30 * SIM_TPS {
        runner.tick(&[]);
        runner.take_events(&mut events);
        for event in events.drain(..) {
            if let SimEvent::ChargeBlocked {
                tick,
                regiment_id,
                by_regiment_id,
                at,
            } = &event
                && *regiment_id == rosters[1].0
                && *by_regiment_id == rosters[0].0
            {
                println!(
                    "showcase charge_blocked tick={tick} point=({},{})",
                    at.x, at.y
                );
                blocked_at.get_or_insert(*tick as usize);
            }
            if let SimEvent::CommandRejected { tick, reason, .. } = &event {
                return Err(io::Error::other(format!(
                    "showcase order rejected at {tick}: {reason}"
                )));
            }
        }
        let world = runner.engine().world();
        // Index by the completed simulation tick; the step has already advanced world.tick.
        if blocked_at.is_none_or(|tick| trail.len() <= tick + HALT_WINDOW) {
            let position = |id| {
                let e = world.entities.get(id)?;
                (e.hp > 0).then_some((e.x, e.y))
            };
            trail.push(rosters[1].1.iter().copied().map(position).collect());
        }
        if archers_hit_at.is_none()
            && rosters[2]
                .1
                .iter()
                .any(|&id| world.entities.get(id).is_some_and(|e| e.hp < e.max_hp))
        {
            archers_hit_at = Some(world.tick);
        }
    }
    let engine = runner.engine();
    let world = engine.world();
    let alive: Vec<_> = rosters.iter().map(|(_, m)| living(world, m)).collect();
    println!(
        "showcase archer_first_hit={archers_hit_at:?} survivors spear/heavy/archer/light={alive:?}"
    );
    let recording: ReplayDocument = serde_json::from_slice(&serde_json::to_vec(
        &engine.export_replay().map_err(io::Error::other)?,
    )?)?;
    if recording.command_log.is_empty() || recording.checksums.is_empty() {
        return Err(io::Error::other(
            "showcase recording lacks commands or checkpoints",
        ));
    }
    let original = engine.state_hash();
    for pass in 1..=2 {
        let mut reopened = open_replay(
            Arc::clone(&world.registry),
            (*world.map).clone(),
            &recording,
        )
        .map_err(io::Error::other)?;
        reopened.install_gameplay_systems();
        play_replay(&mut reopened, &recording, world.tick).map_err(io::Error::other)?;
        println!(
            "replay={pass} tick={} checkpoints={} live={original:08x} replay={:08x}",
            world.tick,
            recording.checksums.len(),
            reopened.state_hash()
        );
        if reopened.state_hash() != original {
            return Err(io::Error::other("showcase final hash diverged"));
        }
    }
    Ok(measured_halt(&trail, blocked_at)
        && archers_hit_at.is_some()
        && alive[0] > 0
        && alive[1] == 0
        && alive[2] == 0
        && alive[3] > 0)
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Outcome {
    Win,
    Draw,
    Loss,
    Timeout,
}

impl Outcome {
    fn label(self) -> Option<Verdict> {
        match self {
            Self::Win => Some(Verdict::Advantage),
            Self::Draw => Some(Verdict::Even),
            Self::Loss => Some(Verdict::Disadvantage),
            Self::Timeout => None,
        }
    }
}

struct Trial {
    verdict: Verdict,
    outcome: Outcome,
    east: bool,
}

fn fight(
    mut runner: EngineRunner,
    east: bool,
    seed: u32,
    pair: [Kind; 2],
    encounter: Encounter,
) -> io::Result<Trial> {
    let owner = i32::from(east);
    let mut frame = WorldView::default();
    runner.write_view(&mut frame);
    frame.tick = runner.engine().world().tick;
    let world = runner.engine().world();
    let company = |side| {
        world
            .entities
            .iter()
            .filter(|e| e.owner_id == side)
            .map(|e| e.id)
            .collect::<Vec<_>>()
    };
    let members = [company(owner), company(1 - owner)];
    let mut spent = [0, 0];
    for (i, company) in members.iter().enumerate() {
        if company.is_empty() {
            return Err(io::Error::other("empty duel field"));
        }
        for &id in company {
            let e = world.entities.get(id).expect("opening entity");
            let def = world.get_def_for_entity(e);
            let cost = def
                .cost
                .as_ref()
                .ok_or_else(|| io::Error::other("regiment has no member cost"))?;
            if def.archetype != Some(pair[i])
                || def.regiment.as_ref().map(|r| r.size) != Some(company.len() as i32)
            {
                return Err(io::Error::other(
                    "duel did not deploy exactly one full company per side",
                ));
            }
            spent[i] += cost.food + cost.wood + cost.gold + cost.stone;
        }
    }
    if spent[0] <= 0 || spent[0] != spent[1] {
        return Err(io::Error::other(format!(
            "unequal resolved field cost {spent:?} for {pair:?}"
        )));
    }
    let forecast =
        HudState::for_frame_with_hover(&frame, &[members[0][0]], Some(members[1][0]), None)
            .and_then(|hud| hud.payload().engagement_forecast.clone())
            .ok_or_else(|| io::Error::other("viewer received no opening forecast"))?;
    let verdict = forecast.verdict;
    let (outcome, remaining, tick) = loop {
        runner.tick(&[]);
        let world = runner.engine().world();
        let alive = members.each_ref().map(|roster| living(world, roster));
        // Arrows launched by slain archers can still reach their targets.
        if alive.contains(&0) && world.projectiles.is_empty() {
            let outcome = match alive[0].cmp(&alive[1]) {
                Ordering::Greater => Outcome::Win,
                Ordering::Less => Outcome::Loss,
                Ordering::Equal => Outcome::Draw,
            };
            break (outcome, alive, world.tick);
        }
        if world.tick >= TIME_LIMIT {
            if !east {
                let survivors = world
                    .entities
                    .iter()
                    .map(|e| (e.id, e.owner_id, e.action, (e.x, e.y), e.target_entity_id))
                    .collect::<Vec<_>>();
                eprintln!("unresolved {encounter:?} {pair:?} seed={seed}: {survivors:?}");
            }
            break (Outcome::Timeout, alive, world.tick);
        }
    };
    println!(
        "{encounter:?},{:?},{:?},{seed},{owner},{},{verdict:?},{:?},{outcome:?},{},{},{tick}",
        pair[0], pair[1], spent[0], forecast.reason, remaining[0], remaining[1]
    );
    Ok(Trial {
        verdict,
        outcome,
        east,
    })
}

struct Series {
    trials: Vec<Trial>,
    wins: usize,
    draws: usize,
    losses: usize,
    timeouts: usize,
    west: usize,
    east: usize,
    raw_hits: usize,
}

fn series(
    registry: &Arc<ContentRegistry>,
    rules: &RegimentRules,
    pair: [Kind; 2],
    encounter: Encounter,
) -> io::Result<Series> {
    let seeds = match encounter {
        Encounter::HeadOn => 1001..=1010,
        Encounter::RearGuard => 2001..=2010,
    };
    let mut trials = Vec::new();
    for seed in seeds {
        for east in [false, true] {
            let runner =
                regiment_clash::duel(Arc::clone(registry), rules, pair, seed, east, encounter)?;
            trials.push(fight(runner, east, seed, pair, encounter)?);
        }
    }
    let count = |outcome| trials.iter().filter(|t| t.outcome == outcome).count();
    let wins = count(Outcome::Win);
    let draws = count(Outcome::Draw);
    let losses = count(Outcome::Loss);
    let timeouts = count(Outcome::Timeout);
    let west = trials
        .iter()
        .filter(|t| {
            (t.outcome == Outcome::Win && !t.east) || (t.outcome == Outcome::Loss && t.east)
        })
        .count();
    let raw_hits = trials
        .iter()
        .filter(|t| t.outcome.label() == Some(t.verdict))
        .count();
    Ok(Series {
        trials,
        wins,
        draws,
        losses,
        timeouts,
        west,
        east: wins + losses - west,
        raw_hits,
    })
}

fn main() -> io::Result<()> {
    let registry = Arc::new(ContentRegistry::from_json(REGISTRY)?);
    let rules = RegimentRules::from_registry(&registry).map_err(io::Error::other)?;
    let mut passed = check_showcase(Arc::clone(&registry))?;
    if std::env::args().any(|a| a == "--showcase") {
        return if passed {
            Ok(())
        } else {
            Err(io::Error::other("two-lane showcase failed"))
        };
    }
    let mut raw_hits = 0;
    let mut aggregate_hits = 0;
    let mut draws = 0;
    let mut timeouts = 0;
    println!("encounter,A,B,seed,A_seat,budget,forecast,reason,outcome,A_alive,B_alive,tick");
    for (i, &a) in KINDS.iter().enumerate() {
        for &b in &KINDS[i..] {
            let pair = [a, b];
            let s = series(&registry, &rules, pair, Encounter::HeadOn)?;
            let (w, d, l, unfinished, west_wins, matched) =
                (s.wins, s.draws, s.losses, s.timeouts, s.west, s.raw_hits);
            // Pre-registered 40–60% interval, draw worth half a point, including both seat orders.
            let actual = if 2 * w + d > 24 {
                Verdict::Advantage
            } else if 2 * w + d < 16 {
                Verdict::Disadvantage
            } else {
                Verdict::Even
            };
            let pair_hits = s
                .trials
                .iter()
                .filter(|t| t.verdict == actual && unfinished == 0)
                .count();
            let declared = rules
                .counter_permille(a, b)
                .cmp(&rules.counter_permille(b, a));
            let balance = match declared {
                Ordering::Equal => actual == Verdict::Even,
                Ordering::Greater => w >= 17,
                Ordering::Less => l >= 17,
            };
            passed &= balance && unfinished == 0;
            draws += d;
            timeouts += unfinished;
            raw_hits += matched;
            aggregate_hits += pair_hits;
            println!(
                "pair {a:?}/{b:?}: A W/D/L={w}/{d}/{l}, timeout={unfinished}, west/east wins={west_wins}/{}, raw={matched}/20, paired={pair_hits}/20, balance={balance}",
                w + l - west_wins
            );
        }
    }
    println!(
        "total strict_raw={raw_hits}/200 paired={aggregate_hits}/200 draws={draws} timeouts={timeouts} showcase_and_balance={passed}"
    );
    let mut rear_hits = 0;
    for kind in KINDS {
        let s = series(&registry, &rules, [kind, kind], Encounter::RearGuard)?;
        let fair = s.timeouts == 0
            && [s.wins, s.losses, s.west, s.east]
                .iter()
                .all(|n| (8..=12).contains(n));
        passed &= fair;
        rear_hits += s.raw_hits;
        println!(
            "rearguard {kind:?}: A W/D/L={}/{}/{}, west={}/20, east={}/20, raw={}/20, timeouts={}, fair={fair}",
            s.wins, s.draws, s.losses, s.west, s.east, s.raw_hits, s.timeouts
        );
    }
    println!(
        "rearguard strict_raw={rear_hits}/80 combined_strict_raw={}/280",
        raw_hits + rear_hits
    );
    if passed && raw_hits >= 160 && rear_hits >= 64 {
        Ok(())
    } else {
        Err(io::Error::other("regiment clash acceptance failed"))
    }
}
