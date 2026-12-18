use super::*;
use crate::desktop_ai::economy::signature_tests::opening_with_rival;

#[test]
fn shared_producer_menus_only_offer_recruits_the_seat_can_train() {
    for (mechanic, can_train_eagle) in [("herd", false), ("capture", true)] {
        let engine = opening_with_rival(mechanic, false);
        let world = engine.world();
        let view = world.desktop_player_view(0).unwrap();
        let city = view.desktop_city.as_ref().unwrap();
        let menu = &view.resolved_defs["barracks"]
            .production
            .as_ref()
            .unwrap()
            .trainable_ids;
        assert!(menu.iter().any(|id| id == "eagle_scout"));
        assert_eq!(!city.blocked.contains("eagle_scout"), can_train_eagle);
        assert!(!city.blocked.contains("militia"));
        for unit in view
            .resolved_defs
            .values()
            .filter(|def| def.kind == EntityKind::Unit)
        {
            let available = crate::economy::unit_available(world, &world.players[&0], &unit.id);
            assert_eq!(
                !city.blocked.contains(&unit.id),
                available,
                "{mechanic}: {}",
                unit.id
            );
        }
    }
}
