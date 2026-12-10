use super::{desktop, place};
use empire_contracts::generated::{AgeId, SimCommand};

#[test]
fn audit_i_p1_11_ironforge_refund_hooks_use_bounded_workshop_auras() {
    for (tech, workshop, recruit, expected) in [
        (
            "ut_furnace_gauges",
            "bellows_foundry",
            "battering_ram",
            (0, 24),
        ),
        (
            "armored_supply_bogies",
            "guild_armory",
            "hand_cannoneer_guard",
            (12, 12),
        ),
    ] {
        let mut e = desktop(&["ironforge_guild"]);
        let w = e.world_mut();
        let seat = w.players.get_mut(&0).unwrap();
        seat.age = AgeId::Imperial;
        seat.researched_tech_ids.insert(tech.to_string());
        place(w, workshop, 0, 4, 4);
        let near = place(w, recruit, 0, 5, 8);
        let far = place(w, recruit, 0, 19, 19);
        let before = w.players[&0].resources.clone();
        crate::rules::on_civ_unit_spawn(w, 0, far);
        let far_stock = w.players[&0].resources.clone();
        // The civilization also has an ordinary siege rebate. The two recruits
        // must differ only by the proximity-gated technology's refund.
        crate::rules::on_civ_unit_spawn(w, 0, near);
        let near_stock = &w.players[&0].resources;
        assert_eq!(
            (
                near_stock.wood - 2 * far_stock.wood + before.wood,
                near_stock.gold - 2 * far_stock.gold + before.gold
            ),
            expected,
            "{tech}",
        );
    }
}

#[test]
fn audit_i_p1_12_hospital_can_research_scriptorium_then_sanctuary_alms() {
    let mut e = desktop(&["aegis_kingdom"]);
    let w = e.world_mut();
    let hospital = place(w, "aegis_hospital", 0, 8, 8);
    let seat = w.players.get_mut(&0).unwrap();
    seat.age = AgeId::Imperial;
    seat.chosen_age_branches
        .insert("castle".into(), "monastic_order".into());
    seat.resources.food = 2_000;
    seat.resources.wood = 2_000;
    seat.resources.gold = 2_000;
    seat.resources.stone = 2_000;
    w.flags.instant_build = true;
    for id in ["abbey_scriptorium", "sanctuary_alms"] {
        e.step(&[SimCommand::Research {
            player_id: 0,
            queued: None,
            building_id: hospital,
            tech_id: id.into(),
        }]);
        assert!(
            e.world().players[&0].researched_tech_ids.contains(id),
            "{id}"
        );
    }
}

#[test]
fn audit_desktop_steppe_can_research_harvest_baskets_at_ovoo_pasture() {
    let mut engine = desktop(&["steppe_khanate"]);
    let world = engine.world_mut();
    let pasture = place(world, "ovoo_pasture", 0, 8, 8);
    let seat = world.players.get_mut(&0).unwrap();
    seat.resources.food = 1_000;
    seat.resources.wood = 1_000;
    seat.resources.gold = 1_000;
    assert!(!seat.researched_tech_ids.contains("harvest_baskets"));
    world.flags.instant_build = true;

    engine.step(&[SimCommand::Research {
        player_id: 0,
        queued: None,
        building_id: pasture,
        tech_id: "harvest_baskets".into(),
    }]);

    assert!(
        engine.world().players[&0]
            .researched_tech_ids
            .contains("harvest_baskets"),
        "Steppe must be able to unlock food gathering and carrying research without a mill",
    );
}
