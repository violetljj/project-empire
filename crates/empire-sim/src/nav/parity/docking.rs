use empire_contracts::generated::{EntityDefFootprintShape, Vec2i};
use serde::Deserialize;

use crate::nav::{
    DockOccupant, LAND, NavGrid, SiegeBerthRequest, SiegeBody, TravelProfile, WorkSite,
    siege_approach, work_approach,
};

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub(super) enum Case {
    Work {
        id: u32,
        from: Vec2i,
        at: Vec2i,
        size: (i32, i32),
        rotation: usize,
        bodies: Vec<(Vec2i, i32)>,
        path: Vec<Vec2i>,
    },
    Siege {
        from: Vec2i,
        at: Vec2i,
        size: (i32, i32),
        retry: bool,
        previous: Vec2i,
        melee_reach: i32,
        bodies: Vec<Body>,
        path: Vec<Vec2i>,
    },
}

#[derive(Deserialize)]
pub(super) struct Body {
    position: Vec2i,
    radius: i32,
    melee_reach: Option<i32>,
    last_waypoint: Option<Vec2i>,
}

pub(super) fn check(grid: &NavGrid, fixture: Case, number: usize) {
    let p = TravelProfile {
        mask: LAND,
        team: Some(1),
        radius: 300,
        excluded_tiles: None,
    };
    match fixture {
        Case::Work {
            id,
            from,
            at,
            size,
            rotation,
            bodies,
            path,
        } => {
            let bodies: Vec<_> = bodies
                .into_iter()
                .map(|(position, radius)| DockOccupant { position, radius })
                .collect();
            let site = WorkSite {
                position: at,
                shape: EntityDefFootprintShape::Grid,
                size,
                radius: 300,
                farm: false,
            };
            assert_eq!(
                work_approach(grid, (id, &from), &site, p, &bodies, rotation),
                path,
                "case {number} work berth"
            );
        }
        Case::Siege {
            from,
            at,
            size,
            retry,
            previous,
            melee_reach,
            bodies,
            path,
        } => {
            let bodies: Vec<_> = bodies
                .into_iter()
                .map(|body| SiegeBody {
                    position: body.position,
                    radius: body.radius,
                    melee_reach: body.melee_reach,
                    last_waypoint: body.last_waypoint,
                })
                .collect();
            let request = SiegeBerthRequest {
                start: &from,
                center: &at,
                footprint: size,
                profile: p,
                melee_reach: Some(melee_reach),
                crew_size: bodies.len(),
                retry,
                previous: Some(&previous),
            };
            assert_eq!(
                siege_approach(grid, &request, &bodies),
                path,
                "case {number} siege berth"
            );
        }
    }
}
