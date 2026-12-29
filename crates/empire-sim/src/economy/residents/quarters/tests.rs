use super::super::tests::{place, town};
use super::*;
use crate::engine::{Engine, World};
use empire_contracts::generated::{
    ProductionQueueItemView as Order, ProductionQueueItemViewKind as QueueKind, ResidentState,
    SIM_TPS, WorkPriority, WorkplaceOutput,
};

struct Street {
    engine: Engine,
    farm: u32,
    market: u32,
    barracks: u32,
    home: u32,
    worker: u32,
}

fn street() -> Street {
    let mut engine = town();
    let farm = place(&mut engine, "farm", 10, 6);
    let market = place(&mut engine, "market", 14, 10);
    let barracks = place(&mut engine, "barracks", 6, 10);
    let home = place(&mut engine, "house", 10, 10);
    let other = place(&mut engine, "house", 10, 13);
    let worker = place(&mut engine, "villager", 9, 9);
    let b = place(&mut engine, "villager", 9, 13);
    let w = engine.world_mut();
    let mut city = w.residents.take().unwrap();
    city.discover(w);
    city.people.get_mut(&worker).unwrap().home = Some(home);
    city.people.get_mut(&b).unwrap().home = Some(other);
    let job = city.jobs.get_mut(&farm).unwrap();
    job.output = WorkplaceOutput::Normal;
    job.priority = WorkPriority::Normal;
    w.residents = Some(city);
    Street {
        engine,
        farm,
        market,
        barracks,
        home,
        worker,
    }
}

fn review(w: &mut World, seconds: u32) {
    let mut city = w.residents.take().unwrap();
    for _ in 0..seconds {
        w.tick += SIM_TPS;
        city.review_quarters(w);
    }
    w.residents = Some(city);
}

fn unload(w: &mut World, id: u32) -> i32 {
    w.residents
        .as_mut()
        .unwrap()
        .receive_caravan(w.tick, 0, w.entities.get(id).unwrap(), 100)
}
fn ledger(w: &World) -> &Boroughs {
    &w.residents.as_ref().unwrap().quarters[&0]
}

fn drill(w: &mut World, id: u32) -> i32 {
    let progress =
        |world: &World| world.entities.get(id).unwrap().production_queue[0].progress_ticks;
    let before = progress(w);
    for _ in 0..20 {
        w.tick += 1;
        crate::economy::production_world::step_production(w, &BTreeMap::new(), false);
    }
    progress(w) - before
}

#[test]
fn the_same_families_switch_from_farm_to_muster_to_paid_trade_and_back() {
    let Street {
        mut engine,
        farm,
        market,
        barracks,
        ..
    } = street();
    let w = engine.world_mut();
    review(w, 29);
    assert!(!ledger(w).craft(farm));
    review(w, 1);
    assert!(ledger(w).craft(farm));
    w.entities
        .get_mut(barracks)
        .unwrap()
        .production_queue
        .push(Order {
            id: "militia".into(),
            kind: QueueKind::Unit,
            progress_ticks: 1,
            total_ticks: 401,
            branch_id: None,
        });
    review(w, 30);
    assert_eq!(
        w.residents
            .as_ref()
            .unwrap()
            .muster_pct(w, w.entities.get(barracks).unwrap()),
        25
    );
    assert!(!ledger(w).craft(farm));
    assert_eq!(drill(w, barracks), 25);
    assert_eq!(unload(w, market), 100);
    review(w, 30);
    assert_eq!(unload(w, market), 125);
    assert!(!ledger(w).active(barracks, Kind::Muster));
    assert_eq!(drill(w, barracks), 20);
    let city = w.residents.as_mut().unwrap();
    city.jobs.get_mut(&farm).unwrap().priority = WorkPriority::High;
    review(w, 30);
    assert!(ledger(w).craft(farm));
    assert_eq!(unload(w, market), 100);
    assert_eq!(
        ledger(w).history.iter().map(|e| e.kind).collect::<Vec<_>>(),
        [Kind::Craft, Kind::Muster, Kind::Trade, Kind::Craft]
    );
    assert_eq!(
        w.residents.as_ref().unwrap().quarter_view(1),
        QuarterView::default()
    );
}

#[test]
fn losing_a_household_stops_output_and_never_taps_an_empty_home() {
    let Street {
        mut engine,
        worker,
        farm,
        ..
    } = street();
    let w = engine.world_mut();
    review(w, 31);
    assert!(ledger(w).craft(farm));
    w.residents
        .as_mut()
        .unwrap()
        .people
        .get_mut(&worker)
        .unwrap()
        .state = ResidentState::Sheltered;
    review(w, 1);
    assert!(!ledger(w).craft(farm));
    assert_eq!(ledger(w).sites[&farm].ready, 29);
    review(w, 29);
    assert_eq!(ledger(w).sites[&farm].ready, 0);
}

#[test]
fn loss_is_local_and_the_ledger_survives_a_save_and_recovery() {
    let Street {
        mut engine,
        market,
        home,
        farm,
        ..
    } = street();
    let w = engine.world_mut();
    review(w, 30);
    let at = [
        w.entities.get(home).unwrap().x,
        w.entities.get(home).unwrap().y,
    ];
    w.entities.get_mut(home).unwrap().hp = 0;
    Residents::record_ruin(w, home);
    assert!(ledger(w).under_repair(at));
    assert!(!ledger(w).under_repair([at[0] + 8001, at[1]]));
    assert!(!ledger(w).craft(farm));
    assert_eq!(unload(w, market), 100);
    review(w, 74);
    assert!(ledger(w).under_repair(at));
    let city = w.residents.as_ref().unwrap();
    let before = city.quarter_view(0);
    let save = serde_json::to_vec(&city.save()).unwrap();
    let mut restored = Residents::new(&w.registry).unwrap();
    restored.restore(serde_json::from_slice(&save).unwrap());
    assert_eq!(before, restored.quarter_view(0));
    w.residents = Some(restored);
    review(w, 1);
    assert!(!ledger(w).under_repair(at));
    assert_eq!(ledger(w).history.back().unwrap().kind, Kind::Renew);
    assert_eq!(ledger(w).history.len(), 3);
}

#[test]
fn a_foundation_is_not_a_neighbourhood_loss() {
    let Street {
        mut engine, home, ..
    } = street();
    let w = engine.world_mut();
    w.entities.get_mut(home).unwrap().is_complete = false;
    Residents::record_ruin(w, home);
    assert!(
        w.residents
            .as_ref()
            .unwrap()
            .quarter_view(0)
            .scars
            .is_empty()
    );
}
