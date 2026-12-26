use serde::Deserialize;

use crate::math::StateHasher;

use super::{FogOfWar, RevealMode, SightSeat, SightSource};

#[test]
fn restored_coverage_must_not_reveal_a_missing_exploration_on_removal() {
    let mut fog = FogOfWar::new(2, 2, RevealMode::Normal);
    let mut seat = super::SeatGrid::new(4, RevealMode::Normal);
    seat.coverage[1] = 1;
    fog.players.insert(0, seat);
    assert!(!fog.saved_grid_valid(2, 2));
    let mut visible = FogOfWar::new(2, 2, RevealMode::Visible);
    visible
        .players
        .insert(0, super::SeatGrid::new(4, RevealMode::Visible));
    assert!(visible.saved_grid_valid(2, 2));
}

#[test]
fn steady_sight_and_mid_frame_roster_changes_survive_cold_restore() {
    let mut live = FogOfWar::new(32, 32, RevealMode::Normal);
    let mut seats = [0, 1].map(|id| SightSeat {
        id,
        team: id,
        defeated: false,
        mutual_allies: Vec::new(),
    });
    let at = |id, owner_id, tile_x| SightSource {
        id,
        owner_id,
        tile_x,
        tile_y: 9,
        radius: 2,
    };
    let frames = [
        vec![at(2, 0, 7), at(4, 1, 19)],
        vec![at(2, 0, 8), at(4, 1, 19)],
        vec![at(2, 0, 9), at(3, 0, 15), at(4, 1, 20)],
        vec![at(2, 0, 10), at(4, 0, 19), at(2, 0, 11)],
        vec![at(4, 0, 21), at(2, 0, 12)],
        vec![at(4, 0, 21)],
        vec![],
    ];
    for (i, sources) in frames.iter().enumerate() {
        if i == 4 {
            seats[1].mutual_allies.push(0);
        }
        let mut restored: FogOfWar =
            serde_json::from_slice(&serde_json::to_vec(&live).unwrap()).unwrap();
        let old = live.snapshot(0);
        let bytes = old.as_slice().to_vec();
        live.update(&seats, sources);
        restored.update(&seats, sources);
        assert_eq!(old.as_slice(), bytes);
        assert_eq!(
            serde_json::to_vec(&live).unwrap(),
            serde_json::to_vec(&restored).unwrap()
        );
        let now = |id, x| live.is_visible(id, x, 9);
        match i {
            1 => assert!(!now(0, 5) && now(0, 10) && now(1, 19)),
            3 => assert!(!now(0, 15) && !now(1, 19) && now(0, 19) && !now(0, 8)),
            4 => assert!(now(1, 12) && now(1, 21)),
            6 => assert!(!now(0, 21) && !now(1, 21)),
            _ => {}
        }
    }
}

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
