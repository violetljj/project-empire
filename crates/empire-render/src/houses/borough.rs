//! Four street addresses per tier. Model choices depend only on the lot,
//! never on construction order, visibility or the neighbours still standing.
use super::HouseLook;
mod households;

const EXTRA: [&str; 7] = [
    "v4", "tier1b", "tier1c", "tier1d", "tier3b", "tier3c", "tier3d",
];

pub(super) fn alternate(style: &str, tier: Option<i32>, lot: u32) -> Option<String> {
    let bay = (lot % 4) as usize;
    let index = match tier {
        Some(1) if bay != 0 => bay,
        Some(3) if bay != 0 => bay + 3,
        None | Some(2) if bay == 3 => 0,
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
    // Old installs still have three trades. If the fourth is unavailable,
    // repeat the second rather than the first house on the next block.
    match lot % 4 {
        3 => 1,
        bay => bay,
    }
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
    if !suffix(home).is_some_and(|s| s.starts_with("_tier1") || s.starts_with("_tier3"))
        || jambs(&home.style).is_none()
    {
        return 1.;
    }
    // V3 owns the tallest bay: at the eastern house its spire clears
    // 2.261 tiles already, just below the 2.271 tile final roof.
    let sill = [967, 989, 1000, 978][home.lot as usize % 4];
    (sill + home.lot / 4) as f32 * 0.001
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::houses::house_address;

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
            for x in [0, 2000, 4000, 6000] {
                let lot = house_address(x, z);
                let trade = middle("meso_sun", 3, lot);
                assert_eq!(trade, middle("meso_sun", 4, lot));
                seen[trade as usize] = true;
            }
            assert!(seen.into_iter().all(|b| b));
        }
        assert_eq!(middle("west_europe", 5, 0), 2);
    }

    #[test]
    fn the_fourth_address_is_distinct_at_every_tier_and_on_both_axes() {
        const STYLE: &str = "east_asia";
        for tier in [Some(1), None, Some(2), Some(3)] {
            let pick = |x, z| {
                let lot = house_address(x, z);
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
        for lot in 0..20 {
            let small = home("meso_sun", lot, "_tier1").height_scale();
            let tall = home("east_asia", lot, "_tier3").height_scale();
            assert!(1.637 * small < 1.682);
            let roof = [1.675, 1.745, 2.261][middle("east_asia", 1, lot) as usize];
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
