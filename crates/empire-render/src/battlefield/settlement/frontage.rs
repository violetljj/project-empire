//! Choose a street for a new household once, at groundbreaking. Bearings come
//! from the visible street, not a saved list of placements or the order of IDs.
use super::{
    Lot, Paint, clear,
    streetscape::{Network, obstructed},
};
use bevy::prelude::*;
use empire_contracts::map::TerrainType;

pub(super) fn orient(
    paint: &Paint,
    lots: &mut [Lot],
    fixed: &[(Vec2, f32)],
    network: &Network,
    mut settle: impl FnMut(Entity, Option<Quat>),
) {
    // Survey all simultaneous additions against the same snapshot. In
    // particular, don't read a sibling's freshly chosen orientation.
    let survey: Vec<_> = lots
        .iter()
        .enumerate()
        .filter(|(_, l)| {
            l.plot.street() && l.plot.role == "house" && l.plot.auto_front && l.plot.half == Vec2::ONE
        })
        .map(|(i, _)| (i, choose(paint, lots, fixed, network, i)))
        .collect();
    for (i, front) in survey {
        let lot = &mut lots[i];
        let rotation = front.filter(|&dir| dir.dot(lot.front) < 0.9999).map(|dir| {
            lot.front = dir;
            lot.half = lot.plot.half;
            Quat::from_rotation_y(dir.x.atan2(dir.y))
        });
        settle(lot.root, rotation);
    }
}

fn choose(
    paint: &Paint,
    lots: &[Lot],
    fixed: &[(Vec2, f32)],
    network: &Network,
    i: usize,
) -> Option<Vec2> {
    let home = lots[i];
    let mut best = None;
    let mut high = f32::NEG_INFINITY;
    for front in [Vec2::Y, Vec2::X, Vec2::NEG_Y, Vec2::NEG_X] {
        // A street may be one tile wide. Keep both the threshold and a
        // pedestrian's standing room clear of a tree, cliff, wall or water.
        let sill = home.threshold(front, 0.04);
        let door = home.threshold(front, 0.55);
        if !clear(paint.map, lots, i, i, sill, door) || obstructed(sill, door, fixed) {
            continue;
        }
        let mut score =
            street(paint, door, front) + network.attraction(paint.map, lots, fixed, i, front);
        let mut civic = None;
        let mut attraction = 0.;
        let mut court: f32 = 0.;
        let mut row: f32 = 0.;
        for (j, &other) in lots.iter().enumerate() {
            if i == j
                || other.plot.owner != home.plot.owner
                || !other.plot.street()
                || !other.connects()
            {
                continue;
            }
            let delta = other.centre - home.centre;
            let len2 = delta.length_squared();
            if !(1.0..=144.0).contains(&len2) {
                continue;
            }
            let along = delta.dot(front);
            let across = delta.perp_dot(front).abs();
            if other.complete && other.plot.civic() && along > across * 0.64 {
                let pull = 4.8 - 0.25 * len2.sqrt() - across * 0.21;
                if pull > attraction {
                    attraction = pull;
                    civic = Some((j, other.entry(door)));
                }
            }
            if other.plot.role != "house" || len2 > 36. {
                continue;
            }
            // An established neighbour down the same block suggests continuing
            // its eaves. Across a court, face the shared open space instead.
            if !other.plot.auto_front && other.front.dot(front) > 0.99 && along.abs() < 1.3 {
                row = row.max(2.55 - across * 0.16);
            }
            if along >= 3. && across <= 2. {
                let facing = !other.plot.auto_front && other.front.dot(front) < -0.99;
                court = court.max((if facing { 2.7 } else { 1.25 }) - across * 0.3);
            }
        }
        // Only the strongest public-space candidate per side is ray-tested.
        if let Some((j, end)) = civic
            && (door.distance_squared(end) < 0.12
                || (clear(paint.map, lots, i, j, door, end) && !obstructed(door, end, fixed)))
        {
            score += attraction;
        }
        score += row + court;
        // Spatial tie-break for greenfield plots. Small enough that a real
        // street or a neighbouring courtyard wins over it.
        score +=
            (home.centre.dot(Vec2::new(1.71, 2.31)) + front.dot(Vec2::new(2.4, 0.81))).sin() * 0.14;
        if score > high {
            best = Some(front);
            high = score;
        }
    }
    best
}

fn street(paint: &Paint, door: Vec2, front: Vec2) -> f32 {
    let mut score: f32 = 0.;
    // Look along the threshold, not through the next house. Ignore the dark
    // foundation channel: a solid wall is not a street.
    for offset in [-0.71, 0., 0.71] {
        let p = door + front.perp() * offset;
        if p.min_element() < 0. || p.x >= paint.map.width as f32 || p.y >= paint.map.height as f32 {
            continue;
        }
        let tile = p.y as usize * paint.map.width as usize + p.x as usize;
        if paint.map.terrain[tile] == TerrainType::Dirt {
            score += 0.62;
        }
        let colour = paint.texel(p);
        if colour[2] < 115 && colour[0] > 65 {
            score += (f32::from(colour[0]) + f32::from(colour[1].max(colour[3]))) / 220.;
        }
    }
    score
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::battlefield::settlement::{Plot, blank, tests::valley};

    #[test]
    fn household_prefers_the_public_square_or_a_clear_street_and_then_stays_put() {
        let map = valley();
        let mut mask = blank(&map);
        let mut paint = Paint {
            cache: None,
            pixels: mask.data.as_mut().unwrap(),
            map: &map,
        };
        let mut house = Plot::new("house", 0, 5, 1.);
        house.ward = true;
        house.auto_front = true;
        let mut market = Plot::new("market", 0, 9, 1.5);
        market.ward = true;
        let home = Lot::new(
            Entity::PLACEHOLDER,
            &house,
            &Transform::from_xyz(5., 0., 5.),
            false,
        );
        let square = Lot::new(
            Entity::PLACEHOLDER,
            &market,
            &Transform::from_xyz(11., 0., 5.),
            true,
        );
        let mut fresh = [home, square];
        let network = Network::survey(&map, &fresh, &[]);
        orient(&paint, &mut fresh, &[], &network, |_, yaw| {
            assert!((yaw.expect("quarter turn") * Vec3::Z).x > 0.999);
        });
        assert_eq!(fresh[0].front, Vec2::X);
        paint.lane(Vec2::new(3., 3.45), Vec2::new(7., 3.45), true);
        let blocked = [(Vec2::new(6.55, 5.), 0.54)];
        assert_eq!(
            choose(&paint, &[home, square], &blocked, &network, 0),
            Some(Vec2::NEG_Y)
        );
        let mut settled = house.clone();
        settled.auto_front = false;
        let mut row = [
            Lot {
                plot: &settled,
                ..fresh[0]
            },
            square,
        ];
        orient(&paint, &mut row, &blocked, &network, |_, _| {
            panic!("an established house turned")
        });
    }
}
