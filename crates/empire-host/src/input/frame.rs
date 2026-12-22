use std::{collections::BTreeMap, sync::Arc};

use empire_contracts::generated::{
    CivilizationDef, DiplomaticStance, EntityDef, MapDocument, PlayerHudState, RenderSnapshot,
    ResourceBundle, TerrainType,
};
use empire_sim::engine::{PlayerView, VisibleEntityView};
use glam::Vec3;

use crate::runner::{EntityView, WorldView};

pub use super::actor::Actor;
use super::actor::ActorState;
use super::picking::ViewRay;

/// Session data for the local seat. A real session publishes only the viewer's visible snapshot.
pub struct BattlefieldContext {
    pub local_player_id: Option<i32>,
    pub read_only: bool,
    pub prefer_military: bool,
    pub prefer_formation_drag: bool,
    pub map: Option<Arc<MapDocument>>,
    definitions: BTreeMap<String, EntityDef>,
    civilizations: BTreeMap<String, CivilizationDef>,
    snapshot: Option<RenderSnapshot>,
}

impl Default for BattlefieldContext {
    fn default() -> Self {
        Self {
            local_player_id: None,
            read_only: false,
            // A box over a town often crosses work sites. Match the normal
            // military priority instead of marching the haulers into battle.
            prefer_military: true,
            // The desktop help and formation preview promise right-drag for
            // armies. Civilians and an empty selection still pan the camera.
            prefer_formation_drag: true,
            map: None,
            definitions: BTreeMap::new(),
            civilizations: BTreeMap::new(),
            snapshot: None,
        }
    }
}

impl BattlefieldContext {
    pub fn set_definitions(
        &mut self,
        entities: impl IntoIterator<Item = EntityDef>,
        civilizations: impl IntoIterator<Item = CivilizationDef>,
    ) {
        self.definitions = entities
            .into_iter()
            .map(|def| (def.id.clone(), def))
            .collect();
        self.civilizations = civilizations
            .into_iter()
            .map(|civ| (civ.id.clone(), civ))
            .collect();
    }

    pub fn publish_snapshot(&mut self, mut snapshot: RenderSnapshot) {
        snapshot.entities.sort_unstable_by_key(|e| e.id);
        self.snapshot = Some(snapshot);
    }

    pub fn clear_snapshot(&mut self) {
        self.snapshot = None;
    }
}

pub struct Frame<'a> {
    pub view: &'a WorldView,
    pub context: &'a BattlefieldContext,
    snapshot: Option<&'a RenderSnapshot>,
    native: Option<&'a PlayerView>,
}

impl<'a> Frame<'a> {
    pub fn new(view: &'a WorldView, context: &'a BattlefieldContext) -> Self {
        Self {
            view,
            context,
            snapshot: context
                .snapshot
                .as_ref()
                .filter(|snapshot| snapshot.tick == view.tick),
            native: view
                .player_view
                .as_deref()
                .filter(|player| player.tick == view.tick),
        }
    }

    pub fn local_id(&self) -> i32 {
        self.context
            .local_player_id
            .or_else(|| self.native.map(|player| player.player_id))
            .or_else(|| self.snapshot.map(|snapshot| snapshot.viewer_player_id))
            .unwrap_or(1)
    }

    pub fn can_submit(&self) -> bool {
        if self.context.read_only || self.view.observing {
            return false;
        }
        if let Some(player) = self.native {
            return player.player_id == self.local_id() && !player.defeated && !player.match_ended;
        }
        self.view.native_map.is_none()
            && self.view.player_view.is_none()
            && (self.context.snapshot.is_none() || self.snapshot.is_some())
            && self
                .snapshot
                .is_none_or(|s| s.viewer_player_id == self.local_id())
            && self
                .player(self.local_id())
                .is_none_or(|player| !player.defeated)
    }

    pub fn definition(&self, id: &str) -> Option<&'a EntityDef> {
        self.native
            .and_then(|player| player.resolved_defs.get(id))
            .or_else(|| self.context.definitions.get(id))
    }

    pub fn civilization(&self, id: &str) -> Option<&'a CivilizationDef> {
        self.context.civilizations.get(id)
    }

    fn player(&self, id: i32) -> Option<&'a PlayerHudState> {
        self.snapshot?
            .players
            .iter()
            .find(|player| player.player_id == id)
    }

    pub fn resources(&self) -> Option<&'a ResourceBundle> {
        self.native
            .map(|player| &player.resources)
            .or_else(|| self.player(self.local_id()).map(|player| &player.resources))
    }

    pub fn local_civilization(&self) -> Option<&'a CivilizationDef> {
        let id = self
            .native
            .map(|player| player.civ_id.as_str())
            .or_else(|| {
                self.player(self.local_id())
                    .map(|player| player.civ_id.as_str())
            })?;
        self.view
            .local_civilization
            .as_deref()
            .filter(|civ| civ.id == id)
            .or_else(|| self.civilization(id))
    }

    pub fn stance(&self, from: i32, toward: i32) -> DiplomaticStance {
        if from == toward {
            return DiplomaticStance::Ally;
        }
        if let Some(player) = self.native {
            let target = if from == player.player_id {
                toward
            } else {
                from
            };
            return player
                .other_players
                .iter()
                .find(|seat| seat.player_id == target)
                .map_or(DiplomaticStance::Neutral, |seat| {
                    if from == player.player_id {
                        seat.our_stance
                    } else {
                        seat.their_stance
                    }
                });
        }
        match (self.player(from), self.player(toward)) {
            (Some(owner), Some(other)) => owner
                .diplomacy
                .as_ref()
                .and_then(|stances| stances.get(&toward.to_string()).copied())
                .unwrap_or(if owner.team == other.team {
                    DiplomaticStance::Ally
                } else {
                    DiplomaticStance::Enemy
                }),
            _ if self.snapshot.is_none() && from >= 0 && toward >= 0 => DiplomaticStance::Enemy,
            _ => DiplomaticStance::Neutral,
        }
    }

    pub fn entity(&self, view: &'a EntityView) -> Actor<'a> {
        let state = self
            .native
            .and_then(|player| find_native(player, view.id))
            .map(|entity| ActorState::Native(entity, self.view))
            .or_else(|| {
                self.snapshot.and_then(|snapshot| {
                    let index = snapshot
                        .entities
                        .binary_search_by_key(&(view.id as i32), |e| e.id)
                        .ok()?;
                    snapshot.entities.get(index).map(ActorState::Browser)
                })
            });
        let def_id = state.map_or_else(
            || {
                self.view
                    .model_ids
                    .get(view.model_index as usize)
                    .map_or("", String::as_str)
            },
            |entity| match entity {
                ActorState::Native(entity, _) => entity.def_id.as_str(),
                ActorState::Browser(entity) => entity.def_id.as_str(),
            },
        );
        let def = if view.owner_id == self.local_id() {
            self.definition(def_id)
        } else {
            self.context
                .definitions
                .get(def_id)
                .or_else(|| self.definition(def_id))
        };
        Actor {
            view,
            state,
            def_id,
            def,
        }
    }

    pub fn by_id(&self, id: u32) -> Option<Actor<'a>> {
        let index = self
            .view
            .entities
            .binary_search_by_key(&id, |entity| entity.id)
            .ok()?;
        Some(self.entity(&self.view.entities[index]))
    }

    pub fn actors(&self) -> impl Iterator<Item = Actor<'a>> + '_ {
        self.view.entities.iter().map(|view| self.entity(view))
    }

    pub fn tile(&self, x: i32, y: i32) -> Option<(TerrainType, i32)> {
        if let Some(player) = self.native {
            return Some((
                display_terrain(player.tile_terrain(x, y)?),
                player.tile_elevation(x, y)?,
            ));
        }
        let map = self.context.map.as_ref()?;
        let tile = tile_index(x, y, map.width, map.height)?;
        if self
            .snapshot
            .is_some_and(|snapshot| snapshot.fog_grid.get(tile).copied().unwrap_or(0) == 0)
        {
            return None;
        }
        Some((*map.terrain.get(tile)?, *map.elevation.get(tile)?))
    }

    pub fn is_visible(&self, x: i32, y: i32) -> bool {
        if let Some(player) = self.native {
            return player.is_visible(x, y);
        }
        let Some(snapshot) = self.snapshot else {
            return false;
        };
        tile_index(x, y, snapshot.map_width, snapshot.map_height)
            .is_some_and(|tile| snapshot.fog_grid.get(tile) == Some(&2))
    }

    /// A beast is not a permanent property of its district. A player who
    /// merely remembers the animal cannot tell if it still bars the flag.
    pub fn wild_guard(&self, id: u32) -> bool {
        self.view.region_blockers.contains(&id)
            && self.by_id(id).is_some_and(|a| {
                a.view.owner_id < 0
                    && a.live()
                    && a.tags("wildlife")
                    && self.is_visible(a.view.x.div_euclid(1000), a.view.y.div_euclid(1000))
            })
    }

    pub fn is_landing_ground(&self, x: i32, y: i32, allow_shallows: bool) -> bool {
        self.tile(x.div_euclid(1_000), y.div_euclid(1_000))
            .is_some_and(|(terrain, _)| match terrain {
                TerrainType::DeepWater => false,
                TerrainType::ShallowWater => allow_shallows,
                _ => true,
            })
    }

    pub fn is_bridge(&self, x: i32, y: i32) -> bool {
        if let Some(player) = self.native {
            return player.is_bridge_tile(x, y);
        }
        self.context
            .map
            .as_ref()
            .and_then(|map| map.bridges.as_ref())
            .is_some_and(|bridges| {
                bridges.iter().any(|bridge| {
                    let along_x = bridge.start_tile_y == bridge.end_tile_y;
                    let left = (bridge.width_tiles - 1) / 2;
                    let right = bridge.width_tiles - 1 - left;
                    let (dx, dy) = if along_x { (0, 1) } else { (1, 0) };
                    let min_x = bridge.start_tile_x.min(bridge.end_tile_x) - dx * left;
                    let max_x = bridge.start_tile_x.max(bridge.end_tile_x) + dx * right;
                    let min_y = bridge.start_tile_y.min(bridge.end_tile_y) - dy * left;
                    let max_y = bridge.start_tile_y.max(bridge.end_tile_y) + dy * right;
                    x >= min_x && x <= max_x && y >= min_y && y <= max_y
                })
            })
    }

    pub fn terrain_hit(&self, ray: ViewRay) -> Option<Vec3> {
        if self.view.native_map.is_none() && self.context.map.is_none() && self.native.is_none() {
            return None;
        }
        super::ground::hit(
            ray,
            self.view.map_width_tiles as i32,
            self.view.map_height_tiles as i32,
            |x, y| {
                if let Some(map) = &self.view.native_map {
                    let i = tile_index(x, y, map.width, map.height)?;
                    return Some((display_terrain(map.terrain[i]), map.elevation[i]));
                }
                self.tile(x, y)
            },
        )
    }
}

fn display_terrain(terrain: empire_contracts::map::TerrainType) -> TerrainType {
    use empire_contracts::map::TerrainType as Native;
    match terrain {
        Native::Grass => TerrainType::Grass,
        Native::Meadow => TerrainType::Meadow,
        Native::Dirt => TerrainType::Dirt,
        Native::Sand => TerrainType::Sand,
        Native::Rock => TerrainType::Rock,
        Native::ShallowWater => TerrainType::ShallowWater,
        Native::DeepWater => TerrainType::DeepWater,
        Native::Snow => TerrainType::Snow,
    }
}

fn find_native(player: &PlayerView, id: u32) -> Option<&VisibleEntityView> {
    [
        &player.own_entities,
        &player.visible_enemies,
        &player.allied_entities,
        &player.discovered_resources,
        &player.visible_objectives,
        &player.neutral_entities,
    ]
    .into_iter()
    .find_map(|items| {
        items
            .binary_search_by_key(&id, |item| item.id)
            .ok()
            .map(|index| &items[index])
    })
}

fn tile_index(x: i32, y: i32, width: i32, height: i32) -> Option<usize> {
    (x >= 0 && y >= 0 && x < width && y < height).then(|| (y * width + x) as usize)
}
