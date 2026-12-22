use super::{Journal, Kind};
use empire_contracts::generated::SIM_TPS;
use empire_sim::{engine::World, rules::FlagObservation};

#[derive(Clone, Copy, Default)]
pub(super) struct Flag {
    seen: Option<FlagObservation>,
    last_tick: u32,
    defense: Option<Defense>,
}

#[derive(Clone, Copy)]
struct Defense {
    witness: u32,
    contested: u32,
    safe: u32,
}

impl Flag {
    /// A defense needs continuous local evidence from the same participant.
    /// A passing opponent, a brief loss of vision or a save/load boundary may
    /// cancel a credit, but must never be used to invent one.
    fn defended(&mut self, flag: FlagObservation, guard: Option<u32>) -> bool {
        let Some(id) = guard else {
            self.defense = None;
            return false;
        };
        if self.defense.is_some_and(|d| d.witness != id) {
            self.defense = None;
        }
        if flag.contested {
            let d = self.defense.get_or_insert(Defense {
                witness: id,
                contested: 0,
                safe: 0,
            });
            if d.safe != 0 {
                d.contested = 0;
                d.safe = 0;
            }
            d.contested = d.contested.saturating_add(1);
            return false;
        }
        let Some(d) = &mut self.defense else {
            return false;
        };
        if d.contested < SIM_TPS {
            self.defense = None;
            return false;
        }
        // A force can be moving through the circle instead of attempting
        // a capture. Wait for it to leave before calling this a defense.
        if flag.hostile_present {
            d.safe = 0;
            return false;
        }
        d.safe += 1;
        if d.safe < 2 * SIM_TPS {
            return false;
        }
        self.defense = None;
        true
    }

    fn update(
        &mut self,
        tick: u32,
        now: Option<FlagObservation>,
        seat: i32,
        guard: Option<u32>,
    ) -> Option<Kind> {
        let earlier = self
            .seen
            .take()
            .filter(|_| self.last_tick.checked_add(1) == Some(tick));
        self.seen = now;
        self.last_tick = tick;
        let (Some(old), Some(new)) = (earlier, now) else {
            self.defense = None;
            return None;
        };
        let me = Some(seat);
        if old.controller != new.controller {
            self.defense = None;
            if new.controller == me {
                return Some(Kind::Gained);
            }
            if old.controller == me {
                return Some(Kind::Lost);
            }
        } else if new.owner != old.owner && new.owner == me {
            self.defense = None;
            return Some(Kind::Deed);
        } else if new.controller == me && self.defended(new, guard) {
            return Some(Kind::Defended);
        }
        None
    }
}

impl Journal {
    pub(super) fn holdings(&mut self, w: &World, seat: i32) {
        let Some(map) = w.map.territory.as_ref() else {
            return;
        };
        self.flags.resize(map.regions.len(), Flag::default());
        for (i, region) in map.regions.iter().enumerate() {
            let sight = w.witnessed_flag(seat, i);
            let witness = sight
                .filter(|s| s.controller == Some(seat))
                .and_then(|_| w.local_flag_witness(seat, i));
            let Some(kind) = self.flags[i].update(w.tick, sight, seat, witness.map(|(id, _)| id))
            else {
                continue;
            };
            let at = Some([
                region.capture_tile.x * 1000 + 500,
                region.capture_tile.y * 1000 + 500,
            ]);
            let label = &region.name;
            let title = match kind {
                Kind::Gained | Kind::Defended => {
                    let prefix = if kind == Kind::Defended {
                        "守住"
                    } else {
                        "夺得"
                    };
                    let who = witness
                        .map(|(id, name)| format!(" · 旗下{name} #{id}"))
                        .unwrap_or_default();
                    format!("{prefix}{label}{who}")
                }
                Kind::Lost => format!("失去{label}实控权"),
                Kind::Deed => format!("{label}归入我方领土"),
                _ => continue,
            };
            self.record(w.tick.saturating_sub(1), kind, title, at);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    const MINE: FlagObservation = FlagObservation {
        owner: None,
        controller: Some(0),
        contested: false,
        hostile_present: false,
    };
    const PRESSURE: FlagObservation = FlagObservation {
        contested: true,
        hostile_present: true,
        ..MINE
    };
    const MOVING: FlagObservation = FlagObservation {
        hostile_present: true,
        ..MINE
    };

    fn contest() -> Flag {
        let mut f = Flag::default();
        assert_eq!(f.update(0, Some(MINE), 0, Some(5)), None);
        for t in 1..=SIM_TPS {
            assert_eq!(f.update(t, Some(PRESSURE), 0, Some(5)), None);
        }
        f
    }

    #[test]
    fn a_named_defender_must_remain_until_opponents_have_cleared_the_flag() {
        let mut f = contest();
        let depart = SIM_TPS + 8;
        for t in SIM_TPS + 1..=depart {
            assert_eq!(f.update(t, Some(MOVING), 0, Some(5)), None);
        }
        for t in depart + 1..=depart + 3 * SIM_TPS {
            let result = f.update(t, Some(MINE), 0, Some(5));
            assert_eq!(
                result,
                (t == depart + 2 * SIM_TPS).then_some(Kind::Defended)
            );
        }
    }

    #[test]
    fn no_credit_for_replacements_missing_sight_brief_or_unobserved_attacks() {
        for (offset, sight, witness, expected) in [
            (1, None, Some(5), None),
            (1, Some(MINE), None, None),
            (1, Some(MINE), Some(7), None),
            (2, Some(MINE), Some(5), None),
            (
                1,
                Some(FlagObservation {
                    controller: Some(1),
                    ..MINE
                }),
                None,
                Some(Kind::Lost),
            ),
            (
                1,
                Some(FlagObservation {
                    owner: Some(0),
                    ..MINE
                }),
                Some(5),
                Some(Kind::Deed),
            ),
        ] {
            let mut f = contest();
            let now = SIM_TPS + offset;
            assert_eq!(f.update(now, sight, 0, witness), expected);
            for t in now + 1..=now + 4 * SIM_TPS {
                assert_ne!(f.update(t, Some(MINE), 0, Some(5)), Some(Kind::Defended));
            }
        }
        let mut f = Flag::default();
        for t in 0..=5 * SIM_TPS {
            let view = if t < SIM_TPS { PRESSURE } else { MINE };
            assert_eq!(f.update(t, Some(view), 0, Some(5)), None);
        }
    }
}
