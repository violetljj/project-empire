use super::*;

#[test]
fn a_visible_trade_gap_is_private_and_disappears_in_fog() {
    use crate::rules::fog::{FogOfWar, SightSeat};
    use empire_contracts::generated::RevealMode;

    let mut f = Fixture::working_route();
    let world = f.engine.world_mut();
    let mut territory = world.territory.take().unwrap();
    territory.regions = f.regions;
    territory.hegemony = f.ledger;
    territory.config.hegemony = Some(HegemonyThresholds {
        battle: None,
        economy: Some(EconomicThreshold {
            min_guarded_trade_routes: 1,
            min_wealth: 14000,
            hold_ticks: 2400,
        }),
        min_region_permille: None,
        diplomatic_hold_ticks: None,
        diplomatic_lead_decay: None,
        diplomatic_council_tick: None,
    });
    let seats = [0, 1].map(|id| SightSeat {
        id,
        team: id,
        defeated: false,
        mutual_allies: Vec::new(),
    });
    world.fog = FogOfWar::new(world.map.width, world.map.height, RevealMode::Visible);
    world.fog.update(&seats, &[]);
    territory.observe(world);
    let read = |t: &Territory, w: &World, viewer| {
        t.views(w, viewer)
            .into_iter()
            .map(|r| r.capture.and_then(|c| c.trade_guarded))
            .collect::<Vec<_>>()
    };
    assert_eq!(read(&territory, world, 0), [Some(true), Some(true)]);
    assert_eq!(read(&territory, world, 1), [None, None]);
    let guard = territory.regions[0].participants[0];
    world.entities.get_mut(guard).unwrap().action = EntityActionState::Moving;
    assert_eq!(read(&territory, world, 0), [Some(false), Some(true)]);
    world.entities.get_mut(guard).unwrap().action = EntityActionState::Idle;
    assert_eq!(read(&territory, world, 0), [Some(true), Some(true)]);
    territory.regions[0].controller = None;
    assert_eq!(read(&territory, world, 0), [Some(false), Some(true)]);
    world.fog = FogOfWar::new(world.map.width, world.map.height, RevealMode::Explored);
    world.fog.update(&seats, &[]);
    assert_eq!(read(&territory, world, 0), [None, None]);
}

#[test]
fn discovering_a_flag_does_not_require_discovering_its_mine() {
    use crate::rules::fog::{FogOfWar, SightSeat, SightSource};
    use empire_contracts::generated::RevealMode;

    let mut f = Fixture::working_route();
    let world = f.engine.world_mut();
    let far = &mut Arc::make_mut(&mut world.map)
        .territory
        .as_mut()
        .unwrap()
        .regions[1];
    far.values[0].tile.y = 14;
    let seats = [0, 1].map(|id| SightSeat {
        id,
        team: id,
        defeated: false,
        mutual_allies: Vec::new(),
    });
    let mut territory = world.territory.take().unwrap();
    territory.knowledge.get_mut(&0).unwrap().fill(None);
    territory.regions[1].capture_player = Some(0);
    territory.regions[1].capture_ticks = territory.config.capture_ticks * 9 / 10;
    let source = SightSource {
        id: 1,
        owner_id: 0,
        tile_x: 17,
        tile_y: 10,
        radius: 1,
    };
    world.fog = FogOfWar::new(world.map.width, world.map.height, RevealMode::Normal);
    world.fog.update(&seats, &[source]);
    territory.observe(world);
    let read = |w: &World, viewer| {
        territory
            .views(w, viewer)
            .into_iter()
            .find(|r| r.id == "east")
    };
    assert!(read(world, 1).is_none());
    let visible = read(world, 0).expect("flag is visible");
    assert!(visible.values.is_empty());
    assert_eq!(visible.capture.unwrap().progress_permille, 900);

    world.fog.update(&seats, &[]);
    let remembered = read(world, 0).unwrap();
    assert!(remembered.values.is_empty());
    assert!(remembered.capture.is_none());

    world.fog.update(
        &seats,
        &[SightSource {
            tile_y: 14,
            ..source
        }],
    );
    let deposit = read(world, 0).unwrap();
    assert_eq!(deposit.values.len(), 1);
    assert!(deposit.capture.is_none());
}

#[test]
fn paused_load_reconstructs_the_public_lead_and_frozen_clock_without_advancing_either() {
    let mut f = queued();
    assert_eq!(f.step(), (0, 1));
    let w = f.engine.world_mut();
    let mut rival = w.players[&0].clone();
    rival.player_id = 1;
    rival.team = 1 + w.players[&0].team;
    w.players.insert(1, rival);
    let mut t = w.territory.take().unwrap();
    t.regions = f.regions;
    t.hegemony = f.ledger;
    t.config.hegemony = Some(HegemonyThresholds {
        battle: None,
        economy: Some(EconomicThreshold {
            min_guarded_trade_routes: 1,
            min_wealth: 14_000,
            hold_ticks: 2400,
        }),
        min_region_permille: Some(428),
        diplomatic_hold_ticks: Some(600),
        diplomatic_lead_decay: Some(2),
        diplomatic_council_tick: None,
    });
    let saved = serde_json::to_vec(&t.hegemony).unwrap();
    t.hegemony = serde_json::from_slice(&saved).unwrap();
    w.territory = Some(t);
    let view = w.host_player_view(0).unwrap();
    let before = w.hegemony_progress(0).unwrap();
    let paused = w.race_reading(&view).unwrap();
    assert_eq!((paused.lead, paused.queue_ticks), ("ahead", 1));
    assert_ne!(paused.route_state, Some("stopped"));
    assert_eq!(
        w.hegemony_progress(0).unwrap().economy.held_ticks,
        before.economy.held_ticks
    );
    let t = w.territory.as_mut().unwrap();
    assert_eq!(serde_json::to_vec(&t.hegemony).unwrap(), saved);
    t.regions[1].owner = Some(1);
    t.regions[1].controller = Some(1);
    assert_eq!(w.race_reading(&view).unwrap().lead, "tied");
    // A teammate with the same score does not block our independent claim.
    w.players.get_mut(&1).unwrap().team = w.players[&0].team;
    assert_eq!(w.race_reading(&view).unwrap().lead, "ahead");
}
