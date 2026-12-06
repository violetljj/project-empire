//! Desktop catalogues publish only current IDs. A saved world can still need the literal ID
//! and footprint of a retired definition: replacing them changes both navigation and its checksum.
use super::RegistryWire;
use serde::{Deserialize, de::Error};
use serde_json::Value;
use std::collections::{BTreeMap, BTreeSet};

#[derive(Default, Deserialize)]
struct DefinitionAliases {
    entities: BTreeMap<String, String>,
    techs: BTreeMap<String, String>,
}

#[derive(Clone, Debug, Default)]
pub(super) struct ReadAliases {
    entities: BTreeMap<String, Value>,
    techs: BTreeMap<String, Value>,
    requested: BTreeSet<String>,
}

impl ReadAliases {
    pub(super) fn request<'a>(&mut self, ids: impl Iterator<Item = &'a str>) {
        self.requested = ids.map(str::to_owned).collect();
    }

    pub(super) fn apply(
        &mut self,
        data: &mut RegistryWire,
        pack: &Value,
    ) -> serde_json::Result<()> {
        let Some(aliases) = pack["triggers"]
            .as_array()
            .into_iter()
            .flatten()
            .flat_map(|t| t["actions"].as_array().into_iter().flatten())
            .find(|a| a["type"] == "civilization_mechanics")
            .and_then(|a| a["params"].get("definitionAliases"))
        else {
            return Ok(());
        };
        let aliases = DefinitionAliases::deserialize(aliases)?;
        let requested = std::mem::take(&mut self.requested);
        retire(
            &mut data.entities,
            &mut self.entities,
            &aliases.entities,
            &requested,
            true,
        )?;
        retire(
            data.tables.entry("techs".into()).or_default(),
            &mut self.techs,
            &aliases.techs,
            &requested,
            false,
        )
    }
}

fn retire(
    rows: &mut Vec<Value>,
    archive: &mut BTreeMap<String, Value>,
    aliases: &BTreeMap<String, String>,
    requested: &BTreeSet<String>,
    entity: bool,
) -> serde_json::Result<()> {
    for (old_id, new_id) in aliases {
        let current = rows.iter().find(|r| r["id"] == *new_id).ok_or_else(|| {
            serde_json::Error::custom(format!("missing desktop replacement {new_id} for {old_id}"))
        })?;
        let display = current["displayName"].clone();
        let name = current["name"].clone();
        let visual = current["visualAssetKey"].clone();
        let description = current["description"].clone();
        // A caller may supply a pre-layered registry; keep its original, unmodified source row.
        if let Some(index) = rows.iter().position(|r| r["id"] == *old_id) {
            archive
                .entry(old_id.clone())
                .or_insert_with(|| rows[index].clone());
            rows.remove(index);
        }
        if !requested.contains(old_id) {
            continue;
        }
        let mut row = archive.get(old_id).cloned().ok_or_else(|| {
            serde_json::Error::custom(format!(
                "saved definition {old_id} is absent from the frozen content pack"
            ))
        })?;
        row["displayName"] = display;
        if entity {
            let object = row.as_object_mut().expect("content entity is an object");
            object.remove("cost");
            object.remove("production");
            row["name"] = name;
            row["visualAssetKey"] = visual;
        } else {
            row["description"] = description;
            row["researchedAtIds"] = Value::Array(Vec::new());
        }
        rows.push(row);
    }
    Ok(())
}
