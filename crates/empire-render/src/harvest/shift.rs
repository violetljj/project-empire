//! Pose from the same pinned, fog-filtered view pair as the actors. The
//! crop bends while a hand is in it, then springs back after that resident
//! takes up an actual load. An assigned worker on the road is not a hand.
use super::{
    Crop, Field,
    station::{self, running, visible},
};
use crate::{
    ReducedEffects,
    actors::ActorMark,
    feedback::Construction,
    look::{CurrentPreset, Preset},
    regiments::BattleReports,
    ruin::StruckDown,
};
use bevy::{mesh::MeshTag, prelude::*};
use empire_client_core::{BattlefieldMap, GraphicsQuality};
use empire_contracts::generated::{ResidentState, ResourceType, SIM_TPS, SeasonId};
use empire_host::runner::{ActorLook, EntityView, WorldView};
use std::collections::HashMap;

#[derive(Clone, Copy, PartialEq, Eq)]
struct Stamp {
    owner: i32,
    observing: bool,
    tick: u32,
}

#[derive(Default)]
struct Brush {
    hands: Vec<(u32, Vec2)>,
    pickup: Option<(u32, Vec2)>,
}

impl Brush {
    fn signal(
        &self,
        tick: f32,
        reach: impl Fn(u32, Vec2) -> Option<(Vec2, u32)>,
    ) -> Option<(Vec2, u32)> {
        if let Some((start, at)) = self.pickup {
            let age = (tick - start as f32).max(0.) / (1.65 * SIM_TPS as f32);
            if age < 1. {
                return Some((at, 32 + (31. * age).round() as u32));
            }
        }
        self.hands
            .iter()
            .filter_map(|&(id, at)| reach(id, at))
            .max_by_key(|&(_, p)| p)
    }
}

// Packed per instance, never per material: phase 14 bits, worker xz 5 each,
// pressure 6 (0 still, 1..31 reaching, 32..63 lifting and recovering), low, live.
// All oscillators complete integer cycles over 128 seconds (wind.wesl).
fn pose(tick: f32, low: bool, action: Option<(Vec2, u32)>) -> u32 {
    let phase = (tick * (128. / SIM_TPS as f32)).round() as u32 & 0x3fff;
    let mut tag = (1 << 31) | (u32::from(low) << 30) | phase;
    if let Some((hand, motion)) = action {
        let cell = |x: f32| ((x.clamp(-1., 1.) + 1.) * 15.5).round() as u32;
        tag |= (cell(hand.x) << 14) | (cell(hand.y) << 19) | (motion << 24);
    }
    tag
}

pub(super) struct Delivery {
    pub crop: Crop,
    job: u32,
    fill: u8,
}

impl Delivery {
    fn held(&self, job: Option<u32>, worker: &EntityView) -> bool {
        job == Some(self.job)
            && worker.carrying == Some(ResourceType::Food)
            && worker.load_percent == self.fill
    }
}

#[derive(Resource, Default)]
pub(super) struct Shift {
    // Worker ID -> actual crop. Traffic still owns all sockets and loads.
    pub(super) loads: HashMap<u32, Delivery>,
    kind: HashMap<u32, Crop>,
    brush: HashMap<u32, Brush>,
    last: Option<Stamp>,
    hands: HashMap<u32, (u32, Vec2)>,
    previous: HashMap<u32, (u32, Vec2)>,
}

impl Shift {
    fn begin(&mut self, now: Stamp) {
        let continuous = self.last.is_some_and(|old| {
            old.owner == now.owner
                && old.observing == now.observing
                && now
                    .tick
                    .checked_sub(old.tick)
                    .is_some_and(|d| d <= SIM_TPS / 3)
        });
        self.last = Some(now);
        self.kind.clear();
        self.previous.clear();
        if !continuous {
            self.loads.clear();
            self.brush.clear();
            self.hands.clear();
        }
        std::mem::swap(&mut self.previous, &mut self.hands);
    }

    fn observe(&mut self, view: &WorldView, owner: i32, alarm: bool) {
        // An order can interrupt the trip, not its contents. Keep a
        // witnessed sheaf on the same back until delivery or a change
        // of cargo. Don't infer a new crop merely from the reservation.
        self.loads.retain(|id, load| {
            let job = view.city_entities.get(id).and_then(|p| p.job);
            visible(view, *id).is_some_and(|w| w.owner_id == owner && load.held(job, w))
        });
        self.brush.retain(|id, b| {
            b.hands.clear();
            !alarm && self.kind.contains_key(id) && running(view, *id)
        });
        for (&id, resident) in &view.city_entities {
            let Some(job) = resident.job else { continue };
            let Some(&crop) = self.kind.get(&job) else {
                continue;
            };
            let Some(worker) = visible(view, id).filter(|e| e.owner_id == owner) else {
                continue;
            };
            let hauling = resident.resident_state == Some(ResidentState::Hauling)
                && worker.carrying == Some(ResourceType::Food);
            if hauling {
                self.loads.entry(id).or_insert(Delivery {
                    job,
                    crop,
                    fill: worker.load_percent,
                });
            }
            if alarm || resident.away || resident.blocked || !running(view, job) {
                continue;
            }
            if hauling {
                // A loaded person in a save, or first seen halfway down
                // the road, cannot trigger a second pickup in the field.
                if let Some(&(last, at)) = self.previous.get(&id)
                    && last == job
                {
                    self.brush.entry(job).or_default().pickup = Some((view.tick, at));
                }
            } else if let Some(post) = station::at(view, worker)
                && let Some(feet) = post.field
            {
                let hand = feet + (post.facing * Vec3::Z).xz() * 0.41;
                self.hands.insert(id, (job, hand));
                self.brush.entry(job).or_default().hands.push((id, feet));
            }
        }
    }
}

type Lighting<'w> = (
    Option<Res<'w, BattlefieldMap>>,
    Res<'w, CurrentPreset>,
    Res<'w, ReducedEffects>,
    Res<'w, GraphicsQuality>,
);
type Standing = (With<ActorMark>, Without<Construction>, Without<StruckDown>);

pub(super) fn tend(
    reports: Res<BattleReports>,
    reach: super::reach::Reach,
    (map, preset, reduced, quality): Lighting,
    standing: Query<(), Standing>,
    mut fields: Query<(Ref<Field>, &mut MeshTag)>,
    mut shift: ResMut<Shift>,
) {
    let restart = reports.reloaded || map.is_none_or(|f| f.is_changed());
    let Some((pair, player)) = reports
        .sample
        .as_ref()
        .and_then(|s| Some((s, s.current.player_view.as_ref()?)))
        .filter(|_| !fields.is_empty())
    else {
        if shift.last.is_some() {
            *shift = default();
        }
        for (_, mut tag) in &mut fields {
            tag.set_if_neq(MeshTag::new(0));
        }
        return;
    };
    let view = &pair.current;
    let owner = player.player_id;
    let stamp = Stamp {
        owner,
        observing: view.observing,
        tick: view.tick,
    };
    if restart {
        *shift = default();
    }
    let still =
        reduced.0 || preset.0 == Preset::WinterNight || player.season == Some(SeasonId::Winter);
    if shift.last != Some(stamp) || fields.iter().any(|(part, _)| part.is_added()) {
        shift.begin(stamp);
        for (part, _) in fields.iter() {
            if standing.contains(part.root)
                && visible(view, part.id)
                    .is_some_and(|e| e.owner_id == owner && e.look != ActorLook::Cold)
                && view
                    .city_entities
                    .get(&part.id)
                    .and_then(|c| c.defaults)
                    .is_some_and(|j| j.resource == ResourceType::Food)
            {
                shift.kind.insert(part.id, part.crop);
            }
        }
        shift.observe(
            view,
            owner,
            still || player.own_entities.iter().any(|e| e.town_bell_active),
        );
    }
    let tick = (pair.previous.tick as f32).lerp(view.tick as f32, pair.alpha);
    for (part, mut tag) in &mut fields {
        let next = if still || !standing.contains(part.root) || visible(view, part.id).is_none() {
            0
        } else {
            let hand = shift
                .brush
                .get(&part.id)
                .and_then(|b| b.signal(tick, |id, at| reach.contact(visible(view, id)?, at)));
            pose(tick, *quality == GraphicsQuality::Low, hand)
        };
        tag.set_if_neq(MeshTag::new(next));
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_diverted_delivery_keeps_the_witnessed_sheaf_not_a_later_load() {
        let sheaf = Delivery {
            job: 9,
            crop: Crop::Grain,
            fill: 80,
        };
        let mut carrier = EntityView {
            carrying: Some(ResourceType::Food),
            load_percent: 80,
            ..default()
        };
        assert!(sheaf.held(Some(9), &carrier));
        carrier.activity = empire_contracts::generated::DesktopEntityActivity::Move;
        assert!(sheaf.held(Some(9), &carrier));
        assert!(!sheaf.held(Some(5), &carrier));
        carrier.load_percent = 90;
        assert!(!sheaf.held(Some(9), &carrier));
        carrier.load_percent = 80;
        carrier.carrying = None;
        assert!(!sheaf.held(Some(9), &carrier));
    }

    #[test]
    fn pause_wrap_and_lift_use_independent_bits() {
        let t = (128 * SIM_TPS) as f32;
        let busy = Brush {
            hands: Vec::new(),
            pickup: Some((t as u32, Vec2::new(-1., 1.))),
        };
        let resting = |_, _| None;
        let start = pose(t, true, busy.signal(t, resting));
        assert_eq!(start, pose(0., true, busy.signal(t, resting)));
        assert_eq!((start >> 14) & 31, 0);
        assert_eq!((start >> 19) & 31, 31);
        assert_eq!((start >> 24) & 63, 32);
        assert_eq!(start >> 30, 3);
        assert!(busy.signal(t + 2. * SIM_TPS as f32, resting).is_none());
        assert_ne!(pose(t, false, None), 0);
    }

    #[test]
    fn pickup_marks_its_actual_furrow_then_hands_control_back_to_the_strongest_reach() {
        let mut field = Brush {
            hands: vec![(7, Vec2::X), (9, Vec2::NEG_Y)],
            pickup: Some((50, Vec2::NEG_X)),
        };
        let reach = |id, at| Some((at, if id == 7 { 28 } else { 12 }));
        assert_eq!(field.signal(50., reach), Some((Vec2::NEG_X, 32)));
        assert_eq!(field.signal(90., reach), Some((Vec2::X, 28)));
        assert_eq!(field.signal(90., |_, _| None), None);
        field.hands.clear();
        assert_eq!(field.signal(90., reach), None);
    }

    #[test]
    fn an_old_hand_cannot_start_a_lift_on_rewind_change_of_seat_or_a_long_gap() {
        let last = Stamp {
            tick: 50,
            owner: 1,
            observing: false,
        };
        for now in [
            Stamp { tick: 49, ..last },
            Stamp { owner: 2, ..last },
            Stamp {
                observing: true,
                ..last
            },
            Stamp { tick: 100, ..last },
        ] {
            let mut shift = Shift::default();
            shift.begin(last);
            shift.hands.insert(9, (2, Vec2::Y));
            shift.brush.insert(2, Brush::default());
            shift.begin(now);
            assert!(shift.previous.is_empty() && shift.brush.is_empty());
        }
    }
}
