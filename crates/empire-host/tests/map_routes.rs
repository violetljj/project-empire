//! Desktop opening audit. The population is all authored seat counts, not
//! just one head-to-head seed. No AI or changes to the generator are needed.
//! Run the opt-in census with --ignored --nocapture to retain JSON lines.
use empire_contracts::generated::{MapSkeletonDef, ReplayPlayer, RulesetId, Vec2i};
use empire_host::skeleton_match::{PACKAGED_CATALOG, catalog, team_size};
use empire_sim::{
    batch::single_threaded,
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
    mapgen::skeleton::generate_desktop,
    nav::{LAND, SHALLOW},
};
use serde_json::{Value, json};
use std::{cmp::Reverse, collections::BinaryHeap, sync::Arc};

#[path = "map_routes/crossings.rs"]
mod crossings;
#[path = "map_routes/districts.rs"]
mod districts;
#[path = "map_routes/drills.rs"]
mod drills;
#[path = "map_routes/encounters.rs"]
mod encounters;
#[path = "map_routes/expedition.rs"]
mod expedition;
#[path = "map_routes/fog.rs"]
mod fog;
#[path = "map_routes/forest.rs"]
mod forest;
#[path = "map_routes/gates.rs"]
mod gates;
#[path = "map_routes/mixed.rs"]
mod mixed;
#[path = "map_routes/outpost.rs"]
mod outpost;
#[path = "map_routes/six_rivers.rs"]
mod six_rivers;
#[path = "map_routes/span.rs"]
mod span;
#[path = "map_routes/timber.rs"]
mod timber;

const BASE: &str = "aegis_kingdom";
const PAIRS: [i64; 3] = [160197, 160294, 160391];
const MASK: i32 = LAND | SHALLOW;
const UNREACHED: i32 = i32::MAX;

fn registry() -> Arc<ContentRegistry> {
    Arc::new(
        ContentRegistry::from_json(include_bytes!(
            "../../empire-client/src/host/registry.generated.json"
        ))
        .unwrap(),
    )
}

fn opening(
    content: &Arc<ContentRegistry>,
    atlas: &MapSkeletonDef,
    seats: i32,
    seed: i64,
    competitive: bool,
    civ: &str,
) -> Engine {
    launch(
        content,
        match_config(content, atlas, seats, seed, competitive, civ),
    )
}

fn match_config(
    content: &Arc<ContentRegistry>,
    atlas: &MapSkeletonDef,
    seats: i32,
    seed: i64,
    competitive: bool,
    civ: &str,
) -> MatchConfig {
    let size = team_size(atlas, seats);
    let generated = generate_desktop(content, atlas, seed, seats, competitive)
        .unwrap_or_else(|err| panic!("{} {seats} {seed}: {}", atlas.id, err.message));
    MatchConfig {
        seed,
        ruleset: Some(RulesetId::DesktopV1),
        map: generated.map,
        players: (0..seats)
            .map(|i| ReplayPlayer {
                player_id: i,
                name: format!("seat-{i}"),
                civ_id: civ.into(),
                team: 1 + i / size,
                color_index: i,
                is_ai: false,
                ai_difficulty: None,
            })
            .collect(),
        max_population_cap: None,
        victory_mode: None,
        diplomacy_locked: None,
        starting_age: None,
        starting_resources_mode: None,
        reveal_mode: None,
        treaty_minutes: None,
        seasons_enabled: None,
        // These trials count rejected player orders in the event stream.
        // Disabling history clears it before the caller can inspect it.
        retain_history: Some(true),
    }
}

fn launch(content: &Arc<ContentRegistry>, config: MatchConfig) -> Engine {
    let mut game = Engine::new(Arc::clone(content), config).unwrap();
    game.install_gameplay_systems();
    game.step(&[]);
    game
}

#[derive(Clone, Copy, PartialEq)]
enum Passage {
    Any,
    Dry,
    NoBridge,
}

struct Survey<'a> {
    world: &'a World,
    costs: Vec<i32>,
    parent: Vec<usize>,
    team: i32,
    origin: Vec2i,
}

fn center(x: i32, y: i32) -> Vec2i {
    Vec2i {
        x: x * 1000 + 500,
        y: y * 1000 + 500,
    }
}

fn narrow_cell(world: &World, team: i32, x: i32, y: i32) -> bool {
    let span = |dx, dy| {
        1 + [-1, 1]
            .into_iter()
            .map(|d| {
                (1..=2)
                    .take_while(|&v| {
                        world.nav.is_walkable(
                            x + dx * v * d,
                            y + dy * v * d,
                            MASK,
                            Some(team),
                            None,
                        )
                    })
                    .count()
            })
            .sum::<usize>()
    };
    span(1, 0).min(span(0, 1)) <= 2
}

impl<'a> Survey<'a> {
    fn paths(world: &'a World, seat: i32, passage: Passage) -> Self {
        let slot = world
            .map
            .player_starts
            .iter()
            .find(|s| s.player_index == seat)
            .expect("seat origin");
        let team = world.players[&seat].team;
        let origin = world
            .nav
            .find_nearest_walkable_tile(slot.tile_x, slot.tile_y, MASK, 12, Some(team))
            .expect("home exit");
        let mut survey = Self {
            world,
            team,
            costs: vec![UNREACHED; world.map.terrain.len()],
            parent: vec![usize::MAX; world.map.terrain.len()],
            origin,
        };
        let mut heap = BinaryHeap::new();
        let start = world.nav.index(survey.origin.x, survey.origin.y);
        survey.costs[start] = 0;
        heap.push(Reverse((0, survey.origin.x, survey.origin.y)));
        let nav = &world.nav;
        while let Some(Reverse((cost, x, y))) = heap.pop() {
            let cell = nav.index(x, y);
            if cost != survey.costs[cell] {
                continue;
            }
            let from = center(x, y);
            for dy in -1..=1 {
                for dx in -1..=1 {
                    let (nx, ny) = (x + dx, y + dy);
                    if !nav.in_bounds(nx, ny) {
                        continue;
                    }
                    let i = nav.index(nx, ny);
                    let next = cost + if dx == 0 || dy == 0 { 1000 } else { 1414 };
                    if next >= survey.costs[i]
                        || (passage == Passage::Dry && nav.is_unfrozen_shallows(i))
                        || (passage == Passage::NoBridge && nav.is_bridge_tile(i))
                        || !nav.can_travel(&from, &center(nx, ny), MASK, Some(team), None)
                    {
                        continue;
                    }
                    survey.costs[i] = next;
                    survey.parent[i] = cell;
                    heap.push(Reverse((next, nx, ny)));
                }
            }
        }
        survey
    }

    // Index of a reachable collection/occupation tile, not the centre of
    // a solid mine. Never allow a diagonal interaction through a wall.
    fn near(&self, x: i32, y: i32, w: i32, h: i32) -> Option<usize> {
        let nav = &self.world.nav;
        let mut answer = None;
        for ty in y - 1..=y + h {
            for tx in x - 1..=x + w {
                if !nav.in_bounds(tx, ty) || ((ty < y || ty >= y + h) && (tx < x || tx >= x + w)) {
                    continue;
                }
                let i = nav.index(tx, ty);
                let cost = self.costs[i];
                if cost < UNREACHED && answer.is_none_or(|(d, _)| cost < d) {
                    answer = Some((cost, i))
                }
            }
        }
        answer.map(|(_, i)| i)
    }
    fn nearest(&self, tag: &str) -> Option<i32> {
        self.world
            .entities
            .iter()
            .filter_map(|e| {
                let def = self.world.get_def_for_entity(e);
                if !def.tags.iter().any(|t| t == tag) && e.def_id != tag {
                    return None;
                }
                let x = e.tile_x.unwrap_or(e.x.div_euclid(1000));
                let y = e.tile_y.unwrap_or(e.y.div_euclid(1000));
                let w = e.footprint_tiles_x.or(def.footprint.tiles_x).unwrap_or(1);
                let h = e.footprint_tiles_y.or(def.footprint.tiles_y).unwrap_or(1);
                self.near(x, y, w, h).map(|i| self.costs[i])
            })
            .min()
    }
    fn plot_count(&self, side: i32) -> usize {
        let mut count = 0;
        for y in self.origin.y - 10..=self.origin.y + 10 {
            for x in self.origin.x - 10..=self.origin.x + 10 {
                if self.world.nav.can_place_building(x, y, side, side, None)
                    && self
                        .near(x, y, side, side)
                        .is_some_and(|i| self.costs[i] <= 10_000)
                {
                    count += 1
                }
            }
        }
        count
    }
    fn route(&self, x: i32, y: i32) -> Option<Value> {
        let mut i = self.near(x, y, 1, 1)?;
        let distance = self.costs[i];
        let (mut narrow, mut ford, mut bridge) = (0, 0, 0);
        let nav = &self.world.nav;
        let width = self.world.map.width as usize;
        while self.parent[i] != usize::MAX {
            let (cx, cy) = ((i % width) as i32, (i / width) as i32);
            if narrow_cell(self.world, self.team, cx, cy) {
                narrow += 1
            }
            if nav.is_bridge_tile(i) {
                bridge += 1
            }
            if nav.is_unfrozen_shallows(i) {
                ford += 1
            }
            i = self.parent[i];
        }
        Some(json!({"distance":distance,"tight":narrow,"ford":ford,"bridge":bridge}))
    }
}

fn audit(world: &World, seat: i32, seed: i64, competitive: bool, civ: &str) -> Value {
    let map = &world.map;
    let paths = Survey::paths(world, seat, Passage::Any);
    let alternatives = map.bridges.as_ref().filter(|b| !b.is_empty()).map(|_| {
        (
            Survey::paths(world, seat, Passage::Dry),
            Survey::paths(world, seat, Passage::NoBridge),
        )
    });
    let mut flags = Vec::new();
    for r in &map.territory.as_ref().expect("desktop territory").regions {
        let p = &r.capture_tile;
        let choice = |s: &Survey<'_>| s.near(p.x, p.y, 1, 1).map(|i| s.costs[i]);
        let values: Vec<_> = r
            .values
            .iter()
            .map(|v| json!({"kind":v.kind,"route":paths.route(v.tile.x,v.tile.y)}))
            .collect();
        flags.push(
            json!({"name":r.name,"tile":[p.x,p.y],"route":paths.route(p.x,p.y),
            "dry":alternatives.as_ref().and_then(|(s,_)|choice(s)),
            "noBridge":alternatives.as_ref().and_then(|(_,s)|choice(s)),"values":values}),
        );
    }
    json!({"map":map.template_id,"size":map.width,"seat":seat,"seats":map.player_starts.len(),"team":paths.team,
        "competitive":competitive,"seed":seed,"civ":civ,"origin":paths.origin,"wood":paths.nearest("tree"),
        "gold":paths.nearest("gold"),"stone":paths.nearest("stone"),"berries":paths.nearest("berries"),
        // Retaliatory animals aren't predators. A route to a flock, a hunting
        // ground and a boar each answers a different opening question.
        "herd":paths.nearest("herdable"),"hunt":paths.nearest("huntable"),"boar":paths.nearest("boar"),
        "predator":paths.nearest("predator"),"market":paths.nearest("neutral_market"),
        "rich":paths.nearest("rich_gold_mine"),"plots2":paths.plot_count(2),"plots3":paths.plot_count(3),"flags":flags})
}

#[test]
fn one_actual_opening_has_a_path_to_wood_gold_and_a_buildable_yard() {
    let content = registry();
    let atlas = catalog(PACKAGED_CATALOG).unwrap();
    let game = opening(&content, &atlas[0], 2, PAIRS[0], false, BASE);
    for seat in 0..2 {
        let row = audit(game.world(), seat, PAIRS[0], false, BASE);
        assert!(row["wood"].is_number() && row["gold"].is_number());
        assert!(row["plots3"].as_u64().is_some_and(|n| n > 0));
    }
}

#[test]
#[ignore = "full paired census plus held-out seeds; run with --nocapture"]
fn all_openings_both_seeds_and_all_grassland_civilizations() {
    single_threaded(|| {
        let content = registry();
        let atlas = catalog(PACKAGED_CATALOG).unwrap();
        let mut sizes = 0;
        let mut failures = Vec::new();
        for map in &atlas {
            for band in &map.sizes {
                sizes += 1;
                for seed in PAIRS
                    .into_iter()
                    .chain([82128, 991007, 991109, 991213, 991321])
                {
                    for competitive in [false, true] {
                        let game = opening(&content, map, band.seats, seed, competitive, BASE);
                        for seat in 0..band.seats {
                            let report = audit(game.world(), seat, seed, competitive, BASE);
                            if ["wood", "gold", "stone"]
                                .iter()
                                .any(|k| report[*k].is_null())
                                || report["plots2"] == 0
                                || report["plots3"] == 0
                            {
                                failures.push((
                                    map.id.as_str(),
                                    seed,
                                    band.seats,
                                    competitive,
                                    seat,
                                ));
                            }
                            println!("MAP {report}");
                        }
                    }
                    if map.id == "grass_sea" && !PAIRS.contains(&seed) {
                        for id in content
                            .table("civilizations")
                            .unwrap()
                            .iter()
                            .filter_map(|v| v["id"].as_str())
                            .filter(|&id| id != BASE)
                        {
                            let game = opening(&content, map, band.seats, seed, false, id);
                            for seat in 0..band.seats {
                                let report = audit(game.world(), seat, seed, false, id);
                                if report["wood"].is_null() || report["plots2"] == 0 {
                                    failures.push((map.id.as_str(), seed, band.seats, false, seat));
                                }
                                println!("MAP {report}");
                            }
                        }
                    }
                }
            }
        }
        assert_eq!((atlas.len(), sizes), (6, 11));
        assert!(failures.is_empty(), "{failures:?}");
    });
}
