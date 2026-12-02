//! Ordered tables exported from @empire/data's ContentRegistry. Lookup indexes
//! are independent of table order so RMS and later gameplay can replay TS visits.
use empire_contracts::generated::EntityDef as GameplayEntityDef;
use serde::Deserialize;
use serde_json::Value;
use std::collections::BTreeMap;

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Footprint {
    #[serde(default = "one")]
    pub tiles_x: i32,
    #[serde(default = "one")]
    pub tiles_y: i32,
    pub blocks_movement: bool,
    pub passability_mask: i32,
    #[serde(flatten)]
    pub fields: BTreeMap<String, Value>,
}
fn one() -> i32 {
    1
}
fn hundred() -> i32 {
    100
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ResourceNode {
    pub resource_type: String,
    pub initial_amount: i32,
    #[serde(flatten)]
    pub fields: BTreeMap<String, Value>,
}

#[derive(Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct EntityDef {
    pub id: String,
    pub footprint: Footprint,
    pub resource_node: Option<ResourceNode>,
    #[serde(default = "hundred")]
    pub gather_rate_multiplier_pct: i32,
    #[serde(default)]
    pub is_trade_waystation: bool,
    #[serde(flatten)]
    pub fields: BTreeMap<String, Value>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct MapTemplate {
    pub id: String,
    pub biome: String,
    pub default_size_tiles: i32,
    pub water_coverage_percent: i32,
    pub forest_density_percent: i32,
    pub elevation_bands: i32,
    pub center_resource_cluster: bool,
    #[serde(flatten)]
    pub fields: BTreeMap<String, Value>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
struct RegistryWire {
    pack_ids: Vec<String>,
    entities: Vec<Value>,
    map_templates: Vec<MapTemplate>,
    #[serde(flatten)]
    tables: BTreeMap<String, Vec<Value>>,
}

#[derive(Debug)]
pub struct ContentRegistry {
    data: RegistryWire,
    entities: Vec<EntityDef>,
    entity_indices: BTreeMap<String, usize>,
}
impl ContentRegistry {
    pub fn from_json(json: &[u8]) -> Result<Self, serde_json::Error> {
        let data: RegistryWire = serde_json::from_slice(json)?;
        Self::from_wire(data)
    }

    pub(crate) fn with_entity_overlays(&self, rows: &[Value]) -> Result<Self, serde_json::Error> {
        let mut data = self.data.clone();
        for row in rows {
            let id = row["id"].as_str();
            if let Some(index) = id.and_then(|id| self.entity_indices.get(id)) {
                data.entities[*index] = row.clone();
            } else {
                data.entities.push(row.clone());
            }
        }
        Self::from_wire(data)
    }

    fn from_wire(data: RegistryWire) -> Result<Self, serde_json::Error> {
        let entities: Vec<_> = data
            .entities
            .iter()
            .map(EntityDef::deserialize)
            .collect::<Result<_, _>>()?;
        let entity_indices = entities
            .iter()
            .enumerate()
            .map(|(i, def)| (def.id.clone(), i))
            .collect();
        Ok(Self {
            data,
            entities,
            entity_indices,
        })
    }
    pub fn pack_ids(&self) -> &[String] {
        &self.data.pack_ids
    }
    pub fn entities(&self) -> &[EntityDef] {
        &self.entities
    }
    /// Read gameplay definitions in their original declaration order, including fields RMS does not use.
    pub fn gameplay_entities(&self) -> Result<Vec<GameplayEntityDef>, serde_json::Error> {
        self.data
            .entities
            .iter()
            .map(GameplayEntityDef::deserialize)
            .collect()
    }
    pub fn map_templates(&self) -> &[MapTemplate] {
        &self.data.map_templates
    }
    pub fn table(&self, name: &str) -> Option<&[Value]> {
        self.data.tables.get(name).map(Vec::as_slice)
    }
    pub fn find_entity(&self, id: &str) -> Option<&EntityDef> {
        self.entity_indices.get(id).map(|&i| &self.entities[i])
    }
    pub fn raw_entity(&self, id: &str) -> Option<&Value> {
        self.entity_indices.get(id).map(|&i| &self.data.entities[i])
    }
    pub(crate) fn placed_entity(&self, id: &str) -> &EntityDef {
        self.find_entity(id)
            .expect("the placement references its source definition")
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::mapgen::{MapError, generate_fair_map};
    use empire_contracts::map::MapGeneratorConfig;

    #[test]
    fn compiled_tables_keep_order_and_missing_rms_definitions_report_their_name() {
        let registry = ContentRegistry::from_json(br#"{
            "packIds":["base","extension"],
            "entities":[{"id":"z","footprint":{"tilesX":2,"blocksMovement":true,"passabilityMask":1,"shape":"grid"}},
                        {"id":"a","footprint":{"blocksMovement":false,"passabilityMask":3,"radiusMilli":350}}],
            "mapTemplates":[{"id":"open_plains","biome":"temperate","defaultSizeTiles":80,"waterCoveragePercent":5,
                             "forestDensityPercent":22,"elevationBands":3,"centerResourceCluster":false}],
            "techs":[{"id":"merged-tech"}]
        }"#).unwrap();
        assert_eq!(registry.pack_ids(), ["base", "extension"]);
        assert_eq!(registry.entities()[0].id, "z");
        assert_eq!(
            registry.find_entity("a").unwrap().footprint.fields["radiusMilli"],
            350
        );
        assert_eq!(registry.table("techs").unwrap()[0]["id"], "merged-tech");
        let config = MapGeneratorConfig {
            template_id: "open_plains".into(),
            seed: 0,
            width: 80,
            height: 80,
            player_count: 2,
        };
        let invalid = generate_fair_map(&registry, &config).unwrap_err();
        assert!(matches!(invalid, MapError::Invalid(id) if id.contains("relic")));
    }
}
