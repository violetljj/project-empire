//! Six household families per tier. Model choices depend only on the lot,
//! never on construction order, visibility or the neighbours still standing.
use super::HouseLook;
mod households;

const EXTRA: [&str; 13] = [
    "v4", "v5", "v6", "tier1b", "tier1c", "tier1d", "tier1e", "tier1f", "tier3b", "tier3c",
    "tier3d", "tier3e", "tier3f",
];

pub(super) fn alternate(style: &str, tier: Option<i32>, lot: u32) -> Option<String> {
    let bay = (lot % 6) as usize;
    let index = match tier {
        Some(1) if bay != 0 => bay + 2,
        Some(3) if bay != 0 => bay + 7,
        None | Some(2) if bay >= 3 => bay - 3,
        _ => return None,
    };
    households::details(style)?;
    Some(format!("models/v2/v2_house_{style}_{}.glb", EXTRA[index]))
}

pub(crate) fn neighbour(style: &str, path: &str) -> Option<households::Household> {
    let tail = path
        .strip_prefix("models/v2/v2_house_")?
        .strip_prefix(style)?
        .strip_prefix('_')?
        .strip_suffix(".glb")?;
    let i = EXTRA.iter().position(|&key| key == tail)?;
    Some(households::details(style)?[i])
}

// X of the lowest Kit.door in each house plan (book.py, in milli-tiles).
// publish.streams keeps X. The Byzantine stair door at -546 is upstairs.
// Order: cottage, ordinary house, second trade, third trade, tall house.
fn jambs(style: &str) -> Option<[i16; 5]> {
    Some(match style {
        "steppe_nomad" => [153, 69, 0, 371, 0],
        "east_asia" => [15, 46, -192, -59, 0],
        "desert_oasis" => [-226, -102, 164, 74, -5],
        "nordic_viking" => [52, 109, 57, -103, 0],
        "meso_sun" => [6, -64, 108, -264, -46],
        "byzantine_med" => [-49, 20, 79, 58, 0],
        "ironforge_guild" => [43, 83, 61, 116, 137],
        _ => return None,
    })
}

pub(super) fn middle(style: &str, id: u32, lot: u32) -> u32 {
    if jambs(style).is_none() {
        return id % 3;
    }
    // Only reached for the three original trades or a partial install.
    [0, 1, 2, 1, 0, 2][lot as usize % 6]
}

// Use the resolved mesh, not the requested tier: a missing tier can show
// the ordinary house, and a missing set can show a generic placeholder.
fn suffix(home: &HouseLook) -> Option<&str> {
    home.path
        .strip_prefix("models/v2/v2_house_")?
        .strip_prefix(home.style.as_str())
}

pub(super) fn door_milli(home: &HouseLook) -> i16 {
    if let Some(plan) = neighbour(&home.style, &home.path) {
        return plan.door;
    }
    let Some(row) = jambs(&home.style) else {
        return 0;
    };
    match suffix(home) {
        Some("_tier1.glb") => row[0],
        Some(".glb") => row[1],
        Some("_v2.glb") => row[2],
        Some("_v3.glb") => row[3],
        Some("_tier3.glb") => row[4],
        _ => 0,
    }
}

pub(super) fn height_scale(home: &HouseLook) -> f32 {
    let Some(tail) = suffix(home) else { return 1. };
    let tiered = tail.starts_with("_tier1") || tail.starts_with("_tier3");
    if jambs(&home.style).is_none() || (!tiered && matches!(home.tier, Some(1 | 3))) {
        return 1.;
    }
    // Carry the same modest variation through all three stages. V3 in the
    // east already reaches 2.261 tiles, just below the upgraded 2.281.
    let rise = (940 + (home.lot / 6) * 15) as f32 * 0.001;
    if !tiered {
        return rise;
    }
    let sill = [967, 989, 1000, 978, 990, 980][home.lot as usize % 6];
    sill as f32 * 0.001 * rise
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::houses::residential_lot;

    fn home(style: &str, lot: u32, tail: &str) -> HouseLook {
        HouseLook {
            style: style.into(),
            tier: None,
            lot,
            path: format!("models/v2/v2_house_{style}{tail}.glb"),
        }
    }

    #[test]
    fn a_street_keeps_all_three_trades_after_rebuilding_in_another_order() {
        for z in [-2000, 0, 2000, 4000] {
            let mut seen = [false; 3];
            for x in (0..16000).step_by(2000) {
                let lot = residential_lot("meso_sun", 17, x, z);
                let trade = middle("meso_sun", 3, lot);
                assert_eq!(trade, middle("meso_sun", 4, lot));
                seen[trade as usize] = true;
            }
            assert!(seen.into_iter().all(|b| b));
        }
        assert_eq!(middle("west_europe", 5, 0), 2);
    }

    #[test]
    fn nearby_addresses_are_distinct_at_every_tier_and_on_both_axes() {
        const STYLE: &str = "east_asia";
        for tier in [Some(1), None, Some(2), Some(3)] {
            let pick = |x, z| {
                let lot = residential_lot(STYLE, 107, x, z);
                alternate(STYLE, tier, lot).unwrap_or_else(|| {
                    if matches!(tier, Some(1 | 3)) {
                        return "original".into();
                    }
                    format!("trade-{}", middle(STYLE, 1, lot))
                })
            };
            for i in -8..8 {
                let x = 1000 * i;
                for j in -8..8 {
                    let z = 1000 * j;
                    let here = pick(x, z);
                    for delta in [2000, 3000, 4000, 5000] {
                        assert_ne!(here, pick(x + delta, z));
                        assert_ne!(here, pick(x, z + delta));
                    }
                }
            }
        }
    }

    #[test]
    fn a_long_row_uses_six_distinct_models_at_each_tier() {
        // Check the selected names, not just the numeric lots: two trades
        // resolving to a single suffix would still look like clones.
        const STYLE: &str = "east_asia";
        for tier in [Some(1), None, Some(2), Some(3)] {
            let pick = |i| {
                let lot = residential_lot(STYLE, 2137, 13000 + 2000 * i, 47000);
                if let Some(path) = alternate(STYLE, tier, lot) {
                    let prefix = match tier {
                        Some(1) => "_tier1",
                        Some(3) => "_tier3",
                        _ => "_v",
                    };
                    assert!(path.contains(prefix));
                    assert!(neighbour(STYLE, &path).is_some());
                    path
                } else if matches!(tier, Some(1 | 3)) {
                    "original".into()
                } else {
                    format!("trade-{}", middle(STYLE, 1, lot))
                }
            };
            let row: Vec<_> = (0..24).map(pick).collect();
            assert!(row.windows(5).all(|w| w[0] != w[4]));
            for segment in row.windows(8) {
                assert_eq!(
                    segment
                        .iter()
                        .collect::<std::collections::BTreeSet<_>>()
                        .len(),
                    6
                );
            }
            assert!(row.windows(12).all(|w| w[..6] != w[6..]));
        }
    }

    #[test]
    fn only_a_loaded_alternate_can_change_the_door_and_smoke() {
        assert!(alternate("west_europe", Some(1), 1).is_none());
        assert!(alternate("east_asia", None, 1).is_none());
        let mut guest = home("east_asia", 1, "_tier1b");
        assert_eq!(guest.door_milli(), 202);
        assert!(neighbour(&guest.style, &guest.path).unwrap().flue.is_some());
        guest.path = "models/v2/v2_house_east_asia_tier1.glb".into();
        assert_eq!(guest.door_milli(), 15);
        assert!(neighbour(&guest.style, &guest.path).is_none());
    }

    #[test]
    fn the_entrance_follows_the_loaded_house_even_on_a_missing_upgrade() {
        assert_eq!(home("steppe_nomad", 2, "_v3").door_milli(), 371);
        assert_eq!(home("east_asia", 1, "_v2").door_milli(), -192);
        assert_eq!(home("byzantine_med", 0, "").door_milli(), 20);
        let mut fallback = home("desert_oasis", 0, "");
        fallback.tier = Some(3);
        assert_eq!(fallback.door_milli(), -102);
        assert_eq!(fallback.height_scale(), 1.);
        fallback.path = "models/v2/v2_house_west_europe_tier3.glb".into();
        assert_eq!(fallback.door_milli(), 0);
        assert_eq!(fallback.height_scale(), 1.);
    }

    #[test]
    fn staggered_shared_roofs_do_not_shrink_on_the_closest_upgrades() {
        for lot in 0..30 {
            let small = home("meso_sun", lot, "_tier1").height_scale();
            let tall = home("east_asia", lot, "_tier3").height_scale();
            assert!(1.637 * small < 1.682 * home("meso_sun", lot, "").height_scale());
            let roof = [1.675, 1.745, 2.261, 1.834, 1.881, 1.845][lot as usize % 6]
                * home("east_asia", lot, "").height_scale();
            assert!(roof < 2.271 * tall);
            assert!(2.285 * tall < 2.3);
        }
        for tier in ["_tier1", "_tier3"] {
            let rise = |lot| home("nordic_viking", lot, tier).height_scale();
            assert!(rise(2) - rise(0) > 0.03);
            assert_eq!(home("west_europe", 0, tier).height_scale(), 1.);
        }
    }
}
