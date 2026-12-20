use super::*;

#[test]
fn bridge_track_reaches_only_an_open_arcade() {
    use empire_contracts::map::{MapBridge, MapBridgeStyle};
    let mut map = super::super::tests::valley();
    map.bridges = Some(vec![MapBridge {
        id: "crossing".into(),
        style: MapBridgeStyle::Stone,
        start_tile_x: 7,
        start_tile_y: 7,
        end_tile_x: 7,
        end_tile_y: 10,
        width_tiles: 2,
        deck_height_offset: 0.,
    }]);
    let apron = Vec2::new(7.5, 2.5);
    let door = Portal {
        centre: apron - Vec2::Y * 1.16,
        front: -Vec2::Y,
        gap: 2,
        owner: 0,
    };
    let paved = |arches: &[Portal], trees: &[(Vec2, f32)]| {
        let mut mask = super::super::blank(&map);
        let mut paint = Paint {
            cache: None,
            map: &map,
            pixels: mask.data.as_mut().unwrap(),
        };
        let (gates, _) = routes(&mut paint, &[], arches, trees, false);
        !gates.is_empty() && paint.texel(apron)[1] > 100
    };
    assert!(paved(&[door], &[]));
    assert!(!paved(&[door], &[(Vec2::new(7.5, 5.), 0.7)]));
    assert!(!paved(&[], &[]));
}

#[test]
fn arcade_back_lane_serves_only_a_clear_friendly_square() {
    use empire_contracts::map::{MapBridge, MapBridgeStyle};
    let mut map = super::super::tests::valley();
    map.bridges = Some(vec![MapBridge {
        id: "crossing".into(),
        style: MapBridgeStyle::Stone,
        start_tile_x: 7,
        start_tile_y: 10,
        end_tile_x: 7,
        end_tile_y: 11,
        width_tiles: 2,
        deck_height_offset: 0.,
    }]);
    let door = Portal {
        centre: Vec2::new(7.5, 7.),
        front: Vec2::Y,
        gap: 2,
        owner: 0,
    };
    let paved = |owner, trees: &[(Vec2, f32)]| {
        let mut mask = super::super::blank(&map);
        let mut paint = Paint {
            cache: None,
            map: &map,
            pixels: mask.data.as_mut().unwrap(),
        };
        let mut market = super::super::Plot::new("market", owner, 1, 1.5);
        market.ward = true;
        let square = Lot::new(
            Entity::PLACEHOLDER,
            &market,
            &Transform::from_xyz(7.5, 0., 1.8),
            true,
        );
        routes(&mut paint, &[square], &[door], trees, false);
        paint.texel(Vec2::new(7.5, 4.65))[1] > 100
    };
    assert!(paved(0, &[]));
    assert!(!paved(1, &[]));
    assert!(!paved(0, &[(Vec2::new(7.5, 4.65), 0.65)]));
}
