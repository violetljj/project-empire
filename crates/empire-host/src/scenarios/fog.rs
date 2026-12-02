use std::io;

use empire_sim::{content::ContentRegistry, engine::MatchConfig, math::MILLI_TILE, nav::LAND};

use super::Home;
use crate::{engine_runner::EngineRunner, match_files};

pub(super) fn fog_runner(
    registry: ContentRegistry,
    mut config: MatchConfig,
) -> io::Result<EngineRunner> {
    let start = config
        .map
        .player_starts
        .first()
        .ok_or_else(|| io::Error::other("fog scene has no home town"))?;
    let home = Home {
        x: start.tile_x,
        y: start.tile_y,
    };
    // This meadow is in the opening camera, just beyond the home town's sight radius.
    home.place(&mut config.map, "house", 1, 9, 7);
    let (engine, viewer) = match_files::create_engine(registry, config)?;
    let world = engine.world();
    let scout = world
        .entities
        .iter()
        .find(|e| e.owner_id == viewer && e.def_id == "scout_cavalry")
        .ok_or_else(|| io::Error::other("fog scene has no opening cavalry scout"))?;
    let (id, home_x, home_y) = (scout.id, scout.x, scout.y);
    let team = Some(world.players[&viewer].team);

    // Sample the western two thirds with the opening scout's real line of sight. Each stop
    // uses regular observations, so terrain and previously visible actors are remembered
    // just as during a match. The eastern frontier stays unexplored.
    let mut stops = Vec::new();
    for y in (3..world.map.height).step_by(8) {
        for x in (3..world.map.width * 2 / 3).step_by(8) {
            if let Some(tile) = world.nav.find_nearest_walkable_tile(x, y, LAND, 3, team) {
                stops.push(tile);
            }
        }
    }
    let mut runner = EngineRunner::new(engine, viewer);
    for tile in stops {
        runner.observe_scout_position(
            id,
            tile.x * MILLI_TILE + MILLI_TILE / 2,
            tile.y * MILLI_TILE + MILLI_TILE / 2,
        );
    }
    runner.observe_scout_position(id, home_x, home_y);
    Ok(runner)
}

#[cfg(test)]
mod tests {
    use empire_sim::rules::{EXPLORED, UNEXPLORED};

    use super::*;
    use crate::{
        blackwood,
        runner::{SimRunner, WorldView},
    };

    #[test]
    fn opening_shows_a_remembered_enemy_house_at_the_edge_of_town() {
        let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        let runner = fog_runner(registry, config).unwrap();
        let mut frame = WorldView::default();
        runner.write_view(&mut frame);
        let seat = frame.player_view.as_ref().unwrap();
        assert_eq!(seat.tick, 0);
        let explored = seat.fog.iter().filter(|&&v| v == EXPLORED).count();
        let unexplored = seat.fog.iter().filter(|&&v| v == UNEXPLORED).count();
        assert!(
            explored > seat.fog.len() / 2,
            "{explored} of {} tiles remembered",
            seat.fog.len()
        );
        assert!(
            unexplored > seat.fog.len() / 5,
            "{unexplored} of {} tiles unexplored",
            seat.fog.len()
        );
        let house = frame
            .remembered
            .iter()
            .find(|a| a.owner_id == 1 && a.def_id.as_ref() == "house")
            .unwrap();
        let home = &frame.native_map.as_ref().unwrap().player_starts[0];
        assert_eq!(
            (house.x as i32, house.z as i32),
            (home.tile_x + 10, home.tile_y + 8)
        );
        let tile = house.z as usize * seat.map_width as usize + house.x as usize;
        assert_eq!(seat.fog[tile], EXPLORED);
        assert!(frame.entities.iter().all(|a| a.id != house.id));
    }
}
