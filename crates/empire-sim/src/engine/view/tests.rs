use super::PlannerCache;
use crate::engine::{World, audit::desktop, setup::placement};

fn place(world: &mut World, def: &str, owner: i32, x: i32, y: i32) -> u32 {
    world
        .spawn_entity_at_tile(&placement(def, owner, x, y), true)
        .unwrap()
}

#[test]
fn recycled_rows_follow_current_fog_and_resource_order_not_old_slots() {
    let mut engine = desktop(&["aegis_kingdom", "crescent_sultanate"]);
    let w = engine.world_mut();
    let scout = place(w, "scout_cavalry", 0, 5, 4);
    let pine = place(w, "pine_tree", -1, 4, 3);
    let oak = place(w, "oak_tree", -1, 6, 3);
    let distant = place(w, "pine_tree", -1, 20, 19);
    w.update_fog();
    let original = w.planner_view(0, &w.power_ratings(), Vec::new()).unwrap();
    let ids = |view: &super::PlayerView| {
        view.discovered_resources
            .iter()
            .map(|e| e.id)
            .collect::<Vec<_>>()
    };
    assert_eq!(ids(&original), [pine, oak]);
    let saved = original.clone();
    let mut rows = original.discovered_resources;
    let storage = rows.as_ptr();
    let name = rows[0].def_id.as_ptr();
    rows[0].open_passage = true;
    rows[0].loaded_cart = true;
    rows[0].regiment_id = Some(99);
    rows[0].garrisoned_ids.push(123);
    let stable = w.planner_view(0, &w.power_ratings(), rows).unwrap();
    assert_eq!(stable.discovered_resources.as_ptr(), storage);
    assert_eq!(stable.discovered_resources[0].def_id.as_ptr(), name);
    assert_eq!(
        format!("{:?}", stable.discovered_resources),
        format!("{:?}", saved.discovered_resources)
    );

    w.entities.get_mut(pine).unwrap().resource_remaining = Some(0);
    w.entities.get_mut(oak).unwrap().resource_remaining = Some(17);
    let short = w
        .planner_view(0, &w.power_ratings(), stable.discovered_resources)
        .unwrap();
    assert_eq!(ids(&short), [oak]);
    assert_eq!(short.discovered_resources[0].def_id, "oak_tree");
    assert_eq!(short.discovered_resources[0].resource_remaining, Some(17));
    assert_eq!(ids(&saved), [pine, oak]);
    assert!(short.observed_actor(distant).is_none());

    let actor = w.entities.get_mut(scout).unwrap();
    (actor.x, actor.y) = (20_500, 20_500);
    w.update_fog();
    let grown = w
        .planner_view(0, &w.power_ratings(), short.discovered_resources)
        .unwrap();
    assert_eq!(ids(&grown), [oak, distant]);
    assert_eq!(ids(&w.host_player_view(0).unwrap()), [distant]);
    assert_eq!(ids(&w.player_view(0).unwrap()), ids(&grown));
    // Even supplying another seat's storage must never publish its sightings.
    let empty = w
        .planner_view(1, &w.power_ratings(), grown.discovered_resources)
        .unwrap();
    assert!(empty.discovered_resources.is_empty());
    assert!(empty.survey_rows().next().is_none());
}

#[test]
fn owning_a_waystation_entity_is_not_a_substitute_for_sight() {
    use crate::rules::FogOfWar;
    use empire_contracts::generated::RevealMode;
    let mut engine = desktop(&["aegis_kingdom"]);
    let w = engine.world_mut();
    let id = place(w, "trade_waystation", -1, 7, 7);
    let site = w.change_entity_owner(id, 0);
    site.waystation_owner_id = Some(0);
    site.waystation_capture_progress = 37;
    w.fog = FogOfWar::new(w.map.width, w.map.height, RevealMode::Normal);
    let flags = |w: &World| {
        let view = w.player_view(0).unwrap();
        let row = view.own_entities.iter().find(|e| e.id == id).unwrap();
        (row.waystation_owner_id, row.waystation_capture_progress)
    };
    assert_eq!(flags(w), (None, None));
    place(w, "scout_cavalry", 0, 6, 6);
    w.update_fog();
    assert_eq!(flags(w), (Some(0), Some(37)));
}

#[test]
fn power_counts_control_of_neutral_objectives_only_while_operational() {
    let mut engine = desktop(&["aegis_kingdom"]);
    let w = engine.world_mut();
    place(w, "house", 0, 1, 1);
    let site = place(w, "sacred_site", -1, 6, 6);
    let station = place(w, "trade_waystation", -1, 14, 14);
    let base = w.power_ratings()[&0].expansion;
    w.entities.get_mut(site).unwrap().sacred_owner_id = Some(0);
    w.entities.get_mut(station).unwrap().waystation_owner_id = Some(0);
    assert_eq!(w.power_ratings()[&0].expansion, base + 220 + 140);
    w.entities.get_mut(site).unwrap().hp = 0;
    assert_eq!(w.power_ratings()[&0].expansion, base + 140);
    w.entities.get_mut(station).unwrap().is_complete = false;
    assert_eq!(w.power_ratings()[&0].expansion, base);
}

/// A fresh projection does a complete ordered scan. Compare every projected
/// field (including non-serialized observations), not just resource IDs.
fn compare(w: &World, owner: i32, cache: &mut PlannerCache) -> usize {
    let ratings = w.power_ratings();
    let fresh = w.planner_view(owner, &ratings, Vec::new()).unwrap();
    let warm = w.planner_view_cached(owner, &ratings, cache).unwrap();
    assert_eq!(format!("{warm:?}"), format!("{fresh:?}"));
    let full = w.player_view(owner).unwrap();
    assert!(
        warm.visible_entities()
            .map(|e| e.id)
            .eq(full.visible_entities().map(|e| e.id))
    );
    {
        let cells = warm.surveyed_cells();
        let (direct, rest) = fresh.survey_ground(|_, _, _| true);
        assert!(rest.map(|e| e.id).eq(warm.survey_actors().map(|e| e.id)));
        for (i, occupied) in direct.into_iter().enumerate() {
            let (x, y) = (i as i32 % warm.map_width, i as i32 / warm.map_width);
            assert_eq!(cells(x, y), occupied);
        }
    }
    cache.recycle(warm);
    cache.hits
}

fn forest(w: &mut World) -> Vec<u32> {
    (0..64)
        .map(|i| {
            let def = if i % 2 == 0 { "pine_tree" } else { "oak_tree" };
            place(w, def, -1, 2 + i % 8, 2 + i / 8)
        })
        .collect()
}

#[test]
fn recycled_home_roster_rebuilds_private_fields_after_loss_and_transfer() {
    let mut engine = desktop(&["aegis_kingdom", "crescent_sultanate"]);
    let w = engine.world_mut();
    let first = place(w, "scout_cavalry", 0, 5, 5);
    let second = place(w, "archer", 0, 7, 5);
    w.update_fog();
    let mut cache = PlannerCache::default();
    let mut initial = w
        .planner_view_cached(0, &w.power_ratings(), &mut cache)
        .unwrap();
    let buffer = initial.own_entities.as_ptr();
    let old = initial
        .own_entities
        .iter_mut()
        .find(|e| e.id == first)
        .unwrap();
    old.guard_target_id = Some(second);
    old.garrisoned_ids.push(first);
    old.loaded_cart = true;
    cache.recycle(initial);
    w.kill_entity(first);
    let current = w
        .planner_view_cached(0, &w.power_ratings(), &mut cache)
        .unwrap();
    assert_eq!(current.own_entities.as_ptr(), buffer);
    assert_eq!(
        format!("{current:?}"),
        format!(
            "{:?}",
            w.planner_view(0, &w.power_ratings(), Vec::new()).unwrap()
        )
    );
    cache.recycle(current);
    w.change_entity_owner(second, 1);
    w.update_fog();
    compare(w, 0, &mut cache);
    compare(w, 1, &mut cache);
}

#[test]
fn recycled_contacts_are_reclassified_and_removed_on_loss_of_sight() {
    use crate::rules::FogOfWar;
    use empire_contracts::generated::{DiplomaticStance, RevealMode};
    let mut engine = desktop(&["aegis_kingdom", "crescent_sultanate"]);
    let w = engine.world_mut();
    let first = place(w, "archer", 1, 8, 5);
    let second = place(w, "spearman", 1, 9, 5);
    let site = place(w, "sacred_site", -1, 13, 12);
    w.fog = FogOfWar::new(w.map.width, w.map.height, RevealMode::Visible);
    w.update_fog();
    let mut cache = PlannerCache::default();
    let mut old = w
        .planner_view_cached(0, &w.power_ratings(), &mut cache)
        .unwrap();
    let buffer = old.visible_enemies.as_ptr();
    assert_eq!(old.visible_enemies[0].id, first);
    old.visible_enemies[0].guard_target_id = Some(site);
    old.visible_enemies[0].garrisoned_ids.push(second);
    old.visible_enemies[0].loaded_cart = true;
    cache.recycle(old);
    w.kill_entity(first);
    let current = w
        .planner_view_cached(0, &w.power_ratings(), &mut cache)
        .unwrap();
    assert_eq!(current.visible_enemies.as_ptr(), buffer);
    assert_eq!(current.visible_enemies.len(), 1);
    let enemy = &current.visible_enemies[0];
    assert_eq!(enemy.id, second);
    assert!(enemy.guard_target_id.is_none() && enemy.garrisoned_ids.is_empty());
    assert!(!enemy.loaded_cart);
    cache.recycle(current);
    for (a, b) in [(0, 1), (1, 0)] {
        w.players
            .get_mut(&a)
            .unwrap()
            .diplomacy
            .insert(b, DiplomaticStance::Ally);
    }
    compare(w, 0, &mut cache);
    for (a, b) in [(0, 1), (1, 0)] {
        w.players
            .get_mut(&a)
            .unwrap()
            .diplomacy
            .insert(b, DiplomaticStance::Enemy);
    }
    w.fog = FogOfWar::new(w.map.width, w.map.height, RevealMode::Normal);
    w.update_fog();
    let hidden = w
        .planner_view_cached(0, &w.power_ratings(), &mut cache)
        .unwrap();
    assert!(hidden.observed_actor(second).is_none());
    assert!(hidden.observed_actor(site).is_none());
}

#[test]
fn unchanged_forest_skips_pages_but_ownership_stock_position_and_death_do_not() {
    use crate::rules::FogOfWar;
    use empire_contracts::generated::RevealMode;
    let mut engine = desktop(&["aegis_kingdom", "crescent_sultanate"]);
    let w = engine.world_mut();
    let trees = forest(w);
    let scout = place(w, "scout_cavalry", 0, 11, 5);
    w.fog = FogOfWar::new(w.map.width, w.map.height, RevealMode::Explored);
    w.update_fog();
    let mut cache = PlannerCache::default();
    assert_eq!(compare(w, 0, &mut cache), 0);
    assert_eq!(compare(w, 0, &mut cache), 2);
    // Previously visible -> explored. The pure cells do not change, but
    // moving the scout must still change the live map and owned actor.
    let actor = w.entities.get_mut(scout).unwrap();
    (actor.x, actor.y) = (21_500, 21_500);
    w.update_fog();
    assert_eq!(compare(w, 0, &mut cache), 2);

    let first = w.entities.get_mut(trees[0]).unwrap();
    first.resource_remaining = Some(17);
    first.x += 1000;
    assert_eq!(compare(w, 0, &mut cache), 1);
    w.entities.get_mut(trees[1]).unwrap().resource_remaining = Some(0);
    // One fewer row invalidates the second page's old offset, not its contents.
    assert_eq!(compare(w, 0, &mut cache), 0);
    assert_eq!(cache.moved, 1);
    assert_eq!(compare(w, 0, &mut cache), 1);
    w.change_entity_owner(trees[34], 1);
    assert_eq!(compare(w, 0, &mut cache), 0);
    w.change_entity_owner(trees[34], -1);
    compare(w, 0, &mut cache);
    w.kill_entity(trees[35]);
    compare(w, 0, &mut cache);
    w.entities.remove(trees[36]).unwrap();
    compare(w, 0, &mut cache);
    assert_eq!(compare(w, 1, &mut cache), 0);
}

#[test]
fn partial_discovery_can_grow_and_shrink_around_unchanged_resource_runs() {
    use crate::rules::{FogOfWar, SightSeat, SightSource};
    use empire_contracts::generated::RevealMode;
    let mut engine = desktop(&["aegis_kingdom"]);
    let w = engine.world_mut();
    let patches = [(0, 0), (8, 0), (0, 8), (8, 8), (16, 16)];
    for &(x, y) in &patches[..4] {
        for i in 0..32 {
            place(w, "oak_tree", -1, x + 1 + i % 4, y + i / 4);
        }
    }
    let (width, height) = (w.map.width, w.map.height);
    let survey = |mask: u32| {
        let mut fog = FogOfWar::new(width, height, RevealMode::Normal);
        let sources: Vec<_> = patches
            .iter()
            .enumerate()
            .filter_map(|(i, &(x, y))| {
                (mask & (1 << i) != 0).then_some(SightSource {
                    id: i as u32 + 1,
                    owner_id: 0,
                    tile_x: x + 2,
                    tile_y: y + 2,
                    radius: 0,
                })
            })
            .collect();
        fog.update(
            &[SightSeat {
                id: 0,
                team: 1,
                defeated: false,
                mutual_allies: Vec::new(),
            }],
            &sources,
        );
        fog
    };
    let mut cache = PlannerCache::default();
    w.fog = survey(0b1010);
    assert_eq!(compare(w, 0, &mut cache), 0);
    w.fog = survey(0b1_1010); // unrelated terrain
    assert_eq!(compare(w, 0, &mut cache), 4);
    for (mask, moved) in [(0b1111, 2), (0b1010, 2), (0b1101, 1)] {
        w.fog = survey(mask);
        compare(w, 0, &mut cache);
        assert_eq!(cache.moved, moved);
        assert_eq!(compare(w, 0, &mut cache), 4);
    }
    // Even the last restored run must still respond to an independent
    // regiment change. The earlier membership is in an unseen page.
    let groups = w.regiments.as_mut().unwrap();
    groups.membership.insert(43, 6);
    groups.membership.insert(106, 7);
    assert_eq!(compare(w, 0, &mut cache), 3);
    let view = w
        .planner_view_cached(0, &w.power_ratings(), &mut cache)
        .unwrap();
    assert!(view.observed_actor(43).is_none());
    assert_eq!(view.observed_actor(106).unwrap().regiment_id, Some(7));
}

#[test]
fn discoveries_bulk_mutation_clone_and_restore_rebuild_the_projection() {
    use crate::engine::Engine;
    let mut engine = desktop(&["aegis_kingdom"]);
    let mut cache = PlannerCache::default();
    let w = engine.world_mut();
    let trees = forest(w);
    let scout = place(w, "scout_cavalry", 0, 21, 21);
    w.update_fog();
    assert_eq!(compare(w, 0, &mut cache), 0);
    assert_eq!(compare(w, 0, &mut cache), 2);
    let actor = w.entities.get_mut(scout).unwrap();
    (actor.x, actor.y) = (10_500, 5_500);
    w.update_fog();
    assert_eq!(compare(w, 0, &mut cache), 0);
    assert_eq!(compare(w, 0, &mut cache), 2);
    assert_eq!(compare(w, 0, &mut cache.clone()), 0);
    w.entities = w.entities.clone();
    assert_eq!(compare(w, 0, &mut cache), 0);
    assert_eq!(compare(w, 0, &mut cache), 2);
    w.entities
        .iter_mut()
        .find(|e| e.id == trees[30])
        .unwrap()
        .resource_remaining = Some(8);
    assert_eq!(compare(w, 0, &mut cache), 0);
    assert_eq!(compare(w, 0, &mut cache), 2);
    let saved = engine.capture_save().unwrap();
    let loaded = Engine::from_save(engine.world().registry.clone(), saved).unwrap();
    assert_eq!(compare(loaded.world(), 0, &mut cache), 0);
    assert_eq!(compare(loaded.world(), 0, &mut cache), 2);
}

#[test]
fn unchanged_entities_still_follow_new_fog_definitions_regiments_and_objectives() {
    use crate::rules::{FogOfWar, SightSeat, SightSource};
    use empire_contracts::generated::{RevealMode, VictoryCountdown, VictoryCountdownKind};
    use std::sync::Arc;

    let mut engine = desktop(&["aegis_kingdom"]);
    let w = engine.world_mut();
    let trees = forest(w);
    let mut cache = PlannerCache::default();
    let (width, height) = (w.map.width, w.map.height);
    let one_tile = |x| {
        let mut fog = FogOfWar::new(width, height, RevealMode::Normal);
        fog.update(
            &[SightSeat {
                id: 0,
                team: 1,
                defeated: false,
                mutual_allies: Vec::new(),
            }],
            &[SightSource {
                id: 1,
                owner_id: 0,
                tile_x: x,
                tile_y: 2,
                radius: 0,
            }],
        );
        fog
    };
    w.fog = one_tile(2);
    assert_eq!(compare(w, 0, &mut cache), 0);
    assert_eq!(compare(w, 0, &mut cache), 2);
    // The explored count is still one but the sole known tree is different.
    w.fog = one_tile(3);
    assert_eq!(compare(w, 0, &mut cache), 0);
    assert_eq!(compare(w, 0, &mut cache), 2);
    for blocks in [false, true] {
        Arc::make_mut(&mut w.players.get_mut(&0).unwrap().resolved_defs)
            .get_mut("oak_tree")
            .unwrap()
            .footprint
            .blocks_movement = blocks;
        assert_eq!(compare(w, 0, &mut cache), 0);
    }
    assert_eq!(compare(w, 0, &mut cache), 2);
    // Exercise an independent membership change without any entity write.
    w.regiments.as_mut().unwrap().membership.insert(trees[1], 7);
    assert_eq!(compare(w, 0, &mut cache), 1);
    w.regiments.as_mut().unwrap().membership.remove(&trees[1]);
    let site = place(w, "sacred_site", -1, 16, 16);
    compare(w, 0, &mut cache);
    assert_eq!(compare(w, 0, &mut cache), 3);
    assert!(w.player_view(0).unwrap().visible_objectives.is_empty());
    w.victory_countdown = Some(VictoryCountdown {
        kind: VictoryCountdownKind::SacredSites,
        owner_player_id: 0,
        owner_team: 1,
        remaining_ticks: 100,
        total_ticks: 200,
    });
    assert_eq!(compare(w, 0, &mut cache), 0);
    assert_eq!(w.player_view(0).unwrap().visible_objectives[0].id, site);
}
