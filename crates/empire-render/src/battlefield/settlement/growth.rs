//! Small, legal grid placements: no authored yaw, map-specific coordinates
//! in the solver, pre-existing street mask or high-density scenery required.
use super::{
    Lot, Paint, Plot, blank, edge, frontage, paint_streets, streets, streetscape::Network,
    tests::valley, ward,
};
use bevy::prelude::*;
use std::collections::BTreeSet;

fn plot(role: &str, id: u32) -> Plot {
    let mut plot = Plot::new(role, 0, id, 1.);
    plot.ward = true;
    plot.auto_front = role == "house";
    plot
}

fn at(plot: &Plot, x: f32, y: f32) -> Lot<'_> {
    Lot::new(
        Entity::from_raw_u32(plot.id).unwrap(),
        plot,
        &Transform::from_xyz(x, 0., y),
        true,
    )
}

#[test]
fn two_homes_face_and_join_an_open_high_street_instead_of_replacing_it() {
    let map = valley();
    let mut mask = blank(&map);
    let mut paint = Paint {
        cache: None,
        pixels: mask.data.as_mut().unwrap(),
        map: &map,
    };
    let croft = plot("house", 25);
    let inn = plot("house", 19);
    let hall = plot("town_center", 7);
    let market = plot("market", 5);
    let mut lots = [
        at(&croft, 7., 3.),
        at(&inn, 10., 3.),
        at(&hall, 3., 7.),
        at(&market, 13.5, 7.5),
    ];
    lots[0].door_milli = -502;
    lots[1].door_milli = -223;
    for l in &mut lots[..2] {
        l.complete = false;
        l.front = Vec2::NEG_Y;
    }
    // Simultaneous additions can take their bearings before the first
    // repaint. No residential lane or bakery belongs to a building site.
    let plan = Network::survey(&map, &lots, &[]);
    frontage::orient(&paint, &mut lots, &[], &plan, |_, _| {});
    assert!(lots[..2].iter().all(|l| l.front == Vec2::Y));
    let initial = paint_streets(&mut paint, &lots, &[], plan);
    assert_eq!(initial, BTreeSet::from([(2, 3)]));
    assert!(ward::uses(&lots, &initial)[..2].iter().all(Option::is_none));
    lots[0].complete = true;
    lots[1].complete = true;
    paint.pixels.fill(0);
    let roads = streets(&mut paint, &lots, &[]);
    assert_eq!(roads, BTreeSet::from([(0, 2), (1, 3), (2, 3)]));
    assert!(ward::uses(&lots, &roads)[..2].iter().all(Option::is_some));
    // Through route still paved. Two narrower footpaths below it; the gap
    // between them remains green, not a triangular fan of cart tracks.
    assert!(paint.texel(Vec2::new(8.5, 6.64))[1] > 210);
    for lot in &lots[..2] {
        let texel = paint.texel(lot.door() + lot.front * 1.1);
        assert!(texel[0] > 75 && texel[1] < 120 && texel[3] == 0);
    }
    assert!(paint.texel(Vec2::new(8.2, 5.1))[0] < 65);
}

#[test]
fn the_second_home_can_join_a_founding_lane_before_there_is_a_market() {
    let map = valley();
    let mut mask = blank(&map);
    let mut paint = Paint {
        cache: None,
        pixels: mask.data.as_mut().unwrap(),
        map: &map,
    };
    let mut first = plot("house", 8);
    first.auto_front = false;
    let hall = plot("town_center", 2);
    let second = plot("house", 9);
    let mut settled = second.clone();
    settled.auto_front = false;
    let mut lots = [at(&second, 8., 3.), at(&hall, 3., 7.), at(&first, 13., 7.)];
    lots[0].front = Vec2::X;
    lots[0].complete = false;
    lots[2].front = Vec2::NEG_X;
    let plan = Network::survey(&map, &lots, &[]);
    frontage::orient(&paint, &mut lots, &[], &plan, |_, _| {});
    assert_eq!(lots[0].front, Vec2::Y);
    assert_eq!(lots[2].front, Vec2::NEG_X);
    let initial = paint_streets(&mut paint, &lots, &[], plan);
    assert_eq!(initial, BTreeSet::from([(1, 2)]));
    lots[0].plot = &settled;
    lots[0].complete = true;
    paint.pixels.fill(0);
    let roads = streets(&mut paint, &lots, &[]);
    assert_eq!(roads, BTreeSet::from([(0, 1), (1, 2)]));
    assert!(paint.texel(Vec2::new(8., 5.35))[0] > 75);
}

#[test]
fn a_turn_in_needs_a_clear_door_and_a_friendly_live_street() {
    let map = valley();
    let house = plot("house", 23);
    let hall = plot("town_center", 12);
    let market = plot("market", 5);
    let wall = plot("stone_wall", 7);
    let lots = [
        at(&house, 7., 3.),
        at(&hall, 3., 7.),
        at(&market, 13.5, 7.5),
    ];
    let pull = |lots: &[Lot], fixed: &[(Vec2, f32)]| {
        let plan = Network::survey(&map, lots, fixed);
        plan.attraction(&map, lots, fixed, 0, Vec2::Y)
    };
    assert!(pull(&lots, &[]) > 0.);
    assert_eq!(pull(&lots, &[(Vec2::new(7., 5.4), 0.46)]), 0.);
    let mut blocked = lots.to_vec();
    blocked.insert(
        1,
        Lot {
            complete: false,
            ..at(&wall, 7.5, 5.5)
        },
    );
    assert_eq!(pull(&blocked, &[]), 0.);
    let mut other = house.clone();
    other.owner = 2;
    let mut foreign = lots;
    foreign[0].plot = &other;
    assert_eq!(pull(&foreign, &[]), 0.);
    assert_eq!(pull(&lots[..2], &[]), 0.);
}

#[test]
fn a_one_tile_setback_uses_the_shared_front_walk_even_without_public_buildings() {
    let map = valley();
    let mut mask = blank(&map);
    let mut paint = Paint {
        cache: None,
        pixels: mask.data.as_mut().unwrap(),
        map: &map,
    };
    let mut old = plot("house", 3);
    old.auto_front = false;
    let new = plot("house", 8);
    let mut lots = [at(&old, 4., 4.), at(&new, 8., 5.)];
    let plan = Network::survey(&map, &lots, &[]);
    frontage::orient(&paint, &mut lots, &[], &plan, |root, _| {
        assert_eq!(root, Entity::from_raw_u32(new.id).unwrap())
    });
    assert_eq!(lots[1].front, lots[0].front);
    let elbow = Vec2::new(4., 6.46);
    assert_eq!(
        paint_streets(&mut paint, &lots, &[], plan),
        BTreeSet::from([edge(0, 1)])
    );
    assert!(paint.texel(elbow)[0] > 200);
    assert!(paint.texel(Vec2::new(6., 4.5))[0] < 40);
    paint.pixels.fill(0);
    assert!(streets(&mut paint, &lots, &[(elbow, 0.48)]).is_empty());
}
