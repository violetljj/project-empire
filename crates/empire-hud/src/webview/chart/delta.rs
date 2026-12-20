//! The flat mark arrays are sorted by entity id on the host. A new sighting
//! near the front shifts every following index but often changes one record.
//! Keep an identical prefix and suffix verbatim, including paint order.
use serde_json::{Value, json};

#[derive(Default)]
pub(super) struct Layer {
    pub(super) values: Vec<i32>,
}

impl Layer {
    pub(super) fn refresh(
        &mut self,
        scratch: &mut Vec<i32>,
        next: impl Iterator<Item = i32>,
        chart: &mut Value,
        name: &str,
    ) {
        scratch.clear();
        scratch.extend(next);
        let before = &self.values;
        if before.as_slice() == scratch.as_slice() {
            return;
        }
        let prefix = before.iter().zip(&*scratch).take_while(|(a, b)| a == b).count();
        let suffix = before[prefix..]
            .iter()
            .rev()
            .zip(scratch[prefix..].iter().rev())
            .take_while(|(a, b)| a == b)
            .count();
        if prefix + suffix > 16 {
            // Offsets count scalars, not records. Never split across messages.
            chart["splice"][name] = json!([
                prefix,
                before.len() - prefix - suffix,
                &scratch[prefix..scratch.len() - suffix]
            ]);
        } else {
            chart[name] = json!(&*scratch);
        }
        std::mem::swap(&mut self.values, scratch);
    }
}

fn digits(values: &[u8]) -> String {
    values.iter().map(|&s| char::from(b'0' + s.min(2))).collect()
}

/// Post contiguous changes, bridging short unchanged gaps when that costs
/// less than another offset. Dense changes and initial attachment use a keyframe.
pub(super) fn fog(before: &mut Vec<u8>, next: &[u8], chart: &mut Value) -> bool {
    if before.as_slice() == next {
        return false;
    }
    if before.len() == next.len()
        && let Some(runs) = fog_runs(before, next)
    {
        chart["fogRuns"] = Value::Array(runs);
    } else {
        chart["fog"] = digits(next).into();
    }
    before.clear();
    before.extend_from_slice(next);
    true
}

fn fog_runs(before: &[u8], next: &[u8]) -> Option<Vec<Value>> {
    let mut runs = Vec::new();
    let mut budget = next.len().saturating_sub(4); // longer field name
    let mut i = 0;
    while i < next.len() {
        if before[i] == next[i] {
            i += 1;
            continue;
        }
        let start = i;
        let mut end = i + 1;
        i += 1;
        while i < next.len() && i - end < 6 {
            if before[i] != next[i] {
                end = i + 1;
            }
            i += 1;
        }
        // Conservative bound, including [offset,"..."] and a comma.
        budget = budget.checked_sub(16 + end - start)?;
        runs.push(json!([start, digits(&next[start..end])]));
    }
    Some(runs)
}
