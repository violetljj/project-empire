//! The three inhabited bays and the two shared end tiers of a borough street.
use super::HouseLook;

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
    // One of each trade per four bays. The end bay varies with the course
    // rather than repeating the same pair of shops on every cross street.
    match lot % 4 {
        3 => (lot / 4) % 2,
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
    if !matches!(suffix(home), Some("_tier1.glb" | "_tier3.glb")) || jambs(&home.style).is_none() {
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
