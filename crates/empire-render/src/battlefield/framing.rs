//! Frame the starting settlement, not the fog beyond it. Never size the view
//! from another seat's troops, unrevealed resources or a later tick.
use super::BattlefieldMap;
use bevy::prelude::*;
use empire_contracts::generated::EntityKind;

const VILLAGE: f32 = 20.4;
const OVERVIEW: f32 = 34.;

fn fit(offsets: impl Iterator<Item = Vec2>) -> f32 {
    let mut height = VILLAGE;
    let mut any = false;
    for p in offsets {
        any = true;
        // A 45-degree yaw with a (1,1,1) camera. Reserve space above a
        // far roof, below the near doorstep and on both sides on 4:3.
        let x = (p.x - p.y).abs() * std::f32::consts::FRAC_1_SQRT_2;
        let y = (p.x + p.y).abs() / 6_f32.sqrt();
        height = height.max((x + 3.5) * 1.5).max((y + 5.5) * 2.);
        if height >= OVERVIEW {
            return OVERVIEW;
        }
    }
    if any { height } else { OVERVIEW }
}

pub(super) fn height(field: &BattlefieldMap, owner: i32, focus: Vec2) -> f32 {
    fit(field
        .initial_entities
        .iter()
        .filter(|e| e.owner_id == owner && e.kind == EntityKind::Building)
        .map(|e| Vec2::new(e.position[0] as f32, e.position[1] as f32) * 0.001 - focus))
}

#[test]
fn open_close_to_home_but_fit_both_diagonals_of_a_town() {
    assert_eq!(fit([Vec2::splat(-2.)].into_iter()), VILLAGE);
    for d in [Vec2::ONE, Vec2::new(1., -1.)] {
        assert!(fit([d * 8.].into_iter()) > VILLAGE);
        assert_eq!(fit([d * 20.].into_iter()), OVERVIEW);
    }
    assert_eq!(fit(std::iter::empty()), OVERVIEW);
}
