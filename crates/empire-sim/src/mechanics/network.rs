use std::{borrow::Cow, collections::BTreeMap};

use empire_contracts::generated::{DesktopHudNetwork, EntityKind, NetworkMechanic};

use crate::{engine::World, math::MILLI_TILE};

/// Pure projection of live, completed buildings; no network state needs saving or hashing.
#[derive(Clone, Default)]
pub(super) struct Layout {
    topology: u64,
    groups: BTreeMap<i32, Vec<DesktopHudNetwork>>,
    sight: BTreeMap<u32, i32>,
    trade_bps: BTreeMap<u32, i32>,
}

#[derive(Clone, Copy)]
struct Node {
    id: u32,
    x: i32,
    y: i32,
    vision: i32,
}

fn components(nodes: &[Node], radius: i32) -> Vec<Vec<Node>> {
    let radius_sq = (i128::from(radius) * i128::from(MILLI_TILE)).pow(2);
    let mut visited = vec![false; nodes.len()];
    let mut groups = Vec::new();
    for start in 0..nodes.len() {
        if visited[start] {
            continue;
        }
        let mut group = vec![nodes[start]];
        let mut cursor = 0;
        visited[start] = true;
        while let Some(&from) = group.get(cursor) {
            cursor += 1;
            for (index, &candidate) in nodes.iter().enumerate() {
                if !visited[index]
                    && (i128::from(from.x) - i128::from(candidate.x)).pow(2)
                        + (i128::from(from.y) - i128::from(candidate.y)).pow(2)
                        <= radius_sq
                {
                    visited[index] = true;
                    group.push(candidate);
                }
            }
        }
        group.sort_unstable_by_key(|node| node.id);
        groups.push(group);
    }
    groups
}

impl Layout {
    fn build(world: &World) -> Self {
        let mut layout = Self {
            topology: world.building_topology_version,
            ..Self::default()
        };
        if let Some(state) = &world.mechanics {
            for (&owner, seat) in &state.seats {
                if let Some(rule) = &seat.mechanics.network {
                    layout.add_seat(world, owner, rule);
                }
            }
        }
        layout
    }

    fn add_seat(&mut self, world: &World, owner: i32, rule: &NetworkMechanic) {
        let nodes: Vec<_> = world
            .entities
            .iter()
            .filter(|e| e.owner_id == owner && e.is_complete && e.hp > 0)
            .filter_map(|e| {
                let def = world.get_def_for_entity(e);
                (def.kind == EntityKind::Building
                    && rule.building_tags.iter().any(|tag| def.tags.contains(tag)))
                .then_some(Node {
                    id: e.id,
                    x: e.x,
                    y: e.y,
                    vision: def.vision_radius_tiles,
                })
            })
            .collect();
        let groups = self.groups.entry(owner).or_default();
        for group in components(&nodes, rule.link_radius_tiles) {
            let peers = group.len() as i32 - 1;
            let best_sight = group.iter().map(|node| node.vision).max().unwrap_or(0);
            for node in &group {
                if peers > 0 && rule.shared_vision {
                    // A beacon relays the best lookout in the component, plus sight per link.
                    self.sight.insert(
                        node.id,
                        best_sight
                            .saturating_add(rule.vision_per_node_tiles.saturating_mul(peers))
                            .min(world.map.width.saturating_add(world.map.height)),
                    );
                }
                if peers > 0 && rule.trade_bonus_per_node_bps > 0 {
                    self.trade_bps
                        .insert(node.id, rule.trade_bonus_per_node_bps.saturating_mul(peers));
                }
            }
            groups.push(DesktopHudNetwork {
                entity_ids: group.iter().map(|node| node.id).collect(),
            });
        }
    }
}

fn enabled(world: &World) -> bool {
    world.mechanics.as_ref().is_some_and(|state| {
        state
            .seats
            .values()
            .any(|seat| seat.mechanics.network.is_some())
    })
}

fn cached(world: &World) -> Option<&Layout> {
    world
        .mechanics
        .as_ref()?
        .network_layout
        .as_ref()
        .filter(|frame| frame.topology == world.building_topology_version)
}

fn current(world: &World) -> Cow<'_, Layout> {
    cached(world).map_or_else(|| Cow::Owned(Layout::build(world)), Cow::Borrowed)
}

pub(crate) fn refresh(world: &mut World) {
    if enabled(world) && cached(world).is_none() {
        let frame = Layout::build(world);
        world
            .mechanics
            .as_mut()
            .expect("network enabled")
            .network_layout = Some(frame);
    }
}

pub(super) fn hud(world: &World, owner: i32) -> Option<Vec<DesktopHudNetwork>> {
    super::rules(world, owner)?.mechanics.network.as_ref()?;
    current(world).groups.get(&owner).cloned()
}

/// Only connected markets in an opted-in commercial network form ordinary domestic routes.
pub(crate) fn domestic_route(world: &World, owner: i32, remote: u32, home: Option<u32>) -> bool {
    if !super::rules(world, owner)
        .and_then(|seat| seat.mechanics.network.as_ref())
        .is_some_and(|rule| rule.trade_bonus_per_node_bps > 0)
    {
        return false;
    }
    current(world).groups.get(&owner).is_some_and(|groups| {
        groups.iter().any(|group| {
            group.entity_ids.len() > 1
                && group.entity_ids.binary_search(&remote).is_ok()
                && home.is_none_or(|id| group.entity_ids.binary_search(&id).is_ok())
        })
    })
}

pub(crate) fn trade_yield(world: &World, owner: i32, market: u32, base: i32) -> i32 {
    if !super::rules(world, owner)
        .and_then(|seat| seat.mechanics.network.as_ref())
        .is_some_and(|rule| rule.trade_bonus_per_node_bps > 0)
    {
        return base;
    }
    let bps = current(world).trade_bps.get(&market).copied().unwrap_or(0);
    (i64::from(base) * (10_000 + i64::from(bps)) / 10_000).min(i64::from(i32::MAX)) as i32
}

pub(crate) fn sight(world: &World, entity: u32) -> Option<i32> {
    world
        .mechanics
        .as_ref()?
        .network_layout
        .as_ref()?
        .sight
        .get(&entity)
        .copied()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn transitive_beacons_split_when_the_middle_node_disappears() {
        let node = |id, x| Node {
            id,
            x,
            y: 500,
            vision: 5,
        };
        let chain = [node(1, 500), node(2, 3500), node(3, 6500)];
        let groups = components(&chain, 3);
        assert_eq!(groups.len(), 1);
        assert_eq!(groups[0].len(), 3);
        let split = components(&[chain[0], chain[2]], 3);
        assert_eq!(split.iter().map(Vec::len).collect::<Vec<_>>(), [1, 1]);
    }
}
