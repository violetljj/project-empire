use std::collections::BTreeMap;

use super::{EngineError, EntityStore, SpanDefs, World};

/// Older saves contain sorted definition slots from before new desktop entities were added.
/// Translate from each actor's stable definition id, preserving whether a transferred
/// wall was using a custom-span slot or its owner's ordinary definition.
pub(super) fn rebind(
    world: &World,
    entities: &mut EntityStore,
    spans: &mut BTreeMap<i32, SpanDefs>,
) -> Result<(), EngineError> {
    let stale = entities.history().any(|e| {
        world.definition_ids.get(&e.def_id) != Some(&e.base_definition_index)
            || (e.footprint_tiles_x.is_none()
                && world.seat_definition_index(e.owner_id, e.base_definition_index)
                    != e.definition_index)
    });
    if !stale {
        return Ok(());
    }

    let mut bases = BTreeMap::new();
    for e in entities.history() {
        let base = world
            .definition_ids
            .get(&e.def_id)
            .ok_or_else(|| EngineError(format!("存档中的实体定义不存在：{}", e.def_id)))?;
        if bases
            .insert(e.base_definition_index, *base)
            .is_some_and(|old| old != *base)
        {
            return Err(EngineError("存档中的实体定义索引冲突".into()));
        }
    }
    let mut slots = BTreeMap::new();
    let mut next = world.indexed_definitions.len() as u32;
    for by_base in spans.values_mut() {
        for (old_base, mut sizes) in std::mem::take(by_base) {
            // Without any actor of this kind (including dead ones), this entry is only
            // an unused cache. Building that span again recreates it from content.
            let Some(&base) = bases.get(&old_base) else {
                continue;
            };
            for slot in sizes.values_mut() {
                slots.insert(*slot, next);
                *slot = next;
                next += 1;
            }
            by_base.insert(base, sizes);
        }
    }
    let ids: Vec<_> = entities.history().map(|e| e.id).collect();
    for id in ids {
        let e = entities.get_mut(id).expect("recorded entity");
        e.base_definition_index = bases[&e.base_definition_index];
        e.definition_index = slots
            .get(&e.definition_index)
            .copied()
            .unwrap_or_else(|| world.seat_definition_index(e.owner_id, e.base_definition_index));
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
    };

    #[test]
    fn an_additional_definition_does_not_invalidate_an_existing_save() {
        let fixture: serde_json::Value =
            serde_json::from_str(include_str!("../../economy/fixtures/settlement.json")).unwrap();
        let config: MatchConfig = serde_json::from_value(fixture["config"].clone()).unwrap();
        let mut rows = fixture["registry"].clone();
        let read = |value: &serde_json::Value| {
            Arc::new(ContentRegistry::from_json(&serde_json::to_vec(value).unwrap()).unwrap())
        };
        let mut before = Engine::new(read(&rows), config).unwrap();
        let saved = before.capture_save().unwrap();
        let defs = rows["entities"].as_array_mut().unwrap();
        let mut addition = defs[0].clone();
        addition["id"] = "added_before_existing_definitions".into();
        defs.push(addition);
        let mut after = Engine::from_save(read(&rows), saved).unwrap();
        before.step(&[]);
        after.step(&[]);
        assert_eq!(before.state_hash(), after.state_hash());
        for e in after.world().entities.history() {
            assert_eq!(e.def_id, after.world().get_def_for_entity(e).id);
        }
    }
}
