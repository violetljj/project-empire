//! Reproducible live street, not an animation. A trader and an enemy rider
//! meet between the same occupied shop tiles used during a match.
use std::{io, sync::Arc};

use empire_contracts::generated::{
    AgeId, CombatStance, MapEntityPlacement, SIM_TPS, SimCommand, TerrainType, Vec2i,
};
use empire_sim::{content::ContentRegistry, engine::Engine};

use super::{EngineRunner, regiment_clash};

pub(super) fn showcase(registry: Arc<ContentRegistry>, oath: bool) -> io::Result<EngineRunner> {
    let mut config = regiment_clash::field(&registry, 813, 40)?;
    let (owner, hall, passer, key, title) = if oath {
        (
            "frostwolf_jarldom",
            "mead_hall",
            "saga_champion",
            "oath_street",
            "霜狼 · 英灵长厅",
        )
    } else {
        (
            "aegis_kingdom",
            "market",
            "trade_cart",
            "market_street",
            "圣盾 · 穿街廊市",
        )
    };
    config.players[0].civ_id = owner.into();
    config.players[1].civ_id = "aegis_kingdom".into();
    config.starting_age = Some(AgeId::Feudal);
    let map = &mut config.map;
    map.id = key.into();
    map.template_id.clone_from(&map.id);
    map.name = title.into();
    for z in 0..map.height {
        for x in 0..map.width {
            let tile = &mut map.terrain[(z * map.width + x) as usize];
            if (17..19).contains(&x) || (20..22).contains(&z) && (8..28).contains(&x) {
                *tile = TerrainType::Dirt;
            } else if (x * 7 + z * 11) % 13 < 3 {
                *tile = TerrainType::Meadow;
            }
        }
    }
    // Keep the two lanes clear and put real doors on both approaches.
    for (owner_id, def_id, tile_x, tile_y, facing_milli_deg) in [
        (0, passer, 17, 13, 90_000),
        (1, "knight", 18, 23, 270_000),
        (0, hall, 16, 17, 90_000),
        (0, "house", 13, 18, 90_000),
        (0, "house", 20, 18, 90_000),
        (0, "house", 14, 15, 0),
        (0, "house", 20, 14, 180_000),
        (0, "house", 15, 12, 0),
        (0, "mill", 11, 14, 90_000),
        (0, "farm", 11, 10, 90_000),
        (0, "farm", 7, 12, 90_000),
        (0, "granary", 22, 16, 90_000),
        (0, "barracks", 21, 10, 90_000),
        (0, "house", 21, 22, 270_000),
        (0, "house", 12, 22, 270_000),
        (0, "house", 14, 23, 270_000),
        (0, "town_center", 15, 6, 90_000),
        (1, "town_center", 16, 31, 270_000),
    ] {
        let street = def_id == hall;
        map.placements.push(MapEntityPlacement {
            def_id: def_id.into(),
            owner_id,
            tile_x,
            tile_y,
            facing_milli_deg,
            footprint_tiles_x: street.then_some(4),
            footprint_tiles_y: street.then_some(3),
        });
    }
    let engine = Engine::new_live(registry, config).map_err(io::Error::other)?;
    let mut runner = EngineRunner::new(engine, 0);
    for (player_id, id, x, y) in [(0, 1, 17_500, 23_500), (1, 2, 18_500, 13_500)] {
        runner.schedule_commands(
            0,
            vec![SimCommand::SetStance {
                entity_ids: vec![id],
                player_id,
                queued: None,
                stance: CombatStance::NoAttack,
            }],
        );
        runner.schedule_commands(
            2 * SIM_TPS,
            vec![SimCommand::Move {
                entity_ids: vec![id],
                player_id,
                queued: None,
                target: Vec2i { x, y },
                formation: None,
                line_end: None,
                facing_milli_deg: None,
            }],
        );
    }
    Ok(runner)
}

#[test]
fn a_live_market_and_oath_street_are_crossed_by_both_sides() {
    use crate::runner::SimRunner;
    let registry = ContentRegistry::from_json(crate::blackwood::TEST_REGISTRY).unwrap();
    let registry = Arc::new(registry);
    for oath in [false, true] {
        let mut runner = showcase(registry.clone(), oath).unwrap();
        let mut crossed = [false; 2];
        for _ in 0..360 {
            runner.tick(&[]);
            let world = runner.engine().world();
            for (i, id) in [1, 2].into_iter().enumerate() {
                let e = world.entities.get(id).unwrap();
                if (17_000..20_000).contains(&e.y) {
                    assert!((17_000..19_000).contains(&e.x));
                    crossed[i] = true;
                }
            }
        }
        assert_eq!(crossed, [true; 2]);
    }
}
