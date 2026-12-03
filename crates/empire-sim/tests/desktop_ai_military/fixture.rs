use std::{collections::BTreeSet, error::Error, path::PathBuf, process::Command};

use empire_contracts::{
    generated::{
        AgeId, MapRegionBlockers, MapSkeletonDef, RegimentArchetype, RegionBlockerKind,
        ReplayPlayer, RevealMode, RulesetId, VictoryMode,
    },
    map::{MapDocument, MapEntityPlacement, TerrainType},
};
use empire_sim::{
    content::ContentRegistry, engine::MatchConfig, mapgen::skeleton,
    regiments::config::RegimentRules,
};

pub const REGISTRY: &[u8] =
    include_bytes!("../../../empire-client/src/host/registry.generated.json");

pub fn authored_map() -> Result<MapSkeletonDef, Box<dyn Error>> {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../..");
    let result = Command::new("node")
        .args([
            "--experimental-strip-types",
            "tools/map-preview/skeletons.mjs",
        ])
        .current_dir(root)
        .output()?;
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    Ok(
        serde_json::from_slice::<Vec<MapSkeletonDef>>(&result.stdout)?
            .into_iter()
            .find(|def| def.id == "blackwood_pass")
            .expect("authored Blackwood map"),
    )
}

struct Placement<'a> {
    map: &'a mut MapDocument,
    used: BTreeSet<(i32, i32)>,
}

impl<'a> Placement<'a> {
    fn new(map: &'a mut MapDocument, registry: &ContentRegistry) -> Self {
        let mut used = BTreeSet::new();
        for prop in &map.placements {
            let (width, height) = registry.find_entity(&prop.def_id).map_or((1, 1), |def| {
                (
                    prop.footprint_tiles_x.unwrap_or(def.footprint.tiles_x),
                    prop.footprint_tiles_y.unwrap_or(def.footprint.tiles_y),
                )
            });
            for y in prop.tile_y..prop.tile_y + height {
                for x in prop.tile_x..prop.tile_x + width {
                    used.insert((x, y));
                }
            }
        }
        for start in &map.player_starts {
            for dy in -2..6 {
                for dx in -2..3 {
                    used.insert((start.tile_x + dx, start.tile_y + dy));
                }
            }
        }
        Self { map, used }
    }

    fn place(
        &mut self,
        def: &str,
        owner: i32,
        origin: (i32, i32),
        n: i32,
        size: (i32, i32),
        region: Option<usize>,
    ) -> Vec<i32> {
        let mut cells = Vec::new();
        for radius in 0_i32..=11 {
            for dy in -radius..=radius {
                for dx in -radius..=radius {
                    if dx.abs().max(dy.abs()) != radius {
                        continue;
                    }
                    let (x, y) = (origin.0 + dx, origin.1 + dy);
                    let free = (y..y + size.1).all(|y| {
                        (x..x + size.0).all(|x| {
                            if x < 1
                                || y < 1
                                || x >= self.map.width - 1
                                || y >= self.map.height - 1
                                || self.used.contains(&(x, y))
                            {
                                return false;
                            }
                            let index = (y * self.map.width + x) as usize;
                            matches!(
                                self.map.terrain[index],
                                TerrainType::Grass
                                    | TerrainType::Meadow
                                    | TerrainType::Dirt
                                    | TerrainType::Sand
                            ) && region.is_none_or(|region| {
                                self.map
                                    .territory
                                    .as_ref()
                                    .expect("territory")
                                    .tile_region_indices[index]
                                    == region as i32
                            })
                        })
                    });
                    if !free {
                        continue;
                    }
                    for yy in y..y + size.1 {
                        for xx in x..x + size.0 {
                            self.used.insert((xx, yy));
                        }
                    }
                    cells.push(self.map.placements.len() as i32);
                    self.map.placements.push(MapEntityPlacement {
                        def_id: def.into(),
                        owner_id: owner,
                        tile_x: x,
                        tile_y: y,
                        facing_milli_deg: 0,
                        footprint_tiles_x: None,
                        footprint_tiles_y: None,
                    });
                    if cells.len() == n as usize {
                        return cells;
                    }
                }
            }
        }
        cells
    }
}

pub fn config(
    registry: &ContentRegistry,
    map: &MapSkeletonDef,
    rules: &RegimentRules,
    seed: i64,
) -> Result<MatchConfig, Box<dyn Error>> {
    let mut map = skeleton::generate_desktop(registry, map, seed, 4, false)?.map;
    let homes: Vec<_> = map
        .player_starts
        .iter()
        .map(|slot| (slot.tile_x, slot.tile_y))
        .collect();
    let territory = map.territory.as_ref().expect("Blackwood district layout");
    let home_regions: BTreeSet<_> = homes
        .iter()
        .map(|&(x, y)| territory.tile_region_indices[(y * map.width + x) as usize])
        .collect();
    let mut fronts: Vec<_> = territory
        .regions
        .iter()
        .enumerate()
        .filter(|(i, _)| !home_regions.contains(&(*i as i32)))
        .map(|(i, region)| (i, region.capture_tile.x, region.capture_tile.y))
        .collect();
    let center = (map.width / 2, map.height / 2);
    fronts.sort_by_key(|&(i, x, y)| ((x - center.0).pow(2) + (y - center.1).pow(2), i));
    let mut place = Placement::new(&mut map, registry);
    let archetypes = [
        RegimentArchetype::Spear,
        RegimentArchetype::Archer,
        RegimentArchetype::LightCavalry,
        RegimentArchetype::HeavyCavalry,
    ];
    for (owner, &(x, y)) in homes.iter().enumerate() {
        let owner = owner as i32;
        for (index, kind) in archetypes.into_iter().enumerate() {
            let profile = rules.profile(kind);
            let offset = [(-5, 0), (5, 0), (0, -5), (0, 6)][index];
            let placed = place.place(
                &profile.def_id,
                owner,
                (x + offset.0, y + offset.1),
                profile.regiment.size,
                (1, 1),
                None,
            );
            assert_eq!(
                placed.len(),
                profile.regiment.size as usize,
                "opening cohort at seat {owner}"
            );
        }
        place.place("house", owner, (x + 4, y - 4), 4, (2, 2), None);
        place.place("barracks", owner, (x - 6, y - 4), 1, (3, 3), None);
    }
    for (pair, &(region, x, y)) in fronts.iter().take(2).enumerate() {
        let outpost = &registry
            .find_entity("outpost")
            .expect("outpost content")
            .footprint;
        let camp = place.place(
            "outpost",
            -1,
            (x, y + 2),
            1,
            (outpost.tiles_x, outpost.tiles_y),
            Some(region),
        );
        if !camp.is_empty() {
            place
                .map
                .territory
                .as_mut()
                .expect("Blackwood districts")
                .regions[region]
                .blockers
                .get_or_insert_with(Vec::new)
                .push(MapRegionBlockers {
                    kind: RegionBlockerKind::BanditCamp,
                    placement_indices: camp,
                });
        }
        // Full cohorts at either end of the contested clearing expose a real unfavorable matchup.
        let cavalry = rules.profile(RegimentArchetype::HeavyCavalry);
        let spears = rules.profile(RegimentArchetype::Spear);
        place.place(
            &cavalry.def_id,
            (pair * 2) as i32,
            (x - 3, y),
            cavalry.regiment.size,
            (1, 1),
            None,
        );
        place.place(
            &spears.def_id,
            (pair * 2 + 1) as i32,
            (x + 3, y),
            spears.regiment.size,
            (1, 1),
            None,
        );
    }
    let players = [
        "aegis_kingdom",
        "steppe_khanate",
        "xuanyao_dynasty",
        "aurelian_empire",
    ]
    .into_iter()
    .enumerate()
    .map(|(i, id)| ReplayPlayer {
        player_id: i as i32,
        civ_id: id.into(),
        name: id.into(),
        team: i as i32,
        color_index: i as i32,
        is_ai: false,
        ai_difficulty: None,
    })
    .collect();
    Ok(MatchConfig {
        ruleset: Some(RulesetId::DesktopV1),
        seed,
        map,
        players,
        max_population_cap: None,
        victory_mode: Some(VictoryMode::Conquest),
        diplomacy_locked: None,
        starting_age: Some(AgeId::Imperial),
        starting_resources_mode: None,
        reveal_mode: Some(RevealMode::Normal),
        treaty_minutes: None,
        seasons_enabled: None,
        retain_history: Some(true),
    })
}
