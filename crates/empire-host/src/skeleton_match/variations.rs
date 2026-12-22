//! Change one opening condition after a solo skirmish. Only the viewer's
//! civilization is replaceable. Never expose rolled enemy choices or accept
//! serialized settings, player IDs or a map file name from a HUD request.
use super::{MapSkeletonDef, PACKAGED_CATALOG, Rematch, catalog, team_size};
use empire_contracts::generated::CivilizationDef;
use std::sync::OnceLock;

#[derive(Clone, Debug, serde::Serialize)]
pub(crate) struct Variations {
    seed: i64,
    current: String,
    nations: Vec<(String, String)>,
    fields: Vec<(String, String, String)>,
}

fn fields() -> &'static [MapSkeletonDef] {
    static ALL: OnceLock<Vec<MapSkeletonDef>> = OnceLock::new();
    // The current match can still be reviewed if the catalogue is unavailable.
    ALL.get_or_init(|| catalog(PACKAGED_CATALOG).unwrap_or_default())
}

impl Rematch {
    pub(crate) fn variations(&self, civilizations: &[CivilizationDef]) -> Variations {
        let setup = &self.settings;
        let home = setup.civs.first().and_then(Option::as_deref);
        let here = fields().iter().find(|map| map.id == setup.skeleton);
        let size = here.map(|m| team_size(m, setup.seats));
        Variations {
            seed: setup.seed,
            current: here.map_or_else(String::new, |m| m.display_name.clone()),
            nations: civilizations
                .iter()
                .filter(|c| home.is_some_and(|id| id != c.id))
                .map(|c| (c.id.clone(), c.display_name.clone()))
                .collect(),
            fields: fields()
                .iter()
                .filter(|m| {
                    m.id != setup.skeleton
                        && m.sizes.iter().any(|s| s.seats == setup.seats)
                        && Some(team_size(m, setup.seats)) == size
                })
                .map(|m| (m.id.clone(), m.display_name.clone(), m.question.clone()))
                .collect(),
        }
    }

    pub(crate) fn choose(&self, mode: &str, civilizations: &[CivilizationDef]) -> Option<Self> {
        let Some((kind, id)) = mode.split_once('/') else {
            return self.next(mode);
        };
        let offers = self.variations(civilizations);
        let mut choice = self.clone();
        match kind {
            "map" if offers.fields.iter().any(|m| m.0 == id) => {
                choice.settings.skeleton = id.into();
            }
            "civ" if offers.nations.iter().any(|c| c.0 == id) => {
                *choice.settings.civs.first_mut()? = Some(id.into());
            }
            _ => return None,
        }
        Some(choice)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        blackwood::TEST_REGISTRY,
        skeleton_match::{SkeletonMatch, opening},
    };
    use empire_contracts::generated::AIDifficulty;
    use empire_sim::desktop_ai::Persona;

    #[test]
    fn changing_one_thing_keeps_the_seed_actual_seats_sides_and_opponent_styles() {
        let setup = SkeletonMatch {
            seed: 82225,
            skeleton: "twin_river_crossings".to_string(),
            civs: vec![Some("crescent_sultanate".into()), None],
            difficulties: vec![AIDifficulty::Grandmaster],
            personas: vec![Persona::Merchant],
            ..Default::default()
        };
        let (registry, original) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &setup).unwrap();
        let defs = registry
            .table("civilizations")
            .unwrap()
            .iter()
            .map(|row| serde_json::from_value(row.clone()).unwrap())
            .collect::<Vec<_>>();
        let mut plan = Rematch::from_game(&original, 0).unwrap();
        plan.reversed = true;
        plan.settings.personas = setup.personas;
        let options = plan.variations(&defs);
        assert_eq!(options.seed, 82225);
        assert_eq!(options.nations.len(), 7);
        assert!(options.fields.iter().any(|m| m.0 == "blackwood_pass"));
        for (nation, _) in options.nations {
            let changed = plan.choose(&format!("civ/{nation}"), &defs).unwrap();
            let mut expected = plan.clone();
            expected.settings.civs[0] = Some(nation);
            assert_eq!(changed, expected);
        }
        for (id, _, _) in options.fields {
            let changed = plan.choose(&format!("map/{id}"), &defs).unwrap();
            let mut expected = plan.clone();
            expected.settings.skeleton = id;
            assert_eq!(changed, expected);
            let (_, round) = opening(TEST_REGISTRY, PACKAGED_CATALOG, &changed.settings).unwrap();
            assert_eq!(round.players, original.players);
            assert_eq!(round.seed, original.seed);
        }
        for action in [
            "map/twin_river_crossings",
            "map/unknown",
            "civ/crescent_sultanate",
            "civ/",
            "civ/ironforge_guild/1",
            "civ/unknown",
            "map/../start",
        ] {
            assert_eq!(plan.choose(action, &defs), None);
        }
    }

    #[test]
    fn all_map_changes_preserve_number_and_composition_of_teams() {
        for map in fields() {
            for size in &map.sizes {
                let settings = SkeletonMatch {
                    skeleton: map.id.clone(),
                    seats: size.seats,
                    ..Default::default()
                };
                let plan = Rematch {
                    settings,
                    reversed: false,
                };
                for (id, _, _) in plan.variations(&[]).fields {
                    let m = fields().iter().find(|v| v.id == id).unwrap();
                    assert_ne!(m.id, map.id);
                    assert!(m.sizes.iter().any(|s| s.seats == size.seats));
                    assert_eq!(team_size(map, size.seats), team_size(m, size.seats));
                }
            }
        }
    }
}
