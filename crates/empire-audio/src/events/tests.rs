use super::*;
use empire_contracts::generated::{DesktopHudNotice, DiplomaticOffer, WorkPriority, WorkersView};
use empire_host::runner::MatchOutcome;
use std::sync::Arc;

#[test]
fn no_battle_in_the_workyard() {
    let (host, _) = empire_host::scenarios::spawn(
        "economy",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let views = host.subscribe_views().unwrap();
    let next = || {
        views
            .recv_timeout(std::time::Duration::from_secs(2))
            .unwrap()
    };
    let mut last = next();
    let mut events = EventFrame::default();
    for _ in 0..15 {
        host.step().unwrap();
        let view = next();
        derive(&last, &view, &mut events);
        assert!(
            !events.seat_battle && !events.seat_tension,
            "unexpected combat at tick {}",
            view.tick
        );
        last = view;
    }
    assert!(
        last.entities
            .iter()
            .any(|e| e.build_permille.is_some_and(|p| p > 0))
    );
    // A real hit while the house is going up must still be heard.
    let mut attacked = last.as_ref().clone();
    attacked.tick += 1;
    let house = attacked
        .entities
        .iter_mut()
        .find(|e| e.build_permille.is_some())
        .unwrap();
    house.hp_permille -= 1;
    derive(&last, &attacked, &mut events);
    assert!(events.seat_battle);
}

#[test]
fn work_and_old_grievances_do_not_keep_the_score_on_guard() {
    let (host, _) = empire_host::scenarios::spawn(
        "market_street",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut frame = host.sample_view().current.as_ref().clone();
    drop(host);
    let seat = Arc::make_mut(frame.player_view.as_mut().unwrap());
    seat.visible_attackers.push(1);
    let mut actor = seat.own_entities[0].clone();
    let rival = seat
        .other_players
        .iter_mut()
        .find(|r| r.player_id == 1)
        .unwrap();
    rival.our_stance = DiplomaticStance::Enemy;
    actor.owner_id = 1;
    actor.def_id = "villager".into();
    seat.visible_enemies = vec![actor];
    assert!(!nearby_threat(&frame));
    Arc::make_mut(frame.player_view.as_mut().unwrap()).visible_enemies[0].def_id = "militia".into();
    assert!(nearby_threat(&frame));
    Arc::make_mut(frame.player_view.as_mut().unwrap()).visible_enemies[0].x += 100_000;
    assert!(!nearby_threat(&frame));
}

#[test]
fn only_new_deaths_completions_and_local_notices_sound() {
    let building = EntityView {
        id: 1,
        build_permille: Some(982),
        ..Default::default()
    };
    let soldier = EntityView {
        id: 2,
        ..Default::default()
    };
    let absent = EntityView {
        id: 3,
        ..Default::default()
    };
    let previous = WorldView {
        tick: 9,
        entities: vec![building, soldier, absent],
        ..Default::default()
    };
    let current = WorldView {
        tick: 10,
        entities: vec![
            EntityView {
                build_permille: None,
                ..building
            },
            EntityView {
                death_tick: Some(9),
                ..soldier
            },
        ],
        notices: vec![DesktopHudNotice {
            id: 4,
            kind: Notice::UnderAttack,
            text: String::new(),
            at: None,
        }],
        outcome: Some(MatchOutcome {
            result: MatchResult::Victory,
            reason: OutcomeReason::Conquest,
            tick: 9,
        }),
        ..Default::default()
    };
    let mut frame = EventFrame::default();
    derive(&previous, &current, &mut frame);
    assert_eq!(
        frame.shots.iter().map(|s| s.id).collect::<Vec<_>>(),
        [
            "match.victory",
            "alert.under_attack",
            "building.complete",
            "unit.death"
        ]
    );
    let next = WorldView {
        tick: 11,
        ..current.clone()
    };
    derive(&current, &next, &mut frame);
    assert!(frame.shots.is_empty());
    derive(&current, &current, &mut frame);
    assert!(frame.shots.is_empty());
}

#[test]
fn construction_uses_visible_forward_crossings_without_replaying_skipped_work() {
    use empire_contracts::generated::{DesktopCampState, DesktopCampStatePhase};
    let (host, _) = empire_host::scenarios::spawn(
        "two_civs",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let scene = host.sample_view().current.as_ref().clone();
    drop(host);
    let mut frame = EventFrame::default();
    for (kind, from, to, packing, expected) in [
        ("house", 149, 150, false, Some("building.frame")),
        ("house", 150, 230, false, None),
        ("house", 290, 450, false, Some("building.beam")),
        ("house", 80, 901, false, Some("building.strike")),
        ("house", 901, 210, false, None),
        ("house", 440, 460, true, None),
        ("farm", 320, 502, false, None),
    ] {
        let mut old = scene.clone();
        let i = old
            .entities
            .iter()
            .position(|e| definition(&old, e.id).is_some_and(|d| d.id == kind))
            .unwrap();
        old.entities[i].build_permille = Some(from);
        let mut now = old.clone();
        now.tick += 3;
        now.entities[i].build_permille = Some(to);
        if packing {
            now.camps.insert(
                old.entities[i].id,
                DesktopCampState {
                    phase: DesktopCampStatePhase::Packing,
                    permille: 460,
                    building_def_id: kind.into(),
                },
            );
        }
        derive(&old, &now, &mut frame);
        assert!(frame.shots.iter().map(|s| s.id).eq(expected));
        old.entities.remove(i);
        derive(&old, &now, &mut frame);
        assert!(frame.shots.is_empty());
    }
}

#[test]
fn only_witnessed_breaches_sound_and_follow_the_lost_building_not_the_listeners_style() {
    use empire_host::runner::BuildingLoss;

    let (host, _) = empire_host::scenarios::spawn(
        "two_civs",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let opening = host.sample_view().current.as_ref().clone();
    drop(host);
    let mut frame = EventFrame::default();
    for (owner, kind, progress, cue) in [
        (0, "house", None, "building.destroyed"),
        (1, "house", None, "building.destroyed_canvas"),
        (0, "chapter_house", None, "building.destroyed_stone"),
        (0, "farm", None, "building.destroyed_field"),
        (0, "chapter_house", Some(150), "building.destroyed_field"),
    ] {
        let mut old = opening.clone();
        let target = old
            .entities
            .iter()
            .position(|e| {
                e.owner_id == owner && definition(&old, e.id).is_some_and(|d| d.id == kind)
            })
            .unwrap();
        old.entities[target].build_permille = progress;
        let lost = old.entities[target];
        let mut now = old.clone();
        now.tick += 5;
        now.entities.remove(target);
        // Mere disappearance on a visible tile (e.g. demolition) is silent.
        derive(&old, &now, &mut frame);
        assert!(frame.shots.is_empty());
        now.building_losses = Arc::new(vec![BuildingLoss {
            id: lost.id,
            tick: old.tick + 2,
        }]);
        derive(&old, &now, &mut frame);
        assert_eq!(frame.shots, [Signal::world(cue, lost.id, lost.x, lost.y)]);
        let mut held = now.clone();
        held.tick += 1;
        derive(&now, &held, &mut frame);
        assert!(frame.shots.is_empty());
    }
    let house = opening
        .entities
        .iter()
        .position(|e| definition(&opening, e.id).is_some_and(|d| d.id == "house"))
        .unwrap();
    for (from, to, construction, count) in [
        (641, 640, None, 1),
        (640, 590, None, 0),
        (290, 650, None, 0),
        (641, 299, None, 1),
        (301, 290, None, 1),
        (301, 290, Some(450), 0),
    ] {
        let mut old = opening.clone();
        old.entities[house].hp_permille = from;
        old.entities[house].build_permille = construction;
        let mut now = old.clone();
        now.tick += 1;
        now.entities[house].hp_permille = to;
        derive(&old, &now, &mut frame);
        assert_eq!(frame.shots.len(), count);
        assert!(frame.shots.iter().all(|s| s.id == "building.fracture"));
    }
}

#[test]
fn a_blocked_charge_a_stopped_farm_and_a_rejected_offer_have_distinct_edges() {
    // Borrow a real, locally filtered seat. Only the two published boundaries are edited;
    // the paused fixture never needs to advance the simulation clock.
    let (host, _) = empire_host::scenarios::spawn(
        "regiment_clash",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut opening = host.sample_view().current.as_ref().clone();
    drop(host);
    opening.paused = false;
    let seat = Arc::make_mut(opening.player_view.as_mut().unwrap());
    let keep = seat
        .own_entities
        .iter_mut()
        .find(|e| e.def_id == "castle")
        .unwrap();
    // Reuse the stationary building as a staffed farm in the sampled city projection.
    keep.def_id = "farm".into();
    let farm = keep.id;
    let workplace = opening.city_entities.entry(farm).or_default();
    workplace.workers = Some(WorkersView {
        assigned: 1,
        slots: 2,
        priority: WorkPriority::Normal,
    });
    workplace.output = Some(WorkplaceOutput::Slowed);
    let group = seat
        .regiments
        .iter()
        .position(|r| r.archetype == empire_contracts::generated::RegimentArchetype::HeavyCavalry)
        .unwrap();
    seat.regiments[group].state = RegimentState::Moving;
    let rival = seat.other_players[0].player_id;
    seat.other_players[0].our_stance = DiplomaticStance::Enemy;
    seat.other_players[0].their_stance = DiplomaticStance::Enemy;

    let mut charging = WorldView {
        tick: opening.tick + 1,
        ..opening.clone()
    };
    let seat = Arc::make_mut(charging.player_view.as_mut().unwrap());
    seat.regiments[group].state = RegimentState::Charging;
    seat.incoming_offers.push(DiplomaticOffer {
        id: 42,
        from_player_id: rival,
        to_player_id: seat.player_id,
        subject_id: seat.player_id,
        kind: TermsKind::Peace,
        tribute: None,
        tribute_rate_pct: None,
        regional_terms: None,
        expires_tick: charging.tick as i32 + 300,
    });
    let mut frame = EventFrame::default();
    derive(&opening, &charging, &mut frame);
    assert_eq!(
        frame.shots.iter().map(|s| s.id).collect::<Vec<_>>(),
        ["formation.charge", "treaty.proposed"]
    );
    assert!(
        frame
            .loops
            .iter()
            .any(|s| s.id == "work.farm" && s.source == farm)
    );

    let mut alarm = charging.clone();
    let seat = Arc::make_mut(alarm.player_view.as_mut().unwrap());
    seat.own_entities
        .iter_mut()
        .find(|e| e.id == farm)
        .unwrap()
        .town_bell_active = true;
    derive(&charging, &alarm, &mut frame);
    assert!(frame.loops.is_empty());
    derive(&alarm, &charging, &mut frame);
    assert!(frame.loops.iter().any(|s| s.source == farm));

    let mut rejected = WorldView {
        tick: charging.tick + 1,
        ..charging.clone()
    };
    let seat = Arc::make_mut(rejected.player_view.as_mut().unwrap());
    seat.regiments[group].state = RegimentState::ChargeBlocked;
    seat.incoming_offers.clear();
    rejected.city_entities.get_mut(&farm).unwrap().output = Some(WorkplaceOutput::Stopped);
    derive(&charging, &rejected, &mut frame);
    assert_eq!(
        frame.shots.iter().map(|s| s.id).collect::<Vec<_>>(),
        ["formation.charge_blocked"]
    );
    assert!(frame.loops.iter().all(|s| s.source != farm));
    let held = WorldView {
        tick: rejected.tick + 1,
        ..rejected.clone()
    };
    derive(&rejected, &held, &mut frame);
    assert!(frame.shots.is_empty());

    let mut peace = rejected;
    let seat = Arc::make_mut(peace.player_view.as_mut().unwrap());
    seat.other_players[0].our_stance = DiplomaticStance::Neutral;
    seat.other_players[0].their_stance = DiplomaticStance::Neutral;
    derive(&charging, &peace, &mut frame);
    assert!(
        frame
            .shots
            .contains(&Signal::global("treaty.completed", 42))
    );
}

#[test]
fn local_weapon_cycles_and_witnessed_impacts_are_separate_edges() {
    use empire_contracts::generated::{ProjectileRenderState, ProjectileRenderStateKind as Kind};
    let (host, _) = empire_host::scenarios::spawn(
        "battle",
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut before = host.sample_view().current.as_ref().clone();
    drop(host);
    before.paused = false;
    let seat = before.player_view.as_ref().unwrap();
    let id = |name| {
        seat.own_entities
            .iter()
            .find(|e| e.def_id == name)
            .unwrap()
            .id
    };
    let archer = id("archer");
    let pike = id("spearman");
    let target = seat
        .visible_enemies
        .iter()
        .find(|e| e.def_id == "spearman")
        .unwrap()
        .id;
    let mut now = before.clone();
    now.tick += 1;
    let current = Arc::make_mut(now.player_view.as_mut().unwrap());
    for unit in &mut current.own_entities {
        if unit.id == archer || unit.id == pike {
            unit.attack_cooldown_ticks = 20;
            unit.target_entity_id = Some(target);
        }
    }
    let mut frame = EventFrame::default();
    derive(&before, &now, &mut frame);
    let count = |f: &EventFrame, id| f.shots.iter().filter(|s| s.id == id).count();
    assert_eq!(count(&frame, "weapon.bow"), 1);
    assert_eq!(count(&frame, "impact.blade"), 0);
    now.entities
        .iter_mut()
        .find(|e| e.id == target)
        .unwrap()
        .hp_permille -= 100;
    derive(&before, &now, &mut frame);
    assert_eq!(count(&frame, "impact.blade"), 1);
    assert_eq!(count(&frame, "unit.hit"), 0);
    let victim = now.entities.iter().find(|e| e.id == pike).unwrap();
    now.projectiles.push(ProjectileRenderState {
        id: 22,
        kind: Kind::Arrow,
        owner_id: seat.player_id + 1,
        x: victim.x - 400,
        y: victim.y,
        z: 400,
        vx: 400,
        vy: 0,
        vz: -20,
    });
    let mut next = now.clone();
    next.tick += 1;
    next.projectiles.clear();
    derive(&now, &next, &mut frame);
    assert_eq!(count(&frame, "weapon.bow"), 0);
    assert_eq!(count(&frame, "impact.arrow"), 0);
    next.entities
        .iter_mut()
        .find(|e| e.id == pike)
        .unwrap()
        .hp_permille -= 50;
    derive(&now, &next, &mut frame);
    assert_eq!(count(&frame, "impact.arrow"), 1);
    next.tick += 1;
    derive(&now, &next, &mut frame);
    assert_eq!(count(&frame, "impact.arrow"), 0);
    assert_eq!(count(&frame, "unit.hit"), 1);
    derive(&next, &next, &mut frame);
    assert!(frame.shots.is_empty());
}
