use std::collections::{BTreeMap, BTreeSet};

use empire_contracts::generated::{EntityDef, EntityKind, ResourceBundle};

use super::{BuildingTiles, TileRect, gathering::has_tag};

pub fn is_wall_def(def: &EntityDef) -> bool {
    def.kind == EntityKind::Building && has_tag(def, "wall") && !def.footprint.is_gate
}

pub fn is_gate_def(def: &EntityDef) -> bool {
    def.kind == EntityKind::Building && def.footprint.is_gate
}

pub fn is_connector(def: &EntityDef) -> bool {
    is_wall_def(def)
        || is_gate_def(def)
        || (def.kind == EntityKind::Building && (has_tag(def, "tower") || has_tag(def, "castle")))
}

pub fn can_replace_building(incoming: &EntityDef, existing: &EntityDef) -> bool {
    fn stone_defense(def: &EntityDef) -> i32 {
        def.health
            .as_ref()
            .and_then(|health| health.armor_by_class.get("stone_defense").copied())
            .unwrap_or_default()
    }
    (is_gate_def(incoming) && is_wall_def(existing))
        || (is_wall_def(incoming) && is_gate_def(existing))
        || (is_wall_def(incoming)
            && is_wall_def(existing)
            && stone_defense(incoming) > 0
            && stone_defense(existing) == 0)
}

pub(crate) fn orientation(
    rect: TileRect,
    variable_span: bool,
    current: i32,
    connector_at: impl Fn(i32, i32) -> bool,
) -> i32 {
    if variable_span && rect.width != rect.height {
        return if rect.height > rect.width { 90_000 } else { 0 };
    }
    let east_west = (rect.y..rect.y + rect.height)
        .flat_map(|y| [(rect.x - 1, y), (rect.x + rect.width, y)])
        .filter(|&(x, y)| connector_at(x, y))
        .count();
    let north_south = (rect.x..rect.x + rect.width)
        .flat_map(|x| [(x, rect.y - 1), (x, rect.y + rect.height)])
        .filter(|&(x, y)| connector_at(x, y))
        .count();
    match north_south.cmp(&east_west) {
        std::cmp::Ordering::Greater => 90_000,
        std::cmp::Ordering::Less => 0,
        std::cmp::Ordering::Equal => current,
    }
}

pub(crate) fn refund_wall(
    price: &mut ResourceBundle,
    paid: &ResourceBundle,
    remaining: i32,
    total: i32,
) {
    let refund =
        |amount| (i64::from(amount) * i64::from(remaining)).div_euclid(i64::from(total)) as i32;
    price.food -= refund(paid.food);
    price.wood -= refund(paid.wood);
    price.gold -= refund(paid.gold);
    price.stone -= refund(paid.stone);
}

pub fn has_battlements(def: &EntityDef) -> bool {
    def.garrison.is_some() && (has_tag(def, "wall") || def.footprint.is_gate)
}

pub fn is_inside_garrison(host: Option<u32>, mounted_on_wall: Option<u32>) -> bool {
    host.is_some() && mounted_on_wall.is_none()
}

pub struct Battlement<'a> {
    pub id: u32,
    pub rect: TileRect,
    pub occupied: usize,
    pub capacity: i32,
    pub allowed_tags: &'a [String],
}

pub struct BattlementUnit<'a> {
    pub id: u32,
    pub tags: &'a [String],
    pub carries_passengers: bool,
}

fn rect_distance(origin: TileRect, other: TileRect) -> i32 {
    0.max(origin.x - (other.x + other.width - 1))
        .max(other.x - (origin.x + origin.width - 1))
        + 0.max(origin.y - (other.y + other.height - 1))
            .max(other.y - (origin.y + origin.height - 1))
}

fn adjacent(
    origin: &Battlement<'_>,
    walls: &BTreeMap<u32, Battlement<'_>>,
    tiles: &BuildingTiles,
) -> Vec<u32> {
    let mut found = vec![origin.id];
    let mut seen = BTreeSet::from([origin.id]);
    let mut index = 0;
    while let Some(id) = found.get(index) {
        let wall = &walls[id];
        let TileRect {
            x,
            y,
            width,
            height,
        } = wall.rect;
        let perimeter = (x..x + width)
            .flat_map(|cx| [(cx, y - 1), (cx, y + height)])
            .chain((y..y + height).flat_map(|cy| [(x - 1, cy), (x + width, cy)]));
        for (cx, cy) in perimeter {
            if rect_distance(
                origin.rect,
                TileRect {
                    x: cx,
                    y: cy,
                    width: 1,
                    height: 1,
                },
            ) > 10
            {
                continue;
            }
            for &neighbour in tiles.at(cx, cy) {
                if walls.contains_key(&neighbour) && seen.insert(neighbour) {
                    found.push(neighbour);
                }
            }
        }
        index += 1;
    }
    found.remove(0);
    found.sort_unstable_by_key(|id| {
        let wall = &walls[id];
        (
            rect_distance(origin.rect, wall.rect),
            wall.rect.y,
            wall.rect.x,
            *id,
        )
    });
    found
}

/// The caller supplies live completed wall walks belonging to the origin owner.
pub fn assign_battlements(
    origin_id: u32,
    walls: &BTreeMap<u32, Battlement<'_>>,
    tiles: &BuildingTiles,
    requested: &[BattlementUnit<'_>],
    approaching: &BTreeMap<u32, u32>,
) -> Vec<(u32, u32)> {
    let Some(origin) = walls.get(&origin_id) else {
        return Vec::new();
    };
    let mut reserved = BTreeMap::new();
    for wall in approaching.values() {
        *reserved.entry(*wall).or_insert(0) += 1;
    }
    let mut adjacent_walls = None;
    let mut assigned = Vec::new();
    for unit in requested {
        let accepts =
            |wall: &Battlement<'_>| wall.allowed_tags.iter().any(|tag| unit.tags.contains(tag));
        if unit.carries_passengers
            || !accepts(origin)
            || unit
                .tags
                .iter()
                .any(|tag| matches!(tag.as_str(), "cavalry" | "camel" | "mounted" | "siege"))
        {
            continue;
        }
        let previous = approaching.get(&unit.id).copied();
        let has_room = |wall: &&Battlement<'_>| {
            let others = reserved.get(&wall.id).copied().unwrap_or_default()
                - i32::from(previous == Some(wall.id));
            (wall.occupied as i32 + others) < wall.capacity && accepts(wall)
        };
        let wall = if has_room(&origin) {
            Some(origin)
        } else {
            adjacent_walls
                .get_or_insert_with(|| adjacent(origin, walls, tiles))
                .iter()
                .map(|id| &walls[id])
                .find(has_room)
        };
        if let Some(wall) = wall {
            if let Some(previous) = previous {
                *reserved.entry(previous).or_insert(0) -= 1;
            }
            *reserved.entry(wall.id).or_insert(0) += 1;
            assigned.push((unit.id, wall.id));
        }
    }
    assigned
}
