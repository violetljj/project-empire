use std::{
    collections::{BTreeMap, BTreeSet},
    hash::{DefaultHasher, Hash, Hasher},
};

use empire_contracts::generated::{
    AgeId, CombatStance, DesktopHudAction, DesktopHudActionKind as Kind, DesktopHudIdle,
    DesktopHudQueueItem, EntityActionState, EntityKind, ProductionQueueItemViewKind as QueueKind,
    ResourceBundle, SimCommand,
};
use empire_sim::engine::{PlayerView, VisibleEntityView};

use crate::{input::TargetOrder, runner::WorldView};

use super::{HudAction, HudTarget, IdleSelection};

mod draft;
mod fourth_pair;
mod mechanics;
mod orders;
mod rules;
mod shortcuts;
mod third_pair;
mod workplace;
use rules::{
    adjusted_research_cost, affordable, allowed, capable, listed, research_factor, tagged,
};

pub(super) struct Card {
    pub queue: Vec<DesktopHudQueueItem>,
    pub actions: Vec<DesktopHudAction>,
    pub order_notes: BTreeMap<String, String>,
    pub effects: Vec<HudAction>,
}

pub(super) fn command_card(
    frame: &WorldView,
    view: &PlayerView,
    selected: &[&VisibleEntityView],
    foreign: &[&VisibleEntityView],
    idle: &DesktopHudIdle,
    enabled: bool,
) -> Card {
    let mut card = CommandCard {
        frame,
        view,
        buttons: Vec::new(),
        order_notes: BTreeMap::new(),
    };
    card.mechanics(selected);
    card.fourth_pair(selected, foreign);
    let queue = card.production(selected);
    card.workplace(selected);
    card.drafts(selected);
    card.reinforce(selected);
    card.units(selected);
    card.terms();
    card.idle_selection(idle);
    let (mut actions, effects): (Vec<_>, Vec<_>) = card
        .buttons
        .into_iter()
        .map(|(mut button, effect)| {
            button.enabled &= enabled;
            (button, effect)
        })
        .unzip();
    shortcuts::assign_hotkeys(
        &mut actions,
        frame.city_player.is_some(),
        selected
            .iter()
            .filter_map(|entity| view.resolved_defs.get(&entity.def_id)),
    );
    Card {
        queue,
        order_notes: card.order_notes,
        actions,
        effects,
    }
}

struct CommandCard<'a> {
    frame: &'a WorldView,
    view: &'a PlayerView,
    buttons: Vec<(DesktopHudAction, HudAction)>,
    order_notes: BTreeMap<String, String>,
}

impl CommandCard<'_> {
    fn reinforce(&mut self, selected: &[&VisibleEntityView]) {
        let groups: BTreeSet<_> = selected
            .iter()
            .filter_map(|entity| entity.regiment_id)
            .collect();
        for regiment_id in groups {
            let cost = self.frame.reinforcement_costs.get(&regiment_id);
            if cost.is_none()
                && !self
                    .view
                    .regiments
                    .iter()
                    .any(|r| r.id == regiment_id && r.members.len() < r.size as usize)
            {
                continue;
            }
            if let Some(hint) = self.frame.reinforcement_hints.get(&regiment_id) {
                self.order_notes.insert(
                    format!("reinforce/{regiment_id}"),
                    orders::refill_note(self.view, hint),
                );
            }
            self.offer(
                format!("reinforce/{regiment_id}"),
                Kind::Train,
                "编队补员",
                cost.is_some(),
                cost,
                HudAction::Command(SimCommand::Reinforce {
                    player_id: self.view.player_id,
                    regiment_id,
                    queued: None,
                }),
            );
        }
    }

    fn offer(
        &mut self,
        id: String,
        kind: Kind,
        label: impl Into<String>,
        enabled: bool,
        cost: Option<&ResourceBundle>,
        effect: HudAction,
    ) {
        // Unmodified desktop bindings for the target modes advertised by this card.
        let hotkey = match &effect {
            HudAction::Target(HudTarget::Order(TargetOrder::AttackMove)) => Some("A".to_owned()),
            HudAction::Target(HudTarget::Order(TargetOrder::AttackGround)) => Some("T".to_owned()),
            HudAction::Target(HudTarget::Order(TargetOrder::Rally)) => Some("G".to_owned()),
            _ => None,
        };
        self.buttons.push((
            DesktopHudAction {
                id,
                kind,
                label: label.into(),
                enabled,
                cost: cost.cloned(),
                hotkey,
            },
            effect,
        ));
    }

    fn idle_selection(&mut self, idle: &DesktopHudIdle) {
        for (id, label, count, selection) in [
            (
                "select/idle_villager",
                "选择空闲村民",
                idle.villagers,
                IdleSelection::Villager,
            ),
            (
                "select/idle_military",
                "选择空闲军事单位",
                idle.military,
                IdleSelection::Military,
            ),
        ] {
            self.offer(
                id.into(),
                Kind::Target,
                label,
                count > 0,
                None,
                HudAction::Target(HudTarget::SelectIdle(selection)),
            );
        }
    }

    fn production(&mut self, selected: &[&VisibleEntityView]) -> Vec<DesktopHudQueueItem> {
        let mut queue = Vec::new();
        let mut producers: Vec<_> = selected
            .iter()
            .filter_map(|&e| {
                self.view
                    .resolved_defs
                    .get(&e.def_id)
                    .filter(|def| e.is_complete && def.kind == EntityKind::Building)
                    .map(|def| (e, def))
            })
            .collect();
        if producers.is_empty() {
            return queue;
        }
        producers.sort_by_key(|(e, _)| (e.production_queue.len(), e.id));
        let mut trains = BTreeSet::new();
        let mut research = BTreeSet::new();
        let mut research_price_factor = None;
        let mut advance = false;
        let mut rally = false;
        let pending_techs: BTreeSet<_> = self
            .view
            .own_entities
            .iter()
            .flat_map(|e| &e.production_queue)
            .filter(|item| item.kind == QueueKind::Tech)
            .map(|item| item.id.as_str())
            .chain(self.view.researched_tech_ids.iter().map(String::as_str))
            .collect();
        let civ = self.frame.local_civilization.as_deref();
        let player_id = self.view.player_id;
        for (building, def) in producers {
            let building_id = building.id;
            let queue_key = queue_key(building);
            for (index, item) in building.production_queue.iter().enumerate() {
                let index = index as i32;
                queue.push(DesktopHudQueueItem {
                    building_id,
                    index,
                    item: item.clone(),
                });
                self.offer(
                    format!("cancel/{building_id}/{index}/{queue_key:x}"),
                    Kind::CancelTrain,
                    format!("取消队列第 {} 项", index + 1),
                    true,
                    None,
                    HudAction::Command(SimCommand::CancelTrain {
                        player_id,
                        building_id,
                        queue_index: index,
                        queued: None,
                    }),
                );
            }
            let production = def.production.as_ref();
            if self
                .frame
                .mechanics
                .as_ref()
                .and_then(|hud| hud.temples.as_deref())
                .is_some_and(|temples| {
                    temples
                        .iter()
                        .any(|t| t.entity_id == building_id && t.target_age.is_some())
                })
            {
                continue;
            }
            let unique = civ
                .filter(|_| tagged(def, "castle"))
                .map(|civ| &civ.unique_unit_id);
            for id in production
                .into_iter()
                .flat_map(|p| &p.trainable_ids)
                .chain(unique)
            {
                if self.frame.resident_def_id.as_deref() == Some(id.as_str())
                    && self.frame.blocked_resident_training.contains(&building_id)
                {
                    continue;
                }
                let Some(unit) = self
                    .view
                    .resolved_defs
                    .get(id)
                    .filter(|d| d.kind == EntityKind::Unit)
                else {
                    continue;
                };
                let eligible = unit.age as u8 <= self.view.age as u8
                    || (tagged(def, "unique_building")
                        && self.view.age as u8 >= AgeId::Castle as u8);
                if !eligible
                    || self.frame.mechanic_blocked_entities.contains(id)
                    || !allowed(civ, &self.frame.civilization_defs, id, |c, id| {
                        c.unique_unit_id == id || listed(c.extra_unique_unit_ids.as_deref(), id)
                    })
                    || !trains.insert(id)
                {
                    continue;
                }
                let regiment_cost = self
                    .frame
                    .regiment_rules
                    .as_ref()
                    .and_then(|_| empire_sim::regiments::regiment_cost(unit));
                let cost = regiment_cost.as_ref().or(unit.cost.as_ref());
                let hero = self.hero_price(id);
                let label = hero.map_or_else(
                    || unit.display_name.clone(),
                    |(price, _)| format!("{}（{} 名望）", unit.display_name, price),
                );
                let (label, stocked) = self.arms_price(id, false, label);
                let action = format!("train/{building_id}/{id}");
                let room = building.production_queue.len() < 15;
                let renowned = hero.is_none_or(|(price, balance)| balance >= price);
                if !room {
                    self.order_notes
                        .insert(action.clone(), "训练队列已满".into());
                } else if !stocked {
                    self.order_notes.insert(action.clone(), "甲械不足".into());
                } else if !renowned {
                    self.order_notes.insert(action.clone(), "名望不足".into());
                }
                self.offer(
                    action,
                    Kind::Train,
                    label,
                    room && affordable(&self.view.resources, cost) && stocked && renowned,
                    cost,
                    HudAction::Command(SimCommand::Train {
                        player_id,
                        building_id,
                        unit_def_id: id.clone(),
                        count: 1,
                        queued: None,
                    }),
                );
            }
            for tech in self.frame.tech_defs.iter() {
                let own_unique = civ.is_some_and(|c| c.unique_tech_ids.contains(&tech.id));
                let offered_here = tech.researched_at_ids.contains(&def.id)
                    || production.is_some_and(|p| p.researchable_ids.contains(&tech.id))
                    || (own_unique && tagged(def, "castle"));
                if tech.age as u8 > self.view.age as u8
                    || self.frame.mechanic_blocked_technologies.contains(&tech.id)
                    || pending_techs.contains(tech.id.as_str())
                    || civ.is_some_and(|c| c.disabled_tech_ids.contains(&tech.id))
                    || (!own_unique
                        && self
                            .frame
                            .civilization_defs
                            .iter()
                            .any(|c| c.unique_tech_ids.contains(&tech.id)))
                    || !offered_here
                    || !research.insert(&tech.id)
                {
                    continue;
                }
                let conflict = tech.exclusive_group.as_ref().and_then(|group| {
                    self.frame.tech_defs.iter().find(|other| {
                        other.exclusive_group.as_ref() == Some(group)
                            && pending_techs.contains(other.id.as_str())
                    })
                });
                let factor = *research_price_factor
                    .get_or_insert_with(|| research_factor(self.frame, self.view));
                let cost = adjusted_research_cost(&tech.cost, factor);
                let (label, stocked) = self.arms_price(&tech.id, true, tech.display_name.clone());
                let missing = tech
                    .requires_tech_ids
                    .iter()
                    .find(|id| !self.view.researched_tech_ids.contains(*id));
                let action = format!("research/{building_id}/{}", tech.id);
                // Explain the current gate, not a possibly stale copy of the tech index.
                if let Some(other) = conflict {
                    self.order_notes
                        .insert(action.clone(), format!("与「{}」互斥", other.display_name));
                } else if let Some(id) = missing {
                    let message = self
                        .frame
                        .tech_defs
                        .iter()
                        .find(|t| t.id == *id)
                        .map_or_else(
                            || "缺少前置研究".into(),
                            |t| format!("先研究「{}」", t.display_name),
                        );
                    self.order_notes.insert(action.clone(), message);
                } else if !stocked {
                    self.order_notes.insert(action.clone(), "甲械不足".into());
                }
                self.offer(
                    action,
                    Kind::Research,
                    label,
                    stocked
                        && conflict.is_none()
                        && missing.is_none()
                        && affordable(&self.view.resources, Some(&cost)),
                    Some(&cost),
                    HudAction::Command(SimCommand::Research {
                        player_id,
                        building_id,
                        tech_id: tech.id.clone(),
                        queued: None,
                    }),
                );
            }
            if !advance && production.is_some_and(|p| p.can_advance_age) {
                advance = true;
                self.ages(building_id, selected);
            }
            if !rally
                && (production.is_some_and(|p| !p.trainable_ids.is_empty())
                    || tagged(def, "castle"))
            {
                rally = true;
                self.offer(
                    "target/rally".into(),
                    Kind::Target,
                    "设置集结点",
                    true,
                    None,
                    HudAction::Target(TargetOrder::Rally.into()),
                );
            }
        }
        queue.sort_unstable_by_key(|item| (item.building_id, item.index));
        queue
    }

    fn ages(&mut self, building_id: u32, selected: &[&VisibleEntityView]) {
        // These seats advance by funding a particular temple layer, never at a town centre.
        if self
            .frame
            .mechanics
            .as_ref()
            .is_some_and(|hud| hud.temples.is_some())
        {
            return;
        }
        let view = self.view;
        let Some(age) = self
            .frame
            .age_defs
            .iter()
            .find(|age| age.id as u8 == view.age as u8 + 1)
        else {
            return;
        };
        if let Some(mechanics) = &self.frame.mechanics
            && let Some(progress) = &mechanics.age_progress
        {
            let cost = self
                .frame
                .local_civilization
                .as_deref()
                .and_then(|civ| civ.mechanics.as_ref()?.age_progress.as_ref())
                .and_then(|rules| {
                    rules
                        .transitions
                        .iter()
                        .find(|stage| stage.target_age == progress.target_age)
                })
                .and_then(|stage| stage.gold_cost)
                .map(mechanics::gold_price);
            let ready = progress.current >= progress.threshold
                && cost
                    .as_ref()
                    .is_none_or(|price| view.resources.gold >= price.gold);
            let choices = mechanics
                .pending_age_branch
                .as_ref()
                .map(|branch| branch.choices.as_slice())
                .unwrap_or_default();
            for choice in choices
                .iter()
                .map(Some)
                .chain(choices.is_empty().then_some(None))
            {
                let branch_id = choice.map(|choice| choice.id.clone());
                let label = choice.map_or_else(
                    || format!("晋升{}", age.display_name),
                    |choice| format!("晋升{}・{}", age.display_name, choice.display_name),
                );
                self.offer(
                    format!(
                        "advance/{building_id}/{:?}/{}",
                        age.id,
                        branch_id.as_deref().unwrap_or("")
                    ),
                    Kind::AdvanceAge,
                    label,
                    ready,
                    cost.as_ref(),
                    HudAction::Command(SimCommand::AdvanceAge {
                        player_id: view.player_id,
                        building_id,
                        target_age: age.id,
                        branch_id,
                        landmark_tile: None,
                        builder_ids: None,
                        queued: None,
                    }),
                );
            }
            return;
        }
        let mut prior = 0;
        let mut castle = false;
        for e in &view.own_entities {
            if e.hp <= 0 || e.action == EntityActionState::Dead {
                continue;
            }
            let Some(def) = view.resolved_defs.get(&e.def_id) else {
                continue;
            };
            if e.production_queue.iter().any(|q| q.kind == QueueKind::Age)
                || (!e.is_complete && tagged(def, "age_landmark"))
            {
                return;
            }
            if e.is_complete && def.kind == EntityKind::Building && def.age == view.age {
                prior += 1;
                castle |= tagged(def, "castle");
            }
        }
        let funded = affordable(&view.resources, Some(&age.advance_cost));
        let enough = prior >= age.required_previous_age_buildings;
        for branch in age
            .branches
            .iter()
            .map(Some)
            .chain(age.branches.is_empty().then_some(None))
        {
            let branch_id = branch.map(|branch| branch.id.clone());
            let label = branch.map_or_else(
                || format!("晋升{}", age.display_name),
                |branch| format!("晋升{}・{}", age.display_name, branch.display_name),
            );
            let id = format!(
                "advance/{building_id}/{:?}/{}",
                age.id,
                branch_id.as_deref().unwrap_or("")
            );
            let advance = SimCommand::AdvanceAge {
                player_id: view.player_id,
                building_id,
                target_age: age.id,
                branch_id,
                landmark_tile: None,
                builder_ids: None,
                queued: None,
            };
            self.offer(
                id.clone(),
                Kind::AdvanceAge,
                label,
                funded && (enough || (view.age == AgeId::Castle && castle)),
                Some(&age.advance_cost),
                HudAction::Command(advance.clone()),
            );
            if let Some(def) = branch
                .and_then(|branch| branch.landmark_building_id.as_ref())
                .and_then(|id| view.resolved_defs.get(id))
                .filter(|def| {
                    def.kind == EntityKind::Building
                        && self
                            .frame
                            .local_civilization
                            .as_ref()
                            .is_none_or(|civ| !civ.disabled_entity_ids.contains(&def.id))
                })
            {
                let builder = |e: &VisibleEntityView| {
                    view.resolved_defs.get(&e.def_id).is_some_and(|unit| {
                        tagged(unit, "villager")
                            && capable(unit, def, self.frame.local_civilization.as_deref())
                    })
                };
                let worker = selected.iter().any(|e| builder(e))
                    || view.own_entities.iter().any(|e| {
                        e.action == EntityActionState::Idle
                            && !e.queued_waypoints
                            && e.hp > 0
                            && builder(e)
                    });
                self.offer(
                    format!("{id}/landmark"),
                    Kind::AdvanceAge,
                    format!("兴建{}", def.display_name),
                    funded && enough && worker,
                    Some(&age.advance_cost),
                    HudAction::Landmark(def.id.clone(), advance),
                );
            }
        }
    }

    fn units(&mut self, selected: &[&VisibleEntityView]) {
        let view = self.view;
        let civ = self.frame.local_civilization.as_deref();
        let units: Vec<_> = selected
            .iter()
            .filter_map(|e| view.resolved_defs.get(&e.def_id))
            .filter(|def| def.kind == EntityKind::Unit)
            .collect();
        self.field_orders(selected);
        let planning = self.frame.city_player.is_some()
            && selected.iter().all(|entity| {
                entity.owner_id == view.player_id
                    && view
                        .resolved_defs
                        .get(&entity.def_id)
                        .is_some_and(|def| def.kind == EntityKind::Building)
            });
        let planner = self
            .frame
            .resident_def_id
            .as_deref()
            .filter(|_| planning)
            .and_then(|id| view.resolved_defs.get(id));
        if units.is_empty() && planner.is_none() {
            return;
        }
        for def in view.resolved_defs.values().filter(|def| {
            def.kind == EntityKind::Building
                && !self.frame.mechanic_blocked_entities.contains(&def.id)
                && def.cost.is_some()
                && def.age as u8 <= view.age as u8
                && def.is_trade_waystation != Some(true)
                && !tagged(def, "age_landmark")
                && allowed(civ, &self.frame.civilization_defs, &def.id, |c, id| {
                    c.unique_building_id.as_deref() == Some(id)
                        || listed(c.extra_unique_building_ids.as_deref(), id)
                })
                && units
                    .iter()
                    .copied()
                    .chain(planner)
                    .any(|unit| capable(unit, def, civ))
        }) {
            self.offer(
                format!("build/{}", def.id),
                Kind::Build,
                format!("建造{}", def.display_name),
                affordable(&view.resources, def.cost.as_ref()),
                def.cost.as_ref(),
                HudAction::Build(def.id.clone()),
            );
        }
    }
}

fn queue_key(building: &VisibleEntityView) -> u64 {
    // Progress ticks change without changing an item's queue position.
    let mut key = DefaultHasher::new();
    building.production_queue.len().hash(&mut key);
    for item in &building.production_queue {
        (item.kind as u8, &item.id, &item.branch_id).hash(&mut key);
    }
    key.finish()
}
