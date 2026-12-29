//! The host has already censored the mailbox to the viewing seat. Recheck
//! *current* fog every frame: a contact cannot outlive sight of its tile.
mod breakwater;
mod dust;
mod gunwale;
mod melee;
mod powder;
mod steel;
pub(super) use powder::Report;
use super::{Frame, facing_dir, on_ground};
use crate::battlefield::{deck_height, water_surface};
use bevy::prelude::*;
use dust::Dust;
pub(super) use steel::Filings;
use empire_contracts::generated::{SIM_TPS, SimEvent, SimEventTacticalCalloutKind as Call};
use empire_host::{
    runner::{EntityView, WorldView},
    runtime::TickEvents,
};

const BUDGET: usize = 20;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
enum Weight {
    Footing,
    Blow,
    Counter,
    Fall,
    Charge,
    Brace,
    Stop,
}

impl Weight {
    fn life(self) -> f32 {
        match self {
            Self::Footing => 0.48,
            Self::Blow | Self::Counter => 0.64,
            Self::Fall => 0.94,
            Self::Charge | Self::Brace => 0.72,
            Self::Stop => 0.93,
        }
    }

    fn strength(self) -> f32 {
        match self {
            Self::Footing => 0.43,
            Self::Blow => 0.74,
            Self::Fall => 0.97,
            Self::Counter => 0.68,
            Self::Charge | Self::Brace => 0.82,
            Self::Stop => 1.,
        }
    }
}

fn injury(old: &EntityView, now: &EntityView) -> Option<Weight> {
    // Model and allegiance are part of the observation. Regiment membership
    // alone can disappear on the killing blow, when the company disbands.
    if old.id != now.id
        || old.owner_id != now.owner_id
        || old.model_index != now.model_index
        || old.death_tick.is_some()
        || old.hp_permille <= now.hp_permille
        || (old.regiment_id != now.regiment_id && now.death_tick.is_none())
    {
        return None;
    }
    Some(if now.hp_permille == 0 {
        Weight::Fall
    } else if crate::feedback::impact::steel(old.hp_permille, now.hp_permille) {
        Weight::Blow
    } else {
        Weight::Footing
    })
}

fn contact(event: &SimEvent) -> Option<(Weight, Vec2)> {
    let (weight, x, y) = match event {
        SimEvent::ChargeBlocked { at, .. } => (Weight::Stop, at.x, at.y),
        SimEvent::TacticalCallout { kind, x, y, .. } => {
            let w = match kind {
                Call::Charge => Weight::Charge,
                Call::Brace => Weight::Brace,
                Call::Counter | Call::ShieldCover => Weight::Counter,
                _ => return None,
            };
            (w, *x, *y)
        }
        _ => return None,
    };
    Some((weight, Vec2::new(x as f32, y as f32) / 1000.))
}

struct Hit {
    at: Vec3,
    born: f32,
    weight: Weight,
    drive: Option<Vec2>,
    wet: bool,
}

#[derive(Default)]
pub(super) struct Impacts {
    hits: Vec<Hit>,
    dust: Vec<Dust>,
    powder: Vec<Report>,
    pub(super) filings: Filings,
    contacts: melee::Contacts,
    brakes: breakwater::Brakes,
    wakes: gunwale::Wakes,
    breakers: steel::Breakers,
}

impl Impacts {
    pub(super) fn clear(&mut self) {
        self.hits.clear();
        self.contacts.clear();
        self.dust.clear();
        self.powder.clear();
        self.brakes.clear();
        self.wakes.clear();
        self.breakers.clear();
    }

    /// One contact may produce a block, a brace callout *and* visible HP loss.
    /// Keep the strongest beat in that patch instead of tripling the effect.
    fn insert(&mut self, hit: Hit) {
        if let Some(prior) = self
            .hits
            .iter_mut()
            .find(|h| (h.born - hit.born).abs() < 0.19 && h.at.xz().distance_squared(hit.at.xz()) < 0.70)
        {
            if prior.weight < hit.weight {
                *prior = hit;
            }
            return;
        }
        if self.hits.len() < BUDGET {
            self.hits.push(hit);
        } else if let Some(weak) = self.hits.iter_mut().min_by_key(|h| h.weight)
            && weak.weight < hit.weight
        {
            *weak = hit;
        }
    }

    pub(super) fn push(&self, id: u32) -> Option<Vec2> {
        self.contacts.push(id)
    }

    /// True for an in-view contact, including a merged or budgeted hit.
    fn record(&mut self, frame: &Frame, born: f32, p: Vec2, weight: Weight, drive: Option<Vec2>) -> bool {
        if !(-0.25..weight.life()).contains(&(frame.now - born)) || !frame.visible(p) {
            return false;
        }
        let mut at = on_ground(frame.field, p);
        if !frame.in_shot(at, 1.6) {
            return false;
        }
        let map = &frame.field.document;
        let water = water_surface(map, p.x, p.y).filter(|_| deck_height(map, p.x, p.y).is_none());
        if let Some(y) = water {
            at.y = y + 0.04;
        }
        self.insert(Hit { at, born, weight, drive, wet: water.is_some() });
        true
    }

    fn expire(&mut self, now: f32, seen: impl Fn(Vec3) -> bool) {
        self.hits.retain(|h| now - h.born < h.weight.life() && seen(h.at));
    }

    pub(super) fn advance<'a>(
        &mut self, frame: &Frame, reports: &[TickEvents], previous: Option<&WorldView>,
        ship: impl Fn(&EntityView) -> Option<(&'a crate::vat::Hull, Transform)>,
    ) {
        self.dust.clear();
        self.contacts.clear();
        self.expire(frame.now, |p| frame.visible(p.xz()) && frame.in_shot(p, 1.6));
        for batch in reports {
            let born = batch.tick as f32 / SIM_TPS as f32;
            for event in &batch.events {
                let Some((weight, p)) = contact(event) else {
                    continue;
                };
                // Use the riders' observed facing only for the true intercept.
                // Other reports carry no attacker direction; spray symmetrically.
                let drive = match event {
                    SimEvent::ChargeBlocked { regiment_id, .. } => {
                        let Some(group) = frame
                            .view
                            .player_view
                            .as_deref()
                            .and_then(|v| v.regiments.iter().find(|r| r.id == *regiment_id))
                        else {
                            continue;
                        };
                        Some(facing_dir(group.facing))
                    }
                    _ => None,
                };
                if self.record(frame, born, p, weight, drive) && weight == Weight::Stop {
                    trace!(target: "empire_client::render::spacing", tick = batch.tick, "visible interception");
                    if let (SimEvent::ChargeBlocked { regiment_id, .. }, Some(direction)) = (event, drive) {
                        self.brakes.check(frame, *regiment_id, p, direction, born);
                    }
                }
            }
        }
        // Only a loss between consecutive observed samples releases steel.
        // This includes the first frame of a visible death, not a despawn.
        if let Some(prev) = previous
            && (1..=4).contains(&frame.view.tick.saturating_sub(prev.tick))
        {
            self.contacts.observe(frame, prev);
            let mut ends = gunwale::arrivals(prev, frame);
            for unit in &frame.view.entities {
                if unit.hp_permille >= 1000 || unit.build_permille.is_some() {
                    continue;
                }
                let Ok(i) = prev.entities.binary_search_by_key(&unit.id, |e| e.id) else {
                    continue;
                };
                let Some(weight) = injury(&prev.entities[i], unit) else {
                    continue;
                };
                if unit.regiment_id.is_none()
                    && frame
                        .view
                        .model_ids
                        .get(unit.model_index as usize)
                        .and_then(|name| crate::placeholder::definition(name.as_str()))
                        .is_some_and(|def| def.building)
                {
                    continue;
                }
                let p = Vec2::new(unit.x as f32, unit.y as f32) / 1000.;
                if !frame.reduced && (ends.is_some() || weight == Weight::Fall)
                    && let Some((hull, deck)) = ship(unit)
                {
                    if let Some(ref mut shots) = ends
                        && let Some(shot) = shots.take(unit, true)
                        && let Some(at) = hull.strike(deck, shot.travel)
                    {
                        self.wakes.strike(frame, at, shot);
                        // The flame or timber already marks the contact.
                        if weight != Weight::Fall { continue; }
                    }
                    if weight == Weight::Fall && self.breakers.founder(frame, hull, deck) {
                        continue;
                    }
                }
                let push = self.push(unit.id);
                let edge = push.map_or(p, |d| p - d * (unit.radius_milli as f32 * 0.00068));
                self.record(frame, frame.now, edge, weight, push);
            }
        }
        self.brakes.draw(frame, &mut self.dust, &mut self.filings);
        self.wakes.draw(frame, &mut self.dust, &mut self.filings);
        self.breakers.draw(frame, &mut self.dust, &mut self.filings);
        self.smoke(frame);
        for hit in &self.hits {
            let age = frame.now - hit.born;
            if age >= 0. {
                let emphasis = hit.emphasis(&self.hits);
                // In normal mode a graze is already drawn by feedback::impact.
                if hit.weight != Weight::Footing || frame.reduced {
                    self.filings.cut(frame, hit, age, emphasis);
                }
                hit.scatter(frame, age, emphasis, &mut self.dust);
            }
        }
    }
}

// Keep the dusty wake in the lit hoof batch and the hot, sharp edge in
// one unlit draw for the whole army. The order of the two draws is immaterial.
pub(super) fn submit(
    mut cues: ResMut<super::Cues>,
    mut batch: Local<steel::Batch>,
    mut commands: Commands,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
) {
    batch.upload(&mut cues.impacts.filings, &mut commands, &mut meshes, &mut materials);
}

impl Hit {
    /// The same wound is a focal point in a duel, a short glint in a volley.
    /// Keep a local pocket of air around each impact so a falling first rank
    /// doesn't become a solid curtain of orange. At most BUDGET² comparisons.
    fn emphasis(&self, nearby: &[Hit]) -> f32 {
        if self.weight >= Weight::Charge {
            return 1.;
        }
        let neighbors: f32 = nearby
            .iter()
            .filter(|h| !std::ptr::eq(self, *h))
            .map(|h| {
                let interval = (h.born - self.born).abs();
                let distance = h.at.distance_squared(self.at);
                (1. - interval / 0.24).max(0.) * (1. - distance / 7.56).max(0.)
            })
            .sum();
        (1. + 0.39 * neighbors).recip().max(0.46)
    }

    // Use the *same* world-space fan for steel chips and the earth pushed
    // up under the boots. An uncertain source always gets a circular spray.
    fn fan(&self, side: f32, depth: f32) -> Vec3 {
        let v = match self.drive {
            Some(d) => d.perp() * side + d * (0.57 + depth * 0.54),
            None => Vec2::new(side, depth),
        };
        Vec3::new(v.x, 0., v.y)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_contracts::generated::Vec2i;

    #[test]
    fn a_witnessed_last_blow_can_disband_a_company_but_never_replays_on_a_corpse() {
        let old = EntityView { regiment_id: Some(1), ..default() };
        let mut now = old;
        assert_eq!(injury(&old, &now), None);
        now.hp_permille -= 20;
        assert_eq!(injury(&old, &now), Some(Weight::Footing));
        now.hp_permille -= 150;
        assert_eq!(injury(&old, &now), Some(Weight::Blow));
        now.regiment_id = None;
        assert_eq!(injury(&old, &now), None);
        now.hp_permille = 0;
        now.death_tick = Some(10);
        assert_eq!(injury(&old, &now), Some(Weight::Fall));
        assert_eq!(injury(&now, &now), None);
        now.owner_id += 1;
        assert_eq!(injury(&old, &now), None);
    }

    fn hit(x: f32, weight: Weight) -> Hit {
        Hit { at: Vec3::X * x, born: 3., weight, drive: None, wet: false }
    }

    #[test]
    fn only_a_witnessed_direction_can_drive_debris_towards_the_second_rank() {
        let mut h = hit(1., Weight::Blow);
        assert_eq!(h.fan(0.6, 0.8), -h.fan(-0.6, -0.8));
        h.drive = Some(Vec2::X);
        assert!(h.fan(0., -1.).x > 0.);
        assert!(h.fan(-1., 0.).z < 0.);
        h.drive = Some(Vec2::NEG_Y);
        assert!(h.fan(0., 1.).z < -1.);
    }

    #[test]
    fn mass_casualties_leave_air_over_the_front_without_hiding_a_braced_stop() {
        let row = [hit(0., Weight::Fall), hit(1., Weight::Fall), hit(2., Weight::Stop)];
        assert_eq!(row[0].emphasis(&row[..1]), 1.);
        assert!(row[1].emphasis(&row) < 0.65);
        assert!(row[0].emphasis(&row) > row[1].emphasis(&row));
        assert_eq!(row[2].emphasis(&row), 1.);
        assert_eq!(hit(6., Weight::Blow).emphasis(&row), 1.);
        assert_eq!(Hit { born: 3.3, ..hit(1., Weight::Blow) }.emphasis(&row), 1.);
    }

    #[test]
    fn intercept_is_at_the_rider_not_the_centre_and_has_priority_over_coincident_calls() {
        let block = SimEvent::ChargeBlocked {
            tick: 60,
            regiment_id: 1,
            by_regiment_id: 2,
            at: Vec2i { x: 6750, y: 1250 },
        };
        assert_eq!(contact(&block), Some((Weight::Stop, Vec2::new(6.75, 1.25))));
        let mut fx = Impacts::default();
        fx.insert(hit(6.5, Weight::Brace));
        fx.insert(hit(6.75, Weight::Stop));
        fx.insert(hit(6.85, Weight::Footing));
        assert_eq!(fx.hits.len(), 1);
        assert_eq!(fx.hits[0].weight, Weight::Stop);
        assert_eq!(fx.hits[0].at.x, 6.75);
    }

    #[test]
    fn paused_echo_holds_but_does_not_reappear_after_fog_or_flood_the_batch() {
        let mut fx = Impacts::default();
        for i in 0..BUDGET + 8 {
            fx.insert(hit(i as f32, Weight::Footing));
        }
        fx.insert(hit(100., Weight::Stop));
        for _ in 0..3 {
            fx.expire(3.2, |_| true);
        }
        assert_eq!(fx.hits.len(), BUDGET);
        fx.expire(3.5, |_| true);
        assert_eq!(fx.hits.len(), 1);
        fx.expire(3.5, |p| p.x < 99.);
        fx.expire(3.5, |_| true);
        assert!(fx.hits.is_empty());
    }
}
