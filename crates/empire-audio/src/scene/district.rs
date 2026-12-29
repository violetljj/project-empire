//! Town atmosphere follows the streets in view. A raid on the frontier
//! must not close the capital, and a recurring cart sound requires travel.
use crate::events::{EventFrame, Signal};
use bevy::math::Vec2;
use empire_contracts::generated::{EntityKind, SIM_TPS, WorkplaceOutput, WorkplaceStopReason};
use empire_host::runner::WorldView;
use std::collections::BTreeMap;

#[derive(Default)]
pub(super) struct District {
    doors: BTreeMap<u32, Door>,
    axles: BTreeMap<u32, Wheel>,
    shelters: Vec<Vec2>,
}

struct Door {
    seen: u32,
    quiet_until: u32,
    opened: Option<u32>,
}

#[derive(Default)]
struct Wheel {
    seen: u32,
    distance: f32,
}

impl Wheel {
    fn travel(&mut self, tick: u32, delta: f32) -> bool {
        self.seen = tick;
        self.distance += delta;
        // A wheel joint, not a metronome. No catch-up cascade on a missed frame.
        if self.distance >= 1.67 {
            self.distance %= 1.67;
            true
        } else {
            false
        }
    }
}

impl District {
    pub fn bustle(&self, id: u32, tick: u32) -> f32 {
        self.doors.get(&id).map_or(1., |door| {
            door.opened.map_or(0., |t| {
                let elapsed = tick.saturating_sub(t) as f32 / SIM_TPS as f32;
                let x = (elapsed / 3.65).min(1.);
                x * x * (3. - 2. * x)
            })
        })
    }

    pub fn observe(&mut self, before: &WorldView, now: &WorldView, frame: &mut EventFrame) {
        let Some((old, seat)) = before
            .player_view
            .as_deref()
            .zip(now.player_view.as_deref())
        else {
            *self = Self::default();
            return;
        };
        let tick = now.tick;
        if seat.player_id != old.player_id || tick < before.tick || tick - before.tick > SIM_TPS {
            *self = Self::default();
            return;
        }
        if now.paused || tick == before.tick {
            return;
        }
        // A local stoppage is observable even with no attacker in sight.
        // Only the original workplaces count; never propagate from a
        // neighbour, a hidden rival or a previous closure.
        self.shelters.clear();
        for (&id, work) in &now.city_entities {
            if work.stop_reason == Some(WorkplaceStopReason::Sheltered)
                && let Ok(i) = seat.own_entities.binary_search_by_key(&id, |p| p.id)
            {
                let shop = &seat.own_entities[i];
                if shop.hp > 0
                    && shop.is_complete
                    && seat.is_visible(shop.x.div_euclid(1000), shop.y.div_euclid(1000))
                {
                    self.shelters
                        .push(Vec2::new(shop.x as f32, shop.y as f32) * 0.001);
                }
            }
        }
        let mut prior = old.own_entities.iter().peekable();
        for place in &seat.own_entities {
            if !place.is_complete || place.hp <= 0 || place.garrisoned_in_id.is_some() {
                continue;
            }
            let Some(def) = seat.resolved_defs.get(&place.def_id) else {
                continue;
            };
            let cart = def.kind == EntityKind::Unit && def.tags.iter().any(|s| s == "trade");
            if !(cart
                || def.kind == EntityKind::Building && def.tags.iter().any(|s| s == "economic"))
            {
                continue;
            }
            let id = place.id;
            while prior.next_if(|e| e.id < id).is_some() {}
            let Some(last) = prior.next_if(|e| e.id == id) else {
                continue;
            };
            if !last.is_complete
                || last.def_id != place.def_id
                || last.garrisoned_in_id.is_some()
                || !seat.is_visible(place.x.div_euclid(1000), place.y.div_euclid(1000))
                || !old.is_visible(last.x.div_euclid(1000), last.y.div_euclid(1000))
            {
                continue;
            }
            let at = Vec2::new(place.x as f32, place.y as f32) * 0.001;
            let bell = frame.bells.at(place.x, place.y);
            let signal = |name: &'static str| Signal {
                id: name,
                source: id,
                at: Some(at),
            };
            if cart {
                let gap = tick - before.tick;
                let delta = (at - Vec2::new(last.x as f32, last.y as f32) * 0.001).length();
                if !bell
                    && gap <= 4
                    && delta > 0.
                    && delta <= 0.35 * gap as f32
                    && self.axles.entry(id).or_default().travel(tick, delta)
                {
                    frame.shots.push(signal(if place.loaded_cart() {
                        "street.freight"
                    } else {
                        "street.axle"
                    }));
                }
                continue;
            }
            let city = now.city_entities.get(&id);
            let closing = place.hp < last.hp
                || self
                    .shelters
                    .iter()
                    .any(|shop| shop.distance_squared(at) <= 6.25 * 6.25)
                || frame.fighters.iter().any(|p| {
                    p.distance_squared(at) < 15.
                        && seat.is_visible(p.x.floor() as i32, p.y.floor() as i32)
                });
            if bell || closing {
                let door = self.doors.entry(id).or_insert_with(|| {
                    if !bell {
                        frame.shots.push(signal("street.shut"));
                    }
                    Door {
                        seen: tick,
                        quiet_until: tick,
                        opened: None,
                    }
                });
                door.seen = tick;
                door.opened = None;
                // Neighbours hear the all-clear at different times. Both
                // silence and the return to business freeze in a pause.
                let hold = 46 + (((id.wrapping_mul(0x9e37_79b9) >> 16) * 58) >> 16);
                door.quiet_until = tick.saturating_add(hold);
            } else if let Some(door) = self.doors.get_mut(&id) {
                door.seen = tick;
                let open = city.is_none_or(|c| {
                    c.stop_reason.is_none()
                        && c.output != Some(WorkplaceOutput::Stopped)
                        && c.workers.as_ref().is_none_or(|w| w.assigned > 0)
                        && c.residents != Some(0)
                });
                if tick >= door.quiet_until && door.opened.is_none() && open {
                    door.opened = Some(tick);
                    frame.shots.push(signal("street.open"));
                }
            }
        }
        self.axles.retain(|_, a| a.seen == tick);
        self.doors
            .retain(|_, d| d.seen == tick && d.opened.is_none_or(|at| tick - at < 4 * SIM_TPS));
    }
}

#[test]
fn wheels_need_travel_and_a_raided_shop_returns_in_stages() {
    use std::sync::Arc;
    let (host, _) = empire_host::scenarios::spawn(
        "market_street",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut a = host.sample_view().current.as_ref().clone();
    drop(host);
    a.paused = false;
    let seat = a.player_view.as_ref().unwrap();
    let index = |def| {
        seat.own_entities
            .iter()
            .position(|e| e.def_id == def)
            .unwrap()
    };
    let (shop, cart) = (index("market"), index("trade_cart"));
    let id = seat.own_entities[shop].id;
    let neighbour = seat.own_entities[index("house")].id;
    a.city_entities.remove(&id);
    let mut district = District::default();
    let mut frame = EventFrame::default();
    for n in 0..19 {
        let mut b = a.clone();
        b.tick += 1;
        let cart = &mut Arc::make_mut(b.player_view.as_mut().unwrap()).own_entities[cart];
        cart.y += match n {
            0 => 1200,
            1 => 0,
            _ => 100,
        };
        district.observe(&a, &b, &mut frame);
        assert_eq!(frame.shots.len(), usize::from(n == 18));
        a = b;
    }
    assert_eq!(frame.shots[0].id, "street.axle");
    frame.shots.clear();
    let mut b = a.clone();
    b.tick += 1;
    Arc::make_mut(b.player_view.as_mut().unwrap()).own_entities[shop].hp -= 1;
    district.observe(&a, &b, &mut frame);
    assert_eq!(frame.shots[0].id, "street.shut");
    assert_eq!(district.bustle(id, b.tick), 0.);
    assert_eq!(district.bustle(neighbour, b.tick), 1.);
    let mut rising = false;
    for _ in 0..11 {
        a = b.clone();
        b.tick += SIM_TPS;
        district.observe(&a, &b, &mut frame);
        let gain = district.bustle(id, b.tick);
        rising |= gain > 0. && gain < 1.;
    }
    assert!(rising);
    assert_eq!(district.bustle(id, b.tick), 1.);
    assert_eq!(frame.shots.len(), 2);
    assert_eq!(frame.shots[1].id, "street.open");
}
