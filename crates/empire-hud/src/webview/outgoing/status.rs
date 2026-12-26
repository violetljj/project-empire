//! Each update describes a full, current HUD relative to one complete
//! keyframe. It never depends on a trail of incremental patches. Old pages
//! don't opt in. Never diff across maps, seats, rewinds or an interrupted post.
use serde_json::value::RawValue;
use std::collections::BTreeMap;

#[derive(Default)]
pub(super) struct Stream {
    pub enabled: bool,
    base: Option<String>,
    updates: u8,
}

impl Stream {
    pub(super) fn reset(&mut self) {
        self.base = None;
        self.updates = 0;
    }

    pub(super) fn post(
        &mut self,
        status: String,
        send: impl FnOnce(&str) -> bool,
    ) -> Option<usize> {
        if !self.enabled {
            return send(&status).then_some(status.len());
        }
        let diff = self
            .base
            .as_deref()
            .filter(|_| self.updates < 96)
            .and_then(|base| patch(base, &status));
        let payload = diff.as_ref().unwrap_or(&status);
        let bytes = payload.len();
        if !send(payload) {
            self.reset();
            return None;
        }
        if diff.is_some() {
            self.updates += 1;
        } else {
            self.base = Some(status);
            self.updates = 0;
        }
        Some(bytes)
    }
}

// Borrow slices of already filtered JSON. Comparing their exact bytes keeps
// null distinct from omission and never round-trips floats through f64.
// Entries are entire top-level values: arrays, maps and action cards replace,
// never merge. This also removes every stale nested permission or price.
fn patch(base: &str, status: &str) -> Option<String> {
    type Parts<'a> = BTreeMap<&'a str, &'a RawValue>;
    let from: Parts = serde_json::from_str(base).ok()?;
    let mut next: Parts = serde_json::from_str(status).ok()?;
    for key in ["type", "playerId", "civId"] {
        if from.get(key)?.get() != next.get(key)?.get() {
            return None;
        }
    }
    let tick = from.get("tick")?.get().parse::<u32>().ok()?;
    if next.get("tick")?.get().parse::<u32>().ok()? < tick
        || next.contains_key("saves")
        || from.contains_key("saves")
    {
        return None;
    }
    let removed: Vec<_> = from
        .keys()
        .filter(|key| !next.contains_key(**key))
        .collect();
    next.retain(|key, value| {
        from.get(key)
            .is_none_or(|before| before.get() != value.get())
    });
    let values = serde_json::to_string(&(tick, next, removed)).ok()?;
    let packet = format!(r#"{{"type":"state_patch","diff":{values}}}"#);
    (packet.len() < status.len() / 2).then_some(packet)
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::{Value, json};

    fn page(tick: u32, player: u32) -> Value {
        json!({
            "type": "state", "tick": tick, "playerId": player, "civId": "test",
            "regions": ["桥头".repeat(120)], "action": {"enabled":true, "cost":100},
            "readout": 0.125, "nullable": null, "gone": ["a,b}c", "d\"e"]
        })
    }

    #[test]
    fn updates_reconstruct_independently_and_remove_absent_fields() {
        let initial = page(4, 0);
        let mut current = page(5, 0);
        current.as_object_mut().unwrap().remove("gone");
        current["action"] = json!({"enabled":false});
        current["readout"] = Value::Null;
        current["plus"] = json!([{"flag":true}]);
        // Skip an arbitrary intermediate update. The reference doesn't move.
        assert!(patch(&initial.to_string(), &page(5, 0).to_string()).is_some());
        let wire = patch(&initial.to_string(), &current.to_string()).unwrap();
        let packet: Value = serde_json::from_str(&wire).unwrap();
        assert_eq!(packet["type"], "state_patch");
        let diff = &packet["diff"];
        assert_eq!(diff[0], 4);
        let mut merged = initial;
        let map = merged.as_object_mut().unwrap();
        for name in diff[2].as_array().unwrap() {
            map.remove(name.as_str().unwrap());
        }
        map.extend(diff[1].as_object().unwrap().clone());
        assert_eq!(merged, current);
    }

    #[test]
    fn failure_rewind_switch_restore_new_page_and_save_list_get_whole_snapshots() {
        let mut stream = Stream::default();
        let full = |s: &str| !s.contains("state_patch");
        let status = |tick, id| page(tick, id).to_string();
        for tick in 1..=2 {
            assert!(stream.post(status(tick, 0), full).is_some());
        }
        stream.enabled = true;
        assert!(stream.post(status(3, 0), full).is_some());
        assert!(stream.post(status(4, 0), |s| !full(s)).is_some());
        assert!(stream.post(status(5, 0), |_| false).is_none());
        assert!(stream.post(status(6, 0), full).is_some());
        assert!(stream.post(status(3, 0), full).is_some());
        assert!(stream.post(status(3, 1), full).is_some());
        stream.reset();
        assert!(stream.post(status(3, 1), full).is_some());
        let mut saves = page(5, 1);
        saves["saves"] = json!([]);
        assert!(stream.post(saves.to_string(), full).is_some());
        assert!(stream.post(status(6, 1), full).is_some());
    }
}
