//! Ordered tables exported from @empire/data's ContentRegistry. Lookup indexes
//! are independent of table order so RMS and later gameplay can replay TS visits.
use empire_contracts::generated::EntityDef as GameplayEntityDef;
use serde::Deserialize;
use serde_json::Value;
use std::collections::BTreeMap;

mod desktop;
#[path = "mechanics/desktop_ids.rs"]
mod desktop_ids;
mod exclusives;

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

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ResourceNode {
    pub resource_type: String,
    pub initial_amount: i32,
    #[serde(flatten)]
    pub fields: BTreeMap<String, Value>,
}

#[derive(Clone, Debug, Deserialize)]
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

#[derive(Clone, Debug)]
pub struct ContentRegistry {
    data: RegistryWire,
    entities: Vec<EntityDef>,
    entity_indices: BTreeMap<String, usize>,
    row_ids: BTreeMap<String, BTreeMap<String, usize>>,
    tech_hooks: BTreeMap<String, Vec<(usize, usize)>>,
    pub(crate) exclusives: exclusives::Exclusives,
    pub(crate) desktop: crate::mechanics::DesktopCache,
    pub(crate) desktop_source: Option<std::sync::Arc<Value>>,
    desktop_ids: desktop_ids::ReadAliases,
}
impl ContentRegistry {
    pub fn from_json(json: &[u8]) -> Result<Self, serde_json::Error> {
        let data: RegistryWire = serde_json::from_slice(json)?;
        Self::from_wire(data, Default::default())
    }

    /// Layer desktop pack definitions onto the frozen registry without changing its table order.
    /// Keep the original registry untouched for browser rules and older replay formats.
    pub(crate) fn with_desktop_overlays(&self, pack: &Value) -> Result<Self, serde_json::Error> {
        fn overlay(rows: &mut Vec<Value>, overrides: &[Value]) {
            for row in overrides {
                if let Some(prev) = rows.iter_mut().find(|prev| prev["id"] == row["id"]) {
                    *prev = row.clone();
                } else {
                    rows.push(row.clone());
                }
            }
        }
        let mut data = self.data.clone();
        if let Some(entities) = pack["entities"].as_array() {
            overlay(&mut data.entities, entities);
        }
        for key in ["techs", "civilizations"] {
            if let Some(rows) = pack[key].as_array() {
                overlay(data.tables.entry(key.to_owned()).or_default(), rows);
            }
        }
        let mut aliases = self.desktop_ids.clone();
        aliases.apply(&mut data, pack)?;
        let mut layered = Self::from_wire(data, aliases)?;
        layered.desktop_source.clone_from(&self.desktop_source);
        Ok(layered)
    }

    pub(crate) fn retain_saved_ids<'a>(&mut self, ids: impl Iterator<Item = &'a str>) {
        // Saves can request retired aliases absent from the regular overlay.
        self.desktop.take();
        self.desktop_ids.request(ids);
    }

    fn from_wire(
        data: RegistryWire,
        desktop_ids: desktop_ids::ReadAliases,
    ) -> Result<Self, serde_json::Error> {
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
        let mut row_ids = BTreeMap::new();
        let mut tech_hooks = BTreeMap::<String, Vec<_>>::new();
        for (table, rows) in &data.tables {
            let mut ids = BTreeMap::new();
            for (i, row) in rows.iter().enumerate() {
                if let Some(id) = row["id"].as_str() {
                    // Match the original first-hit lookup for duplicate overlay IDs.
                    ids.entry(id.to_owned()).or_insert(i);
                }
                if table == "techs"
                    && let Some(hooks) = row["hooks"].as_array()
                {
                    for (j, hook) in hooks.iter().enumerate() {
                        if let Some(event) = hook["event"].as_str() {
                            tech_hooks.entry(event.to_owned()).or_default().push((i, j));
                        }
                    }
                }
            }
            row_ids.insert(table.clone(), ids);
        }
        Ok(Self {
            desktop: Default::default(),
            desktop_source: None,
            exclusives: exclusives::Exclusives::new(
                data.tables.get("civilizations").map_or(&[], Vec::as_slice),
            ),
            row_ids,
            tech_hooks,
            data,
            entities,
            entity_indices,
            desktop_ids,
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
    pub(crate) fn row(&self, table: &str, id: &str) -> Option<&Value> {
        let &i = self.row_ids.get(table)?.get(id)?;
        Some(&self.data.tables[table][i])
    }

    /// Hook execution follows declaration order, never lookup-key order.
    pub(crate) fn tech_hooks(&self, event: &str) -> impl Iterator<Item = (&str, &Value)> {
        let techs = self.table("techs").unwrap_or_default();
        self.tech_hooks
            .get(event)
            .into_iter()
            .flatten()
            .filter_map(move |&(i, j)| {
                let tech = &techs[i];
                Some((tech["id"].as_str()?, &tech["hooks"][j]))
            })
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
    fn a_saved_archived_building_keeps_its_original_footprint_and_checksum() {
        use crate::engine::{Engine, MatchConfig};
        use empire_contracts::generated::RulesetId;
        use std::sync::Arc;

        let registry = Arc::new(
            ContentRegistry::from_json(include_bytes!(
                "../../empire-client/src/host/registry.generated.json"
            ))
            .unwrap(),
        );
        let fixture: Value =
            serde_json::from_str(include_str!("economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        // Warm the normal overlay first. Loading a legacy save must not borrow that
        // overlay, nor change the one used for subsequent games in this batch.
        let regular = Engine::new(Arc::clone(&registry), config.clone()).unwrap();
        let second = Engine::new(Arc::clone(&registry), config.clone()).unwrap();
        assert!(Arc::ptr_eq(
            &regular.world().registry,
            &second.world().registry
        ));
        assert_eq!(regular.state_hash(), second.state_hash());
        let mut workshop = config.map.placements[0].clone();
        workshop.def_id = "steam_foundry".into();
        workshop.tile_x = 12;
        workshop.tile_y = 8;
        config.map.placements.push(workshop);
        let mut archived = Arc::clone(&registry);
        Arc::make_mut(&mut archived)
            .retain_saved_ids(["steam_foundry", "steam_rail_haulage"].into_iter());
        let mut before = Engine::new(archived, config).unwrap();
        before
            .world_mut()
            .players
            .get_mut(&0)
            .unwrap()
            .researched_tech_ids
            .insert("steam_rail_haulage".into());
        before.world_mut().rebuild_resolved_defs(0).unwrap();
        let image = before.capture_save().unwrap();
        let after = Engine::from_save(registry, image).unwrap();
        assert_eq!(before.state_hash(), after.state_hash());
        let world = after.world();
        let old = world
            .entities
            .iter()
            .find(|e| e.def_id == "steam_foundry")
            .unwrap();
        let def = world.get_def_for_entity(old);
        assert_eq!(def.footprint.tiles_x, Some(3));
        assert!(def.cost.is_none() && def.production.is_none());
        assert!(
            world.table_row("techs", "steam_rail_haulage").unwrap()["researchedAtIds"]
                .as_array()
                .unwrap()
                .is_empty()
        );
        assert!(world.registry.find_entity("iron_rail_depot").is_none());
    }

    #[test]
    fn raw_indexes_keep_first_hit_and_hook_declaration_order() {
        let reg = ContentRegistry::from_json(
            br#"{
            "packIds":[],"entities":[],"mapTemplates":[],
            "techs":[{"id":"z","hooks":[{"event":"a","v":1},{"event":"b"},{"event":"a","v":2}]},
                     {"id":"a","hooks":[{"event":"a","v":3}]},{"id":"z"}]
        }"#,
        )
        .unwrap();
        assert!(reg.row("techs", "z").unwrap()["hooks"].is_array());
        let hooks: Vec<_> = reg
            .tech_hooks("a")
            .map(|(id, h)| (id, h["v"].as_i64().unwrap()))
            .collect();
        assert_eq!(hooks, [("z", 1), ("z", 2), ("a", 3)]);
    }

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
