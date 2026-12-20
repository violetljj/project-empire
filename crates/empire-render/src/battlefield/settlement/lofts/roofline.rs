//! Compose connected runs, not independent rolls of the dice. The path
//! survey already ordered the stores by position, independent of spawn IDs.
use super::{Lot, Portal};
use bevy::prelude::*;
use std::collections::BTreeMap;

type Bay = (Entity, Entity, i32, Transform);

pub(super) fn plan(
    bays: &[Bay],
    doors: &[Portal],
    gates: &[Vec2],
    lots: &[Lot],
) -> Vec<&'static str> {
    let mut roofs = vec![""; bays.len()];
    if bays.is_empty() {
        return roofs;
    }
    let mut tails = BTreeMap::new();
    let mut runs: Vec<Vec<usize>> = Vec::new();
    for (i, &(left, right, ..)) in bays.iter().enumerate() {
        let run = tails.remove(&left).unwrap_or_else(|| {
            runs.push(Vec::new());
            runs.len() - 1
        });
        runs[run].push(i);
        tails.insert(right, run);
    }
    let mut bells = Vec::new();
    for (i, d) in doors.iter().enumerate() {
        if gates.iter().any(|p| p.distance_squared(d.centre) < 0.001) {
            bells.push(d.centre);
            roofs[i] = "bell-";
        }
    }
    for row in runs {
        let mut anchor = row.iter().position(|&i| roofs[i] == "bell-");
        // A long inland market street can have a weigh bell too. Nearby
        // parallel streets share a landmark rather than each growing a tower.
        if anchor.is_none() && row.len() >= 3 {
            let mut best = None;
            let mut cost = 12.;
            for (j, &i) in row.iter().enumerate() {
                let gate = doors[i];
                if bells
                    .iter()
                    .any(|p| p.distance_squared(gate.centre) < 16. * 16.)
                {
                    continue;
                }
                for l in lots
                    .iter()
                    .filter(|l| l.complete && l.plot.owner == gate.owner && l.plot.civic())
                {
                    let delta = l.centre - gate.centre;
                    let score = delta.length()
                        + delta.perp_dot(gate.front).abs()
                        + (2 * j + 1).abs_diff(row.len()) as f32 * 0.6;
                    if score < cost {
                        best = Some(j);
                        cost = score;
                    }
                }
            }
            if let Some(j) = best {
                roofs[row[j]] = "bell-";
                bells.push(doors[row[j]].centre);
                anchor = Some(j);
            }
        }
        // Low vine bays leave sky at the side of the bell; elsewhere keep
        // stretches of contiguous copper and leave an occasional terrace.
        let origin = doors[row[0]].centre;
        let phase = ((origin.x + 3. * origin.y).round() as usize) % 3;
        for (j, &i) in row.iter().enumerate() {
            if !roofs[i].is_empty() {
                continue;
            }
            let terrace = match anchor {
                Some(k) => j.abs_diff(k) % 3 == 1 && (j < k || row.len() > 3),
                None => (phase + j).is_multiple_of(3),
            };
            if terrace {
                roofs[i] = "arbor-";
            }
        }
    }
    roofs
}

#[test]
fn bridge_bell_moves_or_retires_with_the_actual_approach() {
    let bays: Vec<_> = (1..=5)
        .map(|i| {
            (
                Entity::from_raw_u32(i).unwrap(),
                Entity::from_raw_u32(i + 1).unwrap(),
                2,
                Transform::IDENTITY,
            )
        })
        .collect();
    let doors: Vec<_> = (1..=5)
        .map(|i| Portal {
            centre: Vec2::new(4. * i as f32, 12.),
            front: Vec2::Y,
            gap: 2,
            owner: 0,
        })
        .collect();
    let row = plan(&bays, &doors, &[doors[2].centre], &[]);
    assert_eq!(row, ["", "arbor-", "bell-", "arbor-", ""]);
    let moved = plan(&bays, &doors, &[doors[3].centre], &[]);
    assert_eq!(moved[3], "bell-");
    assert_ne!(moved[2], "bell-");
    assert!(!plan(&bays, &doors, &[], &[]).contains(&"bell-"));
    let mut fragmented = bays;
    fragmented[2].0 = Entity::PLACEHOLDER;
    assert_eq!(
        plan(&fragmented, &doors, &[doors[2].centre], &[])[2],
        "bell-"
    );
}
