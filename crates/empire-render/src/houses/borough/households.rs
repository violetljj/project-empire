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

// In EXTRA order: three additional trades, five cottages and five tall houses.
pub(super) fn details(style: &str) -> Option<[Household; 13]> {
    Some(match style {
        "steppe_nomad" => [
            cold(226),
            smoke(-91, -91, 1857, -171),
            cold(212),
            smoke(-211, -211, 1347, -311),
            cold(193),
            smoke(137, 759, 392, 690),
            smoke(-91, -91, 1475, -171),
            cold(194),
            cold(-147),
            cold(-177),
            smoke(213, 213, 2153, -215),
            smoke(-91, -91, 2193, -171),
            cold(235),
        ],
        "east_asia" => [
            cold(-273),
            cold(-251),
            cold(213),
            smoke(202, -96, 1417, -529),
            cold(-294),
            cold(104),
            cold(92),
            cold(-162),
            smoke(-120, 396, 2164, -517),
            cold(219),
            cold(291),
            cold(296),
            cold(-207),
        ],
        "desert_oasis" => [
            cold(241),
            cold(-54),
            cold(166),
            cold(-150),
            cold(141),
            cold(172),
            cold(187),
            cold(-71),
            cold(91),
            cold(-183),
            cold(-147),
            cold(64),
            cold(-27),
        ],
        "nordic_viking" => [
            cold(289),
            smoke(-102, 258, 1845, -283),
            cold(269),
            cold(184),
            smoke(-197, 560, 1487, 286),
            cold(-295),
            smoke(-114, 258, 1468, -283),
            cold(269),
            smoke(244, 492, 1947, -325),
            smoke(-69, -182, 2032, -580),
            smoke(-227, -579, 1673, -357),
            smoke(-78, 258, 2189, -283),
            smoke(269, 483, 2136, -377),
        ],
        "meso_sun" => [
            cold(-303),
            cold(116),
            cold(-143),
            cold(267),
            cold(-241),
            cold(-148),
            cold(-258),
            cold(287),
            cold(252),
            cold(-276),
            cold(51),
            cold(-328),
            cold(66),
        ],
        "byzantine_med" => [
            cold(-166),
            cold(61),
            cold(290),
            cold(204),
            cold(58),
            cold(-222),
            cold(97),
            cold(-83),
            cold(319),
            cold(-273),
            cold(-55),
            cold(-108),
            cold(-39),
        ],
        "ironforge_guild" => [
            cold(-258),
            smoke(-159, -461, 1972, -394),
            cold(163),
            cold(-203),
            smoke(217, 538, 1566, -453),
            smoke(-119, 501, 1497, -73),
            smoke(209, 432, 1535, -424),
            cold(-216),
            cold(-232),
            smoke(-228, -594, 2209, -362),
            smoke(64, 599, 2242, -371),
            smoke(108, 578, 2235, -423),
            cold(12),
        ],
        _ => return None,
    })
}
