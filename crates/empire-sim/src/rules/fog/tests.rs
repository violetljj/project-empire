use serde::Deserialize;

use crate::math::StateHasher;

use super::{FogOfWar, RevealMode, SightSeat, SightSource};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Seat {
    id: i32,
    team: i32,
    defeated: bool,
    mutual_allies: Vec<i32>,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Source {
    id: u32,
    owner_id: i32,
    tile_x: i32,
    tile_y: i32,
    radius: i32,
}

#[derive(Deserialize)]
struct Frame {
    seats: Vec<Seat>,
    sources: Vec<Source>,
    grid: Vec<u32>,
    explored: Vec<u32>,
    teams: Vec<u32>,
}

#[derive(Deserialize)]
struct Fixture {
    width: i32,
    height: i32,
    mode: RevealMode,
    frames: Vec<Frame>,
}

fn digest(values: impl Iterator<Item = i32>) -> u32 {
    let mut hash = StateHasher::default();
    for value in values {
        hash.write_int(value);
    }
    hash.digest()
}

#[test]
fn per_seat_grid_and_exploration_order_match_typescript() {
    let fixtures: Vec<Fixture> =
        serde_json::from_str(include_str!("../fixtures/fog.json")).expect("TS fog fixture");
    for (case, fixture) in fixtures.into_iter().enumerate() {
        let mut fog = FogOfWar::new(fixture.width, fixture.height, fixture.mode);
        for (tick, frame) in fixture.frames.into_iter().enumerate() {
            let seats: Vec<_> = frame
                .seats
                .into_iter()
                .map(|s| SightSeat {
                    id: s.id,
                    team: s.team,
                    defeated: s.defeated,
                    mutual_allies: s.mutual_allies,
                })
                .collect();
            let sources: Vec<_> = frame
                .sources
                .into_iter()
                .map(|s| SightSource {
                    id: s.id,
                    owner_id: s.owner_id,
                    tile_x: s.tile_x,
                    tile_y: s.tile_y,
                    radius: s.radius,
                })
                .collect();
            fog.update(&seats, &sources);
            for (i, seat) in seats.iter().enumerate() {
                assert_eq!(
                    digest(fog.grid(seat.id).iter().copied().map(i32::from)),
                    frame.grid[i],
                    "case {case}, frame {tick}, seat {} grid",
                    seat.id
                );
                assert_eq!(
                    digest(fog.explored_tiles(seat.id).iter().map(|&i| i as i32)),
                    frame.explored[i],
                    "case {case}, frame {tick}, seat {} exploration order",
                    seat.id
                );
            }
            for (team, expected) in frame.teams.into_iter().enumerate() {
                assert_eq!(
                    digest(fog.team_grid(team as i32).iter().copied().map(i32::from)),
                    expected,
                    "case {case}, frame {tick}, team {team}"
                );
            }
        }
    }
}
