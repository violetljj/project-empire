//! Battle losses mark a location, not a building id. Demolition,
//! interrupted foundations and packing never count as enemy action.
use super::{Boroughs, Kind, Point, Reason, Residents, StateHasher, distance, sites};
use crate::{
    economy::{gathering::has_tag, is_trade_origin},
    engine::{Entity, World},
};
use serde::{Deserialize, Serialize};

const RADIUS2: i64 = 8000 * 8000;
const WORK: u8 = 90;

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub(super) struct Scar {
    at: Point,
    tick: u32,
    losses: u32,
    remaining: u8,
    recovered: Option<u32>,
}

impl Scar {
    pub(super) fn write_hash(&self, owner: i32, h: &mut StateHasher) {
        h.write_string("district_loss");
        for n in [
            owner,
            self.at[0],
            self.at[1],
            self.tick as i32,
            self.losses as i32,
            i32::from(self.remaining),
            self.recovered.unwrap_or_default() as i32,
        ] {
            h.write_int(n);
        }
    }
    fn help(&mut self, tick: u32, work: u8) -> bool {
        if self.remaining == 0 {
            return false;
        }
        self.remaining = self.remaining.saturating_sub(work);
        if self.remaining > 0 {
            return false;
        }
        self.recovered = Some(tick);
        true
    }
}

impl Residents {
    pub(crate) fn record_ruin(w: &mut World, id: u32) {
        let Some(city) = &w.residents else { return };
        let Some(e) = w.entities.get(id).filter(|e| e.is_complete) else {
            return;
        };
        let def = w.get_def_for_entity(e);
        if !has_tag(def, &city.rules.house_tag)
            && city.rules.workplace(def).is_none()
            && !is_trade_origin(def)
            && !sites::recruiting_site(def)
        {
            return;
        }
        let q = w
            .residents
            .as_mut()
            .expect("desktop residents")
            .quarters
            .entry(e.owner_id)
            .or_default();
        q.returns.remove(&id);
        q.sites.remove(&id);
        q.ruin(w.tick, [e.x, e.y]);
    }

    pub(in crate::economy) fn receive_caravan(
        &mut self,
        tick: u32,
        owner: i32,
        home: &Entity,
        amount: i32,
    ) -> i32 {
        let q = self.quarters.entry(owner).or_default();
        q.returns.insert(home.id, tick);
        let paid = if q.active(home.id, Kind::Trade) {
            amount.saturating_add(amount / 4)
        } else {
            amount
        };
        let at = [home.x, home.y];
        if let Some(s) = q
            .scars
            .iter_mut()
            .filter(|s| s.remaining > 0 && distance(s.at, at) <= RADIUS2)
            .min_by_key(|s| (distance(s.at, at), s.tick))
            && s.help(tick, 15)
        {
            let old = s.at;
            q.note(tick, old, Kind::Renew);
        }
        paid
    }
}

impl Boroughs {
    pub(super) fn under_repair(&self, at: Point) -> bool {
        self.scars
            .iter()
            .any(|s| s.remaining > 0 && distance(s.at, at) <= RADIUS2)
    }

    fn ruin(&mut self, tick: u32, at: Point) {
        let mut losses = 1;
        if let Some(i) = self.scars.iter().position(|s| s.at == at) {
            losses = self.scars.remove(i).losses.saturating_add(1);
        }
        self.scars.push(Scar {
            at,
            tick,
            losses,
            remaining: WORK,
            recovered: None,
        });
        self.note(tick, at, Kind::Ruin);
        for site in self
            .sites
            .values_mut()
            .filter(|s| distance(s.at, at) <= RADIUS2)
        {
            site.reason = Reason::War;
            site.active = false;
            site.since = None;
            site.homes.clear();
        }
    }

    pub(super) fn rebuild(&mut self, tick: u32, homes: &[(u32, Point)]) {
        for i in 0..self.scars.len() {
            let s = &mut self.scars[i];
            if s.remaining == 0 {
                continue;
            }
            let n = homes
                .iter()
                .filter(|(_, p)| distance(s.at, *p) <= RADIUS2)
                .take(2)
                .count() as u8;
            if s.help(tick, n) {
                let old = s.at;
                self.note(tick, old, Kind::Renew);
            }
        }
        // Keep the latest twelve recovered sites and every unsettled loss.
        let mut discard = self
            .scars
            .iter()
            .filter(|s| s.remaining == 0)
            .count()
            .saturating_sub(12);
        self.scars.retain(|s| {
            if discard > 0 && s.remaining == 0 {
                discard -= 1;
                false
            } else {
                true
            }
        });
    }
}
