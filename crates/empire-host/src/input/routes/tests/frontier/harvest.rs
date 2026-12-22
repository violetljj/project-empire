use super::*;
use crate::input::{BattlefieldCursor as C, TargetOrder, orders};
use empire_contracts::generated::{ResourceType, Vec2i};

fn shore() -> WorldView {
    sample(engine_with(|map| {
        let resource = |name, x| MapEntityPlacement {
            owner_id: -1,
            ..actor(name, x, 10)
        };
        for x in 17..=19 {
            map.terrain[(10 * map.width + x) as usize] = TerrainType::ShallowWater;
        }
        map.placements.extend([
            actor("villager", 14, 10),
            resource("oak_tree", 12),
            resource("shore_fish", 17),
            actor("fishing_boat", 19, 10),
        ]);
    }))
}

fn intent(view: &WorldView, selected: &[&str], target: &str, shift: bool) -> (C, Vec<SimCommand>) {
    let context = BattlefieldContext::default();
    let frame = Frame::new(view, &context);
    let find = |name: &str| {
        frame
            .actors()
            .find(|a| a.def_id == name && a.view.owner_id <= 0)
            .unwrap_or_else(|| panic!("missing actor {name}"))
    };
    let units: Vec<_> = selected.iter().map(|name| find(name)).collect();
    let hit = find(target);
    let ground = Some(Vec2i {
        x: hit.view.x,
        y: hit.view.y,
    });
    (
        orders::cursor(
            &frame,
            &units,
            Some(hit),
            ground.clone(),
            TargetOrder::Context,
            shift,
        ),
        orders::context_orders(&frame, &units, Some(hit), ground, shift),
    )
}

#[test]
fn resident_does_not_advertise_chopping_but_a_fisher_can_still_take_the_catch() {
    let mut view = shore();
    let resident = ["villager"];
    let (cursor, orders) = intent(&view, &["villager", "knight"], "oak_tree", false);
    assert_eq!(cursor, C::Invalid);
    // Preserve the attempt so that the economy can explain its rejection.
    assert!(
        matches!(orders.as_slice(), [SimCommand::Gather { entity_ids, .. }] if entity_ids.len() == 1)
    );
    assert_eq!(intent(&view, &resident, "shore_fish", false).0, C::Invalid);
    assert_eq!(
        intent(&view, &["villager", "fishing_boat"], "shore_fish", false).0,
        C::Fish
    );
    assert_eq!(
        intent(&view, &["fishing_boat"], "shore_fish", false).0,
        C::Fish
    );
    let ledger = std::mem::take(&mut view.city_entities);
    assert_eq!(intent(&view, &resident, "oak_tree", true).0, C::Invalid);
    view.resident_def_id = None;
    assert_eq!(intent(&view, &resident, "oak_tree", true).0, C::Chop);
    view.city_entities = ledger;
    assert_eq!(intent(&view, &resident, "oak_tree", true).0, C::Invalid);
}

#[test]
fn managed_deliveries_cannot_be_diverted_but_a_foundation_can_still_be_built() {
    let mut view = shore();
    let resident = ["villager"];
    let own = &mut Arc::make_mut(view.player_view.as_mut().unwrap()).own_entities;
    let person = own.iter_mut().find(|e| e.def_id == "villager").unwrap();
    person.carry_type = Some(ResourceType::Wood);
    person.carry_amount = 4;
    own.iter_mut()
        .find(|e| e.def_id == "house")
        .unwrap()
        .is_complete = false;
    assert_eq!(intent(&view, &resident, "town_center", true).0, C::Invalid);
    assert_eq!(intent(&view, &resident, "house", false).0, C::Build);
    view.city_entities.clear();
    view.resident_def_id = None;
    assert_eq!(intent(&view, &resident, "town_center", true).0, C::Deposit);
}
