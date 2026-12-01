use super::{CARDINAL, Point, WalkMap};
use crate::content::ContentRegistry;
use crate::mapgen::resources::STANDARD;
use empire_contracts::generated::{MapEntityPlacement, PlayerStartSlot};
use std::collections::BTreeMap;

fn access(
    p: &MapEntityPlacement,
    registry: &ContentRegistry,
    reached: impl Fn(Point) -> bool,
) -> bool {
    let f = &registry.placed_entity(&p.def_id).footprint;
    let (width, height) = (
        p.footprint_tiles_x.unwrap_or(f.tiles_x),
        p.footprint_tiles_y.unwrap_or(f.tiles_y),
    );
    if !f.blocks_movement {
        return reached((p.tile_x, p.tile_y));
    }
    (0..width).any(|dx| {
        reached((p.tile_x + dx, p.tile_y - 1)) || reached((p.tile_x + dx, p.tile_y + height))
    }) || (0..height).any(|dy| {
        reached((p.tile_x - 1, p.tile_y + dy)) || reached((p.tile_x + width, p.tile_y + dy))
    })
}

fn resource_kind<'a>(p: &'a MapEntityPlacement, registry: &ContentRegistry) -> &'a str {
    if registry
        .placed_entity(&p.def_id)
        .resource_node
        .as_ref()
        .is_some_and(|r| r.resource_type == "wood")
    {
        "wood"
    } else {
        &p.def_id
    }
}

/// Interior tiles of a contiguous gold/wood patch can be gathered after its
/// exposed face is depleted. Separate patches must each have a reachable face.
fn groups_accessible(
    nodes: &[MapEntityPlacement],
    registry: &ContentRegistry,
    reached: impl Fn(Point) -> bool + Copy,
) -> bool {
    let mut rest: BTreeMap<_, _> = nodes.iter().map(|p| ((p.tile_x, p.tile_y), p)).collect();
    if rest.len() != nodes.len() {
        return false;
    }
    while let Some((point, first)) = rest.pop_first() {
        let kind = resource_kind(first, registry);
        let mut reachable = access(first, registry, reached);
        let def = registry.placed_entity(&first.def_id);
        if def.footprint.blocks_movement
            && def.resource_node.as_ref().is_some_and(|r| {
                r.fields
                    .get("clearsObstacleOnDeplete")
                    .and_then(|v| v.as_bool())
                    == Some(true)
            })
        {
            let mut pending = vec![point];
            while let Some((x, y)) = pending.pop() {
                for (dx, dy) in CARDINAL {
                    let q = (x + dx, y + dy);
                    if let Some(&p) = rest.get(&q)
                        && resource_kind(p, registry) == kind
                    {
                        reachable |= access(p, registry, reached);
                        rest.remove(&q);
                        pending.push(q);
                    }
                }
            }
        }
        if !reachable {
            return false;
        }
    }
    true
}

/// The main and secondary gold rings have different distances, despite sharing
/// the same definition. Count each ring in the finished map. The two woodland
/// patches use the same distance band, so their counts combine.
pub(super) fn standard(
    w: &WalkMap,
    start: &PlayerStartSlot,
    nodes: &[MapEntityPlacement],
    registry: &ContentRegistry,
) -> bool {
    let mut rings = BTreeMap::new();
    for patch in STANDARD {
        *rings
            .entry((patch.id, patch.inner, patch.outer))
            .or_insert(0) += patch.count;
    }
    if nodes.len() != rings.values().sum::<i32>() as usize {
        return false;
    }
    for ((kind, inner, outer), required) in rings {
        let count = nodes
            .iter()
            .filter(|p| {
                let radius_squared =
                    (p.tile_x - start.tile_x).pow(2) + (p.tile_y - start.tile_y).pow(2);
                resource_kind(p, registry) == kind
                    && (inner.pow(2)..=outer.pow(2)).contains(&radius_squared)
            })
            .count();
        if count != required as usize {
            return false;
        }
    }
    // A mine may be close in a straight line yet require a detour around the
    // entire map. Check the same town catchment used to lay out its economy.
    let radius = STANDARD.iter().map(|p| p.outer).max().unwrap_or(0) + 4;
    let local = w.flood(&[(start.tile_x, start.tile_y + 3)], |(x, y)| {
        (x - start.tile_x).abs() <= radius && (y - start.tile_y).abs() <= radius
    });
    groups_accessible(nodes, registry, |p| w.open_at(p) && local[w.index(p)])
}

pub(super) fn site(
    contents: &[(String, i32)],
    nodes: &[MapEntityPlacement],
    registry: &ContentRegistry,
    reached: impl Fn(Point) -> bool + Copy,
) -> bool {
    let mut counts = BTreeMap::<&str, i32>::new();
    for (name, count) in contents {
        *counts.entry(name).or_default() += count;
    }
    for node in nodes {
        *counts.entry(&node.def_id).or_default() -= 1;
    }
    counts.values().all(|&n| n == 0) && groups_accessible(nodes, registry, reached)
}
