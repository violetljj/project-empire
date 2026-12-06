use crate::{economy::TileRect, engine::World};
use empire_contracts::generated::{
    InfluenceMechanic, InfluenceMechanicTerrainAnchorsTerrain as Water, TerrainType,
};

/// The same disk of known water tiles is used by placement and by fog-filtered planners.
pub(crate) fn terrain_covers(
    rule: &InfluenceMechanic,
    x: i32,
    y: i32,
    terrain: impl Fn(i32, i32) -> Option<TerrainType>,
) -> bool {
    rule.terrain_anchors.iter().flatten().any(|anchor| {
        let water = match anchor.terrain {
            Water::ShallowWater => TerrainType::ShallowWater,
            Water::DeepWater => TerrainType::DeepWater,
        };
        // MapDocument's largest map is 256 × 256. Clip the search window, not the disk.
        let span = anchor.radius_tiles.min(256);
        let radius_sq = i64::from(anchor.radius_tiles).pow(2);
        (-span..=span).any(|dy| {
            (-span..=span).any(|dx| {
                i64::from(dx * dx + dy * dy) <= radius_sq && terrain(x + dx, y + dy) == Some(water)
            })
        })
    })
}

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
    if rect.x < 0
        || rect.y < 0
        || rect.x > world.map.width - rect.width
        || rect.y > world.map.height - rect.height
    {
        return false;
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
            let mx = i64::from(x) * 1000 + 500;
            let my = i64::from(y) * 1000 + 500;
            anchors
                .iter()
                .any(|&(cx, cy, rsq)| (mx - cx).pow(2) + (my - cy).pow(2) <= rsq)
                || terrain_covers(rule, x, y, |tx, ty| {
                    world
                        .nav
                        .in_bounds(tx, ty)
                        .then(|| world.map.terrain[world.nav.index(tx, ty)])
                })
        })
    })
}
