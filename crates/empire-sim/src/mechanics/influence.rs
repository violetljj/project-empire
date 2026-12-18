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

/// Snapshot of one seat's completed, living anchors. Preview adds anchors
/// while indexing visible plots and supplies only explored terrain.
pub struct BuildInfluence<'a> {
    rule: &'a InfluenceMechanic,
    disks: Vec<(i64, i64, i64)>,
}

impl<'a> BuildInfluence<'a> {
    pub fn new(rule: &'a InfluenceMechanic) -> Self {
        Self {
            rule,
            disks: Vec::new(),
        }
    }

    pub fn exempt(&self, building: &str) -> bool {
        self.rule
            .exempt_building_def_ids
            .iter()
            .any(|id| id == building)
    }

    pub fn add_anchor(&mut self, id: &str, x: i32, y: i32) {
        if let Some(anchor) = self.rule.anchors.iter().find(|a| a.building_def_id == id) {
            self.disks.push((
                i64::from(x),
                i64::from(y),
                (i64::from(anchor.radius_tiles) * 1000).pow(2),
            ));
        }
    }

    /// The entire reserved plot must fit, including a street's walkable lane.
    pub fn covers(
        &self,
        rect: TileRect,
        terrain: impl Fn(i32, i32) -> Option<TerrainType>,
    ) -> bool {
        rect.tiles().all(|(x, y)| {
            let mx = i64::from(x) * 1000 + 500;
            let my = i64::from(y) * 1000 + 500;
            self.disks
                .iter()
                .any(|&(cx, cy, rsq)| (mx - cx).pow(2) + (my - cy).pow(2) <= rsq)
                || terrain_covers(self.rule, x, y, &terrain)
        })
    }
}

pub(crate) fn can_build(world: &World, owner: i32, building: &str, rect: TileRect) -> bool {
    let Some(rule) =
        super::rules(world, owner).and_then(|rules| rules.mechanics.influence.as_ref())
    else {
        return true;
    };
    let mut influence = BuildInfluence::new(rule);
    if influence.exempt(building) {
        return true;
    }
    if rect.x < 0
        || rect.y < 0
        || rect.x > world.map.width - rect.width
        || rect.y > world.map.height - rect.height
    {
        return false;
    }
    for entity in world
        .entities
        .iter()
        .filter(|entity| entity.owner_id == owner && entity.is_complete && entity.hp > 0)
    {
        influence.add_anchor(&entity.def_id, entity.x, entity.y);
    }
    influence.covers(rect, |tx, ty| {
        world
            .nav
            .in_bounds(tx, ty)
            .then(|| world.map.terrain[world.nav.index(tx, ty)])
    })
}
