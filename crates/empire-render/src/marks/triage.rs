//! Screen-space triage for the thin rules above wounded actors. Keep the
//! inspection target precise, never float a bar over a different fighter.
use bevy::prelude::*;
use std::cmp::Reverse;

pub(super) fn opacity(hp: i32, since: f32, focused: bool, building: bool) -> f32 {
    if focused {
        return 1.;
    }
    let hold = if building {
        2.4
    } else if hp < 250 {
        1.6
    } else {
        0.62
    };
    0.83 * (1. - ((since - hold) / 0.48).clamp(0., 1.))
}

#[derive(Clone, Copy, Default)]
pub(super) struct Bar {
    pub id: u32,
    pub centre: Vec3,
    pub screen: Vec2,
    pub length: f32,
    pub hp: i32,
    pub tail: f32,
    pub strength: f32,
    pub pin: bool,
    pub hover: bool,
    pub selected: bool,
    pub building: bool,
}

#[derive(Default)]
pub(super) struct Layout {
    size: Vec2,
    pixels: f32,
    offers: Vec<Bar>,
    shown: Vec<Bar>,
    busy: bool,
}

impl Layout {
    pub fn begin(&mut self, lens: (&GlobalTransform, &Camera, &Projection)) {
        self.size = lens.1.logical_viewport_size().unwrap_or_default();
        self.pixels = 1.38 / super::contact::Rim::new(Some(lens)).width.max(0.001);
        self.offers.clear();
    }

    pub fn offer(&mut self, bar: Bar) {
        if bar.screen.cmpge(Vec2::ZERO).all() && bar.screen.cmple(self.size).all() {
            self.offers.push(bar);
        }
    }

    pub fn choose(&mut self) -> &[Bar] {
        // Separate thresholds: don't rearrange a fight as the eighth
        // wounded soldier briefly ducks behind a tree or leaves the view.
        self.busy = self.offers.len() >= if self.busy { 5 } else { 8 };
        let held = |b: &Bar| self.shown.iter().any(|old| old.id == b.id);
        let heavy = |b: &Bar| b.tail - b.hp as f32 >= 88.;
        self.offers.sort_unstable_by_key(|b| {
            Reverse((
                b.hover,
                b.pin,
                b.hp < 250,
                b.selected,
                b.building,
                held(b),
                b.hp < 500,
                heavy(b),
                Reverse(b.hp),
                Reverse(b.id),
            ))
        });
        let air = (self.size.y / 900.).clamp(0.8, 1.6);
        let mut count = 0;
        // Only eight incumbents at most. Replace last frame's choices
        // outright: a despawn or loss of sight never leaves a ghost bar.
        let mut chosen = [Bar::default(); 8];
        for b in &self.offers {
            if count == chosen.len() || (self.busy && !b.pin && count >= 5) {
                break;
            }
            let keep = held(b);
            if self.busy && !(b.pin || b.building || b.hp < 500 || heavy(b) || keep) {
                continue;
            }
            let gap = if b.pin || !self.busy {
                Vec2::new(12., 13.)
            } else {
                Vec2::new(78., 49.) * air * if keep { 0.8 } else { 1. }
            };
            if chosen[..count].iter().any(|old| {
                let delta = (b.screen - old.screen).abs();
                delta.y < gap.y && delta.x < gap.x + 0.5 * (b.length + old.length) * self.pixels
            }) {
                continue;
            }
            chosen[count] = *b;
            count += 1;
        }
        self.shown.clear();
        self.shown.extend_from_slice(&chosen[..count]);
        &self.shown
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn ranks() -> Layout {
        let mut l = Layout {
            size: Vec2::new(1920., 1080.),
            pixels: 60.,
            ..default()
        };
        for id in 0..96 {
            l.offer(Bar {
                id,
                hp: 320,
                length: 0.5,
                screen: Vec2::new(100. + 40. * (id % 12) as f32, 100. + 25. * (id / 12) as f32),
                selected: true,
                ..default()
            });
        }
        l
    }

    #[test]
    fn a_volley_is_not_a_wall_of_labels_and_hover_wins_a_tie() {
        let mut l = ranks();
        l.offers[63].hp = 20;
        assert_eq!(l.choose()[0].id, 63);
        assert!(l.shown.len() <= 5);
        l.offers.reverse();
        let b = l.offers.iter_mut().find(|b| b.id == 64).unwrap();
        b.screen -= Vec2::X * 40.;
        b.hover = true;
        b.pin = true;
        assert_eq!(l.choose()[0].id, 64);
        assert!(!l.shown.iter().any(|b| b.id == 63));
        l.offers.clear();
        assert!(l.choose().is_empty());
    }

    #[test]
    fn offscreen_and_light_hits_do_not_fill_a_melee() {
        let mut l = ranks();
        for b in &mut l.offers {
            b.hp = 900;
        }
        l.offer(Bar {
            screen: Vec2::splat(-20.),
            hover: true,
            ..default()
        });
        assert!(l.choose().is_empty());
        l.offers[0].tail = 1000.;
        assert_eq!(l.choose().len(), 1);
        assert_eq!(opacity(900, 1.2, false, false), 0.);
        assert_eq!(opacity(900, f32::INFINITY, true, false), 1.);
        assert!(opacity(240, 1.2, false, false) > 0.);
    }
}
