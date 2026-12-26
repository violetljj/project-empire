//! Restrict incremental reuse to rules selected by the two seated civ IDs.
//! Unknown fields, shared unit/tech definitions and exclusivity are global.
use empire_sim::content::ContentRegistry;
use serde::Serialize;
use serde_json::Value;
use std::{
    collections::{BTreeMap, BTreeSet},
    fs,
    path::Path,
};

pub(crate) fn read(path: &Path) -> Result<Value, String> {
    if path.is_dir() {
        // Reproduce a diff even when the original trial file was edited.
        // Only import the captured data, never load code from the report.
        let batch = crate::checkpoint::Checkpoint::completed(path)?;
        return batch
            .saved_settings()
            .and_then(|s| s.trial_pack.clone())
            .ok_or_else(|| format!("{}: no trial pack in this batch", path.display()));
    }
    let bytes = fs::read(path).map_err(|e| format!("{}: {e}", path.display()))?;
    serde_json::from_slice(&bytes).map_err(|e| format!("{}: {e}", path.display()))
}

#[derive(Debug, Serialize, PartialEq, Eq)]
#[serde(rename_all = "camelCase")]
pub(crate) enum Invalidation {
    All,
    Seats(BTreeSet<String>),
}

impl Invalidation {
    pub(crate) fn between(
        old: Option<Value>,
        new: &Value,
        roster: &[String],
    ) -> Result<Self, String> {
        let mut before = match old {
            Some(pack) => pack,
            None => ContentRegistry::bundled_desktop_pack().map_err(|e| e.to_string())?,
        };
        let mut after = new.clone();
        let left = separate_seats(&mut before, roster);
        let right = separate_seats(&mut after, roster);
        if before != after {
            return Ok(Self::All);
        }
        Ok(Self::Seats(
            roster
                .iter()
                .filter(|id| left.get(*id) != right.get(*id))
                .cloned()
                .collect(),
        ))
    }
}

// Preserve the source row: a second action must not mask a change to
// the first (active) mechanics definition, even if both name the same seat.
type Seats = BTreeMap<String, Vec<(usize, &'static str, Value)>>;

fn separate_seats(pack: &mut Value, roster: &[String]) -> Seats {
    let mut seats = Seats::new();
    for (index, civ) in pack["civilizations"]
        .as_array_mut()
        .into_iter()
        .flatten()
        .enumerate()
    {
        let Some(id) = civ["id"]
            .as_str()
            .map(str::to_owned)
            .filter(|id| roster.contains(id))
        else {
            continue;
        };
        // Other civilizations consult unique IDs, replacements and tech
        // availability. Never elide the whole civilization definition.
        if let Some(row) = civ.as_object_mut() {
            for field in ["startingResources", "startingUnits", "modifiers"] {
                if let Some(value) = row.remove(field) {
                    seats
                        .entry(id.clone())
                        .or_default()
                        .push((index, field, value));
                }
            }
        }
    }
    let actions = pack["triggers"]
        .as_array_mut()
        .into_iter()
        .flatten()
        .flat_map(|trigger| trigger["actions"].as_array_mut().into_iter().flatten());
    for (index, action) in actions.enumerate() {
        let fields: &[&str] = match action["type"].as_str() {
            // SeatRules are bound only to configured players. Keep
            // exclusiveEntities: the global exclusion index uses every row.
            Some("civilization_mechanics") => &["mechanics", "disabledEntities", "livestockCosts"],
            _ => continue,
        };
        let Some(rules) = action["params"]["civilizations"].as_object_mut() else {
            continue;
        };
        for id in roster {
            if let Some(row) = rules.get_mut(id).and_then(Value::as_object_mut) {
                for &field in fields {
                    if let Some(value) = row.remove(field) {
                        seats
                            .entry(id.clone())
                            .or_default()
                            .push((index, field, value));
                    }
                }
            }
        }
    }
    seats
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn repeated_mechanics_actions_do_not_hide_the_effective_rule() {
        let action = json!({"type":"civilization_mechanics",
            "params":{"civilizations":{"a":{"livestockCosts":{"rider":1}}}}});
        let old = json!({"triggers":[{"actions":[action,action]}]});
        let mut next = old.clone();
        next["triggers"][0]["actions"][0]["params"]["civilizations"]["a"]["livestockCosts"]["rider"] =
            json!(4);
        assert_eq!(
            Invalidation::between(Some(old), &next, &["a".into(), "b".into()]).unwrap(),
            Invalidation::Seats(["a".into()].into())
        );
    }

    #[test]
    fn unknowns_and_exclusivity_invalidate_everyone() {
        let base = json!({"civilizations":[{"id":"a","modifiers":[]}],
            "triggers":[{"actions":[{"type":"civilization_mechanics",
                "params":{"civilizations":{"a":{"exclusiveEntities":["bow"]},"b":{"mechanics":{}}}}}]}]});
        let roster = ["a".to_owned(), "b".to_owned(), "c".to_owned()];
        let change =
            |next: &Value| Invalidation::between(Some(base.clone()), next, &roster).unwrap();
        let mut trial = base.clone();
        assert_eq!(change(&trial), Invalidation::Seats(BTreeSet::new()));
        trial["civilizations"][0]["modifiers"] = json!([1]);
        trial["triggers"][0]["actions"][0]["params"]["civilizations"]["b"]["mechanics"] =
            json!({"x":3});
        assert_eq!(
            change(&trial),
            Invalidation::Seats(["a".into(), "b".into()].into())
        );
        trial["triggers"][0]["actions"][0]["params"]["civilizations"]["a"]["exclusiveEntities"] =
            json!([]);
        assert_eq!(change(&trial), Invalidation::All);
        for field in ["entities", "techs", "future"] {
            let mut next = base.clone();
            next[field] = json!([]);
            assert_eq!(change(&next), Invalidation::All);
        }
    }
}
