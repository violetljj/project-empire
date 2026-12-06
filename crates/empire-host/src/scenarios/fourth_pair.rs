use std::{io, sync::Arc};

use empire_contracts::generated::{
    AgeId, MapDocument, RevealMode, RulesetId, SimCommand, StartingResourcesMode, TerrainType,
};
use empire_sim::{
    content::ContentRegistry,
    engine::{Engine, MatchConfig, World},
};

use super::Home;
use crate::EngineRunner;

#[derive(Clone, Copy)]
pub(super) enum Scene {
    Cistern,
    Forge,
}

impl Scene {
    pub(super) fn named(id: &str) -> Option<Self> {
        match id {
            "cistern_walls" => Some(Self::Cistern),
            "forge_line" => Some(Self::Forge),
            _ => None,
        }
    }

    pub(super) fn showcase(
        self,
        registry: ContentRegistry,
        mut config: MatchConfig,
    ) -> io::Result<EngineRunner> {
        let court = ("aurelian_empire", "紫宸拜占庭");
        let guild = ("ironforge_guild", "赤铁工坊邦");
        let (id, name, seats, age) = match self {
            Self::Cistern => (
                "cistern_walls",
                "水道与军区城墙",
                [court, guild],
                AgeId::Dark,
            ),
            Self::Forge => (
                "forge_line",
                "木轨与风箱炉坊",
                [guild, court],
                AgeId::Castle,
            ),
        };
        config.ruleset = Some(RulesetId::DesktopV1);
        config.reveal_mode = Some(RevealMode::Explored);
        config.starting_age = Some(age);
        config.starting_resources_mode = Some(StartingResourcesMode::High);
        config.retain_history = Some(true);
        for (player, (civ, name)) in config.players.iter_mut().zip(seats) {
            player.civ_id = civ.into();
            player.name = name.into();
            player.is_ai = false;
            player.ai_difficulty = None;
        }
        let map = &mut config.map;
        map.id = id.into();
        map.template_id = id.into();
        map.name = name.into();
        map.width = 44;
        map.height = 32;
        let cells = (map.width * map.height) as usize;
        map.terrain = vec![TerrainType::Grass; cells];
        map.elevation = vec![1; cells];
        map.placements.clear();
        map.bridges = None;
        map.territory = None;
        map.triggers.clear();
        for (slot, (x, y)) in map.player_starts.iter_mut().zip([(8, 8), (36, 25)]) {
            slot.tile_x = x;
            slot.tile_y = y;
        }
        match self {
            Self::Cistern => cistern_walls(map),
            Self::Forge => forge_line(map),
        }
        let engine = Engine::new_live(Arc::new(registry), config).map_err(io::Error::other)?;
        let mut runner = EngineRunner::new(engine, 0);
        match self {
            Self::Cistern => {
                let district = local_id(runner.engine().world(), "theme_barracks")?;
                runner.schedule_commands(
                    0,
                    vec![SimCommand::LevyDistrict {
                        player_id: 0,
                        queued: None,
                        building_id: district,
                    }],
                );
            }
            Self::Forge => {
                let world = runner.engine().world();
                let furnace = local_id(world, "bellows_foundry")?;
                let armory = local_id(world, "guild_armory")?;
                let recruit = local_id(world, "militia")?;
                runner.schedule_commands(
                    0,
                    vec![SimCommand::Research {
                        player_id: 0,
                        queued: None,
                        building_id: furnace,
                        tech_id: "bellows_timing".into(),
                    }],
                );
                // The cart and workshops must have delivered actual arms before the smith can refit.
                runner.schedule_commands(
                    600,
                    vec![SimCommand::RefitUnit {
                        player_id: 0,
                        queued: None,
                        entity_id: recruit,
                        building_id: armory,
                        to_def_id: "shield_swordsman".into(),
                    }],
                );
            }
        }
        Ok(runner)
    }
}

const ORIGIN: Home = Home { x: 0, y: 0 };

fn cistern_walls(map: &mut MapDocument) {
    for (id, owner, x, y) in [
        ("aqueduct_cistern", 0, 12, 10),
        ("aqueduct_cistern", 0, 17, 10),
        ("theme_barracks", 0, 15, 13),
        ("house", 0, 11, 14),
        ("olive_estate", 0, 4, 16),
        ("terraced_vineyard", 0, 7, 16),
        ("neutral_market", -1, 20, 12),
    ] {
        ORIGIN.place(map, id, owner, x, y);
    }
    for y in 7..=16 {
        if y != 11 {
            ORIGIN.place(map, "palisade_wall", 0, 19, y);
        }
    }
    ORIGIN.place(map, "palisade_gate", 0, 19, 11);
}

fn forge_line(map: &mut MapDocument) {
    for (id, owner, x, y) in [
        ("bellows_foundry", 0, 11, 15),
        ("guild_armory", 0, 11, 17),
        ("militia", 0, 10, 17),
        ("stone_mine", -1, 18, 15),
    ] {
        ORIGIN.place(map, id, owner, x, y);
    }
    for x in 13..=17 {
        ORIGIN.place(map, "timber_rail_depot", 0, x, 15);
    }
}

fn local_id(world: &World, def_id: &str) -> io::Result<u32> {
    world
        .entities
        .iter()
        .find(|e| e.owner_id == 0 && e.def_id == def_id)
        .map(|e| e.id)
        .ok_or_else(|| io::Error::other(format!("missing sandbox {def_id}")))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{blackwood, runner::SimRunner};
    use empire_contracts::generated::SubvertMode;

    fn fixture(name: &str) -> EngineRunner {
        let (registry, config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        super::super::create_runner(name, registry, config).unwrap()
    }

    #[test]
    fn cisterns_supply_a_living_district_and_the_neighboring_market_can_change_hands() {
        let mut runner = fixture("cistern_walls");
        runner.tick(&[]);
        let world = runner.engine().world();
        let hud = empire_sim::mechanics::hud(world, 0).unwrap();
        assert_eq!(hud.networks.unwrap()[0].entity_ids.len(), 2);
        assert_eq!(hud.districts.unwrap()[0].entity_ids.len(), 4);
        let market = hud
            .subvert
            .unwrap()
            .quotes
            .into_iter()
            .find(|q| q.mode == SubvertMode::RecruitBuilding)
            .unwrap()
            .target_entity_id
            .unwrap();
        assert_eq!(world.entities.get(market).unwrap().owner_id, -1);
        runner.tick(&[SimCommand::Subvert {
            player_id: 0,
            queued: None,
            mode: SubvertMode::RecruitBuilding,
            target_entity_id: Some(market),
            target_player_id: None,
            patron_player_id: None,
        }]);
        assert_eq!(
            runner
                .engine()
                .world()
                .entities
                .get(market)
                .unwrap()
                .owner_id,
            0
        );
    }

    #[test]
    fn real_cart_and_furnace_refit_the_same_soldier_on_replay() {
        let mut runner = fixture("forge_line");
        let mut repeat = fixture("forge_line");
        let soldier = local_id(runner.engine().world(), "militia").unwrap();
        for _ in 0..620 {
            runner.tick(&[]);
            repeat.tick(&[]);
        }
        let world = runner.engine().world();
        let hud = empire_sim::mechanics::hud(world, 0).unwrap();
        assert_eq!(hud.rails.unwrap()[0].entity_ids.len(), 5);
        let stock = hud.chain.unwrap();
        assert!(stock.produced > 0 && stock.delivered > 0 && stock.spent > 0);
        assert_eq!(stock.refitted, 1);
        assert_eq!(
            world.entities.get(soldier).unwrap().def_id,
            "shield_swordsman"
        );
        assert!(hud.patents.unwrap().earned > 0);
        assert_eq!(runner.engine().state_hash(), repeat.engine().state_hash());
    }

    #[test]
    fn other_six_civilizations_cannot_build_the_line_or_research_its_patents() {
        use crate::{hud::HudState, runner::WorldView};

        let (registry, mut config) = blackwood::opening(blackwood::TEST_REGISTRY).unwrap();
        let registry = Arc::new(registry);
        config.ruleset = Some(RulesetId::DesktopV1);
        config.starting_age = Some(AgeId::Imperial);
        config.starting_resources_mode = Some(StartingResourcesMode::High);
        config.map.placements.clear();
        config.map.territory = None;
        // Even a workshop transferred through a saved map must not unlock another nation's patents.
        ORIGIN.place(&mut config.map, "castle", 0, 20, 20);
        ORIGIN.place(&mut config.map, "bellows_foundry", 0, 24, 20);
        for player in &mut config.players {
            player.is_ai = false;
        }
        let retired_and_foreign = [
            "steam_foundry",
            "iron_rail_depot",
            "steam_rail_haulage",
            "bellows_foundry",
            "guild_armory",
            "timber_rail_depot",
            "bellows_timing",
            "counterweight_jigs",
            "powder_grading",
            "horse_rail_haulage",
            "armored_supply_bogies",
            "ut_furnace_gauges",
        ];
        for civ in [
            "aegis_kingdom",
            "steppe_khanate",
            "xuanyao_dynasty",
            "crescent_sultanate",
            "frostwolf_jarldom",
            "solaris_dominion",
        ] {
            config.players[0].civ_id = civ.into();
            let engine = Engine::new_live(Arc::clone(&registry), config.clone()).unwrap();
            let mut runner = EngineRunner::new(engine, 0);
            let world = runner.engine().world();
            let worker = local_id(world, "villager").unwrap();
            let castle = local_id(world, "castle").unwrap();
            let foundry = local_id(world, "bellows_foundry").unwrap();
            let mut frame = WorldView::default();
            runner.write_view(&mut frame);
            let card = HudState::for_frame(&frame, &[worker, castle, foundry], None).unwrap();
            assert!(
                card.payload().actions.iter().any(|a| a.id == "build/house"),
                "{civ}"
            );
            for action in &card.payload().actions {
                let target = action.id.rsplit('/').next().unwrap();
                assert!(
                    !retired_and_foreign.contains(&target),
                    "{civ}: {}",
                    action.id
                );
            }
            runner.tick(&[SimCommand::Research {
                player_id: 0,
                queued: None,
                building_id: foundry,
                tech_id: "bellows_timing".into(),
            }]);
            assert!(
                runner
                    .engine()
                    .world()
                    .entities
                    .get(foundry)
                    .unwrap()
                    .production_queue
                    .is_empty(),
                "{civ}"
            );
        }
    }

    #[test]
    fn fresh_desktop_catalogues_publish_only_the_new_workshop_ids() {
        let base = ContentRegistry::from_json(blackwood::TEST_REGISTRY).unwrap();
        let runner = fixture("forge_line");
        let world = runner.engine().world();
        for (old, new) in [
            ("steam_foundry", "bellows_foundry"),
            ("iron_rail_depot", "timber_rail_depot"),
        ] {
            assert!(base.raw_entity(old).unwrap()["cost"].is_object());
            assert!(base.find_entity(new).is_none());
            assert!(world.registry.find_entity(old).is_none());
            assert!(world.registry.entities().iter().all(|e| e.id != old));
            assert!(!world.base_defs.contains_key(old));
            assert!(!world.players[&0].resolved_defs.contains_key(old));
            assert!(world.registry.raw_entity(new).unwrap()["cost"].is_object());
        }
        assert!(
            base.table("techs")
                .unwrap()
                .iter()
                .any(|t| t["id"] == "steam_rail_haulage")
        );
        assert!(world.table_row("techs", "steam_rail_haulage").is_none());
        let active = world.table_row("techs", "horse_rail_haulage").unwrap();
        assert_eq!(active["researchedAtIds"][0], "guild_armory");
        assert_eq!(
            world.table_row("civilizations", "ironforge_guild").unwrap()["uniqueBuildingId"],
            "bellows_foundry"
        );
    }
}
