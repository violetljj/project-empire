//! Neighbourhoods compete for occupied homes. Clocks run on simulation
//! seconds, not topology changes or UI frames.
mod recovery;
mod sites;
#[cfg(test)]
mod tests;
use super::Residents;
use crate::math::StateHasher;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, VecDeque};

type Point = [i32; 2];
fn distance(a: Point, b: Point) -> i64 {
    let dx = i64::from(a[0]) - i64::from(b[0]);
    let dy = i64::from(a[1]) - i64::from(b[1]);
    dx * dx + dy * dy
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
enum Kind {
    Craft,
    Trade,
    Muster,
    Ruin,
    Renew,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
enum Reason {
    Idle,
    Homes,
    Forming,
    War,
    Active,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct Site {
    id: u32,
    at: Point,
    kind: Kind,
    homes: Vec<u32>,
    ready: u8,
    active: bool,
    reason: Reason,
    since: Option<u32>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct Entry {
    at: Point,
    tick: u32,
    kind: Kind,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize)]
pub struct QuarterView {
    sites: Vec<Site>,
    scars: Vec<recovery::Scar>,
    history: VecDeque<Entry>,
}

#[derive(Clone, Default, Serialize, Deserialize)]
pub(super) struct Boroughs {
    sites: BTreeMap<u32, Site>,
    returns: BTreeMap<u32, u32>,
    scars: Vec<recovery::Scar>,
    history: VecDeque<Entry>,
}
impl Residents {
    pub(super) fn quarter_view(&self, owner: i32) -> QuarterView {
        self.quarters
            .get(&owner)
            .map_or_else(QuarterView::default, |q| QuarterView {
                sites: q.sites.values().cloned().collect(),
                scars: q.scars.clone(),
                history: q.history.clone(),
            })
    }
}
impl Boroughs {
    fn note(&mut self, tick: u32, at: Point, kind: Kind) {
        if self.history.len() >= 24 {
            self.history.pop_front();
        }
        self.history.push_back(Entry { tick, at, kind });
    }
    fn active(&self, id: u32, kind: Kind) -> bool {
        self.sites
            .get(&id)
            .is_some_and(|s| s.kind == kind && s.active)
    }
    pub(super) fn craft(&self, id: u32) -> bool {
        self.active(id, Kind::Craft)
    }

    pub(super) fn write_hash(&self, owner: i32, h: &mut StateHasher) {
        // Idle candidates, support links and dates in the chronicle are
        // presentation only. Only live investment affects later ticks.
        for s in self.sites.values().filter(|s| s.ready > 0) {
            h.write_string("quarter");
            for v in [
                owner,
                s.id as i32,
                s.kind as i32,
                s.at[0],
                s.at[1],
                i32::from(s.ready),
                i32::from(s.active),
            ] {
                h.write_int(v);
            }
        }
        for (&id, &tick) in &self.returns {
            h.write_string("market_return");
            h.write_int(owner);
            h.write_int(id as i32);
            h.write_int(tick as i32);
        }
        for scar in &self.scars {
            scar.write_hash(owner, h);
        }
    }
}
