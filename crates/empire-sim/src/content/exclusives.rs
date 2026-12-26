//! Definition-level exclusions, not runtime unlocks. Rebuild with each
//! overlay; common menu items should not scan every civilization per beat.
use serde_json::Value;
use std::collections::BTreeSet;

#[derive(Clone, Debug, Default)]
pub(crate) struct Exclusives {
    units: BTreeSet<String>,
    buildings: BTreeSet<String>,
    techs: BTreeSet<String>,
}

fn listed<'a>(row: &'a Value, field: &str) -> impl Iterator<Item = &'a str> {
    row[field]
        .as_array()
        .into_iter()
        .flatten()
        .filter_map(Value::as_str)
}

impl Exclusives {
    pub(super) fn new(civs: &[Value]) -> Self {
        let mut index = Self::default();
        for civ in civs {
            for (ids, main, extra) in [
                (&mut index.units, "uniqueUnitId", "extraUniqueUnitIds"),
                (
                    &mut index.buildings,
                    "uniqueBuildingId",
                    "extraUniqueBuildingIds",
                ),
            ] {
                ids.extend(
                    civ[main]
                        .as_str()
                        .into_iter()
                        .chain(listed(civ, extra))
                        .map(str::to_owned),
                );
            }
            index
                .techs
                .extend(listed(civ, "uniqueTechIds").map(str::to_owned));
        }
        index
    }

    pub(crate) fn unit_allowed(&self, civ: &Value, id: &str) -> bool {
        !self.units.contains(id)
            || civ["uniqueUnitId"] == id
            || listed(civ, "extraUniqueUnitIds").any(|unit| unit == id)
    }

    pub(crate) fn building_allowed(&self, civ: &Value, id: &str) -> bool {
        !self.buildings.contains(id)
            || civ["uniqueBuildingId"] == id
            || listed(civ, "extraUniqueBuildingIds").any(|building| building == id)
    }

    pub(crate) fn unique_tech(&self, id: &str) -> bool {
        self.techs.contains(id)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn duplicate_claims_and_cross_category_ids_keep_the_original_menu_rules() {
        let a = json!({"uniqueUnitId":"alpha","extraUniqueUnitIds":["shared"], "uniqueBuildingId":"gate"});
        let b = json!({"uniqueUnitId":"shared","extraUniqueBuildingIds":["hall"], "uniqueTechIds":["trial"]});
        let civs = [a, b, json!({})];
        let index = Exclusives::new(&civs);
        for row in &civs {
            for id in ["alpha", "shared", "gate", "hall", "trial", "common"] {
                let permit = |main: &str, extra: &str| {
                    let claims = |civ: &Value| {
                        civ[main].as_str() == Some(id)
                            || civ[extra].as_array().is_some_and(|ids| {
                                ids.iter().any(|entry| entry.as_str() == Some(id))
                            })
                    };
                    claims(row) || !civs.iter().any(claims)
                };
                assert_eq!(
                    index.unit_allowed(row, id),
                    permit("uniqueUnitId", "extraUniqueUnitIds")
                );
                assert_eq!(
                    index.building_allowed(row, id),
                    permit("uniqueBuildingId", "extraUniqueBuildingIds")
                );
                assert_eq!(index.unique_tech(id), id == "trial");
            }
        }
    }
}
