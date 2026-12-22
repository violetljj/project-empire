//! A cursor endpoint is not a soldier's destination. Only follow a new
//! visible slot while that unit is still trying to reach that same slot.
use super::*;

pub(super) struct RankWatch {
    last_tick: u32,
    ranks: Vec<Rank>,
}

struct Rank {
    id: u32,
    origin: Vec2,
    prior: Option<Vec2>,
    assigned: Option<Vec2>,
}

fn current_slot(frame: &WorldView, id: u32) -> Option<Vec2> {
    let route = frame.routes.get(&id)?;
    if !route.has_current {
        return None;
    }
    route.points.first().copied()
}

impl RankWatch {
    pub(super) fn new(frame: &WorldView, origins: Vec<(u32, Vec2)>) -> Self {
        Self {
            last_tick: frame.tick,
            ranks: origins
                .into_iter()
                .map(|(id, origin)| Rank {
                    id,
                    origin,
                    prior: current_slot(frame, id),
                    assigned: None,
                })
                .collect(),
        }
    }

    pub(super) fn observe(&mut self, frame: &WorldView, elapsed: u32) -> usize {
        if self.last_tick == frame.tick {
            return self.ranks.len();
        }
        self.last_tick = frame.tick;
        let Some(seat) = &frame.player_view else {
            return 0;
        };
        self.ranks.retain_mut(|rank| {
            let Ok(i) = seat.own_entities.binary_search_by_key(&rank.id, |e| e.id) else {
                return false;
            };
            let e = &seat.own_entities[i];
            if e.hp <= 0
                || e.garrisoned_in_id.is_some()
                || e.target_entity_id.is_some()
                || e.attack_cooldown_ticks > 0
            {
                return false;
            }
            let position = Vec2::new(e.x as f32, e.y as f32) / 1000.;
            let slot = if e.action == EntityActionState::Moving {
                current_slot(frame, rank.id)
            } else {
                None
            };
            rank.continuing(position, slot, elapsed)
        });
        self.ranks.len()
    }
}

impl Rank {
    fn continuing(&mut self, position: Vec2, slot: Option<Vec2>, elapsed: u32) -> bool {
        if self.origin.distance_squared(position) >= 0.0625 {
            return false;
        }
        if self.assigned.is_none() {
            // Leave time for the local command to enter the simulation.
            // Don't attribute an old route, or a late unrelated one, to it.
            if elapsed > SIM_TPS / 2 {
                return false;
            }
            if slot.is_none() || slot == self.prior {
                return true;
            }
            self.assigned = slot;
        }
        slot == self.assigned && slot.is_some_and(|p| p.distance_squared(position) > 4.)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rank() -> Rank {
        Rank {
            id: 7,
            origin: Vec2::ZERO,
            prior: Some(Vec2::Y * 6.0),
            assigned: None,
        }
    }

    #[test]
    fn require_a_new_persistent_slot_not_the_cursor_or_an_old_order() {
        let mut r = rank();
        let slot = Some(Vec2::X * 4.0);
        assert!(r.continuing(Vec2::ZERO, r.prior, 1));
        assert!(r.continuing(Vec2::ZERO, slot, 3));
        assert!(r.continuing(Vec2::ZERO, slot, 60));
        assert!(!r.continuing(Vec2::ZERO, None, 60));
        assert!(!r.continuing(Vec2::ZERO, r.prior, 60));
        assert!(!r.continuing(Vec2::X * 0.25, slot, 60));
        assert!(!rank().continuing(Vec2::ZERO, Some(Vec2::X * 2.), 2));
        assert!(!rank().continuing(Vec2::ZERO, slot, 60));
    }

    #[test]
    fn a_halted_shooting_absent_or_retasked_member_is_not_a_blocked_rank() {
        use empire_host::{SimSpeed, blackwood, input::routes::UnitRoute};
        use std::sync::Arc;

        let pack = std::fs::read(concat!(
            env!("CARGO_MANIFEST_DIR"),
            "/../empire-client/src/host/registry.generated.json"
        ))
        .unwrap();
        let (host, _) = blackwood::spawn(&pack, SimSpeed::Normal, true).unwrap();
        let mut frame = host.sample_view().current.as_ref().clone();
        let seat = frame.player_view.as_ref().unwrap();
        let index = seat
            .own_entities
            .iter()
            .position(|a| seat.resolved_defs[&a.def_id].locomotion.is_some())
            .unwrap();
        let unit = &seat.own_entities[index];
        let id = unit.id;
        let origin = Vec2::new(unit.x as f32, unit.y as f32) / 1000.;
        for case in ["stuck", "halt", "fire", "kill", "task", "fog", "load"] {
            frame.tick = 0;
            frame.routes.clear();
            let mut watch = RankWatch::new(&frame, vec![(id, origin)]);
            let unit = &mut Arc::make_mut(frame.player_view.as_mut().unwrap()).own_entities[index];
            unit.hp = 10;
            unit.attack_cooldown_ticks = 0;
            unit.target_entity_id = None;
            unit.garrisoned_in_id = None;
            unit.action = EntityActionState::Moving;
            frame.routes.insert(
                id,
                UnitRoute {
                    has_current: true,
                    points: vec![origin + 6. * Vec2::Y],
                    ..Default::default()
                },
            );
            frame.tick = 2;
            assert_eq!(watch.observe(&frame, 2), 1);
            let unit = &mut Arc::make_mut(frame.player_view.as_mut().unwrap()).own_entities[index];
            match case {
                "halt" => unit.action = EntityActionState::Idle,
                "fire" => unit.attack_cooldown_ticks = 10,
                "kill" => unit.hp = 0,
                "task" => frame.routes.get_mut(&id).unwrap().points[0] += Vec2::X,
                "fog" => frame.routes.get_mut(&id).unwrap().has_current = false,
                "load" => unit.garrisoned_in_id = Some(99),
                _ => {}
            }
            frame.tick = SIM_TPS * 3;
            assert_eq!(
                watch.observe(&frame, frame.tick),
                usize::from(case == "stuck"),
                "{case}"
            );
        }
    }
}
