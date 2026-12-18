use super::{config, desktop, place};
use crate::{
    content::ContentRegistry,
    engine::{Engine, OrderKind},
    mechanics,
};
use empire_contracts::generated::{
    CombatStance, DesktopCampStatePhase, DiplomaticStance, SimCommand, SubvertMode, TerrainType,
    TurretUpgradeId,
};
use std::sync::Arc;

fn pack(engine: &mut Engine, ids: &[u32]) {
    let commands: Vec<_> = ids
        .iter()
        .map(|&id| SimCommand::PackBuilding {
            player_id: 0,
            queued: None,
            entity_id: id,
        })
        .collect();
    engine.step(&commands);
    engine.world_mut().tick += 100;
    engine.step(&[]);
    for &id in ids {
        assert_eq!(
            engine.world().entities.get(id).unwrap().def_id,
            "steppe_camp_wagon"
        );
    }
}

fn unpack(engine: &mut Engine, id: u32, x: i32, y: i32) {
    engine.step(&[SimCommand::UnpackBuilding {
        player_id: 0,
        queued: None,
        entity_id: id,
        tile_x: x,
        tile_y: y,
    }]);
    engine.world_mut().tick += 100;
    engine.step(&[]);
}

#[test]
fn audit_i_p0_4_packed_buildings_stop_providing_homes_and_jobs() {
    let mut e = desktop(&["steppe_khanate"]);
    let w = e.world_mut();
    let house = place(w, "house", 0, 6, 6);
    let pasture = place(w, "steppe_pasture", 0, 11, 6);
    place(w, "villager", 0, 4, 6);
    e.step(&[]);
    let city = e.world().residents.as_ref().unwrap();
    assert!(city.entity_view(house).capacity.is_some());
    assert!(city.entity_view(pasture).max_worker_slots.is_some());
    pack(&mut e, &[house, pasture]);
    e.step(&[]);
    let city = e.world().residents.as_ref().unwrap();
    assert_eq!(
        (
            city.entity_view(house).capacity,
            city.entity_view(pasture).max_worker_slots
        ),
        (None, None)
    );
}

#[test]
fn audit_i_p1_6_tower_retains_its_upgrade_and_can_fire_after_unpacking() {
    let mut e = desktop(&["steppe_khanate"]);
    let id = place(e.world_mut(), "watch_tower", 0, 8, 8);
    e.world_mut().entities.get_mut(id).unwrap().turret_upgrade = Some(TurretUpgradeId::Springald);
    pack(&mut e, &[id]);
    assert!(e.world_mut().transform_camp(id, "watch_tower", (8, 8)));
    let tower = e.world().entities.get(id).unwrap();
    assert_eq!(tower.def_id, "watch_tower");
    assert_eq!(
        (tower.stance, tower.turret_upgrade),
        (CombatStance::StandGround, Some(TurretUpgradeId::Springald))
    );
}

#[test]
fn audit_i_p1_7_packing_drops_physical_relics_on_land() {
    let mut e = desktop(&["steppe_khanate"]);
    let w = e.world_mut();
    let monastery = place(w, "monastery", 0, 7, 7);
    let relic = place(w, "relic", -1, 6, 7);
    w.entities.get_mut(relic).unwrap().garrisoned_in_id = Some(monastery);
    w.entities.get_mut(monastery).unwrap().relic_count = 1;
    pack(&mut e, &[monastery]);
    assert_eq!(
        e.world().entities.get(relic).unwrap().garrisoned_in_id,
        None
    );
}

#[test]
fn audit_i_p1_8_packed_camp_cannot_use_monk_healing_to_restore_its_building() {
    let mut e = desktop(&["steppe_khanate"]);
    let w = e.world_mut();
    let tc = place(w, "town_center", 0, 7, 7);
    let monk = place(w, "monk", 0, 6, 8);
    let site = w.entities.get_mut(tc).unwrap();
    site.hp = site.max_hp / 2;
    pack(&mut e, &[tc]);
    assert!(!crate::combat::order_monk(
        e.world_mut(),
        monk,
        tc,
        OrderKind::Attack
    ));
}

#[test]
fn audit_i_p1_8_unpacked_building_still_respects_treaty_zone() {
    let mut e = desktop(&["steppe_khanate", "aegis_kingdom"]);
    let w = e.world_mut();
    let tower = place(w, "watch_tower", 0, 6, 6);
    place(w, "town_center", 1, 14, 6);
    place(w, "villager", 1, 19, 7);
    place(w, "villager", 0, 2, 12);
    pack(&mut e, &[tower]);
    assert!(e.world().players.values().all(|seat| !seat.defeated));
    let (_, _, legal) = e
        .world()
        .camp_views(0, |_| true)
        .pop()
        .expect("packed tower");
    let at = legal
        .iter()
        .find(|p| p.x >= 6)
        .expect("legal unpack tile before treaty");
    let (x, y) = (at.x, at.y);
    e.world_mut().treaty_remaining_ticks = 1_000;
    assert!(
        !e.world().camp_views(0, |_| true)[0]
            .2
            .iter()
            .any(|p| p.x == x && p.y == y)
    );
    unpack(&mut e, tower, x, y);
    let (id, state, _) = e
        .world()
        .camp_views(0, |_| true)
        .pop()
        .expect("still has a wagon");
    assert_eq!(id, tower);
    assert_eq!(state.phase, DesktopCampStatePhase::Packed);
}

fn coastal_match(civs: &[&str]) -> Engine {
    let registry = ContentRegistry::from_json(include_bytes!(
        "../../../../empire-client/src/host/registry.generated.json"
    ))
    .unwrap();
    let mut config = config(civs);
    for (i, tile) in config.map.terrain.iter_mut().enumerate() {
        if i % 24 >= 11 {
            *tile = TerrainType::DeepWater;
        }
    }
    let mut e = Engine::new(Arc::new(registry), config).unwrap();
    e.install_gameplay_systems();
    e
}

#[test]
fn audit_i_p1_8_packing_a_dock_launches_the_wagon_onto_land() {
    let mut e = coastal_match(&["steppe_khanate"]);
    let dock = place(e.world_mut(), "dock", 0, 10, 8);
    pack(&mut e, &[dock]);
    let w = e.world();
    let unit = w.entities.get(dock).unwrap();
    let mask = w.get_def_for_entity(unit).footprint.passability_mask;
    assert!(
        w.nav
            .is_walkable(unit.x / 1000, unit.y / 1000, mask, None, None)
    );
}

#[test]
fn audit_i_p1_9_pasture_loss_does_not_make_owned_livestock_unusable() {
    let mut e = desktop(&["steppe_khanate"]);
    let w = e.world_mut();
    let pasture = place(w, "steppe_pasture", 0, 9, 9);
    let slaughter = place(w, "steppe_slaughter_site", 0, 5, 9);
    let horse = place(w, "steppe_herd_horse", 0, 7, 10);
    let sheep = place(w, "steppe_herd_sheep", 0, 7, 11);
    mechanics::step(w, &mut Vec::new());
    assert_eq!(
        mechanics::herd::reservable_count(w, 0, "steppe_herd_horse"),
        1
    );
    w.kill_entity(pasture);
    w.tick = 1;
    mechanics::step(w, &mut Vec::new());
    assert!(w.entities.get(horse).unwrap().hp > 0);
    assert_eq!(
        mechanics::herd::reservable_count(w, 0, "steppe_herd_horse"),
        1
    );
    assert!(w.slaughter_choices(0)[&slaughter].contains(&(sheep as i32)));
}

#[test]
fn audit_i_p1_9_truce_and_foundations_do_not_threaten_herds() {
    for foundation in [false, true] {
        let mut e = desktop(&["steppe_khanate", "aegis_kingdom"]);
        let w = e.world_mut();
        place(w, "steppe_pasture", 0, 9, 9);
        let sheep = place(w, "steppe_herd_sheep", 0, 8, 9);
        if foundation {
            let building = place(w, "barracks", 1, 4, 9);
            let site = w.entities.get_mut(building).unwrap();
            (site.x, site.y) = (8_000, 9_000);
            site.is_complete = false;
        } else {
            place(w, "scout_cavalry", 1, 7, 9);
            w.players.get_mut(&0).unwrap().truces.insert(1, 1_000);
            w.players.get_mut(&1).unwrap().truces.insert(0, 1_000);
        }
        mechanics::step(w, &mut Vec::new());
        w.tick = 10;
        mechanics::step(w, &mut Vec::new());
        assert_eq!(
            w.entities.get(sheep).unwrap().owner_id,
            0,
            "foundation={foundation}"
        );
    }
}

fn subvert(mode: SubvertMode, unit: u32) -> SimCommand {
    SimCommand::Subvert {
        player_id: 0,
        queued: None,
        mode,
        target_entity_id: Some(unit),
        target_player_id: None,
        patron_player_id: None,
    }
}

#[test]
fn audit_i_p1_17_subverted_unit_is_safe_from_buyers_allies_and_conversion() {
    let mut e = desktop(&["aurelian_empire", "aegis_kingdom", "frostwolf_jarldom"]);
    let w = e.world_mut();
    w.fog = crate::rules::FogOfWar::new(
        w.map.width,
        w.map.height,
        empire_contracts::generated::RevealMode::Visible,
    );
    w.players.get_mut(&0).unwrap().resources.gold = 2_000;
    crate::rules::set_realm_stance(w, 0, 2, DiplomaticStance::Ally, true, 0);
    let target = place(w, "spearman", 1, 7, 7);
    let monk = place(w, "monk", 2, 6, 7);
    place(w, "villager", 0, 5, 7);
    e.step(&[subvert(SubvertMode::Truce, target)]);
    let w = e.world_mut();
    assert!(mechanics::subvert::pacified(w, target), "{:?}", w.events);
    assert!(mechanics::subvert::prevents_hit(w, None, 2, target));
    assert!(!crate::combat::order_monk(
        w,
        monk,
        target,
        OrderKind::Attack
    ));
}

#[test]
fn audit_i_p1_17_monks_cannot_convert_noncombat_special_units() {
    let mut e = desktop(&["aurelian_empire", "ironforge_guild"]);
    let w = e.world_mut();
    w.fog = crate::rules::FogOfWar::new(
        w.map.width,
        w.map.height,
        empire_contracts::generated::RevealMode::Visible,
    );
    place(w, "villager", 0, 5, 7);
    let monk = place(w, "monk", 0, 6, 7);
    let cart = place(w, "horse_ore_cart", 1, 7, 7);
    assert!(!crate::combat::order_monk(w, monk, cart, OrderKind::Attack));
}

#[test]
fn audit_i_p1_19_captives_never_revive_a_defeated_seat_or_appear_at_sea() {
    for defeated in [false, true] {
        let mut e = coastal_match(&["solaris_dominion", "ironforge_guild"]);
        let w = e.world_mut();
        let escort = place(w, "eagle_scout", 0, 9, 7);
        let unit = place(w, "spearman", 1, 8, 7);
        let hp = w.entities.get(unit).unwrap().hp;
        assert!(mechanics::capture::try_hit(w, escort, unit, hp));
        let escort_actor = w.entities.get_mut(escort).unwrap();
        escort_actor.x = 15_500;
        mechanics::step(w, &mut Vec::new());
        w.players.get_mut(&1).unwrap().defeated = defeated;
        w.kill_entity(escort);
        mechanics::step(w, &mut Vec::new());
        let prisoner = w.entities.get(unit);
        if defeated {
            assert!(prisoner.is_none_or(|unit| unit.hp <= 0));
        } else {
            let unit = prisoner.unwrap();
            let mask = w.get_def_for_entity(unit).footprint.passability_mask;
            assert_eq!(unit.owner_id, 1);
            assert!(
                w.nav
                    .is_walkable(unit.x / 1000, unit.y / 1000, mask, None, None)
            );
        }
    }
}

#[test]
fn mobile_bunks_count_once_and_do_not_create_seventeen_birth_slots() {
    let mut engine = desktop(&["steppe_khanate"]);
    let w = engine.world_mut();
    let home = place(w, "house", 0, 6, 6);
    let camp = place(w, "ovoo_pasture", 0, 13, 6);
    engine.step(&[]);
    let w = engine.world_mut();
    w.recompute_populations();
    let city = w.residents.as_ref().unwrap();
    let supply =
        |id, kind| city.house_support(id, w.definition(0, kind).unwrap(), &w.base_defs[kind]);
    assert_eq!(city.entity_view(home).capacity, Some(3));
    assert_eq!(city.entity_view(camp).capacity, Some(3));
    assert_eq!(supply(home, "house"), Some(6));
    assert_eq!(supply(camp, "ovoo_pasture"), Some(17));
    let prior = w.players[&0].population_cap;
    pack(&mut engine, &[home]);
    engine.step(&[]);
    engine.world_mut().recompute_populations();
    assert_eq!(engine.world().players[&0].population_cap, prior - 6);
}
