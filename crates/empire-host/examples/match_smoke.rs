//! One process owns one match so an engine panic cannot lose the other nine results.
use std::{env, error::Error, io, time::Instant};

use empire_contracts::generated::{SIM_TICK_MS, SimEvent, SimEventPlayerDefeatedReason};
use empire_host::{headless::HeadlessMatch, skeleton_match::SkeletonMatch};
use serde_json::json;

const REGISTRY: &[u8] = include_bytes!("../../empire-client/src/host/registry.generated.json");
const LIMIT_TICKS: u32 = 60 * 60 * 1000 / SIM_TICK_MS;

fn main() -> Result<(), Box<dyn Error>> {
    let mut args = env::args().skip(1);
    let seats: i32 = args.next().ok_or("missing seat count")?.parse()?;
    let seed: i64 = args.next().ok_or("missing seed")?.parse()?;
    if !matches!(seats, 2 | 4) || !(1..=5).contains(&seed) || args.next().is_some() {
        return Err("expected seat count 2 or 4 and seed 1 to 5".into());
    }
    let settings = SkeletonMatch {
        seed,
        seats,
        ..SkeletonMatch::default()
    };
    let mut game = HeadlessMatch::open(REGISTRY, &settings)?;
    let opening = game.world();
    if opening.config.players.len() != seats as usize
        || opening.config.players.iter().any(|seat| !seat.is_ai)
    {
        return Err("all configured seats must use AI (set EMPIRE_OBSERVE=1)".into());
    }
    let roster: Vec<_> = opening
        .config
        .players
        .iter()
        .map(|player| json!({"seat": player.player_id, "team": player.team, "civ": player.civ_id}))
        .collect();
    let mut peak = opening.entities.len();
    let mut defeats = Vec::new();
    let mut samples = Vec::with_capacity(LIMIT_TICKS as usize);
    let started = Instant::now();
    let mut heartbeat = started;
    while game.world().tick < LIMIT_TICKS
        && game.world().game_over.is_none()
        && !game.world().all_players_defeated
    {
        let before = Instant::now();
        game.step();
        samples.push(before.elapsed().as_nanos() as u64);
        for event in &game.world().events {
            if let SimEvent::PlayerDefeated {
                tick,
                player_id,
                reason,
                ..
            } = event
            {
                defeats.push((*tick, *player_id, *reason));
            }
        }
        peak = peak.max(game.world().entities.len());
        if heartbeat.elapsed().as_secs() >= 10 {
            eprintln!(
                "tick={} entities={}",
                game.world().tick,
                game.world().entities.len()
            );
            heartbeat = Instant::now();
        }
    }
    let duration = started.elapsed();
    let world = game.world();
    let final_seats: Vec<_> = world
        .players
        .values()
        .map(|player| {
            json!({"seat": player.player_id, "age": player.age, "population": player.population,
            "defeated": player.defeated})
        })
        .collect();
    let (status, winner, engine_reason, outcome_tick) = match &world.game_over {
        Some(SimEvent::GameOver {
            winner_team,
            reason,
            tick,
        }) => (
            "finished",
            Some(*winner_team),
            Some(reason.as_str()),
            Some(*tick),
        ),
        Some(_) => return Err(io::Error::other("unexpected terminal event").into()),
        None if world.all_players_defeated => (
            "finished",
            None,
            Some("mutual_elimination"),
            Some(world.tick),
        ),
        None => ("timeout", None, None, None),
    };
    let winning_seat = world
        .players
        .values()
        .find(|seat| !seat.defeated && Some(seat.team) == winner);
    let last_opponent_defeat = winning_seat.and_then(|seat| {
        defeats
            .iter()
            .rev()
            .find(|(_, other, _)| !world.mutually_allied(seat.player_id, *other))
    });
    let reason = match (engine_reason, last_opponent_defeat) {
        (Some("conquest"), Some((tick, _, SimEventPlayerDefeatedReason::Surrender)))
            if outcome_tick == Some(*tick) =>
        {
            Some("surrender")
        }
        (Some("relics"), _) => Some("relic"),
        (other, _) => other,
    };
    let defeat_events: Vec<_> = defeats
        .iter()
        .map(|(tick, seat, cause)| json!({"tick":tick, "seat":seat, "reason":cause}))
        .collect();
    // Nearest rank across every simulated tick, including opening and terminal ticks.
    let rank = (samples.len() * 99).div_ceil(100);
    let p99_ms = rank
        .checked_sub(1)
        .map(|idx| *samples.select_nth_unstable(idx).1 as f64 / 1_000_000.);
    println!(
        "{}",
        json!({
            "seats": seats, "seed": seed, "roster": roster, "finalSeats": final_seats, "status": status,
            "winnerTeam": winner, "reason": reason, "engineReason": engine_reason, "outcomeTick": outcome_tick,
            "defeatEvents": defeat_events,
            "ticks": world.tick, "gameSeconds": world.tick as f64 * f64::from(SIM_TICK_MS) / 1000.,
            "tickP99Ms": p99_ms, "peakEntities": peak, "wallSeconds": duration.as_secs_f64(),
        })
    );
    Ok(())
}
