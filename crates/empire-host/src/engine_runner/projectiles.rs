//! Publish only observed motion. Never hand the renderer a destination, target ID,
//! time to impact or global shot counter (gaps would expose off-screen attacks).
use crate::runner::{Launch, WorldView};
use empire_contracts::generated::{
    ProjectileRenderState as Shot, ProjectileRenderStateKind as Kind,
};
use empire_sim::engine::{Projectile, World};

struct Track {
    serial: u32,
    point: Shot,
    launch: Option<Launch>,
}

#[derive(Default)]
pub(super) struct Flights {
    // Surviving shots keep launch order. Merge the two sorted slices without a map.
    current: Vec<Track>,
    previous: Vec<Track>,
    last: Option<(i32, u32)>,
    sequence: i32,
}

fn tile(milli: i32) -> i32 {
    milli.div_euclid(1_000)
}

fn visible(world: &World, viewer: i32, shot: &Projectile) -> bool {
    let seen = |x, y| world.is_visible(viewer, tile(x), tile(y));
    seen(shot.x, shot.y)
        && seen(shot.start_x, shot.start_y)
        && world
            .entities
            .get(shot.source_entity_id)
            .is_some_and(|source| {
                source.owner_id == shot.owner_id
                    && seen(source.x, source.y)
                    && world.render_visible(viewer, source)
            })
}

fn kind(name: &str) -> Option<Kind> {
    Some(match name {
        "arrow" => Kind::Arrow,
        "bolt" => Kind::Bolt,
        "spear" => Kind::Spear,
        "axe" => Kind::Axe,
        "boulder" => Kind::Boulder,
        "cannonball" => Kind::Cannonball,
        "fire_stream" => Kind::FireStream,
        _ => return None,
    })
}

impl Flights {
    pub(super) fn observe(&mut self, world: &World, viewer: i32) {
        std::mem::swap(&mut self.previous, &mut self.current);
        self.current.clear();
        let last = self.last.replace((viewer, world.tick));
        if world.projectiles.is_empty() || !world.players.contains_key(&viewer) {
            return;
        }
        let mut prior = self.previous.as_slice();
        if last.is_none_or(|(seat, tick)| seat != viewer || tick.checked_add(1) != Some(world.tick))
        {
            prior = &[];
        }
        for shot in &world.projectiles {
            if !visible(world, viewer, shot) {
                continue;
            }
            let Some(kind) = kind(&shot.kind) else {
                continue;
            };
            while prior.first().is_some_and(|record| record.serial < shot.id) {
                prior = &prior[1..];
            }
            // Recheck the previous endpoint against *current* fog. Include the
            // intervening tiles too: a diagonal can graze a hidden corner.
            let old = prior.first().filter(|record| {
                if record.serial != shot.id {
                    return false;
                }
                let p = &record.point;
                let xs = tile(p.x.min(shot.x))..=tile(p.x.max(shot.x));
                let mut ys = tile(p.y.min(shot.y))..=tile(p.y.max(shot.y));
                ys.all(|y| xs.clone().all(|x| world.is_visible(viewer, x, y)))
            });
            let (id, vx, vy, vz) = if let Some(record) = old {
                let p = &record.point;
                (p.id, shot.x - p.x, shot.y - p.y, shot.z - p.z)
            } else {
                self.sequence = self.sequence.wrapping_add(1);
                (self.sequence, 0, 0, 0)
            };
            // The combat phase advances existing missiles before launching
            // new ones. A first observation mid-flight must not connect a
            // projectile to the weapon or replay a release at the fog edge.
            let launch = if shot.elapsed_ticks == 0
                && [shot.x, shot.y, shot.z] == [shot.start_x, shot.start_y, shot.start_z]
            {
                Some(Launch {
                    shot: id,
                    source: shot.source_entity_id,
                    tick: world.tick,
                    origin: [shot.x, shot.y, shot.z],
                })
            } else {
                old.and_then(|record| record.launch)
            };
            self.current.push(Track {
                serial: shot.id,
                launch,
                point: Shot {
                    id,
                    owner_id: shot.owner_id,
                    kind,
                    x: shot.x,
                    y: shot.y,
                    z: shot.z,
                    vx,
                    vy,
                    vz,
                },
            });
        }
    }

    pub(super) fn publish(&self, view: &mut WorldView) {
        view.projectiles.clear();
        view.launches.clear();
        let Some(player) = &view.player_view else {
            return;
        };
        if self.last == Some((player.player_id, player.tick)) {
            // The first observation establishes a baseline, not a direction.
            for record in &self.current {
                if let Some(launch) = record.launch
                    && view
                        .entities
                        .binary_search_by_key(&launch.source, |e| e.id)
                        .is_ok()
                {
                    view.launches.push(launch);
                }
                let shot = &record.point;
                if shot.vx != 0 || shot.vy != 0 || shot.vz != 0 {
                    view.projectiles.push(shot.clone());
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{blackwood, engine_runner::EngineRunner, runner::SimRunner};
    use empire_sim::{
        engine::Engine,
        rules::{SightSeat, SightSource},
    };
    use std::sync::Arc;

    #[test]
    fn only_consecutive_visible_flight_reaches_the_seat_or_its_spectator() {
        let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
        let source = engine
            .world()
            .entities
            .iter()
            .find(|e| e.owner_id == 1 && e.def_id == "town_center")
            .unwrap();
        let (id, x, y) = (source.id, source.x, source.y);
        let origin = tile(x) * 1_000;
        engine.world_mut().projectiles.push(Projectile {
            id: 67,
            owner_id: 1,
            source_entity_id: id,
            target_entity_id: None,
            kind: "arrow".into(),
            x,
            y,
            z: 900,
            start_x: x,
            start_y: y,
            start_z: 900,
            target_x: x + 4_000,
            target_y: y,
            target_z: 400,
            arc_height_milli: 800,
            elapsed_ticks: 0,
            total_ticks: 10,
            splash_radius_milli: 0,
            friendly_fire: false,
            damage_by_class: Default::default(),
            source_elevation: 0,
            ambush: false,
            flank_bonus: false,
            siege: false,
            charge_bonus: 0,
        });
        let mut runner = EngineRunner::new(engine, 0);
        let mut frame = WorldView {
            observing: true,
            ..WorldView::default()
        };
        let seats = [SightSeat {
            id: 0,
            team: 1,
            defeated: false,
            mutual_allies: vec![],
        }];
        let mut launches = Vec::new();
        let mut observe = |at, columns: &[i32]| {
            let world = runner.engine.world_mut();
            world.tick += 1;
            world.projectiles[0].x = origin + at;
            if world.projectiles[0].x != x {
                world.projectiles[0].z += 80;
                world.projectiles[0].elapsed_ticks += 1;
            }
            let sight: Vec<_> = columns
                .iter()
                .map(|&offset| SightSource {
                    id: u32::MAX - offset as u32,
                    owner_id: 0,
                    tile_x: tile(x) + offset,
                    tile_y: tile(y),
                    radius: 0,
                })
                .collect();
            world.fog.update(&seats, &sight);
            runner.observe_world();
            runner.write_view(&mut frame);
            launches.push(frame.launches.clone());
            frame.projectiles.clone()
        };
        assert!(
            observe(x - origin, &[0, 1]).is_empty(),
            "no direction at release"
        );
        assert_eq!(observe(1_200, &[0, 1]).len(), 1);
        let volley = observe(1_600, &[0, 1]);
        assert_eq!(volley.len(), 1);
        let arrow = &volley[0];
        assert_eq!((arrow.owner_id, arrow.kind), (1, Kind::Arrow));
        assert_eq!((arrow.vx, arrow.vy, arrow.vz), (400, 0, 80));
        assert_ne!(arrow.id, 67);
        // Current endpoint visible but last endpoint fogged. Do not draw across the gap.
        assert!(observe(2_000, &[0, 2]).is_empty());
        assert_ne!(observe(2_400, &[0, 2])[0].id, arrow.id);
        assert!(observe(2_800, &[2]).is_empty(), "source hidden");
        assert!(observe(3_200, &[0, 3]).is_empty(), "no trace on re-entry");
        assert_eq!(observe(3_600, &[0, 3]).len(), 1);
        assert!(observe(4_000, &[0, 3]).is_empty(), "shot left sight");
        assert_eq!(launches[0].len(), 1);
        let release = launches[0][0];
        assert_eq!((release.source, release.shot), (id, arrow.id));
        assert_eq!(release.origin, [x, y, 900]);
        assert_eq!(launches[0], launches[2]);
        assert!(
            launches[3..].iter().all(Vec::is_empty),
            "no launch replay on re-entry"
        );
        frame.launches.push(release);
        frame.projectiles.clone_from(&volley);
        frame.player_view = None;
        runner.flights.publish(&mut frame);
        assert!(frame.launches.is_empty());
        assert!(
            frame.projectiles.is_empty(),
            "no fallback to omniscient flight"
        );
    }
}
