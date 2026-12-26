//! Grazers avoid passable plots such as fields. There may be hundreds of
//! excluded tiles, but the footprint list rarely changes between ticks.
use crate::combat::frame::footprint;
use crate::engine::{Entity, Roster, World};
use empire_contracts::generated::{EntityDef, EntityKind};
use std::{collections::BTreeSet, sync::Arc};

#[derive(Clone, Copy, PartialEq, Eq)]
struct Plot {
    x: i32,
    y: i32,
    w: i32,
    h: i32,
}

#[derive(Default)]
pub(in crate::combat) struct Plots {
    previous: Vec<Plot>,
    sampled: Vec<Plot>,
    width: i32,
    tiles: Arc<BTreeSet<usize>>,
}

impl Plots {
    pub(in crate::combat) fn record(&mut self, e: &Entity, def: &EntityDef) {
        if def.kind == EntityKind::Building
            && !def.footprint.blocks_movement
            && let (Some(x), Some(y)) = (e.tile_x, e.tile_y)
        {
            let (w, h) = footprint(e, def);
            self.sampled.push(Plot { x, y, w, h });
        }
    }

    pub(in crate::combat) fn finish(&mut self, nav: &crate::nav::NavGrid) -> Arc<BTreeSet<usize>> {
        let width = nav.width;
        if width != self.width || self.sampled != self.previous {
            self.width = width;
            let tiles = Arc::make_mut(&mut self.tiles);
            tiles.clear();
            for &Plot { x, y, w, h } in &self.sampled {
                for row in y..y + h {
                    for col in x..x + w {
                        tiles.insert(nav.index(col, row));
                    }
                }
            }
            std::mem::swap(&mut self.sampled, &mut self.previous);
        }
        self.sampled.clear();
        Arc::clone(&self.tiles)
    }
}

pub(super) fn grazing_exclusions(world: &World) -> Arc<BTreeSet<usize>> {
    let mut plots = Plots::default();
    for e in world.entities.roster(Roster::UnitsAndBuildings) {
        plots.record(e, world.get_def_for_entity(e));
    }
    plots.finish(&world.nav)
}

#[test]
fn reuse_requires_the_actual_footprints_not_just_a_building_count() {
    let layout: serde_json::Value =
        serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
    let nav =
        crate::nav::NavGrid::new(&serde_json::from_value(layout["config"]["map"].clone()).unwrap());
    let mut plots = Plots::default();
    let field = Plot {
        x: 4,
        y: 5,
        w: 2,
        h: 2,
    };
    let mut sample = |list: &[Plot]| {
        plots.sampled.extend_from_slice(list);
        plots.finish(&nav)
    };
    let first = sample(&[field]);
    assert_eq!(first.len(), 4);
    assert!(Arc::ptr_eq(&first, &sample(&[field])));
    let moved = sample(&[Plot { x: 5, ..field }]);
    assert!(!moved.contains(&nav.index(4, 5)));
    assert!(first.contains(&nav.index(4, 5)));
    assert_eq!(sample(&[field, Plot { x: 5, ..field }]).len(), 6);
    assert_eq!(sample(&[Plot { h: 1, ..field }]).len(), 2);
    assert!(sample(&[]).is_empty());
}
