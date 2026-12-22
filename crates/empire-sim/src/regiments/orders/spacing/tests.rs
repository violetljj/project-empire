use super::*;
use empire_contracts::map::{MapDocument, TerrainType};

fn field() -> NavGrid {
    NavGrid::new(&MapDocument {
        format_version: 1,
        name: "Berths".into(),
        id: "berths".into(),
        template_id: "berths".into(),
        seed: 1221,
        width: 32,
        height: 32,
        elevation: vec![0; 1024],
        terrain: vec![TerrainType::Grass; 1024],
        player_starts: Vec::new(),
        placements: Vec::new(),
        territory: None,
        bridges: None,
        triggers: Vec::new(),
    })
}

fn body(radius: i32) -> TravelProfile<'static> {
    TravelProfile {
        mask: LAND,
        team: Some(1),
        radius,
        excluded_tiles: None,
    }
}

fn squad(n: i32, radius: i32, origin: i32, spacing: i32) -> Footprint {
    Footprint {
        members: (0..n)
            .map(|i| FormationMember {
                id: i,
                x: origin,
                y: 14000 + i * 1000,
                rank: 1,
                radius,
            })
            .collect(),
        bodies: (0..n).map(|i| (i, body(radius))).collect(),
        formation: FormationType::Line,
        pitch: Some(spacing),
        line: None,
    }
}

#[test]
fn opposite_approaches_translate_a_whole_company_not_the_parked_ram() {
    let nav = field();
    for side in [-1, 1] {
        let riders = squad(6, 360, 16000 + side * 7000, 1200);
        let center = Vec2i { x: 16000, y: 16000 };
        let target = Vec2i {
            x: 16000,
            y: 16000 + side * 3250,
        };
        let raw = riders.slots(&target);
        // A turned line fans out from its company center. Put a stationary
        // large ram half a tile from the inner file, not from its standard.
        let closest = raw
            .iter()
            .min_by_key(|s| s.at.y.abs_diff(center.y))
            .unwrap();
        let ram = Slot {
            at: Vec2i {
                x: closest.at.x,
                y: closest.at.y - side * 500,
            },
            profile: body(480),
        };
        let taken = [ram];
        let (to, slots) = riders.shift(&nav, &center, &target, &raw, &taken).unwrap();
        assert_ne!(to, target);
        assert!(slots.iter().all(|s| !s.clashes(&taken[0])));
        assert_eq!(slots.len(), 6);
        let reissued = riders.slots(&to);
        assert!(reissued.iter().zip(&slots).all(|(a, b)| a.at == b.at));
        assert!(riders.shift(&nav, &center, &to, &slots, &taken).is_none());
    }
}

#[test]
fn different_radii_and_a_tangent_do_not_move_an_already_clear_order() {
    let nav = field();
    let unit = squad(1, 300, 4000, 850);
    let center = Vec2i { x: 15000, y: 15000 };
    let target = Vec2i { x: 15800, y: 15000 };
    let raw = unit.slots(&target);
    for radius in [280, 480] {
        let neighbor = Slot {
            at: center.clone(),
            profile: body(radius),
        };
        assert!(
            unit.shift(&nav, &center, &target, &raw, &[neighbor])
                .is_none()
        );
    }
    let ram = Slot {
        at: Vec2i { x: 15001, y: 15000 },
        profile: body(480),
    };
    assert!(unit.shift(&nav, &center, &target, &raw, &[ram]).is_some());
}

#[test]
fn packed_wall_does_not_send_a_second_soldier_across_the_stone() {
    let mut nav = field();
    let unit = squad(1, 300, 4000, 850);
    let target = Vec2i { x: 15500, y: 15500 };
    let raw = unit.slots(&target);
    for (x, y, width, height) in [
        (14, 14, 3, 1),
        (14, 16, 3, 1),
        (14, 15, 1, 1),
        (16, 15, 1, 1),
    ] {
        nav.stamp_obstacle(x, y, width, height, 1, None);
    }
    let ram = Slot {
        at: target.clone(),
        profile: body(480),
    };
    assert!(unit.shift(&nav, &target, &target, &raw, &[ram]).is_none());
}

#[test]
fn drawn_line_keeps_its_extent_and_facing_when_a_side_is_taken() {
    let nav = field();
    let mut unit = squad(3, 300, 5000, 850);
    unit.line = Some((Vec2i { x: 0, y: 2000 }, 0));
    let target = Vec2i { x: 15000, y: 15000 };
    let raw = unit.slots(&target);
    let taken = [Slot {
        at: raw[1].at.clone(),
        profile: body(300),
    }];
    let (_, adjusted) = unit.shift(&nav, &target, &target, &raw, &taken).unwrap();
    let delta = (
        raw[0].at.x - adjusted[0].at.x,
        raw[0].at.y - adjusted[0].at.y,
    );
    for (a, b) in raw.iter().zip(&adjusted) {
        assert_eq!((a.at.x - b.at.x, a.at.y - b.at.y), delta);
        assert!(!b.clashes(&taken[0]));
    }
}

#[test]
fn flanking_riders_keep_their_two_wings_clear_of_the_mixed_order_center() {
    // Desktop charge reversal: the innermost of the six scouts was
    // assigned 0.57 tile from the ram (combined radius 0.84).
    let nav = field();
    let mut riders = squad(6, 360, 20194, 1200);
    riders.formation = FormationType::Flank;
    for member in &mut riders.members {
        member.y += 3670;
    }
    let center = Vec2i { x: 10516, y: 17509 };
    let target = Vec2i { x: 11808, y: 14151 };
    let raw = riders.slots(&target);
    let taken = [Slot {
        at: center.clone(),
        profile: body(480),
    }];
    assert!(raw.iter().any(|s| s.clashes(&taken[0])));
    let (_, slots) = riders.shift(&nav, &center, &target, &raw, &taken).unwrap();
    assert!(slots.iter().all(|s| !s.clashes(&taken[0])));
}
