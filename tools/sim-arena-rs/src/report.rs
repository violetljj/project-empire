//! Deterministic, tick-based arena results. Runtime and machine measurements belong to the CLI.

mod comparison;
pub use comparison::compare;

use empire_contracts::generated::{ResourceBundle, SIM_TPS};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use std::fs::{self, OpenOptions};
use std::io::{BufWriter, Write};
use std::path::Path;
use std::sync::atomic::{AtomicU64, Ordering};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct GameResult {
    pub index: usize,
    pub seed: i64,
    pub map: String,
    pub ticks: u32,
    pub state_hash: u32,
    /// Physical seats in simulation order. Seat 0 is the first seat.
    pub seats: [SeatResult; 2],
    pub outcome: Outcome,
    /// Engine scores at the final tick, indexed by physical seat.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub final_scores: Option<[i32; 2]>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub replay_check: Option<ReplayCheck>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub endgame: Option<crate::endgame::Report>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ReplayCheck {
    pub live_final_state_hash: u32,
    pub replay_final_state_hash: u32,
    pub command_count: usize,
    pub checkpoint_count: usize,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "camelCase")]
pub enum Outcome {
    Win { seat: u8, reason: String },
    Draw { reason: String },
    Timeout,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SeatResult {
    pub civ: String,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub difficulty: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub first_attack_tick: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub first_main_attack_tick: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub sacred_clock: Option<SacredClock>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub first_sampled_monk_tick: Option<u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub first_sampled_monk_producer_tick: Option<u32>,
    pub age_ticks: BTreeMap<String, u32>,
    pub samples: Vec<Sample>,
    pub deaths: BTreeMap<String, u32>,
    pub losses_by_def: BTreeMap<String, u32>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub mechanics: Option<MechanicsUsage>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct SacredClock {
    pub first_tick: u32,
    pub active_ticks: u32,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct HomeDefenseUsage {
    pub fortification_tier: i32,
    pub district_levies: i32,
    #[serde(default)]
    pub peak_local_levies: usize,
    #[serde(default)]
    pub peak_upgraded_fortifications: usize,
    pub subvert_purchases: i32,
    pub defections: i32,
    pub truces: i32,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct IndustryUsage {
    pub peak_connected_track_segments: usize,
    pub arms_produced: i32,
    pub arms_delivered: i32,
    pub arms_spent: i32,
    pub refits: i32,
    pub patent_points_earned: i32,
    pub technologies_completed: i32,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MechanicsUsage {
    /// Largest number of simultaneous completed ward combinations seen at a sample.
    pub peak_ward_combinations: usize,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub home_defense: Option<HomeDefenseUsage>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub industry: Option<IndustryUsage>,
    /// Highest actual lifetime tax ledger on a living official at a sample.
    pub peak_official_tax_collected: i32,
    pub peak_connected_nodes: usize,
    /// Largest number of simultaneously live, finished water-source buildings at a sample.
    #[serde(default)]
    pub peak_completed_water_anchors: usize,
    #[serde(default)]
    pub fame_earned: i32,
    #[serde(default)]
    pub raids: i32,
    #[serde(default)]
    pub hero_deeds: i32,
    #[serde(default)]
    pub successful_landings: i32,
    #[serde(default)]
    pub peak_veteran_rank: i32,
    #[serde(default)]
    pub captured: i32,
    #[serde(default)]
    pub delivered: i32,
    #[serde(default)]
    pub redeemed: i32,
    #[serde(default)]
    pub laborers: i32,
    #[serde(default)]
    pub rescued: i32,
    #[serde(default)]
    pub peak_temple_level: i32,
    pub mercenary_purchases: u32,
    pub mercenary_gold_spent: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Sample {
    pub tick: u32,
    pub population: i32,
    pub resources: ResourceBundle,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Rate {
    wins: u64,
    denominator: u64,
    proportion: Option<f64>,
    wilson95: Option<[f64; 2]>,
}

impl Rate {
    fn new(wins: u64, denominator: u64) -> Self {
        if denominator == 0 {
            return Self {
                wins,
                denominator,
                proportion: None,
                wilson95: None,
            };
        }
        let n = denominator as f64;
        let p = wins as f64 / n;
        let z = 1.959963984540054_f64; // Two-sided 95% standard normal quantile.
        let z2_n = z * z / n;
        let center = (p + z2_n * 0.5) / (1.0 + z2_n);
        let half = z * ((p * (1.0 - p) + z2_n * 0.25) / n).sqrt() / (1.0 + z2_n);
        let low = if wins == 0 {
            0.0
        } else {
            (center - half).max(0.0)
        };
        let high = if wins == denominator {
            1.0
        } else {
            (center + half).min(1.0)
        };
        Self {
            wins,
            denominator,
            proportion: Some(p),
            wilson95: Some([low, high]),
        }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct WinRates {
    all_games: Rate,
    decisive_games: Rate,
}

#[derive(Default)]
struct Counts {
    wins: [u64; 2],
    wins_by_reason: BTreeMap<String, u64>,
    draws: u64,
    timeouts: u64,
    ticks: u64,
}

impl Counts {
    fn add(&mut self, game: &GameResult) {
        self.ticks += u64::from(game.ticks);
        match &game.outcome {
            Outcome::Win { seat, reason } => {
                self.wins[usize::from(*seat)] += 1;
                *self.wins_by_reason.entry(reason.clone()).or_default() += 1;
            }
            Outcome::Draw { .. } => self.draws += 1,
            Outcome::Timeout => self.timeouts += 1,
        }
    }

    fn rates(&self, wins: u64) -> WinRates {
        let decisive = self.wins.iter().sum::<u64>();
        WinRates {
            all_games: Rate::new(wins, decisive + self.draws + self.timeouts),
            decisive_games: Rate::new(wins, decisive),
        }
    }

    fn summary(&self) -> Totals {
        let seat0 = self.rates(self.wins[0]);
        let games = seat0.all_games.denominator;
        let mean_ticks = (games > 0).then(|| self.ticks as f64 / games as f64);
        Totals {
            games,
            decisive_games: seat0.decisive_games.denominator,
            wins_by_reason: self.wins_by_reason.clone(),
            draws: self.draws,
            timeouts: self.timeouts,
            total_ticks: self.ticks,
            mean_ticks,
            mean_simulated_seconds: mean_ticks.map(|ticks| ticks / f64::from(SIM_TPS)),
            seat1_wins: self.wins[1],
            first_seat_advantage_percentage_points: seat0
                .decisive_games
                .proportion
                .map(|p| (p - 0.5) * 100.0),
            seat0_win_rates: seat0,
        }
    }
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Totals {
    #[serde(default)]
    wins_by_reason: BTreeMap<String, u64>,
    games: u64,
    decisive_games: u64,
    draws: u64,
    timeouts: u64,
    total_ticks: u64,
    mean_ticks: Option<f64>,
    mean_simulated_seconds: Option<f64>,
    seat0_win_rates: WinRates,
    seat1_wins: u64,
    first_seat_advantage_percentage_points: Option<f64>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Matchup {
    civilizations: [String; 2],
    totals: Totals,
    games_with_civ_a_in_seat0: u64,
    /// A mirror has no distinct opposing civilizations. Its seat win rates are meaningful.
    civ_a_win_rates: Option<WinRates>,
    civ_b_win_rates: Option<WinRates>,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Summary {
    schema_version: u32,
    ticks_per_second: u32,
    totals: Totals,
    matchups: Vec<Matchup>,
    #[serde(default)]
    replay_checked_indices: Vec<usize>,
}

#[derive(Default)]
struct PairCounts {
    all: Counts,
    a_wins: u64,
    a_in_seat0: u64,
}

/// Aggregate on arrival, retaining no samples or endgame logs. All reductions
/// are integer counts; completion order never enters the published report.
#[derive(Default)]
pub(super) struct Tally {
    all: Counts,
    pairs: BTreeMap<[String; 2], PairCounts>,
    replay_checked_indices: Vec<usize>,
}

impl Tally {
    pub(super) fn add(&mut self, game: &GameResult) -> Result<(), String> {
        if matches!(game.outcome, Outcome::Win { seat, .. } if seat >= 2) {
            return Err(format!(
                "Game {} recorded an invalid winning seat",
                game.index
            ));
        }
        if let Some(check) = &game.replay_check {
            if check.live_final_state_hash != game.state_hash
                || check.replay_final_state_hash != game.state_hash
            {
                return Err(format!("Game {} has conflicting replay hashes", game.index));
            }
            self.replay_checked_indices.push(game.index);
        }
        self.all.add(game);
        let [left, right] = &game.seats;
        let (key, a_seat) = if left.civ <= right.civ {
            ([left.civ.as_str(), right.civ.as_str()], 0)
        } else {
            ([right.civ.as_str(), left.civ.as_str()], 1)
        };
        let pair = self.pairs.entry(key.map(str::to_owned)).or_default();
        pair.all.add(game);
        pair.a_in_seat0 += u64::from(a_seat == 0);
        pair.a_wins +=
            u64::from(matches!(game.outcome, Outcome::Win { seat, .. } if seat == a_seat));
        Ok(())
    }
    fn finish(self) -> Summary {
        let Self {
            all,
            pairs,
            mut replay_checked_indices,
        } = self;
        let matchups = pairs
            .into_iter()
            .map(|([a, b], pair)| {
                let totals = pair.all.summary();
                Matchup {
                    games_with_civ_a_in_seat0: pair.a_in_seat0,
                    civ_a_win_rates: (a != b).then(|| pair.all.rates(pair.a_wins)),
                    civ_b_win_rates: (a != b)
                        .then(|| pair.all.rates(totals.decisive_games - pair.a_wins)),
                    civilizations: [a, b],
                    totals,
                }
            })
            .collect();
        replay_checked_indices.sort_unstable();
        Summary {
            schema_version: 1,
            ticks_per_second: SIM_TPS,
            totals: all.summary(),
            matchups,
            replay_checked_indices,
        }
    }
    pub(super) fn publish(self, output_dir: &Path) -> Result<(), String> {
        write_json(&output_dir.join("summary.json"), &self.finish(), true)
    }
}

#[cfg(test)]
fn summarize(games: &[&GameResult]) -> Result<Summary, String> {
    let mut tally = Tally::default();
    for game in games {
        tally.add(game)?;
    }
    Ok(tally.finish())
}

/// Publish from a temporary file beside the target so a failed write cannot truncate the last report.
pub(super) fn write_json(path: &Path, value: &impl Serialize, pretty: bool) -> Result<(), String> {
    publish(path, |out| {
        if pretty {
            serde_json::to_writer_pretty(&mut *out, value)?;
        } else {
            serde_json::to_writer(&mut *out, value)?;
        }
        out.write_all(b"\n")
    })
}

pub(super) fn publish(
    path: &Path,
    write: impl FnOnce(&mut BufWriter<fs::File>) -> std::io::Result<()>,
) -> Result<(), String> {
    static SERIAL: AtomicU64 = AtomicU64::new(0);
    let temp = path.with_extension(format!(
        "{}.{}.tmp",
        std::process::id(),
        SERIAL.fetch_add(1, Ordering::Relaxed)
    ));
    let file = OpenOptions::new()
        .create_new(true)
        .write(true)
        .open(&temp)
        .map_err(|e| format!("{}: {e}", temp.display()))?;
    let result = (|| -> std::io::Result<()> {
        let mut out = BufWriter::new(file);
        write(&mut out)?;
        out.flush()?;
        drop(out);
        fs::rename(&temp, path)
    })();
    if result.is_err() {
        let _ = fs::remove_file(&temp);
    }
    result.map_err(|e| format!("{}: {e}", path.display()))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn matchup_wins_follow_civilization_across_seats_and_keep_both_denominators() {
        let game = |index: usize, civs: [&str; 2], outcome| GameResult {
            index,
            seed: 12,
            map: "open_plains".into(),
            ticks: 600,
            state_hash: 1,
            seats: civs.map(|civ| SeatResult {
                civ: civ.into(),
                ..SeatResult::default()
            }),
            outcome,
            final_scores: None,
            endgame: None,
            replay_check: None,
        };
        let win = |seat| Outcome::Win {
            seat,
            reason: "conquest".into(),
        };
        let mut cases = [
            game(0, ["a", "b"], win(0)),
            game(1, ["b", "a"], win(1)),
            game(
                2,
                ["a", "b"],
                Outcome::Draw {
                    reason: "draw".into(),
                },
            ),
            game(3, ["b", "a"], Outcome::Timeout),
            game(4, ["a", "a"], Outcome::Timeout),
        ];
        cases[1].replay_check = Some(ReplayCheck {
            live_final_state_hash: 1,
            replay_final_state_hash: 1,
            command_count: 15,
            checkpoint_count: 2,
        });
        let summary = summarize(&cases.iter().rev().collect::<Vec<_>>()).unwrap();
        assert_eq!(summary.replay_checked_indices, [1]);
        let mirror = &summary.matchups[0];
        assert!(mirror.civ_a_win_rates.is_none());
        assert!(
            mirror
                .totals
                .seat0_win_rates
                .decisive_games
                .wilson95
                .is_none()
        );
        let ab = &summary.matchups[1];
        let rates = ab.civ_a_win_rates.as_ref().unwrap();
        assert_eq!((ab.totals.draws, ab.totals.timeouts), (1, 1));
        assert_eq!(ab.totals.first_seat_advantage_percentage_points, Some(0.0));
        assert_eq!((rates.all_games.wins, rates.all_games.denominator), (2, 4));
        assert_eq!(rates.decisive_games.proportion, Some(1.0));
        let [lower, upper] = rates.all_games.wilson95.unwrap();
        assert!((lower - 0.15004).abs() < 0.00001 && (upper - 0.84996).abs() < 0.00001);

        let old_record = serde_json::to_value(&cases[0]).unwrap();
        assert!(old_record.get("finalScores").is_none() && old_record.get("replayCheck").is_none());
        assert_eq!(
            serde_json::from_value::<GameResult>(old_record).unwrap(),
            cases[0]
        );
        cases[1].state_hash = 2;
        assert!(summarize(&[&cases[1]]).is_err());
    }
}
