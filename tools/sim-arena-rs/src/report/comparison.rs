use super::{Matchup, Summary, Totals, write_json};
use serde::Serialize;
use std::collections::BTreeMap;
use std::fs::File;
use std::io::BufReader;
use std::path::Path;

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Changes {
    mean_ticks: Option<f64>,
    seat0_all_games_percentage_points: Option<f64>,
    seat0_decisive_percentage_points: Option<f64>,
}

fn difference(before: Option<f64>, after: Option<f64>) -> Option<f64> {
    Some(after? - before?)
}

fn percentage_points(before: Option<f64>, after: Option<f64>) -> Option<f64> {
    difference(before, after).map(|v| v * 100.0)
}

impl Changes {
    fn between(before: &Totals, after: &Totals) -> Self {
        Self {
            mean_ticks: difference(before.mean_ticks, after.mean_ticks),
            seat0_all_games_percentage_points: percentage_points(
                before.seat0_win_rates.all_games.proportion,
                after.seat0_win_rates.all_games.proportion,
            ),
            seat0_decisive_percentage_points: percentage_points(
                before.seat0_win_rates.decisive_games.proportion,
                after.seat0_win_rates.decisive_games.proportion,
            ),
        }
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct PairComparison<'a> {
    civilizations: &'a [String; 2],
    baseline: Option<&'a Matchup>,
    current: Option<&'a Matchup>,
    changes: Option<Changes>,
    civ_a_all_games_delta_percentage_points: Option<f64>,
    civ_a_decisive_delta_percentage_points: Option<f64>,
}

#[derive(Default)]
struct PairReports<'a> {
    baseline: Option<&'a Matchup>,
    current: Option<&'a Matchup>,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct Comparison<'a> {
    schema_version: u32,
    baseline: &'a Totals,
    current: &'a Totals,
    changes: Changes,
    matchups: Vec<PairComparison<'a>>,
}

fn read_summary(path: &Path) -> Result<Summary, String> {
    let file = File::open(path).map_err(|e| format!("{}: {e}", path.display()))?;
    let result: Summary = serde_json::from_reader(BufReader::new(file))
        .map_err(|e| format!("{}: invalid arena summary: {e}", path.display()))?;
    if result.schema_version != 1 || result.ticks_per_second != super::SIM_TPS {
        return Err(format!(
            "{}: incompatible arena report schema or tick rate",
            path.display()
        ));
    }
    Ok(result)
}

/// Compare rates for the same civilization pair, independent of its physical seating.
/// A missing pair or a zero denominator is reported as null, never as a zero change.
pub fn compare(baseline_path: &Path, current_report_dir: &Path) -> Result<(), String> {
    let before_file = if baseline_path.is_dir() {
        baseline_path.join("summary.json")
    } else {
        baseline_path.to_owned()
    };
    let before = read_summary(&before_file)?;
    let after = read_summary(&current_report_dir.join("summary.json"))?;
    let mut pairs: BTreeMap<&[String; 2], PairReports<'_>> = BTreeMap::new();
    for row in &before.matchups {
        pairs.entry(&row.civilizations).or_default().baseline = Some(row);
    }
    for row in &after.matchups {
        pairs.entry(&row.civilizations).or_default().current = Some(row);
    }
    let matchups = pairs
        .into_iter()
        .map(|(civilizations, PairReports { baseline, current })| {
            let prior = baseline.and_then(|p| p.civ_a_win_rates.as_ref());
            let now = current.and_then(|p| p.civ_a_win_rates.as_ref());
            PairComparison {
                civilizations,
                baseline,
                current,
                changes: baseline
                    .zip(current)
                    .map(|(a, b)| Changes::between(&a.totals, &b.totals)),
                civ_a_all_games_delta_percentage_points: percentage_points(
                    prior.and_then(|r| r.all_games.proportion),
                    now.and_then(|r| r.all_games.proportion),
                ),
                civ_a_decisive_delta_percentage_points: percentage_points(
                    prior.and_then(|r| r.decisive_games.proportion),
                    now.and_then(|r| r.decisive_games.proportion),
                ),
            }
        })
        .collect();
    let comparison = Comparison {
        schema_version: 1,
        baseline: &before.totals,
        current: &after.totals,
        changes: Changes::between(&before.totals, &after.totals),
        matchups,
    };
    write_json(
        &current_report_dir.join("comparison.json"),
        &comparison,
        true,
    )
}
