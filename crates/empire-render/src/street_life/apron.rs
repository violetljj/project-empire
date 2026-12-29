//! Shared space at a market door. Only reserved berths use this route.
use super::{BattleReports, BattlefieldMap, SIM_TPS, Street, district, livery};
use bevy::math::Vec2;

#[derive(Clone, Copy)]
pub(crate) struct Bay {
    pub start: Vec2,
    pub end: Vec2,
}

impl Bay {
    /// The square nose of the plank is not an extra half wheel of
    /// empty road. A buyer standing around the corner can stay put.
    fn free(self, at: Vec2) -> bool {
        let axis = self.end - self.start;
        let along = axis.normalize_or_zero();
        let p = at - self.start;
        let cross = ((p.dot(along.perp())).abs() - 0.386).max(0.);
        let past = p.dot(along);
        let gap = past - past.clamp(-0.87, axis.length());
        gap * gap + cross * cross >= 0.24 * 0.24
    }

    pub(super) fn nearest(self, at: Vec2) -> Vec2 {
        let reach = self.end - self.start;
        let t = reach.dot(at - self.start) / reach.length_squared().max(1e-6);
        self.start + reach * t.clamp(0., 1.)
    }
}

// Use the same local bell, labour and visibility rules as the stalls.
// A caravan shares one lazily surveyed street. No survey on a frame
// without a delivery, nor a fresh map scan for every wagon in line.
pub(crate) struct Reception<'a> {
    reports: &'a BattleReports,
    crowd: Option<&'a Street>,
    street: std::cell::OnceCell<district::StreetView<'a>>,
}

impl<'a> Reception<'a> {
    pub fn new(reports: &'a BattleReports, crowd: Option<&'a Street>) -> Self {
        Self {
            reports,
            crowd,
            street: Default::default(),
        }
    }

    /// If somebody is already crossing the sill, let them finish. Loading
    /// must never displace a customer or override the actual trade result.
    pub fn free(&self, bay: Bay) -> bool {
        self.reports.reloaded
            || self
                .crowd
                .is_none_or(|s| s.visits.people.iter().all(|&p| bay.free(p)))
    }

    pub fn open(&self, field: &BattlefieldMap, id: u32, at: Vec2) -> Option<u8> {
        let sample = self.reports.sample.as_ref()?;
        let view = &sample.current;
        let e = district::entity(view, id)?;
        if e.owner_id != view.player_view.as_ref()?.player_id
            || !district::visible(view, at, Vec2::splat(0.45))
        {
            return None;
        }
        let street = self.street.get_or_init(|| {
            let now = view.tick as f32 / SIM_TPS as f32;
            district::StreetView::gather(view, &sample.previous, now, 0.)
        });
        if !district::open(view, e, street.alarm(e, at)) {
            return None;
        }
        livery(field, e.owner_id)
    }
}
#[test]
fn the_wheels_need_room_but_a_waiting_customer_can_stand_outside_the_corner() {
    let b = Bay {
        start: Vec2::new(12., 20.66),
        end: Vec2::new(14.486, 20.66),
    };
    assert!(!b.free(Vec2::new(14.03, 21.20)));
    assert!(!b.free(Vec2::new(14.53, 20.95)));
    assert!(b.free(Vec2::new(14.78, 21.13)));
    assert!(b.free(Vec2::new(14.87, 21.37)));
}
