use super::*;
use std::sync::Arc;

fn sample(scene: &str) -> WorldView {
    let (host, _) = empire_host::scenarios::spawn(
        scene,
        include_bytes!("../../../empire-client/src/host/registry.generated.json"),
        empire_host::SimSpeed::Normal,
        true,
    )
    .unwrap();
    let mut view = host.sample_view().current.as_ref().clone();
    view.paused = false;
    view
}

#[test]
fn one_audible_report_per_witnessed_salvo_and_no_replay_after_a_gap() {
    use empire_contracts::generated::{
        ProjectileRenderState as Shot, ProjectileRenderStateKind as Kind,
    };
    use empire_host::runner::Launch;
    let mut dock = sample("naval_review");
    dock.tick = 400;
    let ship = dock
        .player_view
        .as_ref()
        .unwrap()
        .own_entities
        .iter()
        .find(|e| e.def_id == "cannon_galleon")
        .unwrap();
    let (id, x, y) = (ship.id, ship.x, ship.y);
    let mut release = dock.clone();
    release.tick += 1;
    for shot in [7, 9] {
        release.launches.push(Launch {
            shot,
            source: id,
            tick: release.tick,
            origin: [x, y, 650],
        });
    }
    let mut flight = release.clone();
    flight.tick += 1;
    for id in [7, 9] {
        flight.projectiles.push(Shot {
            id,
            owner_id: ship.owner_id,
            kind: Kind::Cannonball,
            x: x + 380,
            y,
            z: 750,
            vx: 380,
            vy: 0,
            vz: 100,
        });
    }
    let mut f = EventFrame::default();
    let count = |f: &EventFrame| f.shots.iter().filter(|s| s.id == "weapon.cannon").count();
    derive(&dock, &release, &mut f);
    assert_eq!(count(&f), 0);
    derive(&release, &flight, &mut f);
    assert_eq!(count(&f), 1);
    assert_eq!(
        f.shots.iter().find(|s| s.id == "weapon.cannon").unwrap().at,
        Some(ground(x, y))
    );
    derive(&dock, &flight, &mut f);
    assert_eq!(count(&f), 1);
    let mut next = flight.clone();
    next.tick += 1;
    derive(&flight, &next, &mut f);
    assert_eq!(count(&f), 0);
    next.tick += 6;
    derive(&release, &next, &mut f);
    assert_eq!(count(&f), 0);
    flight.launches.clear();
    derive(&release, &flight, &mut f);
    assert_eq!(count(&f), 0);
}

#[test]
fn a_javelin_shares_the_arrow_channel_but_never_twangs_like_a_bow() {
    use empire_contracts::generated::{
        ProjectileRenderState as Shot, ProjectileRenderStateKind as Kind,
    };
    use empire_host::runner::Launch;
    let mut start = sample("naval_review");
    start.tick = 410;
    let seat = Arc::make_mut(start.player_view.as_mut().unwrap());
    let actor = &mut seat.own_entities[0];
    actor.attack_cooldown_ticks = 0;
    let (id, x, y, owner_id) = (actor.id, actor.x, actor.y, actor.owner_id);
    for (unit, cue) in [("skirmisher", "weapon.cast"), ("archer", "weapon.bow")] {
        Arc::make_mut(start.player_view.as_mut().unwrap()).own_entities[0].def_id = unit.into();
        let mut end = start.clone();
        end.tick += 1;
        Arc::make_mut(end.player_view.as_mut().unwrap()).own_entities[0].attack_cooldown_ticks = 45;
        let mut f = EventFrame::default();
        let check = |f: &EventFrame| {
            let sounds: Vec<_> = f
                .shots
                .iter()
                .filter(|s| s.source == id && s.id.starts_with("weapon."))
                .map(|s| s.id)
                .collect();
            assert_eq!(sounds, [cue]);
        };
        derive(&start, &end, &mut f);
        check(&f);
        end.launches.push(Launch {
            shot: 19,
            source: id,
            tick: start.tick,
            origin: [x, y, 900],
        });
        end.projectiles.push(Shot {
            id: 19,
            owner_id,
            kind: Kind::Arrow,
            x: x + 390,
            y,
            z: 950,
            vx: 390,
            vy: 0,
            vz: 50,
        });
        derive(&start, &end, &mut f);
        check(&f);
    }
}

#[test]
fn a_spent_flame_needs_a_witnessed_burn_not_an_axe_or_a_second_launch() {
    use empire_contracts::generated::{
        ProjectileRenderState as Shot, ProjectileRenderStateKind as Kind,
    };
    let mut a = sample("naval_review");
    let ship = a
        .player_view
        .as_ref()
        .unwrap()
        .own_entities
        .iter()
        .find(|e| e.def_id == "cannon_galleon")
        .unwrap();
    let vessel = ship.id;
    a.projectiles.push(Shot {
        id: 7,
        kind: Kind::FireStream,
        owner_id: ship.owner_id + 1,
        x: ship.x - 287,
        y: ship.y,
        z: 400,
        vx: 287,
        vy: 0,
        vz: 0,
    });
    let mut b = a.clone();
    b.tick += 1;
    b.projectiles.clear();
    let mut f = EventFrame::default();
    let burn = |frame: &EventFrame| {
        frame
            .shots
            .iter()
            .filter(|s| s.id == "impact.scorch")
            .count()
    };
    derive(&a, &b, &mut f);
    assert_eq!(burn(&f), 0);
    b.entities
        .iter_mut()
        .find(|e| e.id == vessel)
        .unwrap()
        .hp_permille -= 51;
    derive(&a, &b, &mut f);
    assert_eq!(burn(&f), 1);
    assert!(
        !f.shots
            .iter()
            .any(|s| matches!(s.id, "unit.hit" | "weapon.siphon" | "impact.blade"))
    );
    b.projectiles.clone_from(&a.projectiles);
    derive(&a, &b, &mut f);
    assert_eq!(burn(&f), 0);
    b.projectiles.clear();
    b.tick += 1;
    derive(&a, &b, &mut f);
    assert_eq!(burn(&f), 0);
}

#[test]
fn the_lost_ship_sounds_once_even_after_its_crew_leaves_the_roster() {
    let mut a = sample("naval_review");
    a.tick = 412;
    let mut b = a.clone();
    b.tick += 1;
    let seat = Arc::make_mut(b.player_view.as_mut().unwrap());
    let index = seat
        .own_entities
        .iter()
        .position(|e| e.def_id == "cannon_galleon")
        .unwrap();
    let ship = seat.own_entities.remove(index);
    let e = b.entities.iter_mut().find(|e| e.id == ship.id).unwrap();
    e.hp_permille = 0;
    e.death_tick = Some(b.tick);
    let mut frame = EventFrame::default();
    derive(&a, &b, &mut frame);
    assert_eq!(
        frame
            .shots
            .iter()
            .filter(|s| s.id == "ship.founder")
            .count(),
        1
    );
    assert!(!frame.shots.iter().any(|s| s.id == "unit.death"));
    a.clone_from(&b);
    b.tick += 1;
    derive(&a, &b, &mut frame);
    assert!(!frame.shots.iter().any(|s| s.id == "ship.founder"));
}

#[test]
fn lowering_pikes_and_losing_the_line_need_a_continuous_sighting() {
    let mut a = sample("regiment_clash");
    let seat = Arc::make_mut(a.player_view.as_mut().unwrap());
    let rank = &mut seat.regiments[0];
    rank.state = RegimentState::Moving;
    let mut f = EventFrame::default();
    for (state, id) in [
        (RegimentState::Braced, Some("formation.brace")),
        (RegimentState::Routing, Some("formation.break")),
        (RegimentState::Withdrawing, None),
    ] {
        let mut now = a.clone();
        now.tick += 1;
        Arc::make_mut(now.player_view.as_mut().unwrap()).regiments[0].state = state;
        derive(&a, &now, &mut f);
        assert_eq!(
            f.shots.iter().map(|s| s.id).collect::<Vec<_>>(),
            id.into_iter().collect::<Vec<_>>()
        );
        let mut gap = now.clone();
        gap.tick += empire_contracts::generated::SIM_TPS;
        derive(&a, &gap, &mut f);
        assert!(f.shots.is_empty());
        Arc::make_mut(now.player_view.as_mut().unwrap()).regiments[0].members = vec![i32::MAX];
        derive(&a, &now, &mut f);
        assert!(f.shots.is_empty());
    }
}

#[test]
fn a_ram_requires_observed_reload_and_fresh_damage_on_that_building() {
    let mut a = sample("market_street");
    let seat = Arc::make_mut(a.player_view.as_mut().unwrap());
    let i = seat
        .own_entities
        .iter()
        .position(|e| e.def_id == "trade_cart")
        .unwrap();
    seat.own_entities[i].def_id = "battering_ram".into();
    let target = seat
        .visible_enemies
        .iter()
        .find(|e| e.def_id == "town_center")
        .unwrap()
        .id;
    let victim = a.entities.iter().position(|e| e.id == target).unwrap();
    let mut now = a.clone();
    now.tick += 1;
    let ram = &mut Arc::make_mut(now.player_view.as_mut().unwrap()).own_entities[i];
    ram.attack_cooldown_ticks = 80;
    ram.target_entity_id = Some(target);
    let mut f = EventFrame::default();
    let ram = |f: &EventFrame| {
        f.shots
            .iter()
            .any(|e| e.id == "impact.ram" && e.source == target)
    };
    derive(&a, &now, &mut f);
    assert!(!ram(&f));
    now.entities[victim].hp_permille -= 80;
    derive(&a, &now, &mut f);
    assert!(ram(&f));
    now.tick += 1;
    derive(&a, &now, &mut f);
    assert!(!ram(&f));
    now.tick -= 1;
    Arc::make_mut(now.player_view.as_mut().unwrap()).own_entities[i].attack_cooldown_ticks = 0;
    derive(&a, &now, &mut f);
    assert!(!ram(&f));
}
