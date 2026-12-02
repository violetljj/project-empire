use std::{collections::BTreeMap, time::Instant};

use empire_contracts::{
    generated::Vec2i,
    map::{MapDocument, TerrainType},
};
use empire_sim::{
    math::StateHasher,
    nav::{
        AgentFrame, ContactSolver, LAND, NavGrid, OrcaAgent, ParallelOrca, TravelProfile,
        VelocityRequest, terrain_velocity, toward,
    },
};

fn corridor() -> NavGrid {
    let (width, height) = (160, 116);
    let mut nav = NavGrid::new(&MapDocument {
        format_version: 1,
        id: "nav-perf".into(),
        name: "Navigation benchmark".into(),
        template_id: "fixture".into(),
        seed: 0,
        width,
        height,
        elevation: vec![0; (width * height) as usize],
        terrain: vec![TerrainType::Grass; (width * height) as usize],
        placements: Vec::new(),
        player_starts: Vec::new(),
        bridges: None,
        territory: None,
        triggers: Vec::new(),
    });
    for (y, height) in [(0, 40), (48, 16), (72, 44)] {
        nav.stamp_obstacle(78, y, 2, height, 1, None);
    }
    nav
}

fn armies(units: i32) -> Vec<OrcaAgent> {
    (0..units)
        .map(|index| {
            let column = index / 2 % 25;
            let row = index / 2 / 25;
            OrcaAgent {
                id: index + 1,
                x: if index % 2 == 0 {
                    29_500 + column * 940
                } else {
                    128_500 - column * 940
                },
                y: 35_700 + row * 930,
                vx: 0,
                vy: 0,
                radius: 300,
                speed: 132 + index % 11,
                moving: true,
                layer: Some(0),
            }
        })
        .collect()
}

fn main() {
    let mut args = std::env::args().skip(1);
    let units = args
        .next()
        .and_then(|value| value.parse::<i32>().ok())
        .unwrap_or(2_000);
    let ticks = args
        .next()
        .and_then(|value| value.parse::<usize>().ok())
        .unwrap_or(320);
    let warmup = 60;
    assert!((1..=2_000).contains(&units) && ticks > 0);
    let nav = corridor();
    let profile = TravelProfile {
        mask: LAND,
        team: None,
        radius: 300,
        excluded_tiles: None,
    };
    let mut agents = armies(units);
    let mut frame = AgentFrame::default();
    let mut solver = ParallelOrca::default();
    let mut contacts = ContactSolver::default();
    let mut answers = Vec::new();
    let mut requests = Vec::new();
    let mut velocities = BTreeMap::new();
    let mut durations = Vec::with_capacity(ticks);
    let mut checksum = StateHasher::default();
    for tick in 0..warmup + ticks {
        let start = Instant::now();
        frame.rebuild(agents.iter().copied());
        requests.clear();
        velocities.clear();
        for agent in &agents {
            let opening = if agent.id / 2 / 25 < 20 {
                43_500
            } else {
                67_500
            };
            let target = Vec2i {
                x: if agent.id % 2 == 1 { 125_000 } else { 33_000 },
                y: opening + (agent.id % 8 - 4) * 340,
            };
            requests.push(VelocityRequest {
                id: agent.id,
                preferred: toward(&agent.position(), &target, agent.speed),
            });
        }
        solver.solve(&frame, &requests, &mut answers);
        for ((agent, request), answer) in agents.iter().zip(&requests).zip(&answers) {
            let velocity = terrain_velocity(
                &nav,
                agent,
                answer.velocity.clone(),
                profile,
                &request.preferred,
            );
            velocities.insert(agent.id, velocity);
        }
        contacts.resolve(&frame, &mut velocities, |id| {
            answers
                .get((id - 1) as usize)
                .map(|answer| &answer.contacts)
        });
        for agent in &mut agents {
            let velocity = &velocities[&agent.id];
            agent.vx = velocity.x;
            agent.vy = velocity.y;
            agent.x += velocity.x;
            agent.y += velocity.y;
        }
        if tick >= warmup {
            durations.push(start.elapsed().as_secs_f64() * 1_000.0);
        }
        for agent in &agents {
            checksum.write_int(agent.x);
            checksum.write_int(agent.y);
        }
    }
    let mean = durations.iter().sum::<f64>() / ticks as f64;
    let late = durations
        .iter()
        .filter(|&&duration| duration > 12.5)
        .count();
    durations.sort_by(f64::total_cmp);
    println!(
        "units={units} warmup={warmup} samples={ticks} target_tps=80 work_tps={:.3} mean_ms={mean:.3} p99_ms={:.3} max_ms={:.3} over_12_5ms={late} checksum={}",
        1_000.0 / mean,
        durations[(ticks * 99).div_ceil(100) - 1],
        durations[ticks - 1],
        checksum.digest(),
    );
}
