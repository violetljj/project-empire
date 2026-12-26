use super::{Action, AgentSetup, MarchPlanner, Motions, Vec2i, World};
use crate::nav::{ChokeEntry, ChokeSchedule, MarchOrder};

struct Sample {
    position: Vec2i,
    group: u64,
    shared: bool,
}

/// Sample the march membership once after route preparation. Recovery only
/// reads orders, so yielding uses this same group even for a held unit.
#[derive(Default)]
pub(super) struct FrameOrders {
    slots: Vec<Option<Sample>>,
}

// Both sequences have increasing unsigned entity IDs. Orders may belong to
// entities excluded from this frame and ordinary workers need no order.
fn ordered<'a, T: 'a>(
    orders: impl IntoIterator<Item = (&'a u32, &'a T)>,
) -> impl FnMut(u32) -> Option<&'a T> {
    let mut pending = orders
        .into_iter()
        .map(|(&key, item)| (key, item))
        .peekable();
    move |id| {
        while pending.next_if(|(key, _)| *key < id).is_some() {}
        pending.next_if(|(key, _)| *key == id).map(|(_, o)| o)
    }
}

impl FrameOrders {
    pub fn schedule(
        &mut self,
        world: &World,
        march: &mut MarchPlanner,
        movers: &[AgentSetup],
        memory: &Motions,
    ) -> ChokeSchedule {
        if march.orders.is_empty() {
            self.slots.clear();
            return march.traffic.schedule(&world.nav, &[]);
        }
        self.slots.resize_with(movers.len(), || None);
        let mut next_order = ordered(&march.orders);
        let approaches = self.slots.iter_mut().enumerate().filter_map(|(row, slot)| {
            let a = &movers[row].a;
            let id = a.id as u32;
            let Some(o) = next_order(id) else {
                *slot = None;
                return None;
            };
            let sample = slot.insert(Sample {
                position: a.position(),
                group: o.group.id,
                shared: o.shared,
            });
            let state = &memory.rows[row];
            if !a.moving || state.engaged || state.exit.is_some() {
                return None;
            }
            let e = world.entities.get(id)?;
            (e.action == Action::Moving && !e.waypoints.is_empty()).then_some(ChokeEntry {
                id,
                order: o.serial,
                group: sample.group,
                shared: sample.shared,
                route_epoch: e.waypoints_revision,
                position: &sample.position,
                route: &e.waypoints,
                goal: &o.goal,
                profile: o.profile,
            })
        });
        march.traffic.schedule_rows(&world.nav, approaches)
    }

    pub fn group(&self, row: usize) -> Option<(u64, bool)> {
        let slot = self.slots.get(row)?.as_ref()?;
        Some((slot.group, slot.shared))
    }

    pub fn current<'a>(
        &self,
        row: usize,
        id: u32,
        march: &'a MarchPlanner,
    ) -> Option<&'a MarchOrder> {
        // Finishing a passage may replace an existing order. Re-read it for
        // the hash; only absence remains invariant through this phase.
        debug_assert_eq!(self.group(row).is_some(), march.orders.contains_key(&id));
        self.group(row)?;
        march.orders.get(&id)
    }
}

#[test]
fn march_merge_skips_missing_rows_without_reordering_unsigned_entity_ids() {
    use std::collections::BTreeMap;

    let orders = BTreeMap::from([(0, 1), (1, 2), (7, 4), (15, 3), (1 << 31, 8), (u32::MAX, 9)]);
    for ids in [
        [0, 1, 4, 15, 16, u32::MAX],
        [2, 3, 7, 10, 15, 17],
        [7, 15, 1 << 31, u32::MAX - 2, u32::MAX - 1, u32::MAX],
    ] {
        let mut next = ordered(&orders);
        for id in ids {
            assert_eq!(next(id), orders.get(&id));
        }
    }
}
