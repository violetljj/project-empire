//! Attached details in the exported x/right, y/up, z/street-facing frame.
//! Index by the *loaded* suffix: a missing tier must never move a flue or door.
use bevy::prelude::Vec3;

#[derive(Clone, Copy)]
pub(crate) struct Household {
    pub door: i16,
    pub flue: Option<Vec3>,
}

const fn cold(door: i16) -> Household {
    Household { door, flue: None }
}

const fn smoke(door: i16, x: i16, y: i16, z: i16) -> Household {
    Household {
        door,
        flue: Some(Vec3::new(
            x as f32 * 0.001,
            y as f32 * 0.001,
            z as f32 * 0.001,
        )),
    }
}

// Fourth trade, three new cottages, three new tall residences. Milli-tiles.
pub(super) fn details(style: &str) -> Option<[Household; 7]> {
    Some(match style {
        "steppe_nomad" => [
            cold(226),
            smoke(-211, -211, 1347, -311),
            cold(193),
            smoke(137, 759, 392, 690),
            cold(-147),
            cold(-177),
            smoke(213, 213, 2153, -215),
        ],
        "east_asia" => [
            cold(-273),
            smoke(202, -96, 1417, -529),
            cold(-294),
            cold(104),
            smoke(-120, 396, 2164, -517),
            cold(219),
            cold(291),
        ],
        "desert_oasis" => [
            cold(241),
            cold(-150),
            cold(141),
            cold(172),
            cold(91),
            cold(-183),
            cold(-147),
        ],
        "nordic_viking" => [
            cold(289),
            cold(184),
            smoke(-197, 560, 1487, 286),
            cold(-295),
            smoke(244, 492, 1947, -325),
            smoke(-69, -182, 2032, -580),
            smoke(-227, -579, 1673, -357),
        ],
        "meso_sun" => [
            cold(-303),
            cold(267),
            cold(-241),
            cold(-148),
            cold(252),
            cold(-276),
            cold(51),
        ],
        "byzantine_med" => [
            cold(-166),
            cold(204),
            cold(58),
            cold(-222),
            cold(319),
            cold(-273),
            cold(-55),
        ],
        "ironforge_guild" => [
            cold(-258),
            cold(-203),
            smoke(217, 538, 1566, -453),
            smoke(-119, 501, 1497, -73),
            cold(-232),
            smoke(-228, -594, 2209, -362),
            smoke(64, 599, 2242, -371),
        ],
        _ => return None,
    })
}
