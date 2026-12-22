//! Keep the street to a nearby ford or bridge usable in both directions.
//! A wide road to a different flag doesn't help returning porters pass an
//! outbound regiment in the last tile between a berry patch and the bank.
use super::super::roads::Tile;
use super::{Footprint, PlayerView, Roads};
use empire_contracts::map::TerrainType;

pub(super) fn approach(
    view: &PlayerView,
    town: Footprint,
    map: &Roads,
    lot: Footprint,
) -> Vec<Tile> {
    if view.population < 16 || !town.padded(13).overlaps(lot) {
        return Vec::new();
    }
    survey(town, map, lot, |(x, y)| {
        matches!(view.tile_terrain(x, y), Some(TerrainType::ShallowWater))
            || view.is_explored(x, y) && view.is_bridge_tile(x, y)
    })
}

pub(super) fn cuts(lane: &[Tile], lot: Footprint) -> bool {
    lane.iter().any(|&(x, y)| lot.intersects(x, y, 2, 2))
}

fn survey(town: Footprint, map: &Roads, lot: Footprint, water: impl Fn(Tile) -> bool) -> Vec<Tile> {
    let belt = town.padded(12);
    // The search starts from any side of the town. Its two-by-two window
    // must actually enter a crossing, not just run parallel to the shore.
    let Some(first) = map.column(town, belt, None, |sq| sq.tiles().all(&water)) else {
        return Vec::new();
    };
    if cuts(&first, lot) {
        // A different way into this same landing is fine. A road into
        // another arm of the river is not a substitute. Keep the alternate
        // witness when checking all subsequent candidate lots.
        let (x, y) = first[0];
        if let Some(byway) = map.column(town, belt, Some(lot), |sq| {
            sq.intersects(x, y, 2, 2) && sq.tiles().all(&water)
        }) {
            return byway;
        }
    }
    first
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_different_boulevard_does_not_replace_the_river_landing() {
        let engine = super::super::super::super::objective_tests::district_scene();
        let view = engine.world().desktop_player_view(0).unwrap();
        let town = Footprint {
            x: 6,
            y: 6,
            width: 4,
            height: 4,
        };
        let mut map = Roads::new(&view, town);
        map.mark(town.padded(14), false);
        // One wide road goes south; another reaches shallow water to
        // the east. The proposed house would leave a single file there.
        map.mark(
            Footprint {
                x: 6,
                y: 10,
                width: 2,
                height: 15,
            },
            true,
        );
        map.mark(
            Footprint {
                x: 10,
                y: 6,
                width: 8,
                height: 2,
            },
            true,
        );
        let lot = Footprint {
            x: 12,
            y: 7,
            width: 2,
            height: 2,
        };
        map.mark(lot, true);
        let water = |(x, y)| x >= 16 && (6..=7).contains(&y);
        assert!(map.wide_exit(town, Some(lot)).is_some());
        assert!(cuts(&survey(town, &map, lot, water), lot));
        // A one-tile sliver or the edge of unexplored fog cannot establish
        // a two-way street. An actual alternative allows this same house.
        assert!(survey(town, &map, lot, |p| water(p) && p.1 == 7).is_empty());
        map.mark(
            Footprint {
                x: 10,
                y: 5,
                width: 6,
                height: 1,
            },
            true,
        );
        let lane = survey(town, &map, lot, water);
        assert!(!lane.is_empty() && !cuts(&lane, lot));
    }
}
