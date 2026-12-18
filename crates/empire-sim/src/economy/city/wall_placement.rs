use crate::economy::{
    TileRect,
    walls::{can_replace_building, is_connector, is_gate_def, is_wall_def, orientation},
    world_helpers::{building_rect, index_buildings},
};
use crate::engine::World;
use empire_contracts::generated::{EntityActionState as Action, EntityDef, ResourceBundle};

pub(super) fn replacement_sites(
    world: &mut World,
    owner: i32,
    def: &EntityDef,
    rect: TileRect,
    occupants: &[u32],
) -> Option<Vec<u32>> {
    if !is_gate_def(def) && !is_wall_def(def) {
        return None;
    }
    let team = world.players.get(&owner).map(|player| player.team);
    let mut entries = Vec::new();
    for &id in occupants {
        let Some(entity) = world
            .entities
            .get(id)
            .filter(|entity| entity.action != Action::Dead)
        else {
            continue;
        };
        let existing = world.get_def_for_entity(entity);
        let footprint = building_rect(entity, existing)?;
        if entity.owner_id != owner
            || !rect.contains(footprint)
            || !can_replace_building(def, existing)
        {
            return None;
        }
        entries.push((
            id,
            footprint,
            if existing.footprint.is_gate {
                team
            } else {
                None
            },
        ));
    }
    if entries.is_empty() {
        return None;
    }
    for (_, r, gate) in &entries {
        world
            .nav
            .stamp_obstacle(r.x, r.y, r.width, r.height, -1, *gate);
    }
    let valid = world.nav.can_place_building(
        rect.x,
        rect.y,
        rect.width,
        rect.height,
        def.footprint.placement_rule,
    );
    for (_, r, gate) in &entries {
        world
            .nav
            .stamp_obstacle(r.x, r.y, r.width, r.height, 1, *gate);
    }
    valid.then(|| entries.into_iter().map(|(id, _, _)| id).collect())
}

pub fn sync_wall_orientations(world: &mut World, changed: TileRect, owner: i32) {
    let tiles = index_buildings(world);
    let candidates = tiles.within(TileRect {
        x: changed.x - 1,
        y: changed.y - 1,
        width: changed.width + 2,
        height: changed.height + 2,
    });
    for id in candidates {
        let Some(entity) = world
            .entities
            .get(id)
            .filter(|entity| entity.action != Action::Dead && entity.owner_id == owner)
        else {
            continue;
        };
        let def = world.get_def_for_entity(entity);
        if !is_gate_def(def) && !is_wall_def(def) {
            continue;
        }
        let Some(rect) = building_rect(entity, def) else {
            continue;
        };
        let angle = orientation(
            rect,
            def.footprint.variable_span.is_some(),
            entity.facing_milli_deg,
            |x, y| {
                tiles.at(x, y).iter().any(|&candidate| {
                    candidate != id
                        && world.entities.get(candidate).is_some_and(|connector| {
                            connector.owner_id == owner
                                && connector.action != Action::Dead
                                && is_connector(world.get_def_for_entity(connector))
                        })
                })
            },
        );
        world
            .entities
            .get_mut(id)
            .expect("wall exists")
            .facing_milli_deg = angle;
    }
}

pub(super) fn size_and_price(
    def: &EntityDef,
    width: Option<i32>,
    height: Option<i32>,
) -> Option<((i32, i32), ResourceBundle)> {
    let base = (
        def.footprint.tiles_x.unwrap_or(1),
        def.footprint.tiles_y.unwrap_or(1),
    );
    let size = (width.unwrap_or(base.0), height.unwrap_or(base.1));
    let mut price = def.cost.clone()?;
    if width.is_none() && height.is_none() {
        return Some((size, price));
    }
    let Some(span) = &def.footprint.variable_span else {
        return crate::engine::plots::accepts(&def.footprint, size.0, size.1)
            .then_some((size, price));
    };
    let length = size.0.max(size.1);
    if size.0.min(size.1) != 1 || !(span.min..=span.max).contains(&length) {
        return None;
    }
    if base != size {
        let extra = length - 1;
        price.food += extra * span.extra_tile_cost.food;
        price.wood += extra * span.extra_tile_cost.wood;
        price.gold += extra * span.extra_tile_cost.gold;
        price.stone += extra * span.extra_tile_cost.stone;
    }
    Some((size, price))
}
