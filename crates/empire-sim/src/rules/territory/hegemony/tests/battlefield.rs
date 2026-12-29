use super::*;
use empire_contracts::generated::DiplomaticStance;

fn field() -> Engine {
    let mut f = Fixture::working_route();
    let w = f.engine.world_mut();
    let mut rival = w.players[&0].clone();
    rival.team += 1;
    rival.player_id = 1;
    rival.diplomacy.insert(0, DiplomaticStance::Enemy);
    w.players
        .get_mut(&0)
        .unwrap()
        .diplomacy
        .insert(1, DiplomaticStance::Enemy);
    w.players.insert(1, rival);
    let t = w.territory.as_mut().unwrap();
    t.regions = f.regions;
    t.hegemony = f.ledger;
    let h = t.config.hegemony.as_mut().unwrap();
    h.battle = Some(BattleRule {
        unit: 1,
        building: 5,
        flag: 10,
        target: 11,
        region_permille: 250,
        hold_ticks: 3,
    });
    h.economy = None;
    f.engine
}

fn assault(w: &mut World, flag: usize) {
    let mut t = w.territory.take().unwrap();
    t.hegemony.record_assault(w, 0, flag, 1);
    w.territory = Some(t);
}

fn step(w: &mut World) {
    let mut t = w.territory.take().unwrap();
    t.step_hegemony(w);
    w.territory = Some(t);
}

fn target(w: &mut World, def: &str) -> u32 {
    w.spawn_entity_at_tile(
        &MapEntityPlacement {
            def_id: def.to_owned(),
            owner_id: 1,
            tile_x: 12,
            tile_y: 15,
            facing_milli_deg: 0,
            footprint_tiles_x: None,
            footprint_tiles_y: None,
        },
        true,
    )
    .unwrap()
}

#[test]
fn a_recapture_is_not_a_second_trophy_and_a_tie_cancels_the_clock_not_the_battle_record() {
    let mut engine = field();
    let w = engine.world_mut();
    let enemy = target(w, "spearman");
    assault(w, 1);
    assault(w, 1);
    step(w);
    let before = w.battle_report(0).unwrap();
    assert_eq!((before.flags, before.points, before.held), (1, 10, 0));
    w.record_battle_loss(0, enemy);
    step(w);
    let victory = w.hegemony_countdowns().find(|c| c.player_id == 0).unwrap();
    assert_eq!((victory.battle, victory.land()), (Some(2), Some(2)));
    let visible = w.battle_report(0).unwrap();
    assert_eq!(
        (visible.points, visible.held, visible.leading),
        (11, 1, true)
    );
    assert_eq!(w.battle_report(1).unwrap().points, 0);
    let t = w.territory.as_mut().unwrap();
    let bytes = serde_json::to_vec(&t.hegemony).unwrap();
    t.hegemony = serde_json::from_slice(&bytes).unwrap();
    assert_eq!(w.battle_report(0).unwrap(), visible);
    step(w);
    let flag = &mut w.territory.as_mut().unwrap().regions[1];
    flag.controller = Some(1);
    flag.owner = Some(1);
    step(w);
    let interrupted = w.battle_report(0).unwrap();
    assert_eq!(
        (interrupted.points, interrupted.held, interrupted.leading),
        (11, 0, false)
    );
    assert!(w.hegemony_countdowns().all(|c| c.battle.is_none()));
    w.territory.as_mut().unwrap().regions[1].controller = Some(0);
    step(w);
    step(w);
    assert!(w.game_over.is_none());
    step(w);
    assert!(matches!(&w.game_over,
        Some(empire_contracts::generated::SimEvent::GameOver { reason, .. })
            if reason == "battlefield_conquest"
    ));
}

#[test]
fn a_live_capture_pays_only_for_foreign_flags_and_wins_a_simultaneous_land_finish() {
    let mut engine = field();
    let w = engine.world_mut();
    let rival = target(w, "spearman");
    w.record_battle_loss(0, rival);
    let mut t = w.territory.take().unwrap();
    t.config.capture_ticks = 1;
    let rule = t.config.hegemony.as_mut().unwrap();
    rule.diplomatic_hold_ticks = Some(3);
    let east = &mut t.regions[1];
    east.owner = Some(1);
    east.controller = Some(1);
    // The fixture's eastern guard takes the enemy flag. A neutral western
    // post and a previously lost home flag must never award another trophy.
    t.regions[0].owner = None;
    t.regions[0].controller = None;
    super::super::super::capture(w, &mut t);
    assert_eq!(t.regions[1].controller, Some(0));
    assert_eq!(t.regions[0].controller, Some(0));
    t.regions[0].controller = Some(1);
    super::super::super::capture(w, &mut t);
    assert_eq!(t.regions[0].controller, Some(0));
    w.territory = Some(t);
    for _ in 0..3 {
        step(w);
    }
    assert_eq!(w.battle_report(0).unwrap().flags, 1);
    let c = w.hegemony_countdowns().find(|c| c.player_id == 0).unwrap();
    assert_eq!((c.battle, c.diplomacy), (Some(0), Some(0)));
    assert!(matches!(&w.game_over,
        Some(empire_contracts::generated::SimEvent::GameOver { reason, .. })
            if reason == "battlefield_conquest"
    ));
}

#[test]
fn no_farming_civilians_allies_foundations_or_kills_without_a_breakthrough() {
    let mut engine = field();
    let w = engine.world_mut();
    let cart = target(w, "trade_cart");
    let camp = target(w, "barracks");
    let enemy = target(w, "spearman");
    w.entities.get_mut(camp).unwrap().is_complete = false;
    w.record_battle_loss(0, cart);
    w.record_battle_loss(0, camp);
    w.players.get_mut(&0).unwrap().truces.insert(1, 100);
    assault(w, 0);
    w.record_battle_loss(0, enemy);
    w.players.get_mut(&0).unwrap().truces.clear();
    let team = w.players[&0].team;
    w.players.get_mut(&1).unwrap().team = team;
    w.record_battle_loss(0, enemy);
    assert_eq!(w.battle_report(0).unwrap().points, 0);
    w.players.get_mut(&1).unwrap().team += 1;
    for _ in 0..12 {
        w.record_battle_loss(0, enemy);
    }
    step(w);
    assert_eq!(w.battle_report(0).unwrap().held, 0);
    w.entities.get_mut(camp).unwrap().is_complete = true;
    w.record_battle_loss(0, camp);
    step(w);
    let report = w.battle_report(0).unwrap();
    assert_eq!((report.points, report.held), (17, 1));
    let keep = target(w, "castle");
    let house = target(w, "house");
    w.record_battle_loss(0, keep);
    w.record_battle_loss(0, house);
    assert_eq!(w.battle_report(0).unwrap().buildings, 2);
    w.config.victory_mode = Some(VictoryMode::Conquest);
    step(w);
    assert!(w.battle_report(0).is_none());
    assert!(w.hegemony_countdowns().next().is_none());
}
