//! A flag can be uncontested yet blocked by a camp elsewhere in the district.
//! Survey the district itself rather than sending every detachment back to its flag.
use std::collections::BTreeMap;

use empire_contracts::generated::{RegionView, Vec2i};
use serde::{Deserialize, Serialize};

use super::{capture, distance, point, soldier, survey};
use crate::engine::{PlayerView, VisibleEntityView};

#[derive(Clone, Debug, Default, Deserialize, Serialize)]
pub(super) struct Patrol {
    // One timestamp per chart sector, not a record of unseen regional blockers.
    swept: BTreeMap<u32, u32>,
}

fn sector(view: &PlayerView, x: i32, y: i32) -> u32 {
    ((y / 4) * ((view.map_width + 3) / 4) + x / 4) as u32
}

impl Patrol {
    pub fn observe(&mut self, view: &PlayerView, scout: &VisibleEntityView) {
        let (ox, oy) = (scout.x.div_euclid(1000), scout.y.div_euclid(1000));
        let sight = view.resolved_defs[&scout.def_id].vision_radius_tiles;
        for y in (oy - sight).max(0)..=(oy + sight).min(view.map_height - 1) {
            for x in (ox - sight).max(0)..=(ox + sight).min(view.map_width - 1) {
                if x % 4 == 2 && y % 4 == 2 && view.is_visible(x, y) {
                    self.swept.insert(sector(view, x, y), view.tick);
                }
            }
        }
    }

    pub fn destination(
        &self,
        view: &PlayerView,
        scout: &VisibleEntityView,
        region: &RegionView,
        failed: &BTreeMap<u32, u32>,
    ) -> Option<(Option<String>, Vec2i)> {
        let at = capture(region);
        let occupying = view.own_entities.iter().any(|e| {
            soldier(view, e)
                && distance(&point(e), &at) <= 6_000_i64.pow(2)
                && view.known_region_id_at(e.x.div_euclid(1000), e.y.div_euclid(1000))
                    == Some(region.id.as_str())
        });
        let mut approach = None;
        let mut sweep = None;
        let origin = (scout.x.div_euclid(1000), scout.y.div_euclid(1000));
        survey::reachable(view, origin, |x, y, steps, border| {
            let key = (y * view.map_width + x) as u32;
            if steps == 0 || failed.contains_key(&key) {
                return;
            }
            let dx = x - region.capture_tile.x;
            let dy = y - region.capture_tile.y;
            let gap = dx * dx + dy * dy;
            let local = || view.known_region_id_at(x, y) == Some(region.id.as_str());
            if !occupying {
                // Choose a reachable position inside the flag's footprint when possible.
                let rank = (!(gap <= 16 && local()), gap, steps, x, y);
                if approach.is_none_or(|previous| rank < previous) {
                    approach = Some(rank);
                }
            } else if (!view.is_visible(x, y) || border && steps > 2) && local() {
                let visited = self.swept.get(&sector(view, x, y)).copied().unwrap_or(0);
                let rank = (visited, !border, steps, x, y);
                if sweep.is_none_or(|previous| rank < previous) {
                    sweep = Some(rank);
                }
            }
        });
        let (claim, x, y) = if occupying {
            let (_, _, _, x, y) = sweep?;
            (None, x, y)
        } else {
            let (out_of_range, gap, _, x, y) = approach?;
            let dx = origin.0 - region.capture_tile.x;
            let dy = origin.1 - region.capture_tile.y;
            if out_of_range && gap >= dx * dx + dy * dy {
                return None;
            }
            ((!out_of_range).then(|| region.id.clone()), x, y)
        };
        Some((
            claim,
            Vec2i {
                x: x * 1000 + 500,
                y: y * 1000 + 500,
            },
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::desktop_ai::coordinator::hegemony::objective_tests::district_scene;

    #[test]
    fn a_guarded_town_can_send_its_single_free_scout_but_an_unguarded_one_cannot() {
        use super::super::Expedition;
        use empire_contracts::generated::AgeId;
        use std::collections::BTreeSet;

        let engine = district_scene();
        let mut view = engine.world().player_view(0).unwrap();
        let scout = view
            .own_entities
            .iter()
            .find(|e| soldier(&view, e))
            .unwrap()
            .clone();
        let mut guard = scout.clone();
        guard.id = scout.id + 100;
        let mut town = scout.clone();
        town.id = guard.id + 1;
        town.def_id = view
            .resolved_defs
            .values()
            .find(|d| d.tags.iter().any(|t| t == "town_center"))
            .unwrap()
            .id
            .clone();
        town.x -= 6_000;
        view.own_entities = vec![scout.clone(), guard.clone(), town];
        view.age = AgeId::Imperial;
        view.hegemony_countdowns.clear();
        view.visible_attackers.clear();
        view.regions.as_mut().unwrap().retain(|r| r.id == "home");
        let width = view.map_width;
        view.fog = (0..width * view.map_height)
            .map(|i| u8::from(i % width < 20))
            .collect::<Vec<_>>()
            .into();

        let reserved = BTreeSet::from([guard.id]);
        let mut expedition = Expedition::default();
        expedition.known.insert("home".into());
        view.tick = 100;
        let guarded = expedition.review(&view, 1, true, &reserved);
        assert!(
            matches!(guarded, Some(empire_contracts::generated::SimCommand::Move { entity_ids, .. })
            if entity_ids == [scout.id])
        );
        view.own_entities.retain(|e| e.id != guard.id);
        let mut alone = Expedition::default();
        alone.known.insert("home".into());
        assert!(alone.review(&view, 1, true, &reserved).is_none());
    }

    #[test]
    fn once_the_flag_is_manned_the_patrol_surveys_fog_in_that_district() {
        let engine = district_scene();
        let mut view = engine.world().player_view(0).unwrap();
        let region = view
            .regions
            .as_ref()
            .unwrap()
            .iter()
            .find(|r| r.id == "frontier")
            .unwrap();
        let scout = view
            .own_entities
            .iter()
            .find(|e| soldier(&view, e))
            .unwrap();
        let tile = &region.capture_tile;
        let width = view.map_width;
        view.fog = (0..width * view.map_height)
            .map(|i| {
                let (x, y) = (i % width, i / width);
                if (x - tile.x).abs() + (y - tile.y).abs() < 5 {
                    2
                } else {
                    1
                }
            })
            .collect::<Vec<_>>()
            .into();
        let (claim, goal) = Patrol::default()
            .destination(&view, scout, region, &BTreeMap::new())
            .unwrap();
        let (x, y) = (goal.x / 1000, goal.y / 1000);
        assert_eq!(claim, None, "another stop at the flag is not a survey");
        assert_eq!(view.known_region_id_at(x, y), Some(region.id.as_str()));
        assert!(!view.is_visible(x, y));
    }
}
