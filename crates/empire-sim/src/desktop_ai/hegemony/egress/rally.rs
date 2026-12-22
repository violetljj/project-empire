//! Draft from the square where a party can form, not whichever handful of
//! workers happens to have the lowest IDs in a narrow harvesting lane.
use super::*;
use crate::engine::SurveyRow;
use empire_contracts::map::TerrainType;

pub(in super::super) struct Rally<'a> {
    view: &'a PlayerView,
    walls: Vec<Footprint>,
}

impl<'a> Rally<'a> {
    pub(in super::super) fn new(view: &'a PlayerView) -> Self {
        let mut walls = Vec::new();
        let mut resolve = crate::desktop_ai::observed_def(view);
        for row in view.survey_rows() {
            let e = match row {
                SurveyRow::Actor(e) => e,
                SurveyRow::Cell { x, y, .. } => {
                    walls.push(Footprint {
                        x,
                        y,
                        width: 1,
                        height: 1,
                    });
                    continue;
                }
            };
            if e.hp <= 0 {
                continue;
            }
            if let Some(d) = resolve(&e.def_id)
                && d.kind != EntityKind::Unit
                && d.footprint.blocks_movement
            {
                let p = Footprint::of(e, d);
                if e.open_passage {
                    walls.extend(p.wings());
                } else {
                    walls.push(p);
                }
            }
        }
        Self { view, walls }
    }

    pub(in super::super) fn rank(&self, at: &Vec2i) -> (bool, usize) {
        let (x, y) = (at.x.div_euclid(1000), at.y.div_euclid(1000));
        let v = self.view;
        let square = space(|a, b| {
            let (i, j) = (x + a, y + b);
            v.is_explored(i, j)
                && (v.is_bridge_tile(i, j)
                    || v.tile_terrain(i, j).is_some_and(|t| {
                        !matches!(
                            t,
                            TerrainType::DeepWater | TerrainType::ShallowWater | TerrainType::Rock
                        )
                    }))
                && !self.walls.iter().any(|w| w.covers((i, j)))
        });
        let crowd = v
            .own_entities
            .iter()
            .filter(|e| {
                e.hp > 0
                    && e.garrisoned_in_id.is_none()
                    && distance(&point(e), at) < 2_000_i64.pow(2)
                    && v.resolved_defs
                        .get(&e.def_id)
                        .is_some_and(|d| d.kind == EntityKind::Unit)
            })
            .count();
        (!square, crowd.saturating_sub(4))
    }
}

fn space(clear: impl Fn(i32, i32) -> bool) -> bool {
    clear(0, 0)
        && [-1, 1]
            .into_iter()
            .any(|x| clear(x, 0) && [-1, 1].into_iter().any(|y| clear(0, y) && clear(x, y)))
}

#[test]
fn a_crossroads_needs_a_free_corner_to_form_up() {
    assert!(!space(|x, y| x == 0 || y == 0));
    assert!(space(|x, y| x == 0 || y == 0 || (x == -1 && y == 1)));
}
