//! Read-only late-match diagnostics for the arena's endgame observer.
use empire_contracts::generated::{DiplomaticStance, EntityActionState, EntityKind, Vec2i};
use empire_sim::{
    engine::World,
    nav::{LAND, TravelProfile, clear_sweep},
};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub(super) struct Timeline {
    windows: Vec<Window>,
    initial_capture_access: [Vec<String>; 2],
    last_capture_access: [Vec<String>; 2],
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Window {
    tick: u32,
    hostile: bool,
    truce: bool,
    seats: [Force; 2],
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Force {
    military: usize,
    siege: usize,
    stationary_ordered: usize,
    enemy_targets: usize,
    siege_targets: usize,
    buildings: usize,
    weariness: i32,
}

impl Timeline {
    pub(super) fn before(&mut self, world: &World) {
        self.initial_capture_access = connected_capture_points(world);
        self.sample(world);
    }

    pub(super) fn after(&mut self, world: &World) {
        self.last_capture_access = connected_capture_points(world);
        self.sample(world);
    }

    pub(super) fn sample(&mut self, world: &World) {
        let [a, b] = [&world.players[&0], &world.players[&1]];
        let mut window = Window {
            tick: world.tick,
            hostile: a.stance(1) == DiplomaticStance::Enemy
                || b.stance(0) == DiplomaticStance::Enemy,
            truce: world.treaty_remaining_ticks > 0
                || a.truces.get(&1).is_some_and(|&end| end > world.tick as i32)
                || b.truces.get(&0).is_some_and(|&end| end > world.tick as i32),
            ..Default::default()
        };
        for (seat, player) in window.seats.iter_mut().zip([a, b]) {
            seat.weariness = player.war_weariness;
        }
        for actor in world
            .entities
            .iter()
            .filter(|a| a.hp > 0 && a.is_complete && a.owner_id >= 0)
        {
            let Some(force) = window.seats.get_mut(actor.owner_id as usize) else {
                continue;
            };
            let def = world.get_def_for_entity(actor);
            force.buildings += usize::from(def.kind == EntityKind::Building);
            if def.kind != EntityKind::Unit
                || actor.garrisoned_in_id.is_some()
                || !def.tags.iter().any(|tag| tag == "military")
            {
                continue;
            }
            force.military += 1;
            force.siege += usize::from(def.tags.iter().any(|tag| tag == "siege"));
            if let Some(target) = actor.target_entity_id.and_then(|id| world.entities.get(id))
                && target.hp > 0
                && target.owner_id >= 0
                && target.owner_id != actor.owner_id
            {
                force.enemy_targets += 1;
                force.siege_targets +=
                    usize::from(world.get_def_for_entity(target).kind == EntityKind::Building);
            }
            if (matches!(actor.action, EntityActionState::Moving)
                || actor.attack_move_target.is_some())
                && actor
                    .previous_velocity
                    .as_ref()
                    .is_none_or(|v| v.x == 0 && v.y == 0)
            {
                force.stationary_ordered += 1;
            }
        }
        self.windows.push(window);
    }
}

// Positive evidence only: ordinary land units can traverse a connected path of tile centres
// to a capturable location in the correct district (not necessarily the exact marker).
fn connected_capture_points(world: &World) -> [Vec<String>; 2] {
    let Some(regions) = world.map.territory.as_ref() else {
        return Default::default();
    };
    let width = world.map.width;
    let height = world.map.height;
    let center = |x: i32, y: i32| Vec2i {
        x: x * 1000 + 500,
        y: y * 1000 + 500,
    };
    [0, 1].map(|owner| {
        let mut queue = std::collections::VecDeque::new();
        let mut reachable = vec![false; (width * height) as usize];
        let profile = TravelProfile {
            mask: LAND,
            team: Some(owner),
            radius: 360,
            excluded_tiles: None,
        };
        if let Some(origin) = world
            .map
            .player_starts
            .iter()
            .find(|s| s.player_index == owner)
        {
            // The town centre may occupy the start itself. A civilian or military body near it
            // is a better origin, and the region id must match the seat's actual spawn.
            let origin = world
                .entities
                .iter()
                .filter(|e| {
                    e.owner_id == owner
                        && e.hp > 0
                        && world.get_def_for_entity(e).locomotion.is_some()
                })
                .min_by_key(|e| {
                    (e.x.div_euclid(1000) - origin.tile_x).abs()
                        + (e.y.div_euclid(1000) - origin.tile_y).abs()
                })
                .map(|e| (e.x.div_euclid(1000), e.y.div_euclid(1000)));
            if let Some((x, y)) = origin {
                queue.push_back((x, y));
                reachable[(y * width + x) as usize] = true;
            }
        }
        let mut access = vec![false; regions.regions.len()];
        while let Some((x, y)) = queue.pop_front() {
            let from = center(x, y);
            let index = regions.tile_region_indices[(y * width + x) as usize];
            if let Ok(district) = usize::try_from(index)
                && let Some(region) = regions.regions.get(district)
            {
                let marker = &region.capture_tile;
                if (x - marker.x).pow(2) + (y - marker.y).pow(2) <= 36 {
                    access[district] = true;
                }
            }
            for (nx, ny) in [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)] {
                if !(0..width).contains(&nx) || !(0..height).contains(&ny) {
                    continue;
                }
                let ix = (ny * width + nx) as usize;
                if !reachable[ix] && clear_sweep(&world.nav, &from, &center(nx, ny), profile) {
                    reachable[ix] = true;
                    queue.push_back((nx, ny));
                }
            }
        }
        regions
            .regions
            .iter()
            .zip(access)
            .filter(|(_, accessible)| *accessible)
            .map(|(region, _)| region.id.clone())
            .collect()
    })
}
