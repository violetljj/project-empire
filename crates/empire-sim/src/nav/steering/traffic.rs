use crate::nav::{AgentFrame, OrcaAgent, crowd::AgentSubset};

pub(in crate::nav) struct YieldFrame<'a> {
    pub(super) frame: &'a AgentFrame,
    pub(super) largest: i32,
    parked: Option<AgentSubset>,
}

impl<'a> YieldFrame<'a> {
    pub fn new(frame: &'a AgentFrame, eligible: impl Fn(i32) -> bool) -> Self {
        let mut parked = AgentSubset::empty(frame);
        let mut largest = 0;
        let mut any = false;
        for (row, a) in frame.agents().iter().enumerate() {
            if !a.moving {
                // Keep the maximum over *all* stationary bodies. Changing it
                // can clip a sidestep differently at a four-tile boundary.
                largest = largest.max(a.radius);
                if (parked.is_some() || !any) && a.speed != 0 && eligible(a.id) {
                    any = true;
                    if let Some(rows) = &mut parked {
                        rows.add(row);
                    }
                }
            }
        }
        Self {
            frame,
            largest: if any { largest } else { 0 },
            parked,
        }
    }

    pub(super) fn may_be_blocked(&self, a: &OrcaAgent) -> bool {
        let Some(rows) = &self.parked else {
            return true;
        };
        if a.speed < 0 || a.radius < 0 {
            return true;
        }
        // Include the longer merchant lookahead and sidestep tolerance.
        let radius = a.radius.saturating_add(self.largest).saturating_add(30);
        let reach = radius.saturating_add(a.speed.saturating_mul(8));
        rows.nearby(self.frame, a, reach)
    }

    pub(super) fn visit_parked(
        &self,
        a: &OrcaAgent,
        radius: i32,
        scratch: &mut Vec<i32>,
        mut visit: impl FnMut(&OrcaAgent),
    ) {
        if let Some(rows) = &self.parked
            && rows.visit_nearby::<30>(self.frame, a, radius, &mut visit)
        {
            return;
        }
        self.frame
            .visit_nearby::<30>(a.x, a.y, radius, scratch, |_, b| visit(b));
    }
}

#[test]
fn selected_traffic_matches_full_scan_across_legacy_cell_boundaries() {
    use super::{TravelProfile, Vec2i, YieldBody, ZERO, yield_to_traffic};
    use crate::nav::{LAND, NavGrid};
    use empire_contracts::map::{MapDocument, TerrainType};
    use std::collections::BTreeMap;

    let scene: serde_json::Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let mut map: MapDocument = serde_json::from_value(scene["config"]["map"].clone()).unwrap();
    map.terrain.fill(TerrainType::Grass);
    map.elevation.fill(0);
    map.territory = None;
    map.bridges = None;
    let nav = NavGrid::new(&map);
    let goal = Vec2i { x: 9100, y: 4000 };
    let walker = OrcaAgent {
        id: 1,
        x: 3020,
        y: 4000,
        vx: 0,
        vy: 0,
        speed: 100,
        radius: 280,
        moving: true,
        layer: None,
    };
    let (mut ordered, mut general) = (AgentFrame::default(), AgentFrame::default());
    for count in [1, 63, 136, 510, 520, 4] {
        // Only a larger *unavailable* parked radius can extend the ordinary
        // four-tile query across x=4000. A merchant also has a longer reach.
        for (x, big, trader, occupied, expected) in [
            (3980, false, false, false, true),
            (4000, false, false, false, false),
            (4000, true, false, false, true),
            (4380, false, true, false, true),
            (4380, false, false, false, false),
            (3980, false, false, true, false),
        ] {
            let mut agents = vec![walker];
            agents.extend((0..count).map(|i| OrcaAgent {
                id: i + 2,
                x: 8200,
                y: 7300,
                moving: false,
                speed: 0,
                radius: if big { 500 } else { 280 },
                ..walker
            }));
            let other = 70000;
            agents.push(OrcaAgent {
                id: other,
                x,
                moving: false,
                ..walker
            });
            ordered.rebuild_ordered(agents.iter().copied());
            general.rebuild(agents.iter().copied());
            let compute = |frame: &AgentFrame| {
                let mut v = BTreeMap::from([(1, ZERO)]);
                yield_to_traffic(
                    &nav,
                    frame,
                    |id| {
                        Some(YieldBody {
                            profile: TravelProfile {
                                mask: LAND,
                                team: Some(1),
                                radius: 280,
                                excluded_tiles: None,
                            },
                            owner: 1,
                            trader,
                            needs_bend: trader,
                            may_edge: true,
                            idle: id == other,
                            target_id: occupied.then_some(3),
                            goal: Some(&goal),
                            group: None,
                            shared: false,
                        })
                    },
                    &mut v,
                    &mut Vec::new(),
                );
                v
            };
            let reference = compute(&general);
            assert_eq!(reference.contains_key(&other), expected);
            assert_eq!(compute(&ordered), reference);
        }
    }
}
