use std::collections::BTreeMap;

use empire_contracts::generated::Vec2i;
use serde::Deserialize;

use crate::nav::{
    AgentFrame, ContactNeighbors, ContactSolver, OrcaAgent, OrcaSolver, ParallelOrca,
    VelocityRequest, resting_push,
};

#[derive(Deserialize)]
pub(super) struct Fixture {
    agents: Vec<OrcaAgent>,
    preferred: Vec<(i32, Vec2i)>,
    picks: Vec<(i32, Vec2i)>,
    nearby: Vec<(i32, ContactNeighbors)>,
    resting: Vec<(i32, Option<Vec2i>)>,
    settled: Vec<(i32, Vec2i)>,
}

#[derive(Default)]
pub(super) struct Checks {
    crowd: AgentFrame,
    solver: OrcaSolver,
    contacts: ContactSolver,
    scratch: Vec<i32>,
}

impl Checks {
    pub fn check(&mut self, fixture: Fixture, number: usize) {
        let Fixture {
            agents,
            preferred,
            picks,
            nearby,
            resting,
            settled,
        } = fixture;
        let Self {
            crowd,
            solver,
            contacts,
            scratch,
        } = self;
        crowd.rebuild(agents);
        solver.begin_frame(crowd);
        let expected_neighbors: BTreeMap<_, _> = nearby.into_iter().collect();
        let mut earlier = BTreeMap::new();
        let mut velocities = BTreeMap::new();
        for ((id, p), (expected_id, expected)) in preferred.into_iter().zip(picks) {
            assert_eq!(id, expected_id);
            let mut neighbors = ContactNeighbors {
                radius: -1,
                ids: Vec::new(),
            };
            let a = crowd
                .get(id)
                .expect("fixture request refers to frame agent");
            let actual = solver.solve(a, &p, crowd, Some(&mut neighbors));
            assert_eq!(actual, expected, "case {number} actor {id} ORCA");
            assert_eq!(
                neighbors.ids, expected_neighbors[&id].ids,
                "case {number} actor {id} neighbor order"
            );
            assert_eq!(
                neighbors.radius, expected_neighbors[&id].radius,
                "case {number} actor {id} contact radius"
            );
            earlier.insert(id, neighbors);
            velocities.insert(id, actual);
        }
        for (id, expected) in resting {
            let a = crowd.get(id).expect("fixture push refers to frame agent");
            let actual = resting_push(a, crowd, crowd.max_radius, scratch);
            assert_eq!(actual, expected, "case {number} actor {id} resting push");
            if let Some(push) = actual {
                velocities.insert(id, push);
            }
        }
        contacts.resolve(crowd, &mut velocities, |id| earlier.get(&id));
        assert_eq!(
            velocities.into_iter().collect::<Vec<_>>(),
            settled,
            "case {number} swept contacts"
        );
    }
}

#[test]
fn parallel_orca_keeps_id_order_and_integer_result() {
    let mut frame = AgentFrame::default();
    frame.rebuild((0i32..350).map(|i| OrcaAgent {
        id: 45 + i,
        x: 2600 + i % 25 * 700,
        y: 4400 + i / 25 * 800,
        vx: if i % 2 == 0 { 80 } else { -80 },
        vy: 20,
        radius: 330,
        speed: 125,
        moving: true,
        layer: Some(0),
    }));
    let requests: Vec<_> = frame
        .agents()
        .iter()
        .map(|a| VelocityRequest {
            id: a.id,
            preferred: Vec2i { x: a.vx, y: -a.vy },
        })
        .collect();
    let mut parallel = ParallelOrca::default();
    let mut sequential = OrcaSolver::default();
    let mut answers = Vec::new();
    parallel.solve(&frame, &requests, &mut answers);
    for ((request, a), parallel) in requests.iter().zip(frame.agents()).zip(answers) {
        let mut neighbors = ContactNeighbors::default();
        let exact = sequential.solve(a, &request.preferred, &frame, Some(&mut neighbors));
        assert_eq!(parallel.velocity, exact, "actor {}", a.id);
        assert_eq!(parallel.contacts.ids, neighbors.ids, "actor {}", a.id);
    }
}
