//! Audio observations from the local seat's published views. The simulation event queue is
//! deliberately left to its existing consumers.
mod foley;
mod street;
pub(crate) use street::Bells;
pub(crate) mod warning;

use bevy::prelude::Vec2;
use empire_contracts::generated::{
    ArchStyleId, DesktopEntityActivity as Activity, DesktopHudNoticeKind as Notice,
    DiplomaticStance, EntityActionState, EntityDef, EntityKind, RegimentState, ResourceType,
    TermsKind, WorkplaceOutput,
};
use empire_host::runner::{EntityView, MatchResult, OutcomeReason, WorldView};

#[derive(Clone, Copy, Debug, PartialEq)]
pub(crate) struct Signal {
    pub id: &'static str,
    pub source: u32,
    pub at: Option<Vec2>,
}

impl Signal {
    fn world(id: &'static str, source: u32, x: i32, y: i32) -> Self {
        Self {
            id,
            source,
            at: Some(ground(x, y)),
        }
    }

    fn global(id: &'static str, source: u32) -> Self {
        Self {
            id,
            source,
            at: None,
        }
    }
}

#[derive(Default)]
pub(crate) struct EventFrame {
    pub shots: Vec<Signal>,
    pub bells: Bells,
    /// Active sources, refreshed at each sampled boundary, including the opening view.
    pub loops: Vec<Signal>,
    pub fighters: Vec<Vec2>,
    pub own_fighters: usize,
    pub seat_battle: bool,
    pub seat_tension: bool,
}

fn ground(x: i32, y: i32) -> Vec2 {
    Vec2::new(x as f32 * 0.001, y as f32 * 0.001)
}

pub(crate) fn derive(previous: &WorldView, current: &WorldView, frame: &mut EventFrame) {
    frame.shots.clear();
    frame.bells.read(current);
    frame.loops.clear();
    frame.fighters.clear();
    frame.own_fighters = 0;
    frame.seat_battle = false;
    frame.seat_tension = false;
    let advanced = current.tick > previous.tick;
    let seat = current.player_view.as_deref().map(|p| p.player_id);
    let mut contacts = foley::Contacts::default();
    if advanced {
        global_events(previous, current, frame);
        street::observe(previous, current, &frame.bells, &mut frame.shots);
        contacts.observe(previous, current, &mut frame.shots);
    }
    // Both arrays are sorted by entity ID. A merge avoids rebuilding an index for moving armies.
    let mut old = previous.entities.iter().peekable();
    for actor in &current.entities {
        while let Some(lost) = old.next_if(|e| e.id < actor.id) {
            if advanced {
                lost_building(previous, current, lost, frame);
            }
        }
        let before = old.next_if(|e| e.id == actor.id);
        if actor.activity == Activity::Attack && actor.death_tick.is_none() {
            frame.fighters.push(ground(actor.x, actor.y));
            frame.own_fighters += usize::from(seat == Some(actor.owner_id));
            frame.seat_battle |= seat == Some(actor.owner_id);
        }
        if advanced {
            actor_change(current, before, actor, seat, frame, &mut contacts);
        }
    }
    if advanced {
        for lost in old {
            lost_building(previous, current, lost, frame);
        }
    }
    if !current.paused {
        workplaces(current, frame);
    }
    frame.seat_tension = nearby_threat(current);
}

// visible_attackers is a diplomacy memory (up to 3600 ticks). Using it for
// the score holds tension for three minutes after a raid. Real hits/notices
// are already observed above; use only current, local contact for anticipation.
fn nearby_threat(view: &WorldView) -> bool {
    let Some(seat) = view.player_view.as_deref() else {
        return false;
    };
    seat.visible_enemies.iter().any(|enemy| {
        enemy.owner_id >= 0
            && enemy.hp > 0
            && seat.other_players.iter().any(|other| {
                other.player_id == enemy.owner_id
                    && (other.our_stance == DiplomaticStance::Enemy
                        || other.their_stance == DiplomaticStance::Enemy)
            })
            && seat.resolved_defs.get(&enemy.def_id).is_some_and(|def| {
                def.kind == EntityKind::Unit
                    && def.combat.is_some()
                    && !def.tags.iter().any(|t| t == "villager")
            })
            && seat.own_entities.iter().any(|own| {
                let dx = own.x.abs_diff(enemy.x);
                let dy = own.y.abs_diff(enemy.y);
                own.hp > 0 && dx <= 10_000 && dy <= 10_000 && dx * dx + dy * dy <= 100_000_000
            })
    })
}

fn actor_change(
    view: &WorldView,
    before: Option<&EntityView>,
    actor: &EntityView,
    seat: Option<i32>,
    frame: &mut EventFrame,
    contacts: &mut foley::Contacts,
) {
    let signal = |id| Signal::world(id, actor.id, actor.x, actor.y);
    // Only witnessed unit deaths have a death tick. A retreat into fog or a garrison has none.
    if actor.death_tick.is_some() {
        if actor.death_tick != before.and_then(|b| b.death_tick) {
            // The dying actor can already have left the living roster.
            // Use the model still in the seat's death snapshot, not its
            // last order, an area search or a hidden wreck.
            let ship = view
                .model_ids
                .get(actor.model_index as usize)
                .and_then(|id| view.player_view.as_ref()?.resolved_defs.get(id.as_str()))
                .is_some_and(|def| def.tags.iter().any(|tag| tag == "ship"));
            frame
                .shots
                .push(signal(if ship { "ship.founder" } else { "unit.death" }));
            frame.seat_battle |= seat == Some(actor.owner_id);
        }
        return;
    }
    let Some(before) = before else { return };
    if let Some(from) = before.build_permille
        && !view.camps.contains_key(&actor.id)
    {
        // A late sample should hear the latest course only. A new sighting
        // has no previous progress; moving or packing a camp isn't building.
        if let Some(to) = actor.build_permille {
            if let Some((_, cue)) = [
                (870, "building.strike"),
                (450, "building.beam"),
                (150, "building.frame"),
            ]
            .into_iter()
            .find(|&(edge, _)| from < edge && edge <= to)
                && definition(view, actor.id)
                    .is_some_and(|d| d.kind == EntityKind::Building && d.id != "farm")
            {
                frame.shots.push(signal(cue));
            }
        } else {
            frame
                .shots
                .push(signal(foley::completion(definition(view, actor.id))));
        }
    }
    if before.hp_permille > actor.hp_permille {
        // A newly placed foundation has provisional HP. The first builder
        // replaces it with HP based on completed work; the apparent drop is
        // not a raid. Witnessed impacts and UnderAttack notices still count.
        let sound = contacts.damage(view, actor);
        let foundation = before.build_permille == Some(0) && actor.build_permille.is_some();
        frame.seat_battle |= seat == Some(actor.owner_id) && (!foundation || sound.is_some());
        if let Some(sound) = sound {
            frame.shots.push(signal(sound));
        }
        // Smoke, then a failing roof. A volley crossing both thresholds
        // releases a single shower of loose material, not a second weapon.
        if actor.hp_permille > 0
            && before.build_permille.is_none()
            && actor.build_permille.is_none()
            && [640, 300]
                .iter()
                .any(|&edge| before.hp_permille > edge && actor.hp_permille <= edge)
            && definition(view, actor.id)
                .is_some_and(|def| def.kind == EntityKind::Building && def.id != "farm")
        {
            frame.shots.push(signal("building.fracture"));
        }
    }
}

/// Resolve an actor's content definition from seat-visible, ID-sorted lists. The renderer's
/// model ID is a visual asset key and can be shared by multiple game entities.
pub(super) fn definition(view: &WorldView, id: u32) -> Option<&EntityDef> {
    let player = view.player_view.as_deref()?;
    for list in [
        &player.own_entities,
        &player.visible_enemies,
        &player.allied_entities,
        &player.discovered_resources,
        &player.neutral_entities,
        &player.visible_objectives,
    ] {
        if let Ok(index) = list.binary_search_by_key(&id, |a| a.id) {
            return player.resolved_defs.get(&list[index].def_id);
        }
    }
    None
}

fn lost_building(
    previous: &WorldView,
    current: &WorldView,
    lost: &EntityView,
    frame: &mut EventFrame,
) {
    // Only the host can distinguish a witnessed combat loss from cancellation,
    // replacement, fog or defeat cleanup. The old/new merge consumes it once,
    // even when the host keeps the loss over multiple publications.
    if !current
        .building_losses
        .iter()
        .any(|loss| loss.id == lost.id)
    {
        return;
    }
    let Some(def) = definition(previous, lost.id) else {
        return;
    };
    let cue = if def.id == "farm" || lost.build_permille.is_some_and(|p| p < 200) {
        "building.destroyed_field"
    } else if def.cost.as_ref().is_some_and(|cost| cost.stone > 0) {
        "building.destroyed_stone"
    } else if canvas_owner(previous, lost.owner_id) {
        "building.destroyed_canvas"
    } else {
        "building.destroyed"
    };
    frame
        .shots
        .push(Signal::world(cue, lost.id, lost.x, lost.y));
}

fn canvas_owner(view: &WorldView, owner: i32) -> bool {
    let Some(seat) = view.player_view.as_deref() else {
        return false;
    };
    let civ = if seat.player_id == owner {
        view.local_civilization.as_deref()
    } else {
        seat.other_players
            .iter()
            .find(|p| p.player_id == owner)
            .and_then(|p| view.civilization_defs.iter().find(|c| c.id == p.civ_id))
    };
    civ.is_some_and(|c| c.arch_style == ArchStyleId::SteppeNomad)
}

fn global_events(previous: &WorldView, current: &WorldView, frame: &mut EventFrame) {
    if previous.outcome.is_none()
        && let Some(outcome) = &current.outcome
    {
        let id = match outcome.result {
            MatchResult::Victory => "match.victory",
            MatchResult::Defeat => "match.defeat",
        };
        frame.shots.push(Signal::global(id, 0));
    }
    let last = previous.notices.last().map_or(0, |notice| notice.id);
    for notice in &current.notices {
        if notice.id > last && notice.kind == Notice::Rejected {
            frame
                .shots
                .push(Signal::global("ui.reject", notice.id as u32));
        }
        if notice.id > last && notice.kind == Notice::UnderAttack {
            frame
                .shots
                .push(Signal::global("alert.under_attack", notice.id as u32));
            frame.seat_battle = true;
        }
    }
    let Some((a, b)) = previous
        .player_view
        .as_deref()
        .zip(current.player_view.as_deref())
    else {
        return;
    };
    if a.age != b.age {
        frame.shots.push(Signal::global("age.up", 0));
    }
    for group in &b.regiments {
        let last = a
            .regiments
            .binary_search_by_key(&group.id, |r| r.id)
            .ok()
            .map(|i| &a.regiments[i]);
        if last.is_some_and(|r| r.state == group.state) {
            continue;
        }
        let witnessed = || {
            a.player_id == b.player_id
                && current.tick - previous.tick <= 4
                && last.is_some_and(|r| {
                    r.def_id == group.def_id
                        && r.members.iter().any(|id| group.members.contains(id))
                })
        };
        let id = match group.state {
            RegimentState::Charging => "formation.charge",
            RegimentState::ChargeBlocked => "formation.charge_blocked",
            // New sightings, or a different file emerging from the fog,
            // are not the sound of a whole rank grounding or dropping pikes.
            RegimentState::Braced if witnessed() => "formation.brace",
            RegimentState::Routing if witnessed() => "formation.break",
            _ => continue,
        };
        frame.shots.push(Signal::world(
            id,
            group.id as u32,
            group.center.x,
            group.center.y,
        ));
    }
    for offer in &b.incoming_offers {
        if !a.incoming_offers.iter().any(|old| old.id == offer.id) {
            frame
                .shots
                .push(Signal::global("treaty.proposed", offer.id as u32));
        }
    }
    // An expired or rejected offer vanishes too. Require its specific relationship transition.
    // Outgoing offers and the TermsResolved result are not projected into the sampled view.
    for offer in &a.incoming_offers {
        if b.incoming_offers.iter().any(|new| new.id == offer.id)
            || i64::from(offer.expires_tick) <= i64::from(previous.tick)
        {
            continue;
        }
        let old = a
            .other_players
            .iter()
            .find(|s| s.player_id == offer.from_player_id);
        let new = b
            .other_players
            .iter()
            .find(|s| s.player_id == offer.from_player_id);
        let Some((old, new)) = old.zip(new) else {
            continue;
        };
        let local_subject = offer.subject_id == b.player_id;
        let accepted = match offer.kind {
            TermsKind::Peace => {
                let neutral = DiplomaticStance::Neutral;
                (old.our_stance != neutral || old.their_stance != neutral)
                    && new.our_stance == neutral
                    && new.their_stance == neutral
            }
            TermsKind::Vassalage => {
                if local_subject {
                    a.overlord_id != Some(new.player_id) && b.overlord_id == Some(new.player_id)
                } else {
                    old.overlord_id != Some(b.player_id) && new.overlord_id == Some(b.player_id)
                }
            }
            TermsKind::Surrender => {
                let surrendered = if local_subject {
                    !a.defeated && b.defeated
                } else {
                    !old.defeated && new.defeated
                };
                surrendered
                    && current
                        .outcome
                        .as_ref()
                        .is_some_and(|o| o.reason == OutcomeReason::Surrender)
            }
        };
        if accepted {
            frame
                .shots
                .push(Signal::global("treaty.completed", offer.id as u32));
        }
    }
}

fn workplaces(view: &WorldView, frame: &mut EventFrame) {
    let Some(player) = view.player_view.as_deref() else {
        return;
    };
    for (id, city) in &view.city_entities {
        if city.stop_reason.is_some()
            || city.workers.as_ref().is_none_or(|w| w.assigned == 0)
            || !matches!(
                city.output,
                Some(WorkplaceOutput::Normal | WorkplaceOutput::Slowed)
            )
        {
            continue;
        }
        let Ok(index) = player.own_entities.binary_search_by_key(id, |e| e.id) else {
            continue;
        };
        let building = &player.own_entities[index];
        if frame.bells.at(building.x, building.y)
            || !player.is_visible(building.x.div_euclid(1000), building.y.div_euclid(1000))
        {
            continue;
        }
        let sound = match building.def_id.as_str() {
            "farm" => "work.farm",
            "lumber_camp" => "work.woodcut",
            "mining_camp" => "work.mine",
            _ => continue,
        };
        frame
            .loops
            .push(Signal::world(sound, *id, building.x, building.y));
    }
    // Legacy gathering has an observable target; food alone cannot distinguish a sheep from berries.
    for worker in &player.own_entities {
        if worker.action != EntityActionState::Gathering || frame.bells.at(worker.x, worker.y) {
            continue;
        }
        let Some(target) = worker.gather_target_id else {
            continue;
        };
        let Ok(index) = view.entities.binary_search_by_key(&target, |e| e.id) else {
            continue;
        };
        let node = &view.entities[index];
        if !player.is_visible(node.x.div_euclid(1000), node.y.div_euclid(1000)) {
            continue;
        }
        let reach = (node.radius_milli + 1200) as f32 * 0.001;
        if ground(worker.x, worker.y).distance_squared(ground(node.x, node.y)) > reach * reach {
            continue;
        }
        let Some(def) = definition(view, target) else {
            continue;
        };
        let Some(resource) = &def.resource_node else {
            continue;
        };
        let has_tag = |tag| def.tags.iter().any(|s| s == tag);
        let sound = match resource.resource_type {
            ResourceType::Wood => "work.woodcut",
            ResourceType::Stone | ResourceType::Gold => "work.mine",
            ResourceType::Food if resource.is_farm => "work.farm",
            ResourceType::Food if has_tag("herdable") || has_tag("huntable") => "work.slaughter",
            _ => continue,
        };
        frame
            .loops
            .push(Signal::world(sound, worker.id, worker.x, worker.y));
    }
}

#[cfg(test)]
mod field_tests;
#[cfg(test)]
mod tests;
