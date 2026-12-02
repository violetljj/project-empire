use crate::{economy::TileRect, engine::World};

pub(crate) fn available(world: &World, owner: i32, id: &str) -> bool {
    let Some(mechanics) = &world.mechanics else {
        return true;
    };
    mechanics
        .exclusive
        .get(id)
        .is_none_or(|civ| &world.players[&owner].civ_id == civ)
        && super::rules(world, owner).is_none_or(|rules| !rules.disabled_entities.contains(id))
        && super::unlocked(world, owner, id, false)
}

pub(crate) fn can_build(world: &World, owner: i32, building: &str, rect: TileRect) -> bool {
    let Some(rule) =
        super::rules(world, owner).and_then(|rules| rules.mechanics.influence.as_ref())
    else {
        return true;
    };
    if rule.exempt_building_def_ids.iter().any(|id| id == building) {
        return true;
    }
    let anchors: Vec<_> = world
        .entities
        .iter()
        .filter(|entity| entity.owner_id == owner && entity.is_complete && entity.hp > 0)
        .filter_map(|entity| {
            let radius = rule
                .anchors
                .iter()
                .find(|anchor| anchor.building_def_id == entity.def_id)?
                .radius_tiles;
            Some((
                i64::from(entity.x),
                i64::from(entity.y),
                (i64::from(radius) * 1000).pow(2),
            ))
        })
        .collect();
    (rect.y..rect.y + rect.height).all(|y| {
        (rect.x..rect.x + rect.width).all(|x| {
            let x = i64::from(x) * 1000 + 500;
            let y = i64::from(y) * 1000 + 500;
            anchors
                .iter()
                .any(|&(cx, cy, rsq)| (x - cx).pow(2) + (y - cy).pow(2) <= rsq)
        })
    })
}
