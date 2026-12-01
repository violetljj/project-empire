use empire_contracts::generated::{AgeId, TerrainType};
use empire_sim::engine::MatchConfig;

use super::Home;

pub(super) fn prepare(config: &mut MatchConfig, home: Home) {
    config.starting_age = Some(AgeId::Castle);
    let map = &mut config.map;
    home.clear(map, -14, -13, 14, 15);
    // The castle-age kit adds houses, the barracks and blacksmith in the central courtyard.
    for (id, x, y) in [
        ("castle", -6, -7),
        ("monastery", 0, -7),
        ("university", 4, -7),
        ("chapter_house", -11, -7),
        ("jousting_arena", 8, -7),
        ("market", -6, 3),
        ("guild_hall", -10, 3),
        ("siege_workshop", 5, 4),
        ("archery_range", 5, 0),
        ("stable", 9, 0),
        ("watch_tower", -8, -2),
        ("lumber_camp", -10, 8),
        ("mining_camp", -6, 8),
        ("mill", -2, 8),
        ("granary", 1, 8),
        ("farm", 4, 9),
        ("farm", 8, 9),
        ("outpost", 11, 4),
        ("keep_tower", 10, -11),
        ("war_camp", 6, -11),
        ("treasury_vault", -1, -12),
        ("landmark_feudal_eco", -6, -12),
        ("landmark_castle_mil", -11, -12),
        ("dock", -12, 12),
        ("harbor_fort", -8, 12),
    ] {
        home.place(map, id, 0, x, y);
    }
    for (wall, gate, y) in [
        ("palisade_wall", "palisade_gate", -9),
        ("stone_wall", "stone_gate", -4),
    ] {
        for x in 1..=6 {
            home.place(map, if x == 3 { gate } else { wall }, 0, x, y);
        }
    }
    // Land at the dock entrance, shallow water on the far side of both harbor buildings.
    for dy in 11..=15 {
        for dx in -14..=-6 {
            let i = ((home.y + dy) * map.width + home.x + dx) as usize;
            map.elevation[i] = i32::from(dy == 11);
            map.terrain[i] = match dy {
                15 => TerrainType::DeepWater,
                14 => TerrainType::ShallowWater,
                _ => TerrainType::Sand,
            };
        }
    }
}
