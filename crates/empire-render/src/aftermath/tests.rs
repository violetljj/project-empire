use super::*;
use bevy::mesh::VertexAttributeValues;
use empire_contracts::map::{MapBridge, MapBridgeStyle, TerrainType};

fn token(kind: Find, x: f32) -> DropSite {
    DropSite {
        kind,
        at: Vec2::new(x, 5.5),
        direction: Vec2::X,
        seed: 137,
        owner: 1,
        tick: 45,
        carrier: None,
    }
}

#[test]
fn the_staff_stays_in_the_mud_and_only_the_free_edge_stirs() {
    let points = |mesh: &Mesh| {
        mesh.attribute(Mesh::ATTRIBUTE_POSITION)
            .unwrap()
            .as_float3()
            .unwrap()
            .to_vec()
    };
    let first = points(&carving::sculpt(Find::Colours, 0, 0));
    let mut moved = 0;
    for wave in 1..carving::BREEZE {
        let mesh = carving::sculpt(Find::Colours, 0, wave);
        let next = points(&mesh);
        assert_eq!(first.len(), next.len());
        for (&p, &q) in first.iter().zip(&next) {
            let motion = Vec3::from(p).distance(Vec3::from(q));
            if motion > 0.0001 {
                assert!(p[2] > 0.23 && q[1] > 0. && motion < 0.032);
                moved += 1;
            }
        }
        let normals = mesh.attribute(Mesh::ATTRIBUTE_NORMAL).unwrap().as_float3().unwrap();
        assert!(normals.iter().all(|&n| Vec3::from(n).is_normalized()));
    }
    assert!(moved > 0 && moved < first.len() * usize::from(carving::BREEZE) / 3);
}

#[test]
fn issued_colours_and_provisional_seat_markings_are_not_interchangeable() {
    let mut site = token(Find::Colours, 4.1);
    let fallback = finish::Silk::of(site, 0, false);
    site.carrier = Some(Carrier {
        root: Entity::PLACEHOLDER,
        at: site.at,
        issued: true,
    });
    let royal = finish::Silk::of(site, 0, false);
    assert_ne!(royal, fallback);
    assert_ne!(royal, finish::Silk::of(site, 0, true));
    site.owner += 1;
    assert_eq!(royal, finish::Silk::of(site, 0, false));
}

#[test]
fn only_credible_patches_hold_debris_and_dirt_stops_at_the_bridge() {
    let mut map = MapDocument {
        format_version: 1,
        id: "valley".into(),
        name: String::new(),
        template_id: String::new(),
        seed: 0,
        width: 12,
        height: 12,
        elevation: vec![0; 144],
        terrain: vec![TerrainType::Grass; 144],
        player_starts: vec![],
        placements: vec![],
        bridges: None,
        territory: None,
        triggers: vec![],
    };
    let shaft = token(Find::Shaft, 5.5);
    let pose = footing::seat(&map, shaft).unwrap();
    assert!(pose.rotation.abs_diff_eq(Quat::IDENTITY, 0.001));
    map.terrain.fill(TerrainType::DeepWater);
    assert!(footing::seat(&map, shaft).is_none());
    for row in map.terrain.as_chunks_mut::<12>().0 {
        row[..2].fill(TerrainType::Grass);
        row[9..].fill(TerrainType::Grass);
    }
    map.bridges = Some(vec![MapBridge {
        id: "arch".into(),
        style: MapBridgeStyle::Stone,
        start_tile_x: 2,
        end_tile_x: 8,
        start_tile_y: 5,
        end_tile_y: 5,
        width_tiles: 3,
        deck_height_offset: 0.46,
    }]);
    assert!(footing::seat(&map, shaft).unwrap().translation.y > 0.3);
    assert!(footing::seat(&map, token(Find::Hooves, 5.5)).is_none());
    map.bridges = None;
    map.terrain.fill(TerrainType::Grass);
    map.elevation[5 * 12 + 5] = 3;
    assert!(footing::seat(&map, shaft).is_none());
}

#[test]
fn no_piece_is_big_enough_to_advertise_an_unseen_fight() {
    for kind in [
        Find::Arrow,
        Find::Hooves,
        Find::Shot,
        Find::Rock,
        Find::Shaft,
        Find::Shield,
        Find::Bow,
        Find::Lance,
        Find::Musket,
        Find::Colours,
        Find::Cart,
        Find::Wreck,
        Find::Gun,
    ] {
        let mesh = carving::sculpt(kind, 0, 0);
        let Some(VertexAttributeValues::Float32x3(points)) = mesh.attribute(Mesh::ATTRIBUTE_POSITION) else {
            panic!("missing remains")
        };
        assert!(points.len() >= 12);
        for &p in points {
            let v = Vec3::from(p);
            assert!(
                v.is_finite() && v.length() <= kind.radius() && v.y < 0.48,
                "{kind:?}: {p:?}"
            );
        }
        assert!(mesh.indices().unwrap().len() < 6000);
    }
    let flag = token(Find::Colours, 4.99);
    assert!(!flag.clear(&|x, _| x < 5));
    assert!(flag.clear(&|x, _| x <= 5));
}

#[test]
fn one_remnant_per_patch_falls_hold_then_fade_as_the_game_clock_advances() {
    let arrow = token(Find::Arrow, 1.);
    let fallen = token(Find::Shield, 1.1);
    let elsewhere = token(Find::Shield, 7.);
    let debris = |site| Relic {
        site,
        custody: Custody::Ground,
        breeze: 0,
        pose: default(),
        entity: None,
        alpha: FULL,
    };
    assert_eq!(place(&[debris(arrow)], fallen, 1), Some(0));
    assert_eq!(place(&[debris(fallen)], arrow, 1), None);
    assert_eq!(place(&[debris(fallen)], elsewhere, 1), None);
    assert_eq!(place(&[debris(fallen)], elsewhere, 2), Some(1));
    assert_eq!(fallen.alpha(fallen.tick), 0);
    let end = fallen.tick + fallen.kind.life();
    assert_eq!(fallen.alpha(end - 5 * SIM_TPS), FULL);
    assert_eq!(fallen.alpha(end - 2 * SIM_TPS), FULL / 2);
    assert_eq!(fallen.alpha(end), 0);
}
