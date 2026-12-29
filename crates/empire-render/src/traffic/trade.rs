//! Cargo and payment are two different observations. An outbound cart
//! comes back with a manifest, not with a credit. A changed order, death or
//! loss of sight never substitutes for a book entry at the home market.
use crate::{
    actors::ActorMark,
    regiments::BattleReports,
    vat::{Footfalls, RunningGear},
};
use bevy::{mesh::MeshTag, prelude::*};
use empire_contracts::generated::{ResourceType, SIM_TPS};
use empire_host::runner::WorldView;

mod apron;
pub(super) use apron::Berths;
mod counter;
mod receipts;
mod tackle;

pub(crate) fn install(app: &mut App) {
    app.add_systems(Update, counter::exchange.after(super::travel))
        .add_systems(
            PostUpdate,
            receipts::show.before(bevy::ui::UiSystems::Prepare),
        );
}

// The articulated train retains its VAT. A halted wheel stays oriented
// as it was, even if the draught animal has gone back to its idle clip.
pub(super) fn roll(tag: &mut MeshTag, gear: RunningGear, start: f64, end: f64) {
    let clip = tag.value & 7;
    if clip != 1 && !(clip == 0 && matches!(gear, RunningGear::Wheel { .. })) {
        return;
    }
    let travel = Footfalls::rolling(start, end, gear.travel());
    let team = ((tag.value >> 3) & 7) as usize;
    *tag = travel.tag(&crate::vat::vat_tag(1, team, 0.), 1.);
}

#[derive(Clone, Copy, Default, PartialEq, Eq, Debug)]
enum Bill {
    // Includes foreign carts, packed camps using the same visual key, and
    // shots with no player. Keep the original livery with no economic hints.
    #[default]
    Unobserved,
    Outbound,
    Inbound(ResourceType),
}

fn bill(view: &WorldView, id: u32) -> Bill {
    let Some(seat) = view.player_view.as_ref() else {
        return Bill::Unobserved;
    };
    let Ok(i) = seat.own_entities.binary_search_by_key(&id, |e| e.id) else {
        return Bill::Unobserved;
    };
    let actor = &seat.own_entities[i];
    if !seat
        .resolved_defs
        .get(&actor.def_id)
        .is_some_and(|d| d.tags.iter().any(|t| t == "trade"))
    {
        return Bill::Unobserved;
    }
    if actor.loaded_cart() {
        Bill::Inbound(actor.trade_cargo_resource.unwrap_or(ResourceType::Gold))
    } else {
        Bill::Outbound
    }
}

#[derive(Clone, Copy)]
struct Exchange {
    tick: u32,
    age: f32,
    resource: ResourceType,
    paid: bool,
    root: Transform,
    market: Vec3,
    bed: Vec3,
    room: f32,
}

#[derive(Default)]
pub(super) struct Docket {
    bill: Bill,
    checked: Option<(i32, bool, u32)>,
    hand: Option<Exchange>,
    dock: Option<apron::Dock>,
}

pub(super) fn clock(view: &empire_host::view::ViewSample) -> f32 {
    (view.previous.tick as f32).lerp(view.current.tick as f32, view.alpha)
}

fn point(view: &WorldView, id: u32) -> Option<Vec3> {
    let i = view.entities.binary_search_by_key(&id, |e| e.id).ok()?;
    let e = view.entities[i];
    Some(Vec3::new(e.x as f32, e.z as f32, e.y as f32) * 0.001)
}

const BED: Vec3 = Vec3::new(0., 0.93, -0.50);
const UNLOAD: f32 = 0.18;

impl Docket {
    pub(super) fn room(&self) -> f32 {
        self.hand.map_or(0., |h| h.room)
    }

    pub(super) fn follow(&mut self, at: &Transform) {
        if let Some(hand) = &mut self.hand {
            hand.bed = at.transform_point(BED);
        }
        self.on_board(at);
    }

    pub(super) fn observe(
        &mut self,
        reports: &BattleReports,
        mark: &ActorMark,
        root: &Transform,
        berths: Option<&mut Berths>,
    ) {
        let Some(sample) = &reports.sample else {
            *self = default();
            return;
        };
        let view = &sample.current;
        let Some(seat) = &view.player_view else {
            *self = default();
            return;
        };
        let key = (seat.player_id, view.observing, view.tick);
        if reports.reloaded
            || self.checked.is_some_and(|(player, observer, tick)| {
                player != key.0 || observer != key.1 || view.tick < tick || view.tick - tick > 4
            })
        {
            *self = default();
        }
        if berths.is_none() {
            self.dock = None;
        }
        if mark.hp <= 0 {
            *self = default();
            return;
        }
        if self.checked != Some(key) {
            let was = self.checked.replace(key);
            let now = bill(view, mark.id);
            let event = match (was, self.bill, now) {
                (Some(_), Bill::Outbound, Bill::Inbound(resource)) => {
                    Some((view.tick, resource, None))
                }
                (Some((_, _, last)), Bill::Inbound(_), Bill::Outbound) => view
                    .deliveries
                    .iter()
                    .find(|trip| trip.cart == mark.id && (last..view.tick).contains(&trip.tick))
                    .map(|t| (t.tick + 1, t.resource, Some(t.home))),
                _ => None,
            };
            if self.bill != now {
                self.hand = None;
            }
            if let Some((tick, resource, home)) = event {
                // Hand over at the observed wagon, even if it immediately
                // turns back onto the road. Never project a private route.
                let market = home
                    .and_then(|id| point(view, id))
                    .unwrap_or_else(|| root.transform_point(Vec3::Z * 1.4));
                self.hand = Some(Exchange {
                    tick,
                    age: 0.,
                    resource,
                    paid: home.is_some(),
                    root: *root,
                    market,
                    bed: root.transform_point(BED),
                    room: super::steering::open_side(view, mark.id, root),
                });
                debug!(target: "empire_client::render::trade",
                    "cart={} tick={} resource={resource:?} home={home:?} at={:?}", mark.id, tick, root.translation);
            }
            self.bill = now;
            if let Some(berths) = berths {
                self.reserve(
                    view,
                    mark.id,
                    root,
                    berths,
                    event.and_then(|(_, _, home)| home),
                    clock(sample) / SIM_TPS as f32,
                );
                if let (Some(d), Some(hand)) = (&self.dock, &mut self.hand)
                    && hand.paid
                {
                    hand.room = d.turn;
                }
            }
        }
        if let Some(hand) = &mut self.hand {
            hand.age = ((clock(sample) - hand.tick as f32) / SIM_TPS as f32).max(0.);
            if hand.age > 0.95 && self.dock.is_none() {
                self.hand = None;
            }
        }
        self.drawbar(clock(sample) / SIM_TPS as f32);
    }

    pub(super) fn fit(&self, at: &mut Transform, clearance: f32) -> Visibility {
        // A receipt lets the load clear the rail *before* the bed is
        // empty. A cancellation or newly visible cart never invents a lift.
        if clearance >= 0.99
            && let Some(pallet) = self.dock.as_ref().and_then(|d| d.pallet)
        {
            *at = pallet;
            return Visibility::Inherited;
        }
        let lift = match (self.bill, self.hand) {
            (Bill::Outbound, Some(h)) if h.paid && h.age < UNLOAD && clearance > 0. => {
                let t = h.age / UNLOAD;
                t * t * (3. - 2. * t)
            }
            (Bill::Outbound, _) => return Visibility::Hidden,
            (Bill::Inbound(_), Some(h)) if !h.paid && clearance > 0. => {
                if h.age < 0.05 {
                    return Visibility::Hidden;
                }
                (1. - (h.age - 0.05) / 0.28).max(0.).powi(2)
            }
            _ => 0.,
        } * clearance;
        if lift > 0. {
            // Rotate about the bundle, not the hooves. Covered carts have
            // very little room; no prop, rib, wheel or animal is scaled.
            let hinge = Vec3::new(0., 0.52, -0.6);
            let tilt = Quat::from_rotation_z(-0.095 * lift);
            at.translation +=
                at.rotation * (hinge - tilt * hinge + Vec3::new(0.084, 0.132, 0.) * lift);
            at.rotation *= tilt;
        }
        Visibility::Inherited
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_a_declared_empty_run_hides_the_existing_cargo() {
        let mut cart = Docket::default();
        let mut at = Transform::IDENTITY;
        assert_eq!(cart.fit(&mut at, 1.), Visibility::Inherited);
        cart.bill = Bill::Outbound;
        assert_eq!(cart.fit(&mut at, 1.), Visibility::Hidden);
        cart.bill = Bill::Inbound(ResourceType::Gold);
        assert_eq!(cart.fit(&mut at, 1.), Visibility::Inherited);
        assert_eq!(at, Transform::IDENTITY);
    }

    #[test]
    fn the_manifest_follows_the_bed_but_the_payment_stays_at_the_market() {
        let origin = Transform::IDENTITY;
        let mut cart = Docket {
            bill: Bill::Outbound,
            hand: Some(Exchange {
                tick: 12,
                age: UNLOAD * 0.5,
                resource: ResourceType::Gold,
                paid: true,
                root: origin,
                market: Vec3::Z,
                bed: BED,
                room: 0.,
            }),
            ..default()
        };
        let mut at = origin;
        assert_eq!(cart.fit(&mut at, 1.), Visibility::Inherited);
        assert!((0.06..0.07).contains(&at.translation.y));
        assert_eq!(cart.fit(&mut at, 0.), Visibility::Hidden);
        cart.hand.as_mut().unwrap().age = UNLOAD;
        assert_eq!(cart.fit(&mut at, 1.), Visibility::Hidden);
        cart.bill = Bill::Inbound(ResourceType::Gold);
        cart.hand.as_mut().unwrap().paid = false;
        let drift = Transform::from_xyz(0.21, 0., 0.07).with_rotation(Quat::from_rotation_y(1.3));
        cart.follow(&drift);
        assert_eq!(cart.hand.unwrap().bed, drift.transform_point(BED));
        assert_eq!(cart.hand.unwrap().root, origin);
        cart.hand.as_mut().unwrap().age = 0.4;
        let mut seated = origin;
        assert_eq!(cart.fit(&mut seated, 1.), Visibility::Inherited);
        assert_eq!(seated, origin);
    }

    #[test]
    fn wheel_turns_once_per_circumference_and_never_overwrites_a_death() {
        let mut tag = crate::vat::vat_tag(1, 2, 0.);
        let axle = RunningGear::Wheel {
            circumference: 1.8,
            lateral: 0.445,
        };
        roll(&mut tag, axle, 0., 0.45);
        assert_eq!((tag.value >> 14) & 1023, 256);
        roll(&mut tag, axle, 0., -0.45);
        assert_eq!((tag.value >> 14) & 1023, 768);
        let delta = (((tag.value >> 24) & 63) << 5) | ((tag.value >> 9) & 31);
        assert_eq!(delta, 768);
        roll(&mut tag, axle, 1.8, 1.8);
        assert_eq!((tag.value >> 14) & 1023, 0);
        assert_eq!((tag.value >> 3) & 7, 2);
        tag = crate::vat::vat_tag(5, 2, 0.);
        let dying = tag.value;
        roll(&mut tag, axle, 1.8, 1.92);
        assert_eq!(tag.value, dying);
    }
}
