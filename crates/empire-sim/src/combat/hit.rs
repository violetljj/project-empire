use super::{
    casualty::{finish_casualty, react_to_hit},
    damage::{Damage, DamageAmount, armor_class_damage, percent},
    frame::CombatFrame,
    inside_garrison, sq_distance,
    tactics::wading,
    tagged,
    targeting::combat_elevation,
    treaty_protects,
};
use crate::engine::{Entity, Projectile, World};
use crate::math::{atan2_milli_deg, milli_to_tile};
use crate::rules::{ability_effects, edict_effects, has_truce, note_war_contact};
use empire_contracts::generated::{
    DiplomaticStance, EntityActionState, EntityKind, FormationType, RulesetId, SimEvent,
    SimEventTacticalCalloutKind as Callout, Vec2i,
};
use std::collections::BTreeMap;

#[derive(Default)]
pub(super) struct Feedback {
    last_callout: BTreeMap<(u8, i32, i32), u32>,
    last_counter: BTreeMap<u32, u32>,
    regiment_impacts: Vec<ResolvedHit>,
}

impl Feedback {
    pub fn emit(&mut self, world: &mut World, kind: Callout, x: i32, y: i32) {
        if world.config.retain_history == Some(false) {
            return;
        }
        let area = (kind as u8, x.div_euclid(8000), y.div_euclid(8000));
        if self
            .last_callout
            .get(&area)
            .is_some_and(|&at| world.tick - at < 40)
        {
            return;
        }
        self.last_callout.insert(area, world.tick);
        world.events.push(SimEvent::TacticalCallout {
            tick: world.tick,
            kind,
            x,
            y,
            value: None,
        });
    }

    fn counter(&mut self, world: &mut World, hit: &ResolvedHit, x: i32, y: i32) {
        if world.config.retain_history == Some(false) {
            return;
        }
        let emitter = hit.source_id.unwrap_or(hit.target_id);
        if self
            .last_counter
            .get(&emitter)
            .is_some_and(|&at| world.tick - at < 60)
        {
            return;
        }
        self.last_counter.insert(emitter, world.tick);
        world.events.push(SimEvent::TacticalCallout {
            tick: world.tick,
            kind: Callout::Counter,
            x,
            y,
            value: Some(hit.bonus),
        });
    }
}

pub(super) struct Hit<'a> {
    pub target_id: u32,
    pub source_id: Option<u32>,
    pub owner_id: i32,
    pub damage: i32,
    pub bonus: i32,
    pub callout: Option<Callout>,
    pub projectile: Option<&'a Projectile>,
}

/// Armor, shield cover and flight have already been resolved when an impact enters this queue.
pub(super) struct ResolvedHit {
    pub target_id: u32,
    pub source_id: Option<u32>,
    pub owner_id: i32,
    pub damage: i32,
    pub bonus: i32,
    pub callout: Option<Callout>,
    pub projectile_source: Option<u32>,
    pub shelter: bool,
}

pub(super) fn damage_at_target(
    world: &World,
    target: &Entity,
    attack: &Damage,
    source_elevation: i32,
    crew_damage: i32,
) -> DamageAmount {
    let def = world.get_def_for_entity(target);
    let armor = def.health.as_ref().map(|health| &health.armor_by_class);
    let (mut melee, mut pierce) = (0, 0);
    if def.kind == EntityKind::Unit {
        let edict = edict_effects(world, target.owner_id).map_or(0, |effect| effect.armor_add);
        let ability = ability_effects(world, target);
        let tactical = i32::from(target.tactical_formation == Some(FormationType::Box))
            - i32::from(wading(world, target, def));
        melee = edict + tactical + ability.as_ref().map_or(0, |effect| effect.melee_armor_add);
        pierce = edict
            + tactical
            + ability.as_ref().map_or(0, |effect| effect.pierce_armor_add)
            + if target.mounted_on_wall_id.is_some() {
                3
            } else {
                0
            };
    }
    armor_class_damage(
        attack,
        armor,
        source_elevation,
        combat_elevation(world, target),
        melee,
        pierce,
        crew_damage,
    )
}

pub(super) fn incoming_angle(target: &Entity, source: &Vec2i) -> i32 {
    approach_angle(source, &super::point(target), target.facing_milli_deg)
}

pub(crate) fn approach_angle(source: &Vec2i, target: &Vec2i, facing: i32) -> i32 {
    let bearing = atan2_milli_deg(source.y - target.y, source.x - target.x);
    ((bearing - facing + 180_000).rem_euclid(360_000) - 180_000).abs()
}

pub(crate) fn flanking_percent(angle: i32, flank: bool) -> i32 {
    if angle < 60_000 {
        return 100;
    }
    match (angle > 135_000, flank) {
        (true, true) => 150,
        (true, false) | (false, true) => 130,
        (false, false) => 115,
    }
}

pub(super) fn flanking_damage(
    world: &World,
    base: i32,
    target: &Entity,
    angle: i32,
    source: Option<u32>,
    flank: bool,
) -> i32 {
    let def = world.get_def_for_entity(target);
    if def.kind != EntityKind::Unit || def.locomotion.is_none() || angle < 60_000 {
        return base;
    }
    let rear = angle > 135_000;
    let rate = flanking_percent(angle, flank);
    let engaged = (target.action == EntityActionState::Attacking
        && target.target_entity_id != source)
        && target
            .target_entity_id
            .and_then(|id| world.entities.get(id))
            .is_some_and(|e| {
                e.hp > 0
                    && world.get_def_for_entity(e).kind == EntityKind::Unit
                    && sq_distance(target.x, target.y, e.x, e.y) <= 2_200_i64.pow(2)
                    && incoming_angle(target, &super::point(e)) < 60_000
            });
    percent(
        base,
        rate + if engaged {
            if rear { 15 } else { 10 }
        } else {
            0
        },
    )
}

pub(super) fn impact_modifier(mut damage: i32, target: &Entity, splash: i32, ambush: bool) -> i32 {
    if ambush {
        damage = percent(damage, 125);
    }
    if splash > 0 && target.tactical_formation == Some(FormationType::Staggered) {
        damage = percent(damage, 65).max(1);
    }
    damage
}

fn shield_cover(
    world: &World,
    frame: &CombatFrame,
    target: &Entity,
    shot: &Projectile,
) -> Option<(i32, i32)> {
    if !world.players.contains_key(&target.owner_id) {
        return None;
    }
    let (ax, ay) = (
        i128::from(shot.start_x - target.x),
        i128::from(shot.start_y - target.y),
    );
    frame
        .candidates(target.x, target.y, 2500)
        .into_iter()
        .find_map(|id| {
            let shield = world.entities.get(id as u32)?;
            if shield.id == target.id
                || shield.hp <= 0
                || shield.garrisoned_in_id.is_some()
                || !world.mutually_allied(shield.owner_id, target.owner_id)
            {
                return None;
            }
            let def = world.get_def_for_entity(shield);
            if def.kind != EntityKind::Unit
                || !tagged(def, "infantry")
                || ["ranged", "villager", "siege"]
                    .iter()
                    .any(|tag| tagged(def, tag))
            {
                return None;
            }
            let (dx, dy) = (
                i128::from(shield.x - target.x),
                i128::from(shield.y - target.y),
            );
            let distance = dx * dx + dy * dy;
            let dot = dx * ax + dy * ay;
            let cross = dx * ay - dy * ax;
            (distance <= 2_500_i128.pow(2)
                && 2 * dot > distance
                && 279 * dot * dot > 121 * cross * cross)
                .then_some((shield.x, shield.y))
        })
}

fn report_attack(world: &mut World, hit: &ResolvedHit, owner: i32, x: i32, y: i32) {
    let area = format!("{owner}/{}/{}", x.div_euclid(12000), y.div_euclid(12000));
    if world
        .last_attack_alert_tick
        .get(&area)
        .is_some_and(|&at| world.tick - at < 100)
    {
        return;
    }
    world.last_attack_alert_tick.insert(area, world.tick);
    world.events.push(SimEvent::UnderAttack {
        tick: world.tick,
        player_id: owner,
        entity_id: hit.target_id,
        x,
        y,
    });
}

fn remember_visible_attack(
    world: &mut World,
    frame: &CombatFrame,
    hit: &ResolvedHit,
    target_owner: i32,
) {
    if target_owner == hit.owner_id
        || (world.config.ruleset != Some(RulesetId::DesktopV1) && world.players.len() < 3)
    {
        return;
    }
    let (Some(defender), Some(attacker), Some(source)) = (
        world.players.get(&target_owner),
        world.players.get(&hit.owner_id),
        hit.source_id.and_then(|id| world.entities.get(id)),
    ) else {
        return;
    };
    if source.owner_id != hit.owner_id
        || source.action == EntityActionState::Dead
        || inside_garrison(source)
        || attacker.stance(target_owner) == DiplomaticStance::Ally
        || defender
            .last_visible_attacks
            .get(&hit.owner_id)
            .is_some_and(|&at| world.tick - at < 20)
        || !world.is_visible(
            target_owner,
            milli_to_tile(source.x),
            milli_to_tile(source.y),
        )
        || !frame.can_see_stealth(world, target_owner, source)
    {
        return;
    }
    world
        .players
        .get_mut(&target_owner)
        .expect("defender has seat")
        .last_visible_attacks
        .insert(hit.owner_id, world.tick);
}

pub(super) fn deal_damage(
    world: &mut World,
    frame: &mut CombatFrame,
    feedback: &mut Feedback,
    mut hit: Hit<'_>,
) {
    let Some(target) = world.entities.get(hit.target_id) else {
        return;
    };
    let owner = target.owner_id;
    if target.hp <= 0
        || hit.damage <= 0
        || crate::mechanics::subvert::prevents_hit(
            world,
            hit.source_id
                .or_else(|| hit.projectile.map(|p| p.source_entity_id)),
            hit.owner_id,
            hit.target_id,
        )
        || treaty_protects(world, hit.owner_id, owner)
        || world
            .players
            .get(&hit.owner_id)
            .is_some_and(|p| has_truce(p, owner, world.tick))
    {
        return;
    }
    hit.damage =
        crate::regiments::battle::scale_damage(world, hit.source_id, hit.target_id, hit.damage);
    hit.damage = crate::mechanics::district::scale_damage(
        world,
        hit.source_id
            .or_else(|| hit.projectile.map(|p| p.source_entity_id)),
        hit.damage,
    );
    let def = world.get_def_for_entity(target);
    let kind = def.kind;
    let shelter = def.gatherer.is_some()
        && tagged(def, "villager")
        && world
            .players
            .get(&owner)
            .is_some_and(|p| p.auto_shelter_villagers);
    if let Some(shot) = hit.projectile
        && kind == EntityKind::Unit
        && !shot.siege
        && let Some((sx, sy)) = shield_cover(world, frame, target, shot)
    {
        hit.damage = percent(hit.damage, 75).max(1);
        feedback.emit(world, Callout::ShieldCover, sx, sy);
    }
    let hit = ResolvedHit {
        target_id: hit.target_id,
        source_id: hit.source_id,
        owner_id: hit.owner_id,
        damage: hit.damage,
        bonus: hit.bonus,
        callout: hit.callout,
        projectile_source: hit.projectile.map(|shot| shot.source_entity_id),
        shelter,
    };
    // Every member alive at the start of the exchange may release its strike. Record impacts
    // only for actual regiment opponents; legacy actors preserve their original ordered hit path.
    if world.regiments.as_ref().is_some_and(|army| {
        army.membership.contains_key(&hit.target_id)
            && hit
                .source_id
                .is_some_and(|id| army.membership.contains_key(&id))
    }) {
        feedback.regiment_impacts.push(hit);
    } else {
        apply_impact(world, frame, feedback, hit);
    }
}

pub(super) fn settle_regiment_impacts(
    world: &mut World,
    frame: &mut CombatFrame,
    feedback: &mut Feedback,
) {
    if feedback.regiment_impacts.is_empty() {
        return;
    }
    let mut impacts = std::mem::take(&mut feedback.regiment_impacts);
    for hit in impacts.drain(..) {
        apply_impact(world, frame, feedback, hit);
    }
    feedback.regiment_impacts = impacts;
}

fn apply_impact(
    world: &mut World,
    frame: &mut CombatFrame,
    feedback: &mut Feedback,
    hit: ResolvedHit,
) {
    let Some(entity) = world.entities.get(hit.target_id).filter(|e| e.hp > 0) else {
        return;
    };
    let (owner, x, y, hp) = (entity.owner_id, entity.x, entity.y, entity.hp);
    if crate::mechanics::capture::held(world, hit.target_id) {
        return;
    }
    let kind = world.get_def_for_entity(entity).kind;
    if hit.damage > 0 {
        if hit.source_id.is_some_and(|source| {
            world
                .entities
                .get(source)
                .is_some_and(|e| e.owner_id == hit.owner_id)
                && crate::mechanics::capture::try_hit(world, source, hit.target_id, hit.damage)
        }) {
            crate::mechanics::veterancy::clear_assists(world, hit.target_id);
            return;
        }
        crate::mechanics::veterancy::hit(world, hit.owner_id, hit.source_id, hit.target_id);
        crate::mechanics::fame::raid(world, hit.owner_id, hit.target_id);
    }
    if kind == EntityKind::Building
        && hit.damage > 0
        && let Some(source) = hit.source_id.or(hit.projectile_source)
        && let Some(observer) = &mut world.analytics
    {
        // Overkill does not remove additional HP. Observe only actual
        // impacts, after protection and capture have both been resolved.
        observer.building_hit(
            world.tick,
            source,
            hit.target_id,
            hit.damage.min(hp) as u32,
        );
    }
    let target = world
        .entities
        .get_mut(hit.target_id)
        .expect("impact target exists");
    target.last_combat_tick = Some(world.tick as i32);
    target.hp -= hit.damage;
    crate::mechanics::plunder::record_hit(world, hit.owner_id, hit.target_id);
    note_war_contact(world, hit.owner_id, owner);
    if let Some(callout) = hit.callout {
        feedback.emit(world, callout, x, y);
    }
    if owner >= 0 {
        report_attack(world, &hit, owner, x, y);
        remember_visible_attack(world, frame, &hit, owner);
    }
    if hit.shelter {
        crate::economy::note_shelter_hit(world, hit.target_id);
    }
    if hit.bonus >= 6
        && owner >= 0
        && matches!(kind, EntityKind::Unit | EntityKind::Building)
        && world
            .players
            .get(&hit.owner_id)
            .is_some_and(|p| p.stance(owner) == DiplomaticStance::Enemy)
    {
        feedback.counter(world, &hit, x, y);
    }
    let target = world
        .entities
        .get(hit.target_id)
        .expect("impact target exists");
    if target.hp > 0 {
        react_to_hit(world, frame, &hit);
    } else {
        if world.regiments.is_some()
            && owner >= 0
            && kind == EntityKind::Unit
            && world
                .players
                .get(&hit.owner_id)
                .is_some_and(|p| p.stance(owner) == DiplomaticStance::Enemy)
        {
            let threat = hit
                .source_id
                .and_then(|id| world.entities.get(id))
                .filter(|e| {
                    e.owner_id == hit.owner_id
                        && !inside_garrison(e)
                        && world.is_visible(owner, milli_to_tile(e.x), milli_to_tile(e.y))
                        && frame.can_see_stealth(world, owner, e)
                })
                .map(|e| (e.x, e.y));
            crate::regiments::cohesion::casualty(world, hit.target_id, threat);
        }
        finish_casualty(world, frame, &hit);
    }
}

#[cfg(test)]
mod fame_tests;

#[cfg(test)]
mod duel_tests {
    use super::*;
    use crate::{
        content::ContentRegistry,
        engine::{Engine, MatchConfig},
    };
    use empire_contracts::generated::{RevealMode, TerrainType};
    use serde_json::{Value, json};
    use std::sync::Arc;

    #[test]
    fn task_282_regression_visible_duel_attacker_reaches_player_view() {
        let mut fixture: Value =
            serde_json::from_str(include_str!("../economy/fixtures/settlement.json")).unwrap();
        let mut config: MatchConfig = serde_json::from_value(fixture["config"].take()).unwrap();
        let mut rival = config.players[0].clone();
        rival.player_id = 1;
        rival.team = 1;
        config.players.push(rival);
        config.reveal_mode = Some(RevealMode::Normal);
        config.map.terrain.fill(TerrainType::Grass);
        config.map.elevation.fill(0);
        config.map.placements = serde_json::from_value(json!([
            {"defId":"militia","ownerId":0,"tileX":8,"tileY":8},
            {"defId":"militia","ownerId":1,"tileX":9,"tileY":8}
        ]))
        .unwrap();
        let registry = Arc::new(
            ContentRegistry::from_json(include_bytes!(
                "../../../empire-client/src/host/registry.generated.json"
            ))
            .unwrap(),
        );

        for ruleset in [None, Some(RulesetId::DesktopV1)] {
            config.ruleset = ruleset;
            let mut engine = Engine::new(registry.clone(), config.clone()).unwrap();
            let world = engine.world_mut();
            world.update_fog();
            let actor = |owner| {
                world
                    .entities
                    .iter()
                    .find(|entity| entity.owner_id == owner && entity.def_id == "militia")
                    .unwrap()
                    .id
            };
            let (target_id, source_id) = (actor(0), actor(1));
            assert!(world.is_visible(0, 9, 8));
            let mut frame = CombatFrame::default();
            frame.begin(world);
            apply_impact(
                world,
                &mut frame,
                &mut Feedback::default(),
                ResolvedHit {
                    target_id,
                    source_id: Some(source_id),
                    owner_id: 1,
                    damage: 1,
                    bonus: 0,
                    callout: None,
                    projectile_source: None,
                    shelter: false,
                },
            );
            let expected: &[i32] = if ruleset.is_some() { &[1] } else { &[] };
            assert_eq!(
                engine.player_view(0).unwrap().visible_attackers,
                expected,
                "{ruleset:?}"
            );
        }
    }
}
