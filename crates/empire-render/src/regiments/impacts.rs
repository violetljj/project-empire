//! The host has already censored the mailbox to the viewing seat. Recheck
//! *current* fog every frame: a contact cannot outlive sight of its tile.
use super::{Frame, RegimentGizmos, facing_dir, on_ground};
use crate::battlefield::{deck_height, water_surface};
use crate::plumes::Plumes;
use bevy::prelude::*;
use empire_contracts::generated::{SIM_TPS, SimEvent, SimEventTacticalCalloutKind as Call};
use empire_host::{runner::WorldView, runtime::TickEvents};

const BUDGET: usize = 20;

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd)]
enum Weight {
    Footing,
    Counter,
    Charge,
    Brace,
    Stop,
}

impl Weight {
    fn life(self) -> f32 {
        match self {
            Self::Footing => 0.38,
            Self::Counter => 0.46,
            Self::Charge | Self::Brace => 0.72,
            Self::Stop => 0.93,
        }
    }

    fn strength(self) -> f32 {
        match self {
            Self::Footing => 0.38,
            Self::Counter => 0.56,
            Self::Charge | Self::Brace => 0.82,
            Self::Stop => 1.,
        }
    }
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
    across: Vec2,
    wet: bool,
}

struct Dust {
    at: Vec3,
    width: f32,
    height: f32,
    tint: [f32; 4],
}

#[derive(Default)]
pub(super) struct Impacts {
    hits: Vec<Hit>,
    dust: Vec<Dust>,
}

impl Impacts {
    pub(super) fn clear(&mut self) {
        self.hits.clear();
        self.dust.clear();
    }

    /// One contact may produce a block, a brace callout *and* visible HP loss.
    /// Keep the strongest beat in that patch instead of tripling the effect.
    fn insert(&mut self, hit: Hit) {
        if let Some(prior) = self.hits.iter_mut().find(|h| {
            (h.born - hit.born).abs() < 0.19 && h.at.xz().distance_squared(hit.at.xz()) < 0.70
        }) {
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

    fn record(&mut self, frame: &Frame, born: f32, p: Vec2, weight: Weight, across: Vec2) {
        if !(-0.25..weight.life()).contains(&(frame.now - born)) || !frame.visible(p) {
            return;
        }
        let mut at = on_ground(frame.field, p);
        if !frame.in_shot(at, 1.6) {
            return;
        }
        let map = &frame.field.document;
        let water = water_surface(map, p.x, p.y).filter(|_| deck_height(map, p.x, p.y).is_none());
        if let Some(y) = water {
            at.y = y + 0.04;
        }
        self.insert(Hit { at, born, weight, across, wet: water.is_some() });
    }

    fn expire(&mut self, now: f32, seen: impl Fn(Vec3) -> bool) {
        self.hits.retain(|h| now - h.born < h.weight.life() && seen(h.at));
    }

    pub(super) fn advance(
        &mut self,
        frame: &Frame,
        reports: &[TickEvents],
        previous: Option<&WorldView>,
        ink: &mut Gizmos<RegimentGizmos>,
    ) {
        self.dust.clear();
        self.expire(frame.now, |p| frame.visible(p.xz()) && frame.in_shot(p, 1.6));
        for batch in reports {
            let born = batch.tick as f32 / SIM_TPS as f32;
            for event in &batch.events {
                let Some((weight, p)) = contact(event) else { continue };
                // Use the riders' observed facing only for the true intercept.
                // Other reports carry no attacker direction; spray symmetrically.
                let across = match event {
                    SimEvent::ChargeBlocked { regiment_id, .. } => {
                        let Some(group) = frame.view.player_view.as_deref()
                            .and_then(|v| v.regiments.iter().find(|r| r.id == *regiment_id))
                        else { continue };
                        facing_dir(group.facing).perp()
                    }
                    _ => Vec2::new(0.8, -0.6),
                };
                self.record(frame, born, p, weight, across);
            }
        }
        // The ordinary glint already lives in marks. Give it weight at the feet
        // only on a witnessed loss, without inferring who hit or from where.
        if let Some(prev) = previous
            && (1..=4).contains(&frame.view.tick.saturating_sub(prev.tick))
        {
            for unit in &frame.view.entities {
                if unit.regiment_id.is_none() || unit.hp_permille >= 1000 {
                    continue;
                }
                let Ok(i) = prev.entities.binary_search_by_key(&unit.id, |e| e.id) else { continue };
                let old = &prev.entities[i];
                if old.regiment_id != unit.regiment_id || old.owner_id != unit.owner_id
                    || old.model_index != unit.model_index || old.hp_permille <= unit.hp_permille
                {
                    continue;
                }
                let p = Vec2::new(unit.x as f32, unit.y as f32) / 1000.;
                self.record(frame, frame.now, p, Weight::Footing, facing_dir(unit.facing_milli_deg).perp());
            }
        }
        for hit in &self.hits {
            let age = frame.now - hit.born;
            if age >= 0. {
                hit.paint(frame, age, ink, &mut self.dust);
            }
        }
    }

    /// Submit through the existing hoofprint mesh, not a draw per strike.
    pub(super) fn clouds(&self, batch: &mut Plumes) {
        for cloud in &self.dust {
            batch.puff(cloud.at, cloud.width, cloud.height, cloud.tint);
        }
    }
}

impl Hit {
    fn paint(&self, frame: &Frame, age: f32, ink: &mut Gizmos<RegimentGizmos>, dust: &mut Vec<Dust>) {
        let power = self.weight.strength();
        let side = Vec3::new(self.across.x, 0., self.across.y);
        let lift = Vec3::Y;
        if self.weight != Weight::Footing && age < 0.34 {
            let anchor = self.at + lift * (0.28 + 0.30 * power);
            let steel = matches!(self.weight, Weight::Brace | Weight::Stop);
            let edge = if steel { Color::srgb(0.88, 0.95, 1.) } else { Color::srgb(1., 0.82, 0.46) };
            // A shearing white edge, then fragments that lose height under gravity.
            let t = age / 0.34;
            let v = side * power;
            let cut = (v + lift * 0.46) * (0.24 + 0.29 * t);
            if age < 0.14 && frame.visible((anchor - cut).xz()) && frame.visible((anchor + cut).xz()) {
                ink.line(anchor - cut, anchor + cut, edge.with_alpha(1. - age / 0.14));
            }
            let count = if self.weight == Weight::Stop { 6 } else { 4 };
            for i in 0..count {
                let sign = if i % 2 == 0 { -1. } else { 1. };
                let k = (i * 5 % 7) as f32 / 7.;
                let velocity = v * (sign * (0.48 + 0.71 * k))
                    + lift * (0.37 + 0.52 * (1. - k))
                    + v.cross(lift) * (0.33 * (k - 0.5));
                let path = |u: f32| anchor + velocity * u - lift * (0.77 * u * u);
                let tip = path(0.12 + t);
                let tail = path((t - 0.10).max(0.));
                if frame.visible(tip.xz()) && frame.visible(tail.xz()) {
                    let fade = (1. - t * t) * power;
                    ink.line_gradient(tail, tip, Color::srgba(0.96, 0.54, 0.20, fade * 0.23), edge.with_alpha(fade));
                }
            }
        }
        // The shoulders of the cloud take longer to develop than the steel.
        let t = age / self.weight.life();
        for sign in [-1., 1.] {
            let spread = sign * power * (0.14 + 0.69 * t * (2. - t));
            let rise = if self.wet { 1.38 * t * (1. - t) } else { 0.07 + 0.37 * t };
            let at = self.at + side * spread + lift * (rise * power);
            if !frame.visible(at.xz()) {
                continue;
            }
            let alpha = (0.42 + 0.58 * (t * 6.).min(1.)) * (1. - t).powi(2) * power;
            let width = power * (0.34 + 0.48 * t);
            let (tint, height) = if self.wet {
                ([0.56, 0.75, 0.83, alpha], width * 0.85)
            } else {
                ([0.56, 0.40, 0.24, alpha * 0.91], width * 0.59)
            };
            dust.push(Dust { at, width, height, tint });
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use empire_contracts::generated::Vec2i;

    fn hit(x: f32, weight: Weight) -> Hit {
        Hit { at: Vec3::X * x, born: 3., weight, across: Vec2::Y, wet: false }
    }

    #[test]
    fn intercept_is_at_the_rider_not_the_centre_and_has_priority_over_coincident_calls() {
        let block = SimEvent::ChargeBlocked {
            tick: 60, regiment_id: 1, by_regiment_id: 2, at: Vec2i { x: 6750, y: 1250 },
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
