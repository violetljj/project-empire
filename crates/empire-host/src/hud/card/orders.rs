//! Issue one ordinary command. The simulation expands each selected regiment
//! separately; a formation is never a request to merge several companies.
use std::collections::BTreeMap;

use empire_contracts::generated::FormationType;

use super::{
    BTreeSet, CombatStance, CommandCard, DesktopHudAction, EntityActionState, EntityKind,
    HudAction, Kind, SimCommand, TargetOrder, VisibleEntityView, tagged,
};

pub(super) fn refill_note(
    view: &empire_sim::engine::PlayerView,
    hint: &empire_sim::regiments::ReinforcementHint,
) -> String {
    use empire_sim::regiments::RefillBlock as Block;
    let reason = match hint.blocked {
        None => return format!("立即补入 {} 人", hint.count),
        Some(Block::Unavailable) => "暂不可补员",
        Some(Block::Refit) => "改装后暂不可补员",
        Some(Block::Population) => "人口已满，先增建住宅",
        Some(Block::Arms) => "军备不足，先恢复加工",
        Some(Block::Stock) => "库存不足以补入一人",
        Some(Block::Livestock) => "可用牲畜不足",
        Some(Block::Camp) => "尚无可供本队补员的营地",
        Some(Block::CheckFlag) => "先侦察营地所属地区的旗位",
        Some(Block::Occupation) => "地区须归我且由我方控制",
        Some(Block::Outside) => "整队靠近营地",
        Some(Block::Scattered) => "仍有队员在营地范围外",
        Some(Block::Sheltered) => "先让驻入建筑的队员出营",
        Some(Block::NoSpace) => "营地周围无补员空位",
    };
    let camp = hint
        .camp
        .and_then(|id| view.own_entities.iter().find(|e| e.id == id));
    let name = camp
        .and_then(|e| view.resolved_defs.get(&e.def_id))
        .map(|def| &def.display_name);
    name.map_or_else(|| reason.to_owned(), |name| format!("{reason} · {name}"))
}

impl CommandCard<'_> {
    pub(super) fn field_orders(&mut self, selected: &[&VisibleEntityView]) {
        let view = self.view;
        let player_id = view.player_id;
        let mut armed = false;
        let mut ground_weapon = false;
        let mut patrol = false;
        let mut soldiers = Vec::new();
        let mut companies = BTreeSet::new();
        let mut affected = Vec::new();
        // HudState already restricted the selection to living local entities.
        for &e in selected {
            let Some(def) = view.resolved_defs.get(&e.def_id) else {
                continue;
            };
            if e.garrisoned_in_id.is_some()
                || def.kind != EntityKind::Unit
                || def.combat.as_ref().is_none_or(|c| c.weapons.is_empty())
            {
                continue;
            }
            armed = true;
            ground_weapon |= crate::input::orders::ground_weapon(def);
            patrol |= def.locomotion.is_some() && tagged(def, "military");
            if !tagged(def, "military") {
                continue;
            }
            soldiers.push(e);
            if let Some(id) = e.regiment_id {
                companies.insert(id);
            } else {
                affected.push(e);
            }
        }
        if armed {
            self.offer(
                "target/attack_move".into(),
                Kind::Target,
                "攻击移动",
                true,
                None,
                HudAction::Target(TargetOrder::AttackMove.into()),
            );
        }
        if ground_weapon {
            self.offer(
                "target/attack_ground".into(),
                Kind::Target,
                "轰击地面",
                true,
                None,
                HudAction::Target(TargetOrder::AttackGround.into()),
            );
        }
        if patrol {
            self.offer(
                "target/patrol".into(),
                Kind::Target,
                "巡逻往返",
                true,
                None,
                HudAction::Target(TargetOrder::Patrol.into()),
            );
        }
        if soldiers.is_empty() {
            return;
        }

        // One clicked rider may command a whole company. Read its fielded
        // members for the indicator, but submit only the original selection.
        if !companies.is_empty() {
            affected.extend(view.own_entities.iter().filter(|e| {
                e.regiment_id.is_some_and(|id| companies.contains(&id))
                    && e.garrisoned_in_id.is_none()
                    && e.action != EntityActionState::Dead
                    && e.hp > 0
            }));
        }
        let entity_ids: Vec<_> = soldiers.iter().map(|e| e.id).collect();
        self.offer(
            "order/stop".into(),
            Kind::Target,
            "停止",
            affected.iter().any(|e| {
                e.action != EntityActionState::Idle
                    || e.queued_waypoints
                    || e.guard_target_id.is_some()
                    || e.target_entity_id.is_some()
            }),
            None,
            HudAction::Command(SimCommand::Stop {
                player_id,
                entity_ids: entity_ids.clone(),
                queued: None,
            }),
        );

        // D consolidates a mixed selection before it can release the guards.
        // One disabled choice with enabled siblings = current, all enabled =
        // mixed. The final, global read-only gate disables every sibling.
        let toggle = if affected
            .iter()
            .all(|e| e.stance == CombatStance::StandGround)
        {
            CombatStance::Aggressive
        } else {
            CombatStance::StandGround
        };
        for (id, label, stance) in [
            ("aggressive", "主动追击", CombatStance::Aggressive),
            ("defensive", "防御", CombatStance::Defensive),
            ("stand_ground", "原地坚守", CombatStance::StandGround),
            ("no_attack", "停火", CombatStance::NoAttack),
        ] {
            self.buttons.push((
                DesktopHudAction {
                    id: format!("stance/{id}"),
                    kind: Kind::Stance,
                    label: label.into(),
                    enabled: affected.iter().any(|e| e.stance != stance),
                    cost: None,
                    hotkey: (toggle == stance).then(|| "D".into()),
                },
                HudAction::Command(SimCommand::SetStance {
                    player_id,
                    entity_ids: entity_ids.clone(),
                    stance,
                    queued: None,
                }),
            ));
        }

        // Movement reforms each regiment and one batch of ungrouped units.
        // Two lone survivors from different companies cannot form a line.
        let mut sizes = BTreeMap::new();
        let mobile = |e: &&VisibleEntityView| {
            view.resolved_defs
                .get(&e.def_id)
                .and_then(|def| def.locomotion.as_ref())
                .is_some_and(|m| m.speed_milli_per_tick > 0)
        };
        affected.retain(mobile);
        soldiers.retain(mobile);
        for e in &affected {
            *sizes.entry(e.regiment_id).or_insert(0u32) += 1;
        }
        affected.retain(|e| sizes[&e.regiment_id] >= 2);
        let mobile: Vec<_> = soldiers
            .iter()
            .filter(|e| sizes.get(&e.regiment_id).is_some_and(|&n| n >= 2))
            .map(|e| e.id)
            .collect();
        if mobile.is_empty() {
            return;
        }
        if affected
            .iter()
            .filter(|e| {
                view.resolved_defs.get(&e.def_id).is_some_and(|d| {
                    d.footprint.passability_mask & 1 != 0 && !tagged(d, "villager")
                })
            })
            .nth(1)
            .is_some()
        {
            self.offer(
                "target/deploy_line".into(),
                Kind::Target,
                "两点布阵",
                true,
                None,
                HudAction::Target(TargetOrder::DeployLine.into()),
            );
        }
        // Q/W/E and S are editable native shortcuts, not host-owned card
        // bindings. Do not claim keys or advertise potentially stale defaults.
        for (id, label, formation) in [
            ("box", "方阵", FormationType::Box),
            ("staggered", "散阵", FormationType::Staggered),
            ("flank", "包抄阵", FormationType::Flank),
            ("line", "横队", FormationType::Line),
        ] {
            self.offer(
                format!("formation/{id}"),
                Kind::Target,
                label,
                affected.iter().any(|e| e.formation != formation),
                None,
                HudAction::Command(SimCommand::SetFormation {
                    player_id,
                    entity_ids: mobile.clone(),
                    formation,
                    queued: None,
                }),
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Arc;

    use crate::{
        blackwood,
        hud::{CancelGate, HudState},
        runner::WorldView,
    };
    use empire_contracts::generated::{
        DesktopHudActionRequest, MapEntityPlacement, RevealMode, RulesetId, TerrainType,
    };
    use empire_sim::engine::Engine;

    fn field() -> (Engine, Vec<u32>) {
        let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        config.ruleset = Some(RulesetId::DesktopV1);
        config.reveal_mode = Some(RevealMode::Visible);
        config.map.terrain.fill(TerrainType::Grass);
        config.map.elevation.fill(0);
        config.map.territory = None;
        config.map.placements.retain(|p| p.def_id == "town_center");
        for i in 0..21 {
            config.map.placements.push(MapEntityPlacement {
                def_id: "knight".into(),
                owner_id: i32::from(i == 20),
                tile_x: 12 + (i / 4) * 12,
                tile_y: 38 + i % 4,
                facing_milli_deg: 0,
                footprint_tiles_x: None,
                footprint_tiles_y: None,
            });
        }
        let mut engine = Engine::new(Arc::new(registry), config).unwrap();
        engine.install_gameplay_systems();
        let view = engine.player_view(0).unwrap();
        let ids = view
            .own_entities
            .iter()
            .filter(|e| e.def_id == "knight")
            .map(|e| e.id)
            .collect();
        (engine, ids)
    }

    fn frame(engine: &Engine) -> WorldView {
        let view = engine.player_view(0).unwrap();
        WorldView {
            tick: view.tick,
            player_view: Some(Arc::new(view)),
            ..Default::default()
        }
    }

    fn order(card: &HudState, id: &str) -> Option<SimCommand> {
        let request = DesktopHudActionRequest {
            action_id: id.into(),
            slot: None,
            name: None,
        };
        match card.resolve(&request, &mut CancelGate::default())? {
            HudAction::Command(command) => Some(command.clone()),
            _ => panic!("not an immediate order: {id}"),
        }
    }

    #[test]
    fn twenty_knights_reform_as_five_companies_and_one_rider_addresses_its_company() {
        let (mut engine, ids) = field();
        assert_eq!(ids.len(), 20);
        let card = HudState::for_frame(&frame(&engine), &ids, None).unwrap();
        assert!(order(&card, "formation/box").is_none());
        assert!(card.resolve_hotkey("Q").is_none());
        let line = order(&card, "formation/line").unwrap();
        assert!(matches!(&line, SimCommand::SetFormation {
            player_id: 0, entity_ids, formation: FormationType::Line, queued: None
        } if entity_ids == &ids));
        engine.step(&[line]);
        let army = frame(&engine);
        let companies: Vec<_> = army
            .player_view
            .as_ref()
            .unwrap()
            .regiments
            .iter()
            .filter(|r| ids.contains(&(r.members[0] as u32)))
            .collect();
        assert_eq!(companies.len(), 5);
        assert!(
            companies
                .iter()
                .all(|r| r.members.len() == 4 && r.formation == FormationType::Line)
        );
        let all = HudState::for_frame(&army, &ids, None).unwrap();
        assert!(order(&all, "formation/line").is_none());
        let one = HudState::for_frame(&army, &ids[..1], None).unwrap();
        engine.step(&[order(&one, "formation/flank").unwrap()]);
        let mixed = frame(&engine);
        let card = HudState::for_frame(&mixed, &ids, None).unwrap();
        assert!(
            card.payload()
                .actions
                .iter()
                .filter(|a| a.id.starts_with("formation/"))
                .all(|a| a.enabled)
        );
        assert_eq!(
            mixed
                .player_view
                .as_ref()
                .unwrap()
                .own_entities
                .iter()
                .filter(|e| ids.contains(&e.id) && e.formation == FormationType::Flank)
                .count(),
            4
        );
        engine.step(&[order(&card, "stance/no_attack").unwrap()]);
        let ceased = frame(&engine);
        let card = HudState::for_frame(&ceased, &ids, None).unwrap();
        assert!(order(&card, "stance/no_attack").is_none());
        assert!(
            matches!(card.resolve_hotkey("D"), Some(HudAction::Command(SimCommand::SetStance {
            stance: CombatStance::StandGround, entity_ids, ..
        })) if entity_ids == &ids)
        );
        assert!(
            ceased
                .player_view
                .as_ref()
                .unwrap()
                .own_entities
                .iter()
                .filter(|e| ids.contains(&e.id))
                .all(|e| e.stance == CombatStance::NoAttack)
        );
    }

    #[test]
    fn field_orders_exclude_foreign_garrisoned_and_read_only_recipients() {
        let (engine, ids) = field();
        let mut army = frame(&engine);
        let view = Arc::make_mut(army.player_view.as_mut().unwrap());
        let enemy = view
            .visible_entities()
            .find(|e| e.owner_id == 1 && e.def_id == "knight")
            .unwrap()
            .id;
        let rider = view
            .own_entities
            .iter_mut()
            .find(|e| e.id == ids[0])
            .unwrap();
        rider.garrisoned_in_id = Some(1);
        let field_button = |a: &&DesktopHudAction| {
            a.id.starts_with("formation/")
                || a.id.starts_with("stance/")
                || matches!(
                    a.id.as_str(),
                    "order/stop"
                        | "target/attack_move"
                        | "target/patrol"
                        | "target/attack_ground"
                        | "target/deploy_line"
                )
        };
        let invalid = HudState::for_frame(&army, &[enemy, ids[0]], None).unwrap();
        assert_eq!(
            invalid
                .payload()
                .actions
                .iter()
                .filter(field_button)
                .count(),
            0
        );
        army.observing = true;
        let watching = HudState::for_frame(&army, &ids, None).unwrap();
        let buttons: Vec<_> = watching
            .payload()
            .actions
            .iter()
            .filter(field_button)
            .collect();
        assert_eq!(buttons.len(), 12);
        assert!(buttons.iter().all(|a| !a.enabled));
        assert!(order(&watching, "formation/staggered").is_none());
        assert!(watching.resolve_hotkey("D").is_none());
    }
}
