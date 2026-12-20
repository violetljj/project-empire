//! The white outline still means "can build". A pair of amber arrows
//! shows which way a cart just passed, or where a slit between walls was.
//! No guess about a trade destination or whether a detour will succeed.
use super::{AMBER, Notes, deck_height, ground_height};
use crate::marks::PlacementGizmos;
use bevy::prelude::*;
use empire_client_core::{BattlefieldMap, HostRuntime, InputPresentation};
use empire_contracts::generated::{
    EntityActionState, EntityDefFootprint, EntityDefFootprintShape, SIM_TPS,
};
use empire_host::{
    input::placement::{Arcade, Site},
    runner::WorldView,
};
use std::collections::{BTreeMap, VecDeque};

mod gap;

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(super) enum Lane {
    Trade,
    Gap,
}

#[derive(Clone, Copy, Debug)]
struct Crossing {
    lane: Lane,
    from: Vec2,
    to: Vec2,
}

impl Crossing {
    // Gap marks are straight, axis-aligned cuts. The foundation reserves
    // the whole plot, but only crossing an actual wing closes a passage.
    fn cuts(&self, site: Site) -> bool {
        self.from
            .min(self.to)
            .cmplt((site.tile + site.size).as_vec2())
            .all()
            && self.from.max(self.to).cmpge(site.tile.as_vec2()).all()
    }
}

fn solid(f: &EntityDefFootprint) -> bool {
    f.blocks_movement && !f.is_gate && f.shape == EntityDefFootprintShape::Grid
}

#[derive(Default)]
struct Wheels {
    seen: u32,
    samples: VecDeque<(u32, Vec2)>,
}

impl Wheels {
    fn record(&mut self, tick: u32, p: Vec2) {
        self.seen = tick;
        // A cart that has stopped, been relocated or disappeared between
        // samples is not evidence for the intervening ground.
        while self
            .samples
            .front()
            .is_some_and(|(t, _)| tick - t > 7 * SIM_TPS)
        {
            self.samples.pop_front();
        }
        if let Some(&(t, previous)) = self.samples.back() {
            let step = p.distance_squared(previous);
            if tick - t > SIM_TPS || step > 1.0 {
                self.samples.clear();
            } else if step < 0.30 * 0.30 {
                return;
            }
        }
        if self.samples.len() == 64 {
            self.samples.pop_front();
        }
        self.samples.push_back((tick, p));
    }

    fn through(&self, site: Site) -> Option<Crossing> {
        let low = site.tile.as_vec2();
        let high = (site.tile + site.size).as_vec2();
        let inside = |p: Vec2| p.cmpge(low).all() && p.cmplt(high).all();
        // A complete pass between opposite edges. A cart grazing a corner,
        // waiting in the footprint or turning back does not qualify.
        let mut outside = None;
        let mut entered = false;
        for &(_, p) in self.samples.iter().rev() {
            if !inside(p) {
                if let Some(end) = outside
                    && entered
                    && (p.min(end).cmplt(low) & p.max(end).cmpge(high)).any()
                {
                    return Some(Crossing {
                        lane: Lane::Trade,
                        from: p,
                        to: end,
                    });
                }
                outside = Some(p);
                entered = false;
            } else if p.cmpgt(low + 0.10).all() && p.cmplt(high - 0.10).all() {
                entered = true;
            }
        }
        None
    }
}

#[derive(Default)]
pub(super) struct Survey {
    clock: Option<(i32, u32)>,
    carts: BTreeMap<u32, Wheels>,
    last: Option<(Site, bool)>,
    crossing: Option<Crossing>,
}

impl Survey {
    fn observe(&mut self, owner: i32, tick: u32, positions: impl Iterator<Item = (u32, Vec2)>) {
        if self.clock == Some((owner, tick)) {
            return;
        }
        if self
            .clock
            .is_some_and(|(seat, old)| seat != owner || tick < old)
        {
            self.carts.clear();
        }
        self.clock = Some((owner, tick));
        self.last = None;
        for (id, p) in positions {
            self.carts.entry(id).or_default().record(tick, p);
        }
        self.carts.retain(|_, wheels| wheels.seen == tick);
    }

    fn read(&mut self, frame: &WorldView, site: Site, arcade: Option<Arcade>) -> Option<Crossing> {
        // Two different buildings can have the same highlighted rectangle.
        let key = (site, arcade.is_some());
        if self.last != Some(key) {
            let view = frame.player_view.as_ref()?;
            let known = |p: Vec2| view.is_visible(p.x.floor() as i32, p.y.floor() as i32);
            let solids = match &arcade {
                Some(street) => street.stalls.as_slice(),
                None => std::slice::from_ref(&site),
            };
            self.last = Some(key);
            self.crossing = self
                .carts
                .values()
                .flat_map(|wheels| solids.iter().filter_map(move |&lot| wheels.through(lot)))
                .find(|mark| known(mark.from) && known(mark.to))
                .or_else(|| {
                    gap::between(frame, site)
                        .filter(|mark| solids.iter().any(|&lot| mark.cuts(lot)))
                });
        }
        self.crossing
    }
}

pub(super) fn draw(
    field: Option<Res<BattlefieldMap>>,
    runtime: Option<Res<HostRuntime>>,
    input: Option<Res<InputPresentation>>,
    mut survey: Local<Survey>,
    mut notes: ResMut<Notes>,
    mut ink: Gizmos<PlacementGizmos>,
) {
    let (Some(field), Some(runtime), Some(input)) = (field, runtime, input) else {
        *survey = Survey::default();
        return;
    };
    if field.is_changed() || runtime.is_added() {
        *survey = Survey::default();
    }
    let sample = runtime.sample_view();
    let frame = &sample.current;
    let Some(view) = frame.player_view.as_ref().filter(|_| !frame.observing) else {
        *survey = Survey::default();
        return;
    };
    survey.observe(
        view.player_id,
        frame.tick,
        view.own_entities
            .iter()
            .filter(|e| e.action == EntityActionState::Trading && e.hp > 0)
            .map(|e| (e.id, Vec2::new(e.x as f32, e.y as f32) * 0.001)),
    );

    // PostUpdate: the more specific portal and bridge marks already exist.
    let [preview] = input.placement_sites() else {
        return;
    };
    if preview.issue.is_some() || notes.exit_cells > 0 || notes.interrupted > 0 {
        return;
    }
    let Some(def) = input
        .placement_def_id()
        .and_then(|id| view.resolved_defs.get(id))
    else {
        return;
    };
    if !solid(&def.footprint) {
        return;
    }
    let Some(mark) = survey.read(frame, preview.site, preview.site.arcade(&def.footprint)) else {
        return;
    };
    notes.lane = Some(mark.lane);
    let map = &field.document;
    let at = |p: Vec2| {
        let base = deck_height(map, p.x, p.y).unwrap_or_else(|| ground_height(map, p.x, p.y));
        Vec3::new(p.x, base + 0.10, p.y)
    };
    let along = (mark.to - mark.from).normalize();
    let across = along.perp();
    // Short parallel ruts and open ends, not the denial cross or bridge bars.
    for side in [-0.11, 0.11] {
        ink.line(
            at(mark.from + across * side),
            at(mark.to + across * side),
            AMBER,
        );
    }
    for (p, dir) in [(mark.from, along), (mark.to, -along)] {
        let tail = p + dir * 0.32;
        ink.linestrip(
            [tail - across * 0.32, p, tail + across * 0.32].map(at),
            AMBER,
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn house() -> Site {
        Site::new(IVec2::new(32, 42), IVec2::splat(2))
    }

    fn passing_cart() -> Survey {
        let mut survey = Survey::default();
        for i in 0..7 {
            let point = Vec2::new(31.5 + i as f32 * 0.5, 43.5);
            survey.observe(0, 5 * i, [(7, point)].into_iter());
        }
        survey
    }

    #[test]
    fn a_street_over_the_wheel_tracks_preserves_the_gap_but_a_stall_closes_it() {
        let survey = passing_cart();
        let wheels = &survey.carts[&7];
        let row = |y| Site::new(IVec2::new(32, y), IVec2::new(2, 1));
        let gap = Crossing {
            lane: Lane::Gap,
            from: Vec2::new(31.5, 43.5),
            to: Vec2::new(34.5, 43.5),
        };
        for wing in [row(42), row(45)] {
            assert!(wheels.through(wing).is_none());
            assert!(!gap.cuts(wing));
        }
        assert!(wheels.through(row(43)).is_some());
        assert!(gap.cuts(row(43)));
    }

    #[test]
    fn only_a_measured_passage_not_a_turnaround_or_a_nearby_house() {
        let mut survey = passing_cart();
        let track = &survey.carts[&7];
        assert_eq!(track.through(house()).unwrap().lane, Lane::Trade);
        assert!(
            track
                .through(Site::new(IVec2::new(32, 41), house().size))
                .is_none()
        );
        survey.observe(0, 31, std::iter::empty());
        assert!(survey.carts.is_empty());
        let mut track = Wheels::default();
        for (tick, x) in [31.8, 32.3, 32.9, 32.3, 31.8].into_iter().enumerate() {
            track.record(tick as u32, Vec2::new(x, 43.2));
        }
        assert!(track.through(house()).is_none());
        track.record(20, Vec2::new(34.4, 43.2));
        assert!(track.through(house()).is_none());
    }

    #[test]
    fn no_tracks_from_a_previous_seat_rewind_departure_or_stalled_cart() {
        for (owner, tick, point) in [
            (1, 31, Vec2::new(34.6, 43.5)),
            (0, 1, Vec2::new(34.6, 43.5)),
            (0, 31, Vec2::new(39.5, 43.5)),
            (0, 30 + SIM_TPS + 1, Vec2::new(34.5, 43.5)),
        ] {
            let mut survey = passing_cart();
            survey.observe(owner, tick, [(7, point)].into_iter());
            assert!(survey.carts[&7].through(house()).is_none());
        }
        // The cart may keep trading on a different route without ever idling.
        let mut survey = passing_cart();
        for step in 1..=30 {
            let point = Vec2::new(34.5, 43.5 + step as f32 * 0.5);
            survey.observe(0, 30 + step * 5, [(7, point)].into_iter());
        }
        assert!(survey.carts[&7].through(house()).is_none());
    }
}
