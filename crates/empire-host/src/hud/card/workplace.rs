use empire_contracts::generated::{DesktopHudActionKind, SimCommand, WorkPriority};
use empire_sim::engine::VisibleEntityView;

use super::{CommandCard, HudAction};

impl CommandCard<'_> {
    pub(super) fn workplace(&mut self, selected: &[&VisibleEntityView]) {
        let [building] = selected else { return };
        let building_id = building.id;
        let player_id = self.view.player_id;
        let Some(city) = self.frame.city_entities.get(&building_id) else {
            return;
        };
        let Some((workers, maximum)) = city.workers.as_ref().zip(city.max_worker_slots) else {
            return;
        };
        let slots = workers.slots;
        let priority = workers.priority;
        let recipe = city.defaults;
        let mut offer = |suffix: String, label: &str, command| {
            self.offer(
                format!("workers/{building_id}/{suffix}"),
                DesktopHudActionKind::Workplace,
                label,
                true,
                None,
                HudAction::Command(command),
            );
        };
        if slots > 0 {
            offer(
                format!("slots/{}", slots - 1),
                "减少一个工位",
                SimCommand::SetWorkerSlots {
                    player_id,
                    building_id,
                    slots: slots - 1,
                    queued: None,
                },
            );
        }
        if slots < maximum {
            offer(
                format!("slots/{}", slots + 1),
                "增加一个工位",
                SimCommand::SetWorkerSlots {
                    player_id,
                    building_id,
                    slots: slots + 1,
                    queued: None,
                },
            );
        }
        for (key, label, priority) in [
            ("low", "低优先级", WorkPriority::Low),
            ("normal", "普通优先级", WorkPriority::Normal),
            ("high", "高优先级", WorkPriority::High),
        ] {
            offer(
                format!("priority/{key}"),
                label,
                SimCommand::SetWorkPriority {
                    player_id,
                    building_id,
                    priority,
                    queued: None,
                },
            );
        }
        let Some(defaults) = recipe else { return };
        let mut orders = Vec::new();
        if priority != defaults.priority {
            orders.push(SimCommand::SetWorkPriority {
                player_id,
                building_id,
                priority: defaults.priority,
                queued: None,
            });
        }
        if slots != defaults.slots {
            orders.push(SimCommand::SetWorkerSlots {
                player_id,
                building_id,
                slots: defaults.slots,
                queued: None,
            });
            // Release surplus posts before raising their priority; restore
            // normal priority before reopening a formerly preferred site.
            if slots > defaults.slots {
                orders.reverse();
            }
        }
        if !orders.is_empty() {
            self.offer(
                format!("workers/{building_id}/defaults"),
                DesktopHudActionKind::Workplace,
                "恢复默认工位与优先级",
                true,
                None,
                HudAction::Commands(orders),
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use super::*;
    use crate::{
        EngineRunner, blackwood,
        hud::{CancelGate, HudContext, HudState},
        runner::{SimRunner, WorldView},
    };
    use empire_contracts::{
        generated::{DesktopHudActionRequest, RevealMode, RulesetId},
        map::MapEntityPlacement,
    };
    use empire_sim::engine::Engine;

    fn frame(runner: &EngineRunner) -> WorldView {
        let mut frame = WorldView {
            tick: runner.engine().world().tick,
            ..WorldView::default()
        };
        runner.write_view(&mut frame);
        frame
    }

    fn click(hud: &HudState, building: u32, suffix: &str) -> Option<SimCommand> {
        let request = DesktopHudActionRequest {
            action_id: format!("workers/{building}/{suffix}"),
            slot: None,
            name: None,
        };
        match hud.resolve(&request, &mut CancelGate::default())? {
            HudAction::Command(order) => Some(order.clone()),
            _ => None,
        }
    }

    #[test]
    fn workplace_buttons_respect_owner_slot_limits_and_submit_real_changes() {
        let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.reveal_mode = Some(RevealMode::Visible);
        for seat in &mut config.players {
            seat.is_ai = false;
        }
        let mut engine = Engine::new_live(Arc::new(registry), config).unwrap();
        let [farm, enemy] = [0, 1].map(|owner| {
            engine
                .world_mut()
                .spawn_entity_at_tile(
                    &MapEntityPlacement {
                        def_id: "farm".into(),
                        owner_id: owner,
                        tile_x: 10 + owner * 5,
                        tile_y: 10,
                        facing_milli_deg: 0,
                        footprint_tiles_x: None,
                        footprint_tiles_y: None,
                    },
                    true,
                )
                .unwrap()
        });
        let mut runner = EngineRunner::new(engine, 0);
        runner.tick(&[]);
        let initial = frame(&runner);
        let maximum = initial.city_entities[&farm].max_worker_slots.unwrap();
        let wrong = HudState::for_frame(&initial, &[enemy], None).unwrap();
        assert!(
            wrong
                .payload()
                .actions
                .iter()
                .all(|a| a.kind != DesktopHudActionKind::Workplace)
        );
        let locked = HudState::for_frame(
            &initial,
            &[farm],
            Some(HudContext {
                read_only: true,
                ..Default::default()
            }),
        )
        .unwrap();
        assert!(click(&locked, farm, "priority/low").is_none());
        let active = HudState::for_frame(&initial, &[farm], None).unwrap();
        for key in ["low", "normal", "high"] {
            assert!(
                matches!(click(&active, farm, &format!("priority/{key}")), Some(SimCommand::SetWorkPriority { building_id, .. }) if building_id == farm)
            );
        }
        runner.tick(&[click(&active, farm, "priority/low").unwrap()]);
        // Each click resolves against the fresh command card; old and forged slot values are rejected.
        for bound in [0, maximum] {
            loop {
                let latest = frame(&runner);
                let hud = HudState::for_frame(&latest, &[farm], None).unwrap();
                let workers = hud.payload().selection[0].workers.as_ref().unwrap();
                assert_eq!(workers.priority, WorkPriority::Low);
                assert!(click(&hud, farm, &format!("slots/{}", workers.slots)).is_none());
                if workers.slots == bound {
                    let outside = if bound == 0 { -1 } else { maximum + 1 };
                    assert!(click(&hud, farm, &format!("slots/{outside}")).is_none());
                    break;
                }
                let next = workers.slots + (bound - workers.slots).signum();
                runner.tick(&[click(&hud, farm, &format!("slots/{next}")).unwrap()]);
                assert_eq!(
                    frame(&runner).city_entities[&farm]
                        .workers
                        .as_ref()
                        .unwrap()
                        .slots,
                    next
                );
            }
        }
        let restore = DesktopHudActionRequest {
            action_id: format!("workers/{farm}/defaults"),
            slot: None,
            name: None,
        };
        let resolve_default = |f: &WorldView| {
            let hud = HudState::for_frame(f, &[farm], None).unwrap();
            hud.resolve(&restore, &mut CancelGate::default()).cloned()
        };
        assert!(resolve_default(&initial).is_none());
        let Some(HudAction::Commands(orders)) = resolve_default(&frame(&runner)) else {
            panic!("changed site can restore its own recipe")
        };
        runner.tick(&orders);
        let restored = frame(&runner);
        let updated = restored.city_entities[&farm].workers.as_ref().unwrap();
        let old = initial.city_entities[&farm].workers.as_ref().unwrap();
        assert_eq!((updated.slots, updated.priority), (old.slots, old.priority));
        assert!(resolve_default(&restored).is_none());
    }
}
