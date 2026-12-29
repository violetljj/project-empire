//! Only the open bed has a removable, full-size pallet. Receive that
//! original mesh on a low barrow, then wheel it all the way under cover.
//! The market stop is observed, never predicted from an order or a wallet.
use super::{Bill, WorldView, point};
use bevy::prelude::*;
use empire_client_core::BattlefieldMap;
use empire_contracts::generated::SIM_TPS;
use std::collections::HashSet;
use std::f32::consts::PI;

pub(super) const ANCHOR: Vec3 = Vec3::new(0., 0.505, -0.628);
const SILL: f32 = 0.48; // clear the last visible barrel under the arcade
const LIMIT: f32 = SILL + 3. * crate::street_life::PUSH;
const OUT: f32 = 1.025;
pub(super) const DOWN: f32 = 0.445;
const BACK: f32 = 1.075;
const CLEAR: f32 = DOWN + BACK;

pub(super) fn ease(x: f32) -> f32 {
    let t = x.clamp(0., 1.);
    t * t * (3. - 2. * t)
}

// Constant walking speed between a short push-off and a braced stop.
// Don't sprint to catch up with a receipt; a late porter can still be
// moving when the wagon unloads. The lot lands on the *moving* board.
fn pace(t: f32) -> f32 {
    const RAMP: f32 = 0.18;
    let t = t.clamp(0., 1.);
    let start = |s: f32| s * s / (2. * RAMP * (1. - RAMP));
    if t < RAMP {
        start(t)
    } else if t > 1. - RAMP {
        1. - start(1. - t)
    } else {
        (t - 0.5 * RAMP) / (1. - RAMP)
    }
}

pub(in crate::traffic) struct Berths<'a> {
    pub occupied: &'a mut HashSet<u32>,
    pub watch: crate::street_life::Reception<'a>,
    pub field: Option<&'a BattlefieldMap>,
}

pub(super) struct Dock {
    pub home: u32,
    pub truck: Transform,
    pub key: usize,
    pub style: u8,
    pub turn: f32,
    pub base: Vec3,
    pub start: f32,
    pub wagon: Transform,
    pub transfer: Option<f32>,
    pub pallet: Option<Transform>,
}

fn home(view: &WorldView, id: u32) -> Option<u32> {
    let entities = &view.player_view.as_ref()?.own_entities;
    let i = entities.binary_search_by_key(&id, |e| e.id).ok()?;
    entities[i].receiving_market
}

fn visible(view: &WorldView, p: Vec2) -> bool {
    let Some(seat) = &view.player_view else {
        return false;
    };
    let cell = p.floor().as_ivec2();
    seat.is_visible(cell.x, cell.y)
}

fn corridor(origin: Vec2, face: Vec2) -> crate::street_life::Bay {
    crate::street_life::Bay {
        start: origin + face * SILL,
        end: origin + face * (LIMIT + 0.49),
    }
}

impl crate::traffic::Cart {
    pub(crate) fn bay(&self) -> Option<crate::street_life::Bay> {
        let d = self.docket.dock.as_ref()?;
        Some(corridor(d.base.xz(), (d.truck.rotation * Vec3::Z).xz()))
    }
}

impl Dock {
    fn site(
        view: &WorldView,
        id: u32,
        root: &Transform,
        berths: &mut Berths,
        now: f32,
    ) -> Option<Self> {
        let home = home(view, id)?;
        if berths.occupied.contains(&home) {
            return None;
        }
        let market = point(view, home)?;
        let delta = (root.translation - market).xz();
        let face = if delta.x.abs() > delta.y.abs() {
            Vec2::X * delta.x.signum()
        } else {
            Vec2::Y * delta.y.signum()
        };
        let depth = delta.dot(face);
        if !(2.15..=5.05).contains(&depth) || (root.rotation * Vec3::Z).xz().dot(face) > -0.74 {
            return None;
        }
        let side = face.perp();
        let lane = delta.dot(side);
        let shift = (lane - lane.signum() * 1.55).clamp(-0.65, 0.65);
        if !(1.24..=1.86).contains(&(shift - lane).abs()) {
            return None;
        }
        let field = berths.field?;
        let base = market.xz() + side * shift;
        if !berths.watch.free(corridor(base, face)) {
            return None;
        }
        for depth in [SILL, 1.58, 2.1, LIMIT] {
            let p = base + face * depth;
            let ground = crate::battlefield::ground_height(&field.document, p.x, p.y);
            if (root.translation.y - ground).abs() > 0.09 || !visible(view, p) {
                return None;
            }
        }
        let berth = base + face * LIMIT;
        let style = berths.watch.open(field, home, berth)?;
        // A horse tied in front of the door is not part of the scenery.
        // Leave the original short handoff intact when this bay is taken.
        if view.entities.iter().any(|e| {
            if e.id == id || e.id == home || e.hp_permille <= 0 {
                return false;
            }
            let p = Vec2::new(e.x as f32, e.y as f32) * 0.001;
            let nearest = base + face * (p - base).dot(face).clamp(1.86, LIMIT);
            let gap = 0.36 + (0.001 * e.radius_milli as f32).clamp(0.15, 0.64);
            p.distance_squared(nearest) < gap * gap
        }) {
            return None;
        }
        let base = Vec3::new(base.x, root.translation.y, base.y);
        let truck = Transform::from_translation(base)
            .with_rotation(Quat::from_rotation_y(face.x.atan2(face.y)));
        berths.occupied.insert(home);
        debug!(target:"empire_client::render::trade","porter market={home} cart={id} tick={} to={berth:?}",view.tick);
        Some(Self {
            home,
            truck,
            base,
            wagon: *root,
            transfer: None,
            key: 0,
            style,
            start: now,
            turn: (lane - shift).signum(),
            pallet: None,
        })
    }

    fn covers(
        &self,
        view: &WorldView,
        id: u32,
        root: &Transform,
        berths: &Berths,
        paid: bool,
    ) -> bool {
        let Some(field) = berths.field else {
            return false;
        };
        let at = self.base + self.truck.rotation * Vec3::Z * LIMIT;
        if !paid
            && (home(view, id) != Some(self.home)
                || view.tick as f32 / SIM_TPS as f32 - self.start > 2.3)
        {
            return false;
        }
        visible(view, root.translation.xz())
            && visible(view, self.base.xz())
            && berths.watch.open(field, self.home, at.xz()) == Some(self.style)
    }

    fn stage(&mut self, now: f32, age: Option<f32>) {
        let t = age.unwrap_or_default();
        // A late second cart can come alongside without the porter
        // reaching the end of the lane. Brake into whatever stop he can
        // reach by the time the load settles; no mid-step direction flip.
        let braking = ((t - DOWN + 0.11) / 0.11).clamp(0., 1.);
        let elapsed = now - self.start - (t - DOWN).max(0.);
        let outgoing = pace((elapsed - 0.055 * braking * braking) / OUT);
        let distance = (LIMIT - SILL) * outgoing * (1. - pace((t - DOWN) / BACK));
        self.truck.translation = self.base + self.truck.rotation * Vec3::Z * (SILL + distance);
        self.key = ((distance / crate::street_life::PUSH * crate::street_life::KEYS as f32).round()
            as usize)
            % crate::street_life::KEYS;
    }

    fn freight(&self, shown: &Transform, t: f32) -> Transform {
        let on_deck = shown.transform_point(ANCHOR);
        let on_board = self.truck.translation + Vec3::Y * 0.45;
        let mix = ease((t - 0.078) / (DOWN - 0.078));
        let lift = 0.239 * ease((t - 0.032) / 0.101) * (1. - ease((t - 0.269) / (DOWN - 0.269)));
        let target = on_deck.lerp(on_board, mix) + Vec3::Y * lift;
        let aligned = self.truck.rotation * Quat::from_rotation_y(PI);
        let inv = shown.rotation.inverse();
        let local = inv * shown.rotation.slerp(aligned, mix);
        Transform::from_translation(
            (inv * (target - shown.translation)) / shown.scale - local * ANCHOR,
        )
        .with_rotation(local)
    }
}

impl super::Docket {
    pub(in crate::traffic) fn reserved(&self) -> Option<u32> {
        self.dock.as_ref().map(|d| d.home)
    }
    pub(super) fn reserve(
        &mut self,
        view: &WorldView,
        id: u32,
        root: &Transform,
        berths: &mut Berths,
        paid: Option<u32>,
        now: f32,
    ) {
        let delivered = self.hand.is_some_and(|h| h.paid);
        if !matches!(self.bill, Bill::Inbound(_)) && !delivered {
            self.dock = None;
        }
        if self.dock.as_ref().is_some_and(|d| {
            paid.is_some_and(|home| {
                home != d.home
                    || (d.base + d.truck.rotation * Vec3::Z * LIMIT)
                        .xz()
                        .distance(root.translation.xz())
                        > 2.2
            }) || !d.covers(view, id, root, berths, delivered)
        }) {
            self.dock = None;
        }
        if self.dock.is_none() && matches!(self.bill, Bill::Inbound(_)) {
            self.dock = Dock::site(view, id, root, berths, now);
        }
    }
    pub(super) fn drawbar(&mut self, now: f32) {
        let Some(d) = &mut self.dock else { return };
        // A late berth has to lower the sling first. Payment still uses
        // the actual receipt tick; only the physical transfer can wait.
        d.transfer = self
            .hand
            .filter(|h| h.paid)
            .map(|h| h.age.min((now - d.start - 0.40).max(0.)));
        if d.transfer.is_some_and(|t| t >= CLEAR) {
            self.dock = None;
        } else {
            d.stage(now, d.transfer);
        }
    }
    pub(super) fn on_board(&mut self, shown: &Transform) {
        if let Some(d) = &mut self.dock {
            d.wagon = *shown;
            d.pallet = d.transfer.map(|t| d.freight(shown, t));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn dock() -> Dock {
        Dock {
            home: 2,
            wagon: Transform::IDENTITY,
            transfer: None,
            truck: Transform::from_rotation(Quat::from_rotation_y(PI / 2.)),
            base: Vec3::new(13., 1., 20.3),
            start: 0.,
            turn: -1.,
            style: 0,
            key: 0,
            pallet: None,
        }
    }
    #[test]
    fn a_second_arrival_cannot_make_the_porter_sprint_or_teleport() {
        for notice in [0., 0.176, 0.39, 0.715, 1.2] {
            let mut d = dock();
            d.stage(0., None);
            let mut last = d.truck.translation;
            for frame in 1..400 {
                let t = frame as f32 / 120.;
                d.stage(t, (t >= notice).then_some(t - notice));
                let next = d.truck.translation;
                assert!(next.distance(last) * 120. < 2.41);
                last = next;
            }
            assert!(((last - d.base).length() - SILL).abs() < 0.0001);
        }
    }

    #[test]
    fn the_same_lot_lands_on_the_barrow_despite_the_wagon_turning_away() {
        let mut d = dock();
        let mut shown =
            Transform::from_xyz(15.4, 1., 19.).with_rotation(Quat::from_rotation_y(-PI / 2.));
        d.stage(1.12, None);
        let stop = d.truck.translation;
        assert_eq!(d.key, 0);
        let start = d.freight(&shown, 0.);
        assert!(
            start.translation.length() < 1e-5
                && start.rotation.angle_between(Quat::IDENTITY) < 0.001
        );
        for i in 0..48 {
            let t = DOWN + i as f32 / 48.;
            d.stage(1.12 + t, Some(t));
            shown.translation.x += 0.04;
            shown.rotation = Quat::from_rotation_y(-PI / 2. - (t * 5.4).min(PI));
            let at = shown.mul_transform(d.freight(&shown, t));
            assert!(
                at.transform_point(ANCHOR)
                    .distance(d.truck.translation + Vec3::Y * 0.45)
                    < 1e-5
            );
            assert!(at.scale == Vec3::ONE && (at.rotation * Vec3::Z).dot(-Vec3::X) > 0.999);
        }
        d.stage(1.12 + CLEAR, Some(CLEAR));
        assert!(
            (d.truck.translation.distance(stop) - 3. * crate::street_life::PUSH).abs() < 0.0001
        );
        assert_eq!(d.key, 0);
    }
}
