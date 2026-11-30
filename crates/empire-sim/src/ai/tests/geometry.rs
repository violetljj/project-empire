use super::*;
use empire_contracts::generated::Vec2i;

#[derive(Deserialize)]
struct GeometryFixtures {
    width: i32,
    height: i32,
    spatial: Vec<SpatialCase>,
    raster: Vec<RasterCase>,
    scout: Vec<ScoutCase>,
}

fn geometry() -> GeometryFixtures {
    serde_json::from_str(include_str!("../fixtures/geometry.json")).expect("TS AI geometry fixture")
}

#[derive(Deserialize)]
struct SpatialCase {
    items: Vec<SpatialItem>,
    queries: Vec<Query>,
}

#[derive(Deserialize)]
struct SpatialItem {
    id: u32,
    x: i32,
    y: i32,
}

#[derive(Deserialize)]
struct Query {
    center: Vec2i,
    radius: Option<i32>,
    query: usize,
    visited: Vec<u32>,
    found: Option<bool>,
    near: Option<Vec<u32>>,
    nearest: Option<u32>,
}

#[test]
fn ts_spatial_queries_preserve_scan_and_tie_order() {
    for case in geometry().spatial {
        let index = SpatialBuckets::new(case.items, |item| (item.x, item.y));
        for query in case.queries {
            let accept =
                |item: &SpatialItem| item.id.is_multiple_of(4) != query.query.is_multiple_of(2);
            if let Some(radius) = query.radius {
                let mut visited = Vec::new();
                let found = index.any(&query.center, radius, |item| {
                    visited.push(item.id);
                    accept(item) && item.id >= 4
                });
                assert_eq!(Some(found), query.found);
                assert_eq!(visited, query.visited);
                let near: Vec<_> = index
                    .near(&query.center, radius)
                    .iter()
                    .map(|item| item.id)
                    .collect();
                assert_eq!(Some(near), query.near);
            }
            let nearest = index.nearest(&query.center, query.radius, accept, |a, b| a.id < b.id);
            assert_eq!(nearest.map(|item| item.id), query.nearest);
        }
    }
}

#[derive(Deserialize)]
struct RasterCase {
    tick: u32,
    eyes: Vec<SightEye>,
    encoded: String,
}

#[test]
fn ts_sight_raster_spans_word_and_tile_edges() {
    let fixture = geometry();
    let (width, height) = (fixture.width, fixture.height);
    let mut sight = SightGrid::default();
    for case in fixture.raster {
        sight.observe(width, height, case.tick, case.eyes);
        let probes = (0..width * height)
            .map(|index| Vec2i {
                x: index % width * 1000 + 500,
                y: index / width * 1000 + 500,
            })
            .chain([
                Vec2i { x: -1, y: 0 },
                Vec2i { x: 0, y: -1 },
                Vec2i {
                    x: width * 1000,
                    y: 0,
                },
                Vec2i {
                    x: 0,
                    y: height * 1000,
                },
            ]);
        for (point, expected) in probes.zip(case.encoded.bytes()) {
            let actual = u8::from(sight.sees(&point))
                | u8::from(sight.sees_inner(&point)) << 1
                | u8::from(sight.sees_sector(&point)) << 2;
            assert_eq!(
                actual,
                expected - b'0',
                "point {point:?} at tick {}",
                case.tick
            );
        }
    }
}

#[derive(Deserialize)]
struct ScoutCase {
    tick: u32,
    eyes: Vec<SightEye>,
    from: Vec2i,
    origin: Vec2i,
    frontier: Option<ScoutingDestination>,
    forts: Vec<Fortification>,
    paths: Vec<PathCase>,
    posts: Vec<PostCase>,
}

#[derive(Deserialize)]
struct PathCase {
    from: Vec2i,
    to: Vec2i,
    breach: Option<u32>,
    safe: bool,
}

#[derive(Deserialize)]
struct PostCase {
    objective: Vec2i,
    post: Option<Vec2i>,
}

#[test]
fn ts_scout_frontier_retry_and_fort_envelopes() {
    let fixture = geometry();
    let (width, height) = (fixture.width, fixture.height);
    let mut chart = ScoutingChart::new(width, height);
    let mut fortifications = Fortifications::new(width, height);
    let mut sight = SightGrid::default();
    for case in fixture.scout {
        sight.observe(width, height, case.tick, case.eyes);
        chart.observe(case.tick, &sight);
        fortifications.update(case.forts);
        let destination = chart.frontier(case.tick, &case.from, &case.origin, |from, to| {
            fortifications.safe_leg(from, to, None)
        });
        assert_eq!(destination, case.frontier, "frontier at tick {}", case.tick);
        if let Some(destination) = destination {
            chart.record_destination(destination.sector, case.tick);
        }
        for path in case.paths {
            assert_eq!(
                fortifications.safe_leg(&path.from, &path.to, path.breach),
                path.safe,
                "{:?} to {:?} at tick {}",
                path.from,
                path.to,
                case.tick
            );
        }
        for plan in case.posts {
            assert_eq!(
                fortifications.observation_post(width, height, &case.from, &plan.objective),
                plan.post,
                "post near {:?} at tick {}",
                plan.objective,
                case.tick
            );
        }
    }
}
