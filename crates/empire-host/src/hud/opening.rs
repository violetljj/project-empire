//! Facts for the first home, not inferred from population, timber or missing
//! needs. A satisfied household and a city without any homes both have no gaps.
use empire_contracts::generated::{
    AdvancingAge, AgeProgressSource, DesktopHudMechanics, DesktopHudStateFirstHome as Stage,
    EntityActionState, EntityKind,
};
use empire_sim::engine::PlayerView;

pub(super) fn first_home(
    view: &PlayerView,
    mechanics: Option<&DesktopHudMechanics>,
) -> Option<Stage> {
    let goal = mechanics?.age_progress.as_ref()?;
    if goal.target_age != AdvancingAge::Feudal
        || goal.current >= goal.threshold
        || !goal
            .sources
            .iter()
            .any(|s| s.kind == AgeProgressSource::Prosperity)
    {
        return None;
    }

    let mut stage = Stage::NoFarm;
    for entity in &view.own_entities {
        if entity.hp <= 0 || entity.action == EntityActionState::Dead {
            continue;
        }
        let Some(def) = view.resolved_defs.get(&entity.def_id) else {
            continue;
        };
        if def.kind != EntityKind::Building {
            continue;
        }
        if def.tags.iter().any(|t| t == "house") {
            if entity.is_complete {
                return None;
            }
            stage = Stage::HouseBuilding;
        } else if matches!(stage, Stage::NoFarm | Stage::FarmBuilding)
            && def.tags.iter().any(|t| t == "farm")
        {
            stage = if entity.is_complete {
                Stage::FarmReady
            } else {
                Stage::FarmBuilding
            };
        }
    }
    Some(stage)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{
        SimSpeed,
        blackwood::TEST_REGISTRY,
        hud::HudState,
        skeleton_match::{self, PACKAGED_CATALOG, SkeletonMatch},
    };

    #[test]
    fn founding_guidance_observes_sites_not_the_current_selection_or_the_opponent() {
        let settings = SkeletonMatch {
            seed: 2437,
            civs: vec![Some("aegis_kingdom".into()), None],
            ..Default::default()
        };
        let (host, _) = skeleton_match::spawn(
            TEST_REGISTRY,
            PACKAGED_CATALOG,
            &settings,
            SimSpeed::Normal,
            true,
        )
        .unwrap();
        let frame = host.sample_view().current;
        let hud = HudState::for_frame(&frame, &[], None).unwrap();
        assert_eq!(hud.payload().first_home, Some(Stage::NoFarm));
        let mut view = frame.player_view.as_deref().unwrap().clone();
        let state = |v: &PlayerView| first_home(v, frame.mechanics.as_ref());
        let mut site = view.own_entities[0].clone();
        site.id = view.own_entities.last().unwrap().id + 1;
        site.def_id = "farm".into();
        site.is_complete = false;
        view.own_entities.push(site.clone());
        assert_eq!(state(&view), Some(Stage::FarmBuilding));
        view.own_entities.last_mut().unwrap().is_complete = true;
        assert_eq!(state(&view), Some(Stage::FarmReady));
        site.id += 1;
        site.def_id = "house".into();
        view.own_entities.push(site.clone());
        assert_eq!(state(&view), Some(Stage::HouseBuilding));
        view.own_entities.last_mut().unwrap().hp = 0;
        assert_eq!(state(&view), Some(Stage::FarmReady));
        site.is_complete = true;
        site.id += 1;
        view.own_entities.push(site);
        assert_eq!(state(&view), None);
    }
}
