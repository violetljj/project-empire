use std::collections::BTreeSet;

use empire_contracts::generated::{
    DesktopHudActionKind as Kind, ResidentState, SimCommand, SimCommandDraftRole as Role, Vec2i,
};
use empire_sim::engine::VisibleEntityView;

use super::{CommandCard, HudAction};

const WORKPLACE_RADIUS: i32 = 6_000;

impl CommandCard<'_> {
    pub(super) fn drafts(&mut self, selected: &[&VisibleEntityView]) {
        let owner = self.view.player_id;
        let city = &self.frame.city_entities;
        let mut residents = Vec::new();
        let mut workplace = None;
        let mut disband = BTreeSet::new();
        for actor in selected.iter().filter(|e| e.owner_id == owner && e.hp > 0) {
            let Some(detail) = city.get(&actor.id) else {
                continue;
            };
            if let Some(group) = detail.draft_group_id {
                disband.insert(group);
            }
            if detail.resident_state.is_some()
                && detail.draft_group_id.is_none()
                && detail.resident_state != Some(ResidentState::Sheltered)
            {
                residents.push(Vec2i {
                    x: actor.x,
                    y: actor.y,
                });
            }
            if detail.workers.is_some() && workplace.is_none() {
                workplace = Some(Vec2i {
                    x: actor.x,
                    y: actor.y,
                });
            }
        }
        let area = if let Some(center) = workplace {
            // The existing simulation command raises a crew by area around the selected workplace.
            let mut available = false;
            for actor in &self.view.own_entities {
                let dx = i64::from(actor.x) - i64::from(center.x);
                let dy = i64::from(actor.y) - i64::from(center.y);
                if dx * dx + dy * dy > i64::from(WORKPLACE_RADIUS).pow(2) || actor.hp <= 0 {
                    continue;
                }
                if let Some(detail) = city.get(&actor.id) {
                    if let Some(group) = detail.draft_group_id {
                        disband.insert(group);
                    } else if detail.resident_state.is_some()
                        && detail.resident_state != Some(ResidentState::Sheltered)
                    {
                        available = true;
                    }
                }
            }
            Some((center, WORKPLACE_RADIUS, available))
        } else {
            residents.first().map(|center| {
                let radius = residents
                    .iter()
                    .map(|at| at.x.abs_diff(center.x) + at.y.abs_diff(center.y))
                    .max()
                    .unwrap_or(0)
                    .max(1) as i32;
                (center.clone(), radius, true)
            })
        };
        if let Some((center, radius, enabled)) = area {
            for (key, label, role) in [
                ("militia", "征召民兵", Role::Militia),
                ("repair", "征召修墙队", Role::Repair),
            ] {
                self.offer(
                    format!("draft/{key}"),
                    Kind::Draft,
                    label,
                    enabled,
                    None,
                    HudAction::Command(SimCommand::Draft {
                        player_id: owner,
                        center: center.clone(),
                        radius,
                        role,
                        queued: None,
                    }),
                );
            }
        }
        for group in disband {
            self.offer(
                format!("disband/{group}"),
                Kind::Draft,
                "解散征召队",
                true,
                None,
                HudAction::Command(SimCommand::Disband {
                    player_id: owner,
                    draft_group_id: group,
                    queued: None,
                }),
            );
        }
    }
}

#[cfg(test)]
#[test]
fn town_centre_omits_resident_training_and_draft_actions_resolve() {
    use std::sync::Arc;

    use empire_contracts::generated::{DesktopHudActionRequest, RulesetId};
    use empire_sim::engine::Engine;

    use crate::{
        EngineRunner, blackwood,
        hud::{CancelGate, HudState},
        runner::{SimRunner, WorldView},
    };

    let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
    config.ruleset = Some(RulesetId::DesktopV1);
    let mut runner = EngineRunner::new(Engine::new_live(Arc::new(registry), config).unwrap(), 0);
    let world = runner.engine().world();
    let own = |def: &str| {
        world
            .entities
            .iter()
            .find(|e| e.owner_id == 0 && e.def_id == def)
            .unwrap()
            .id
    };
    let (center, resident) = (own("town_center"), own("villager"));
    runner.tick(&[]);
    let read = |runner: &EngineRunner, selected| {
        let mut frame = WorldView {
            tick: runner.engine().world().tick,
            ..Default::default()
        };
        runner.write_view(&mut frame);
        HudState::for_frame(&frame, &[selected], None).unwrap()
    };
    let card = read(&runner, center);
    assert!(
        card.payload()
            .actions
            .iter()
            .all(|a| a.id != format!("train/{center}/villager"))
    );
    let card = read(&runner, resident);
    for (id, role) in [
        ("draft/militia", Role::Militia),
        ("draft/repair", Role::Repair),
    ] {
        let button = card.payload().actions.iter().find(|a| a.id == id).unwrap();
        assert_eq!(button.kind, Kind::Draft);
        let command = card.resolve_hotkey(button.hotkey.as_deref().unwrap());
        assert!(
            matches!(command, Some(HudAction::Command(SimCommand::Draft { role: actual, .. })) if *actual == role)
        );
    }
    let resolve = |card: &HudState, id: &str| match card.resolve(
        &DesktopHudActionRequest {
            action_id: id.into(),
            slot: None,
            name: None,
        },
        &mut CancelGate::default(),
    ) {
        Some(HudAction::Command(command)) => command.clone(),
        _ => panic!("missing action {id}"),
    };
    runner.tick(&[resolve(&card, "draft/repair")]);
    let card = read(&runner, resident);
    let disband = card
        .payload()
        .actions
        .iter()
        .find(|a| a.id.starts_with("disband/"))
        .unwrap();
    assert!(matches!(
        resolve(&card, &disband.id),
        SimCommand::Disband { player_id: 0, .. }
    ));
}
