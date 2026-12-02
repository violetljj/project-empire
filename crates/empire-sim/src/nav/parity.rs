use empire_contracts::generated::{FormationType, Vec2i};
use empire_contracts::map::{MapBridge, MapDocument, TerrainType};
use serde::Deserialize;

use super::*;

mod crowd;
mod docking;

#[derive(Deserialize)]
#[serde(tag = "case", rename_all = "snake_case")]
enum Case {
    Map {
        width: i32,
        height: i32,
        paint: Vec<(i32, i32, i32, i32, TerrainType)>,
        bridges: Option<Vec<MapBridge>>,
    },
    Stamp {
        x: i32,
        y: i32,
        w: i32,
        h: i32,
        delta: i32,
        team: Option<i32>,
    },
    Gate {
        x: i32,
        y: i32,
        owner: i32,
        teams: Vec<i32>,
        locked: bool,
        lock_changed: bool,
    },
    Freeze {
        frozen: bool,
    },
    Route {
        from: Vec2i,
        goal: Vec2i,
        mask: i32,
        radius: i32,
        team: Option<i32>,
        max: Option<usize>,
        use_flow: bool,
        revision: u32,
        direct: bool,
        sweep: bool,
        standing: Option<Vec2i>,
        path: Vec<Vec2i>,
        plan: Vec<Vec2i>,
        flow_distance: Option<i32>,
        flow_next: Option<Vec2i>,
    },
    Approach {
        from: Vec2i,
        center: Vec2i,
        footprint: (i32, i32),
        exit: Option<Vec2i>,
        path: Vec<Vec2i>,
    },
    Formation {
        members: Vec<FormationMember>,
        target: Vec2i,
        facing: Option<Vec2i>,
        formation: FormationType,
        start: Vec2i,
        end: Vec2i,
        explicit: Option<i32>,
        angle: Option<i32>,
        expected: Vec<(i32, Vec2i)>,
        line: Vec<(i32, Vec2i)>,
    },
    Crowd {
        #[serde(flatten)]
        fixture: crowd::Fixture,
    },
    Parked {
        agents: Vec<OrcaAgent>,
        goal: Vec2i,
        path: Vec<Vec2i>,
        blocked: bool,
    },
    Steering {
        a: OrcaAgent,
        velocity: Vec2i,
        goal: Vec2i,
        mask: i32,
        radius: i32,
        preferred: Vec2i,
        expected: Vec2i,
    },
    March {
        units: Vec<MarchUnit>,
        target: Vec2i,
        orders: Vec<Order>,
        held: Vec<u32>,
        guides: Vec<(u32, Vec2i)>,
        passages: Vec<(u32, String)>,
    },
    Dock {
        fixture: docking::Case,
    },
}

#[derive(Deserialize)]
struct Order {
    id: u32,
    goal: Vec2i,
    route: Vec<Vec2i>,
    shared: bool,
    revision: u32,
}

#[test]
fn typescript_navigation_fixtures() {
    let mut nav = None;
    let mut flow = FlowFieldCache::default();
    let mut crowd = AgentFrame::default();
    let mut crowd_checks = crowd::Checks::default();
    for (line_no, line) in include_str!("parity/fixtures.jsonl").lines().enumerate() {
        let fixture: Case =
            serde_json::from_str(line).unwrap_or_else(|e| panic!("fixture {}: {e}", line_no + 1));
        if let Case::Map {
            width,
            height,
            paint,
            bridges,
        } = fixture
        {
            let mut terrain = vec![TerrainType::Grass; (width * height) as usize];
            for (left, top, w, h, kind) in paint {
                for y in top..top + h {
                    for x in left..left + w {
                        terrain[(y * width + x) as usize] = kind;
                    }
                }
            }
            nav = Some(NavGrid::new(&MapDocument {
                format_version: 1,
                id: "m2-nav".into(),
                name: "Navigation parity".into(),
                template_id: "fixture".into(),
                seed: 0,
                width,
                height,
                terrain,
                elevation: vec![0; (width * height) as usize],
                bridges,
                territory: None,
                placements: Vec::new(),
                player_starts: Vec::new(),
                triggers: Vec::new(),
            }));
            continue;
        }
        let grid = nav
            .as_mut()
            .expect("map precedes queries in the TS fixture");
        let number = line_no + 1;
        match fixture {
            Case::Map { .. } => unreachable!(),
            Case::Stamp {
                x,
                y,
                w,
                h,
                delta,
                team,
            } => grid.stamp_obstacle(x, y, w, h, delta, team),
            Case::Gate {
                x,
                y,
                owner,
                teams,
                locked,
                lock_changed,
            } => {
                grid.set_gate_access(
                    grid.index(x, y),
                    locked,
                    owner,
                    &teams.into_iter().collect(),
                    (1, 1),
                    lock_changed,
                );
            }
            Case::Freeze { frozen } => grid.set_winter_freeze(frozen),
            Case::Route {
                from,
                goal,
                mask,
                radius,
                team,
                max,
                use_flow,
                revision,
                direct,
                sweep,
                standing,
                path,
                plan,
                flow_distance,
                flow_next,
            } => {
                let profile = TravelProfile {
                    mask,
                    radius,
                    team,
                    excluded_tiles: None,
                };
                let mut field = if use_flow {
                    flow.get(grid, &goal, mask, team)
                } else {
                    None
                };
                assert_eq!(grid.revision, revision, "case {number} revision");
                assert_eq!(
                    grid.can_travel(&from, &goal, mask, team, None),
                    direct,
                    "case {number} direct"
                );
                assert_eq!(
                    clear_sweep(grid, &from, &goal, profile),
                    sweep,
                    "case {number} sweep"
                );
                assert_eq!(
                    standing_point(grid, &goal, profile),
                    standing,
                    "case {number} stand"
                );
                assert_eq!(
                    grid.find_path(&from, &goal, mask, max, team, true),
                    path,
                    "case {number} HPA"
                );
                assert_eq!(
                    plan_route(grid, &from, &goal, profile, field.as_deref_mut()),
                    plan,
                    "case {number} clearance path"
                );
                assert_eq!(
                    field.as_deref_mut().map(|f| f.distance(grid, &from)),
                    flow_distance,
                    "case {number} flow cost"
                );
                assert_eq!(
                    field.and_then(|f| f.next(grid, &from, true)),
                    flow_next,
                    "case {number} flow direction"
                );
            }
            Case::Approach {
                from,
                center,
                footprint,
                exit,
                path,
            } => {
                let p = TravelProfile {
                    mask: LAND,
                    radius: 300,
                    team: Some(2),
                    excluded_tiles: None,
                };
                assert_eq!(
                    exit_point(grid, &from, p, |q| q.x % 2 == 0 && q.y > 8000),
                    exit,
                    "case {number} exit"
                );
                assert_eq!(
                    building_attack_path(grid, &from, &center, footprint, p),
                    path,
                    "case {number} approach"
                );
            }
            Case::Formation {
                members,
                target,
                facing,
                formation,
                start,
                end,
                explicit,
                angle,
                expected,
                line,
            } => {
                assert_eq!(
                    plan_formation(&members, &target, formation, facing.as_ref()),
                    expected,
                    "case {number} formation"
                );
                let actual = line_facing(&start, Some(&end), explicit);
                assert_eq!(actual, angle, "case {number} facing");
                let slots = actual.map_or_else(Vec::new, |angle| {
                    plan_drawn_line(&members, &start, &end, angle)
                });
                assert_eq!(slots, line, "case {number} line");
            }
            Case::Crowd { fixture } => crowd_checks.check(fixture, number),
            Case::Parked {
                agents,
                goal,
                path,
                blocked,
            } => {
                let start = agents[0];
                crowd.rebuild(agents);
                let mut parked = ParkedPath::default();
                let query = ParkedQuery::for_frame(&crowd, &start, false, |_| false, false);
                let p = TravelProfile {
                    mask: LAND,
                    radius: 300,
                    team: Some(1),
                    excluded_tiles: None,
                };
                assert_eq!(
                    parked.around(grid, &start, &goal, p, &crowd, query, |_| false),
                    (path, blocked),
                    "case {number} parked"
                );
            }
            Case::Steering {
                a,
                velocity,
                goal,
                mask,
                radius,
                preferred,
                expected,
            } => {
                let p = TravelProfile {
                    mask,
                    radius,
                    team: Some(1),
                    excluded_tiles: None,
                };
                assert_eq!(
                    toward(&a.position(), &goal, a.speed),
                    preferred,
                    "case {number} preferred"
                );
                assert_eq!(
                    terrain_velocity(grid, &a, velocity, p, &preferred),
                    expected,
                    "case {number} terrain clipping"
                );
            }
            Case::March {
                units,
                target,
                orders,
                held,
                guides,
                passages,
            } => {
                let mut planner = MarchPlanner::default();
                let issued = planner.issue(
                    grid,
                    &units,
                    MarchRequest {
                        target,
                        formation: FormationType::Flank,
                        attack_move: false,
                        team: 1,
                        facing: None,
                        deployment: None,
                    },
                );
                assert_eq!(issued.len(), orders.len(), "case {number} issued");
                for (order, expected) in issued.iter().zip(orders) {
                    let chosen = &planner.orders[&order.id];
                    assert_eq!(order.id, expected.id);
                    assert_eq!(
                        order.goal, expected.goal,
                        "case {number} berth {}",
                        order.id
                    );
                    assert_eq!(
                        order.route.as_ref(),
                        Some(&expected.route),
                        "case {number} route {}",
                        order.id
                    );
                    assert_eq!(
                        chosen.shared, expected.shared,
                        "case {number} shared gradient"
                    );
                    assert_eq!(
                        chosen.revision, expected.revision,
                        "case {number} march epoch"
                    );
                }
                let entries: Vec<_> = units
                    .iter()
                    .zip(&issued)
                    .map(|(unit, issue)| {
                        let o = &planner.orders[&unit.id];
                        ChokeEntry {
                            id: unit.id,
                            order: o.serial,
                            group: o.group.id,
                            shared: o.shared,
                            route_epoch: 1,
                            position: &unit.position,
                            route: issue.route.as_deref().unwrap_or(&[]),
                            goal: &o.goal,
                            profile: o.profile,
                        }
                    })
                    .collect();
                let out = planner.traffic.schedule(grid, &entries);
                assert_eq!(
                    out.held.into_iter().collect::<Vec<_>>(),
                    held,
                    "case {number} held"
                );
                assert_eq!(
                    out.guides.into_iter().collect::<Vec<_>>(),
                    guides,
                    "case {number} lane guides"
                );
                let observed = entries
                    .iter()
                    .filter_map(|e| {
                        planner
                            .traffic
                            .queued_passage(grid, e.order, e.group, e.position)
                            .map(|gate| (e.id, gate.key()))
                    })
                    .collect::<Vec<_>>();
                assert_eq!(observed, passages, "case {number} queued gates");
            }
            Case::Dock { fixture } => docking::check(grid, fixture, number),
        }
    }
}
