//! Map wire types from packages/contracts/src/map.ts.
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TerrainType {
    Grass,
    Meadow,
    Dirt,
    Sand,
    Rock,
    ShallowWater,
    DeepWater,
    Snow,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MapBridgeStyle {
    Stone,
    Wood,
    EastAsia,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MapBridge {
    pub id: String,
    pub style: MapBridgeStyle,
    pub start_tile_x: i32,
    pub start_tile_y: i32,
    pub end_tile_x: i32,
    pub end_tile_y: i32,
    pub width_tiles: i32,
    /// Renderer-only bank crown, in world metres.
    pub deck_height_offset: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MapEntityPlacement {
    pub def_id: String,
    pub owner_id: i32,
    pub tile_x: i32,
    pub tile_y: i32,
    #[serde(default)]
    pub facing_milli_deg: i32,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub footprint_tiles_x: Option<i32>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub footprint_tiles_y: Option<i32>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct PlayerStartSlot {
    pub player_index: i32,
    pub tile_x: i32,
    pub tile_y: i32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub enum TriggerDefEvent {
    OnTick,
    OnEntityDied,
    OnBuildingCompleted,
    OnAgeAdvanced,
    OnRelicDeposited,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct TriggerStep {
    #[serde(rename = "type")]
    pub kind: String,
    pub params: std::collections::BTreeMap<String, serde_json::Value>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct TriggerDef {
    pub id: String,
    pub name: String,
    #[serde(default = "enabled_by_default")]
    pub enabled: bool,
    #[serde(default)]
    pub looping: bool,
    pub event: TriggerDefEvent,
    pub conditions: Vec<TriggerStep>,
    pub actions: Vec<TriggerStep>,
}

fn enabled_by_default() -> bool {
    true
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MapDocument {
    pub format_version: i32,
    pub id: String,
    pub name: String,
    pub template_id: String,
    pub seed: i64,
    pub width: i32,
    pub height: i32,
    pub elevation: Vec<i32>,
    pub terrain: Vec<TerrainType>,
    pub player_starts: Vec<PlayerStartSlot>,
    pub placements: Vec<MapEntityPlacement>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub bridges: Option<Vec<MapBridge>>,
    #[serde(default)]
    pub triggers: Vec<TriggerDef>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MapGeneratorConfig {
    pub template_id: String,
    pub seed: i64,
    #[serde(default = "default_size")]
    pub width: i32,
    #[serde(default = "default_size")]
    pub height: i32,
    #[serde(default = "default_players")]
    pub player_count: i32,
}
fn default_size() -> i32 {
    80
}
fn default_players() -> i32 {
    2
}
